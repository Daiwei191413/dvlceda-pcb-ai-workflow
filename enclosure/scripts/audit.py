"""离线检查保存态 .epcb2、脚网和可选原生回读。只读，Python 3.9+。"""
import argparse, csv, hashlib, io, json, re, sys
from pathlib import Path
from collections import Counter, defaultdict

def require(ok, msg):
    if not ok:
        raise ValueError(msg)

def contents(file):
    return Path(file).read_text(encoding="utf-8-sig")

def records(file):
    """仅接收单 PCB、保存态的逐行记录。拒绝增量日志。"""
    doc = None
    seen = set()
    for i, line in enumerate(contents(file).splitlines(), 1):
        require(line.endswith('|') and '||' in line, f'第 {i} 行格式异常')
        h, v = map(json.loads, line[:-1].split('||', 1))
        require(isinstance(v, dict) and not h.get('deleted') and not h.get('delete'), f'第 {i} 行非完整记录')
        t = h['type']
        if t == 'DOCHEAD':
            require(doc != 'PCB', 'PCB 须为唯一且最后的文档，先分离其他板')
            doc = v['docType']
        if doc == 'PCB':
            if t != 'DOCHEAD':
                key = t, h['id']
                require(key not in seen, f'重复记录 {key}，疑似增量文件')
                seen.add(key)
            yield h, v
    require(doc == 'PCB', '找不到 PCB 文档')

def net(n):
    require(isinstance(n, str), '网络缺失，未接须显式给空字符串')
    return n.strip()

def unique(values, label):
    bad = [k for k,n in Counter(values).items() if n != 1]
    require(not bad, f'{label}重复 {bad[:5]}')

def board(file):
    rec = list(records(file))
    result = {'uuid':rec[0][1]['uuid']}
    comps = {h['id']:v['layerId'] for h,v in rec if h['type']=='COMPONENT'}
    labels = {}
    for h,v in rec:
        if h['type']=='ATTR' and v.get('key')=='Designator' and v.get('parentId') in comps:
            pid = v['parentId']
            require(pid not in labels and v['value'].strip(), '缺少或重复位号')
            labels[pid] = v['value'].strip()
    require(labels.keys()==comps.keys() and comps, '器件未全部关联位号')
    unique(labels.values(), '位号')
    sides = {labels[k]:v for k,v in comps.items()}
    pads = Counter()
    for h,v in rec:
        if h['type']=='PAD_NET':
            tag, pid, pin, objid = json.loads(h['id'])
            require(tag=='PAD_NET' and str(pin).strip() and objid, '异常 PAD_NET')
            pads[labels[pid],str(pin).strip(),net(v['padNet'])] += 1
    require(pads, '没有 PAD_NET，不可判断')
    result['components'] = len(sides)
    result['pad_net_records'] = sum(pads.values())
    result['layers'] = {str(v['layerId']):v['layerType'] for h,v in rec if h['type']=='LAYER'}
    result['objects'] = dict(Counter(h['type'] for h,v in rec))
    result['shell_features'] = [dict(id=h['id'],kind=v.get('type',v.get('shellType')),layer=v.get('layerId'),
      depth_mm=round(v['depth']*.0254,6) if 'depth' in v else None) for h,v in rec if h['type'] in ('SHELL','SHELL_ENTITY')]
    # 比较完整封装记录与板记录。仅忽略 PCB 文件头、元信息和原生外壳。
    lines = contents(file).splitlines()
    start = max(i for i,s in enumerate(lines) if json.loads(s.split('||',1)[0])['type']=='DOCHEAD')
    sig = lines[:start]+[s for s in lines[start:] if json.loads(s.split('||',1)[0])['type'] not in ('DOCHEAD','META','SHELL','SHELL_ENTITY')]
    result['non_shell_sha256'] = hashlib.sha256('\n'.join(sig).encode()).hexdigest()
    return result, sides, pads

def source(file, encoding):
    text = Path(file).read_text(encoding=encoding)
    rows = []
    if text.lstrip().startswith('FILE_TYPE = EXPANDEDNETLIST;'):
        lines = text.splitlines()
        require(text.rstrip().endswith('END.'), '网表未完整结束')
        current = None
        for i,line in enumerate(lines):
            token = line.strip()
            if token.startswith('NET_NAME'):
                require(token=='NET_NAME', f'不支持的 NET_NAME 行 {i+1}')
                current = lines[i+1].strip()
                require(re.fullmatch(r"'[^']+'",current), '网络名换行或转义，请导出 CSV')
                current = current[1:-1]
            if token.startswith('NODE_NAME'):
                fields = token.split()
                require(current and len(fields)==3 and fields[0]=='NODE_NAME', f'异常 NODE_NAME 行 {i+1}')
                rows.append((*fields[1:],current))
    else:
        reader = csv.DictReader(io.StringIO(text))
        cols = ('ref','pin','net') if 'ref' in (reader.fieldnames or []) else ('位号','脚号','网络')
        require(set(cols)<=set(reader.fieldnames or []), 'CSV 需要 ref,pin,net 或 位号,脚号,网络')
        unique(reader.fieldnames, 'CSV 列')
        for row in reader:
            require(None not in row, 'CSV 列数不符')
            rows.append(tuple(row[k] for k in cols))
    require(rows, '源脚表为空')
    out = {}
    for r,p,n in rows:
        k = r.strip(),p.strip()
        require(all(k) and k not in out, f'重复或空的源脚 {k}')
        out[k] = net(n)
    return out

def mapped(src, file, errors):
    """仅接受逐脚明确批准的同位号焊盘映射或已核实的未连标记。"""
    rules = {}
    if file:
        for row in csv.DictReader(io.StringIO(contents(file))):
            k = row['ref'].strip(),row['pin'].strip()
            target = row['pad'].strip()
            n = row['source_net'].strip()
            require(k in src and k not in rules and src[k]==n and target and row['reason'].strip(),f'映射失配 {k}')
            if row['mode']=='mark':
                require(n in ('NC','未连') and target==k[1], 'mark 仅将已核实的定位点记为空网')
                n = ''
            else:
                require(row['mode']=='pad' and n and target!=k[1], 'pad 须映射到另一同网焊盘')
            rules[k] = target,n
    wanted = {}
    for (r,p),n in src.items():
        t, exp = rules.get((r,p),(p,n))
        if (r,t) in wanted and wanted[r,t]!=exp:
            errors.append(f'{r}.{t} 两个源网络不能合并')
        wanted[r,t] = exp
    return wanted,len(rules)

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('pcb')
    ap.add_argument('--source',help='UTF-8 CSV 或展开的 pstxnet.dat')
    ap.add_argument('--encoding',default='utf-8-sig')
    ap.add_argument('--mapping',help='已核准的逐脚例外 CSV')
    ap.add_argument('--snapshot',help='readback.js 返回的完整 JSON')
    ap.add_argument('--baseline',help='仅结构变更时比较原始 .epcb2 非外壳记录')
    args = ap.parse_args()
    result,sides,pads = board(args.pcb)
    errors = []
    groups = defaultdict(list)
    for (r,p,n),count in pads.items():
        groups[r,p].extend([n]*count)
    actual = {}
    for k,v in groups.items():
        if len(set(v))!=1:
            errors.append(f'{k} 同号多盘异网 {v}')
        actual[k] = v[0]
    result['logical_pins'] = len(actual)
    result['multi_pad'] = {f'{r}.{p}':len(ns) for (r,p),ns in groups.items() if len(ns)>1}
    result['no_pad_net'] = sorted(set(sides)-{k[0] for k in groups})
    result.update(source='未查',readback='未查',drc='未查',baseline='未查')
    require(not args.mapping or args.source, '映射必须提供源脚表')
    if args.source:
        src = source(args.source,args.encoding)
        expected,nmaps = mapped(src,args.mapping,errors)
        result['source'] = dict(pins=len(src),explicit_rules=nmaps,targets=len(expected))
        for k in sorted(set(expected)|set(actual)):
            if expected.get(k)!=actual.get(k):
                errors.append(f'{k[0]}.{k[1]} 源 {expected.get(k)!r} 板 {actual.get(k)!r}')
    if args.snapshot:
        env = json.loads(contents(args.snapshot))
        require(env['ok'] is True, 'CLI 执行失败')
        data = env['value']
        require(data['uuid']==result['uuid'], '回读 PCB UUID 不符')
        ss = {}; sp = Counter()
        for r,side,pp in data['cs']:
            require(r not in ss, '回读位号重复')
            ss[r]=side
            for p in pp:
                sp[r,str(p[0]),net(p[1])] += 1
        result['readback'] = dict(components=len(ss),pads=sum(sp.values()))
        if sides!=ss: errors.append('器件或安装面与回读不一致')
        if pads!=sp: errors.append(f'焊盘多重集不同，文件多 {list((pads-sp).items())[:5]}，回读多 {list((sp-pads).items())[:5]}')
        dr = data['drc']
        result['drc'] = {k:dr.get(k) for k in ['state','totalCount','failedItems','checkedAt']}
        if not (dr.get('state')=='passed' and dr.get('totalCount')==0 and dr.get('failedItems')==0 and dr.get('violations')==[]):
            errors.append('DRC 非零或返回不完整，查原始结果')
    if args.baseline:
        base = board(args.baseline)[0]
        result['baseline'] = base['non_shell_sha256']==result['non_shell_sha256']
        if not result['baseline']: errors.append('非外壳记录有变化，请核对差异')
    result['issues'] = errors
    result['scope'] = '仅所列记录，不证明铜形连通、阻抗、几何配合或加工可行'
    print(json.dumps(result,ensure_ascii=False,indent=2))
    return 1 if errors else 0

if __name__=='__main__':
    try: sys.exit(main())
    except (OSError,ValueError,KeyError,IndexError,TypeError,AttributeError,csv.Error) as e:
        sys.exit('输入或格式不支持：'+str(e))
