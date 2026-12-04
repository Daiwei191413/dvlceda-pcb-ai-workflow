#!/usr/bin/env python3
"""EDA 启动器：发现本机嘉立创EDA专业版安装位置 → 拉起进程 → 轮询 Bridge 直到 run-api-gateway 扩展完成握手。

只做「拉起 + 等握手」：不打开工程、不写任何设计数据、不安装扩展、不下单（红线同 SKILL.md）。
前提：run-api-gateway 扩展已在 EDA 里启用（一次性人工安装）；Bridge 建议先行启动（--start-bridge 可代起，需 node）。
实测坑位见 data/known-pitfalls.json：BR-07（间接启动会被执行环境静默拦截，须直接执行 exe）、
BR-08（扩展握手需半分钟量级，须轮询等待）、EN-01（安装位置用注册表发现）、EV-04（版本 API 名）。

用法：
  python scripts/eda_launch.py                     # 发现 → 拉起 → 等握手
  python scripts/eda_launch.py --start-bridge      # Bridge 不在线时代为启动
  python scripts/eda_launch.py --check-only        # 只报告状态，不启动任何进程
  python scripts/eda_launch.py --exe "主程序路径"  # 自动发现失败时显式指定
退出码：0 EDA 已连接（含本来就在线）；1 已拉起但等待握手超时（可稍后重查，EDA 可能仍在加载）；2 BLOCKED（找不到安装 / Bridge 不在线 / 平台不支持）。
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

PORT_START, PORT_END = 49620, 49629  # 与 bridge_client 相同的协议常量（不 import 兄弟模块，避免产生 __pycache__）
SERVICE_ID = "easyeda-bridge"
DISPLAY_KEYWORDS = ("嘉立创eda", "easyeda", "lceda", "jlceda")
EXE_NAMES = ("lceda-pro.exe", "easyeda-pro.exe")
COMMON_INSTALL_DIRS = (
    r"C:\Program Files\lceda-pro",
    r"C:\Program Files (x86)\lceda-pro",
    r"D:\Program Files\lceda-pro",
)
DEFAULT_WAIT_S = 120   # BR-08：实测握手约需半分钟，留足余量
POLL_INTERVAL_S = 3
BRIDGE_BOOT_WAIT_S = 15


def _utf8_stdout():
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass


def health(port):
    """读一次 /health；失败返回 None。"""
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/health", timeout=2) as r:
            return json.loads(r.read().decode("utf-8"))
    except Exception:
        return None


def find_bridge():
    """扫描端口段找 Bridge。返回 (port, health_dict) 或 (None, None)。"""
    for port in range(PORT_START, PORT_END + 1):
        h = health(port)
        if h and h.get("service") == SERVICE_ID:
            return port, h
    return None, None


def display_matches(display):
    """注册表 DisplayName 是否属于嘉立创EDA家族。"""
    text = str(display).lower()
    return any(w in text for w in DISPLAY_KEYWORDS)


def find_from_registry():
    """从 Windows 卸载信息发现安装位置（只读）。返回 [(DisplayName, InstallLocation)]；非 Windows 返回 []。"""
    try:
        import winreg
    except ImportError:
        return []
    roots = (
        (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"),
        (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall"),
        (winreg.HKEY_CURRENT_USER, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"),
    )
    out = []
    for hive, sub in roots:
        try:
            base = winreg.OpenKey(hive, sub)
        except OSError:
            continue
        with base:
            i = 0
            while True:
                try:
                    name = winreg.EnumKey(base, i)
                except OSError:
                    break
                i += 1
                # EN-02：with OpenKey 会在块退出时关闭句柄，所有读取必须在块内完成
                k = None
                try:
                    k = winreg.OpenKey(base, name)
                    display = str(winreg.QueryValueEx(k, "DisplayName")[0])
                    if display_matches(display):
                        try:
                            loc = str(winreg.QueryValueEx(k, "InstallLocation")[0])
                        except OSError:
                            loc = ""
                        out.append((display, loc))
                except OSError:
                    continue
                finally:
                    if k is not None:
                        k.Close()
    return out


def exe_in_dir(install_dir):
    """在安装目录（含一层子目录）里找主程序 exe。返回 Path 或 None。"""
    d = Path(install_dir)
    if not d.is_dir():
        return None
    for name in EXE_NAMES:
        p = d / name
        if p.is_file():
            return p
    for sub in sorted(d.iterdir()):
        if sub.is_dir():
            for name in EXE_NAMES:
                q = sub / name
                if q.is_file():
                    return q
    return None


def exe_from_install_location(loc):
    """InstallLocation 可能指向安装根，也可能指向其配置子目录（实测带尾部 X）：两者都找。"""
    for d in (loc, str(Path(loc).parent)):
        p = exe_in_dir(d)
        if p:
            return p
    return None


def find_eda_exe(explicit=None):
    """按 --exe → 注册表 → 常见路径顺序找主程序。返回 (Path|None, 来源说明)。"""
    if explicit:
        p = Path(explicit)
        return (p if p.is_file() else None), "用户指定"
    for display, loc in find_from_registry():
        if not loc:
            continue
        p = exe_from_install_location(loc)
        if p:
            return p, f"注册表({display})"
    for cand in COMMON_INSTALL_DIRS:
        p = exe_in_dir(cand)
        if p:
            return p, f"常见路径({cand})"
    return None, "未找到"


def bridge_script_path():
    """定位 easyeda-api 的 bridge-server.mjs：环境变量 EASYEDA_API_DIR 或同级 skill 目录。"""
    cands = []
    env_dir = os.environ.get("EASYEDA_API_DIR")
    if env_dir:
        cands.append(Path(env_dir))
    skills_dir = Path(__file__).resolve().parents[2]
    cands.append(skills_dir / "easyeda-api")
    for c in cands:
        p = c / "scripts" / "bridge-server.mjs"
        if p.is_file():
            return p
    return None


def start_bridge():
    """Bridge 不在线时代为启动（后台 node 进程）。返回 (ok, 说明)。"""
    port, h = find_bridge()
    if port:
        return True, f"Bridge 已在线(端口 {port})"
    script = bridge_script_path()
    if not script:
        return False, "未找到 easyeda-api 的 bridge-server.mjs（可用环境变量 EASYEDA_API_DIR 指定其目录）"
    node = shutil.which("node")
    if not node:
        return False, "未找到 node（Bridge 需要 Node.js 22+）"
    log = Path(tempfile.gettempdir()) / "easyeda-bridge-launch.log"
    with log.open("w") as fh:
        proc = subprocess.Popen(
            [node, str(script)],
            stdout=fh,
            stderr=subprocess.STDOUT,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    t0 = time.monotonic()
    while time.monotonic() - t0 < BRIDGE_BOOT_WAIT_S:
        port, h = find_bridge()
        if port:
            return True, f"Bridge 已代起(pid {proc.pid}，端口 {port}，日志 {log})"
        time.sleep(1)
    return False, f"Bridge 代起后未在 {BRIDGE_BOOT_WAIT_S} 秒内监听，日志: {log}"


def launch_eda(exe):
    """直接执行主程序（BR-07：不要经由 PowerShell 等间接启动器）。返回 Popen。"""
    return subprocess.Popen([str(exe)], cwd=str(exe.parent))


def wait_connected(deadline_s, interval_s=POLL_INTERVAL_S, poll=None):
    """轮询直到 edaConnected=true 或超时。poll 可注入（测试用）。返回 (ok, 最后一次 health)。"""
    if poll is None:
        def poll():
            _port, h = find_bridge()
            return h
    t0 = time.monotonic()
    h = poll()
    while not (h and h.get("edaConnected")):
        if time.monotonic() - t0 >= deadline_s:
            return False, h
        time.sleep(interval_s)
        h = poll()
    return True, h


def emit(args, result, notes, final):
    """统一输出：人读中文；--json 时输出机读 JSON。"""
    if args.json:
        result["notes"] = notes
        result["final"] = final
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        for n in notes:
            print(n)
        print(final)


def main(argv=None):
    _utf8_stdout()
    ap = argparse.ArgumentParser(
        description="发现并拉起本机嘉立创EDA专业版，等待 run-api-gateway 扩展与 Bridge 完成握手（不打开工程、不写数据）")
    ap.add_argument("--exe", help="显式指定 EDA 主程序路径（自动发现失败或非 Windows 时用）")
    ap.add_argument("--start-bridge", action="store_true", help="Bridge 不在线时代为启动（需 node 与 easyeda-api skill）")
    ap.add_argument("--wait", type=int, default=DEFAULT_WAIT_S, help=f"等待握手秒数（默认 {DEFAULT_WAIT_S}）")
    ap.add_argument("--check-only", action="store_true", help="只报告当前状态，不启动任何进程")
    ap.add_argument("--json", action="store_true", help="机读 JSON 输出")
    a = ap.parse_args(argv)

    result = {"bridge": None, "eda": None, "exe_source": None, "connected": False}
    notes = []

    # 1) Bridge 状态
    port, h = find_bridge()
    if port and h.get("edaConnected"):
        result.update(bridge=port, connected=True)
        emit(a, result, notes, f"EDA 已在线（端口 {port}），无需启动。")
        return 0
    if a.check_only:
        if not port:
            hint = "Bridge 不在线。可先启动：node <easyeda-api>/scripts/bridge-server.mjs，或用 --start-bridge。"
        else:
            hint = "Bridge 在线但 EDA 未连接：请确认 EDA 已打开且 run-api-gateway 扩展已启用「允许外部交互」。"
        exe, src = find_eda_exe(a.exe)
        result.update(bridge=port, eda=str(exe) if exe else None, exe_source=src)
        notes.append(hint)
        emit(a, result, notes, "CHECK_ONLY: " + hint)
        return 2
    if not port and a.start_bridge:
        ok, msg = start_bridge()
        notes.append(msg)
        if not ok:
            emit(a, result, notes, "BLOCKED: " + msg)
            return 2
        port, h = find_bridge()
    if not port:
        msg = "Bridge 不在线（未指定 --start-bridge）。"
        emit(a, result, notes, "BLOCKED: " + msg)
        return 2

    # 2) 找 EDA 主程序（EN-01）
    exe, src = find_eda_exe(a.exe)
    if not exe:
        msg = f"未找到嘉立创EDA主程序({src})。请用 --exe 指定路径。"
        result.update(exe_source=src)
        emit(a, result, notes, "BLOCKED: " + msg)
        return 2
    result.update(eda=str(exe), exe_source=src)

    # 3) 拉起（BR-07：直接执行；握手成功才算启动证据）
    proc = launch_eda(exe)
    notes.append(f"已直接执行 {exe.name}（pid {proc.pid}，来源 {src}）；扩展握手约需半分钟(BR-08)，开始轮询…")
    ok, h = wait_connected(a.wait)
    result.update(bridge=port, connected=ok)
    if ok:
        emit(a, result, notes, f"EDA 已连接（端口 {port}）。在线设计模式就绪。")
        return 0
    msg = f"等待握手超时({a.wait}s)。EDA 可能仍在加载：稍后用 --check-only 复查；持续失败则检查扩展是否启用「允许外部交互」。"
    emit(a, result, notes, "TIMEOUT: " + msg)
    return 1


if __name__ == "__main__":
    sys.exit(main())
