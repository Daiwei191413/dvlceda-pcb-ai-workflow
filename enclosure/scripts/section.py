"""从单件三角化 OBJ 沿高度轴穿线。用底座上的整料点校准，再检查盲槽。"""
import argparse, json, math, sys
from pathlib import Path

def sample(path, axes, points, tol):
    # axes 是板 X、板 Y、向 PCB 的高度分别对应的 OBJ 分量，例如 x,-z,y。
    names = axes.lower().split(',')
    if sorted(names)!=sorted(set(names)) or sorted(k.lstrip('-') for k in names)!=list('xyz') or any(len(k)>2 or k.startswith('--') for k in names):
        raise ValueError('坐标轴必须为 x,y,z 的有符号排列')
    idx = [('xyz'.index(k[-1]),-1 if k.startswith('-') else 1) for k in names]
    verts, hits = [],[[] for _ in points]
    for raw in Path(path).read_text(encoding='utf-8-sig').splitlines():
        row = raw.split('#',1)[0].split()
        if not row: continue
        if row[0]=='v':
            vec = list(map(float,row[1:4]))
            if len(row)!=4 or not all(map(math.isfinite,vec)):raise ValueError('只支持毫米制笛卡尔顶点')
            verts.append(tuple(vec[i]*s for i,s in idx))
        if row[0]!='f':continue
        if len(row)!=4:raise ValueError('需要三角化 OBJ')
        ids = [int(s.split('/')[0]) for s in row[1:]]
        if min(ids)<1:raise ValueError('要求正顶点索引')
        (x,y,z),(a,b,c),(d,e,f) = [verts[i-1] for i in ids]
        det = (a-x)*(e-y)-(d-x)*(b-y)
        if abs(det)<1e-12:continue
        for j,(px,py) in enumerate(points):
            u=((px-x)*(e-y)-(d-x)*(py-y))/det
            v=((a-x)*(py-y)-(px-x)*(b-y))/det
            if min(u,v,1-u-v)>=-1e-9:
                hits[j].append(z+u*(c-z)+v*(f-z))
    def merge(values):
        out=[]
        for v in sorted(values):
            if not out or abs(v-out[-1])>min(1e-5,tol/10):out.append(v)
        return out
    return [merge(s) for s in hits]

def evaluate(data, thick, depth, tol):
    if any(len(z)!=2 for z in data):
        raise ValueError('剖线交点非两个，请排查穿孔、槽边、装配重叠或网格缺面')
    lo,hi = data[0]
    if abs(hi-lo-thick)>tol:raise ValueError('整料点厚度不符，核实单位、轴向及取点')
    out=[]
    for x,y in data[1:]:
        ok=abs(lo-x)<=tol and abs(hi-y-depth)<=tol and abs((y-x)-(thick-depth))<=tol
        out.append(dict(from_board=round(hi-y,6),from_outside=round(x-lo,6),floor=round(y-x,6),ok=ok))
    return out

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('obj')
    p.add_argument('--axes',required=True)
    p.add_argument('--solid',nargs=2,type=float,required=True)
    p.add_argument('--point',nargs=2,type=float,action='append',required=True)
    for n in ('thickness','depth','tol'):p.add_argument('--'+n,type=float,required=True)
    a=p.parse_args()
    try:
        pts=[a.solid]+a.point
        if not all(math.isfinite(x) for pt in pts for x in pt) or not all(math.isfinite(x) for x in [a.tol,a.thickness,a.depth]) or not (0<a.tol<min(a.depth,a.thickness-a.depth)/2):
            raise ValueError('需有限坐标、正盲槽深度和足够小的比较容差')
        data=sample(a.obj,a.axes,pts,a.tol)
        rows=evaluate(data,a.thickness,a.depth,a.tol)
        print(json.dumps(dict(xy=pts,hits_mm=data,blind_slots_mm=rows),indent=2))
        sys.exit(0 if all(r['ok'] for r in rows) else 1)
    except (OSError,IndexError,ValueError) as e:sys.exit('无法核实：'+str(e))
