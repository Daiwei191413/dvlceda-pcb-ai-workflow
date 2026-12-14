"""对已经核准的单个活动 PCB 执行原生引脚读取与规则检查。无需切页。"""
import argparse, json, subprocess, sys
from pathlib import Path

def capture(exe,session,project,uuid,output):
    path = Path(output)
    if path.exists() or path.suffix.lower()!='.json' or not path.parent.is_dir():
        raise ValueError('请选择已存在的检查目录下未占用的 .json 文件名')
    if not all([session,project,uuid]):raise ValueError('请核实会话、工程名、板 UUID')
    args = json.dumps({'project':project,'uuid':uuid},ensure_ascii=False)
    cmd=[exe,'invoke','--session',session,'--args',args,'--code-file',
         str(Path(__file__).resolve().with_name('readback.js')),'--timeout','150000']
    r=subprocess.run(cmd,capture_output=True,timeout=170,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    if r.returncode:raise ValueError('CLI 未完成，先核对会话与 invoke --help。超时不要重复提交')
    v=json.loads(r.stdout.decode('utf-8-sig'))
    if v.get('ok') is not True or v['value']['uuid']!=uuid or not v['value']['cs'] or not isinstance(v['value']['drc'],dict):
        raise ValueError('结果缺项或工程不符合，未写文件')
    with path.open('x',encoding='utf-8') as fp:
        json.dump({'ok':True,'value':v['value']},fp,ensure_ascii=False)
    print('已保存本地回读。接着用 audit.py 检查，写出文件本身不代表 DRC 通过。')

if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--exe',default='lceda-pro',help='已核实的嘉立创桌面客户端命令或完整路径')
    for k in ['session','project','uuid','output']:ap.add_argument('--'+k,required=True)
    try:capture(**vars(ap.parse_args()))
    except subprocess.TimeoutExpired:sys.exit('请求超时，编辑器可能仍在工作，先查状态')
    except (ValueError,OSError,KeyError,TypeError) as e:sys.exit('无法获取回读：'+str(e))
