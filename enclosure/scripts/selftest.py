"""完全离线的合成回归。临时目录由调用者指定，不会启动 EDA。"""
import argparse, json, os, subprocess, sys, tempfile
from pathlib import Path
from section import sample, evaluate
from trial_slot import generate
from audit import board, require

def run(d):
    data=[]
    def row(t,ident,**fields):
        pack=lambda obj: json.dumps(obj,separators=(',',':'))
        data.append(pack(dict(type=t,ticket=len(data)+1,id=ident))+'||'+pack(fields)+'|\n')
    row('DOCHEAD','h',docType='PCB',uuid='unit')
    row('LAYER','l54',layerId=54,layerType='3D_SHELL_TOP')
    row('LAYER','l55',layerId=55,layerType='3D_SHELL_BOTTOM')
    row('SHELL','body',shellType='T&B',shellHeight=500,thickness=12,pcbHeight=150,
        bottomHeight=150,topInnerHeight=0,bottomInnerHeight=0,path=[['R',0,900,1500,900,0,0]])
    row('SHELL_ENTITY','slab',layerId=55,type='ENTITY',entityBelong='LOWER_SHELLS',
        refs=[''],depth=150,path=[['R',0,900,1500,900,0,0]])
    for idx,(ref,nets) in enumerate([('X4',[('1','SIG'),('2','GND'),('2','GND')]),
                                    ('C3',[('1','SIG'),('2','BIAS')]),('K2',[('1','GND')])]):
        cid='c'+str(idx)
        row('COMPONENT',cid,layerId=2 if idx==0 else 1)
        row('ATTR','a'+cid,key='Designator',parentId=cid,value=ref)
        for num,(p,n) in enumerate(nets):
            row('PAD_NET',json.dumps(['PAD_NET',cid,p,str(num)]),padNet=n)
    # 极小格式片段，仅测试解析。缺少封装和层叠，切勿直接导入。
    f=d/'fragment.epcb2'
    f.write_text(''.join(data),encoding='utf8')
    assets=Path(__file__).resolve().parent.parent/'assets'
    command=[sys.executable,'-B',str(Path(__file__).with_name('audit.py')),str(f),'--source',str(assets/'pins.csv')]
    def check(cmd,expected,key):
        r=subprocess.run(cmd,capture_output=True,timeout=15,encoding='utf-8',env=dict(os.environ,PYTHONUTF8='1'))
        require(r.returncode==expected, r.stderr or r.stdout[:220])
        j=json.loads(r.stdout)
        require(any(key in e for e in j['issues']) if key else not j['issues'],str(j['issues']))
        return j
    check(command,1,'K2.2')
    full=command+['--mapping',str(assets/'mapping.csv')]
    ok=check(full,0,'')
    require(ok['multi_pad']=={'X4.2':2} and ok['logical_pins']==5,'多焊盘丢失')
    bad=d/'fault.csv'
    bad.write_text((assets/'pins.csv').read_text(encoding='utf-8').replace('C3,2,BIAS','C3,2,GND'),encoding='utf-8')
    check(command[:-1]+[str(bad)]+full[-2:],1,'C3.2')
    out=d/'trial'
    m=generate(f,out,6,7,3,4,1,uid='unit')
    require(m['normalized_empty_ref'] and m['intended_floor_mm']==2.81,'深度或引用错误')
    require(board(out/f.name)[0]['non_shell_sha256']==ok['non_shell_sha256'],'改动非壳体记录')
    for sub,depth in [('bad',4),('trial',1)]:
        try:generate(f,d/sub,6,7,3,4,depth)
        except ValueError:pass
        else:raise ValueError('未拒绝穿底或覆盖')
    points=[(1.1,1.3),(6.2,6.4)]
    mesh=d/'section.obj'
    # 只为两个取样点构造三个平面片段。
    mesh.write_text('v 0 0 0\nv 20 0 0\nv 0 20 0\nv 0 0 4\nv 5 0 4\nv 0 5 4\n'
                    'v 5 5 3\nv 10 5 3\nv 5 10 3\nf 1 2 3\nf 4 5 6\nf 7 8 9\n',encoding='ascii')
    for axis,good in [('x,y,z',True),('x,y,-z',False)]:
        require(evaluate(sample(mesh,axis,points,.01),4,1,.01)[0]['ok']==good,'正反向判定错误')
    print('PASS 脚网、同号多盘、并脚审批、错网、候选槽、拒绝覆盖与穿底、正反剖面')

if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--work',required=True,help='已有可写的非工程临时目录')
    a=ap.parse_args()
    with tempfile.TemporaryDirectory(dir=Path(a.work).resolve()) as folder:
        run(Path(folder))
