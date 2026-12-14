"""仅为已存在的简化上下壳生成一个顶向下切的实体槽候选。只在新目录输出。"""
import argparse, json, math, secrets, sys
from pathlib import Path
from audit import board, records, require

def generate(f, dest, x, y, width, length, cut, *, uid=None):
    f, dest = Path(f).resolve(), Path(dest).resolve()
    require(f.suffix.lower()=='.epcb2' and not dest.exists(), '输入单板 .epcb2，输出目录必须不存在')
    require(not any(list(p.glob('*.eprj3')) for p in [dest.parent,*dest.parents[1:]]), '请在 EDA 工程外生成候选')
    require(all(math.isfinite(i) for i in (x,y,width,length,cut)) and min(width,length,cut)>0, '尺寸无效')
    original = f.read_bytes()
    before = board(f)[0]
    if uid: require(before['uuid']==uid,'文档 UUID 不一致')
    require(before['layers'].get('54')=='3D_SHELL_TOP' and before['layers'].get('55')=='3D_SHELL_BOTTOM','层映射不符')
    rec = list(records(f))
    shapes = [v for h,v in rec if h['type']=='SHELL']
    ents = [v for h,v in rec if h['type']=='SHELL_ENTITY']
    require(len(shapes)==1 and shapes[0]['shellType']=='T&B', '需要一个上下壳边框')
    require(len(ents)==1 and ents[0].get('type')=='ENTITY' and ents[0]['layerId']==55
            and ents[0]['entityBelong']=='LOWER_SHELLS' and ents[0].get('refs',[]) in ([],['']),
            '仅支持一块无其他特征的矩形下壳实体，请先做练习副本')
    shell, base = shapes[0],ents[0]
    require(not any(k in before['objects'] for k in ['SHELL_CUT','CREASE','SHELL_SCREW']), '含其他壳特征')
    total = shell['shellHeight']*.0254
    thick = base['depth']*.0254
    require(0<cut<thick<total and abs(shell['bottomHeight']*.0254-thick)<.001
            and abs(shell['pcbHeight']*.0254-thick)<.001 and shell['topInnerHeight']==shell['bottomInnerHeight']==0,
            '需底座实体厚度与下壳高度、PCB 基准一致，内高均为零，且不穿底')
    require(thick-cut>shell['thickness']*.0254, '切入壳皮，停止')
    for region in [shell,base]:
        require(len(region['path'])==1,'仅支持单矩形')
        kind,left,top,w,ht,rot,rad = region['path'][0]
        require(kind=='R' and rot==rad==0 and w>0 and ht>0,'只支持未旋转直角矩形')
        require(left*.0254<x and x+width<(left+w)*.0254 and (top-ht)*.0254<y and y+length<top*.0254,
                '槽未在壳体与底座内部')
    depth=total-thick+cut
    trans=lambda a: round(a/.0254,6)
    ids={h.get('id') for h,v in rec}
    header=dict(type='SHELL_ENTITY',ticket=max(h.get('ticket',0) for h,v in rec)+1,id=secrets.token_hex(8))
    require(header['id'] not in ids,'ID 碰撞')
    data=dict(partitionId='',groupId=0,locked=False,layerId=54,type='SLOT',depth=trans(depth),
              refs=[],strokeWidth=0.2,path=[['R',trans(x),trans(y+length),trans(width),trans(length),0,0.0]],
              slotOptions=['ENTITY'])
    pack=lambda s:json.dumps(s,ensure_ascii=False,separators=(',',':')).encode()
    require(f.read_bytes()==original,'读取期间文件发生变化')
    nl=b'\r\n' if b'\r\n' in original else b'\n'
    # 部分客户端把无侧边绑定序列化成一个空 ID。仅在候选内规范这一块实体。
    normalized = base.get('refs')==['']
    if normalized:
        rows = original.splitlines(keepends=True)
        for i,line in enumerate(rows):
            head,body=line.split(b'||',1)
            if json.loads(head.decode('utf-8-sig'))['type']=='SHELL_ENTITY':
                original_entity=json.loads(body.rstrip()[:-1])
                require(original_entity==base, '基准实体歧义')
                original_entity['refs']=[]
                rows[i]=head+b'||'+pack(original_entity)+b'|'+nl
        original=b''.join(rows)
    dest.mkdir()
    out=dest/f.name
    with out.open('xb') as stream:
        stream.write(original+(b'' if original.endswith(b'\n') else nl)+pack(header)+b'||'+pack(data)+b'|'+nl)
    after=board(out)[0]
    require(before['non_shell_sha256']==after['non_shell_sha256'] and len(after['shell_features'])==3,'副本复核失败')
    return dict(feature=header['id'],candidate=out.name,normalized_empty_ref=normalized,layer=54,depth_field_mm=round(depth,6),
                intended_floor_mm=round(thick-cut,6),status='候选，须格式校验、重开选中并测真实截面')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('pcb');p.add_argument('new_directory')
    p.add_argument('--rect',type=float,nargs=4,metavar=('X','Y','W','H'),required=True,help='毫米，左下角，X右Y上，与文件原点一致')
    p.add_argument('--cut',type=float,required=True,help='从贴板面向下切入实体的毫米数')
    p.add_argument('--uuid',required=True,help='先用 audit.py 回读')
    a=p.parse_args()
    try:print(json.dumps(generate(a.pcb,a.new_directory,*a.rect,a.cut,uid=a.uuid),ensure_ascii=False))
    except (ValueError,OSError,KeyError,TypeError,IndexError) as e:sys.exit('停止：'+str(e))
