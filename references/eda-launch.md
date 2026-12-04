# EDA 启动与握手（Windows 实测）

本页用于旧 Bridge，内置连接见官方 CLI（见 `SKILL.md` 的入口）。2026-11-30 的实测顺序为 Bridge 在线 → 拉起嘉立创 EDA 专业版 → 等待 run-api-gateway 扩展完成 WebSocket 握手。脚本 `scripts/eda_launch.py` 实现这条启动路线。坑位编号见 `data/known-pitfalls.json`。

## 前提

- run-api-gateway 扩展已在 EDA 中安装并启用「允许外部交互」（一次性人工操作，脚本无法代装；下载地址 jlc-ext.com/item/oshwhub/run-api-gateway）。
- EDA 与 Bridge 必须在同一台机器（扩展连 127.0.0.1 的 49620–49629 端口）。
- Bridge 先行启动最稳；`--start-bridge` 可代起（需 node ≥ 22 与同级 easyeda-api skill，或环境变量 EASYEDA_API_DIR 指定其目录）。

## 用法

```bash
python $S/scripts/eda_launch.py --start-bridge   # 一键：起 Bridge(如需) → 拉起 EDA → 等握手
python $S/scripts/eda_launch.py --check-only     # 只读探查：Bridge/EDA 在线状态 + 本机安装位置
python $S/scripts/eda_launch.py --exe "路径"     # 自动发现失败时显式指定主程序
python $S/scripts/eda_launch.py --json           # 机读输出（供 Agent 解析）
```

## 发现安装位置（EN-01）

顺序：`--exe` 参数 → Windows 注册表卸载信息 → 常见安装路径。

注册表（只读查询）：HKLM/HKCU 的 `SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall`（含 WOW6432Node），按 DisplayName 匹配「嘉立创EDA / EasyEDA / lceda」，取 InstallLocation，再在该目录（含一层子目录）找 `lceda-pro.exe`。实测两点：安装目录可能不在标准 Program Files 位置，注册表是最可靠的发现方式；InstallLocation 可能指向配置子目录（实测带尾部 `X`），主程序在其父目录，须两级都找。

## 实测坑与对策

| 编号 | 现象 | 对策 |
|---|---|---|
| BR-07 | 受限执行环境里用间接方式（如 PowerShell Start-Process）启动 GUI：命令回执成功但进程从未出现，且窗口状态文件无更新 | 由脚本直接执行 exe；以握手结果或进程证据为准，命令回执不算启动证据 |
| BR-08 | EDA 进程已出现但 edaConnected 仍为 false：扩展在界面完全加载后才建立 WebSocket，实测约 30–60 秒 | 以 3 秒间隔轮询 /health，总窗口默认 120 秒；超时≠失败，可稍后重查 |
| EV-04 | `sys_Application.getVersion` 不存在（undefined 报错） | 读版本用 `sys_Environment.getEditorCurrentVersion(true)` |
| EN-02 | winreg 的 `with OpenKey(...)` 块退出即关句柄；块外读 InstallLocation 静默失败成空串 | 所有键值读取放在块内，或显式 OpenKey/CloseKey |

## 边界

- 只拉起进程：不开工程、不建文档、不写设计数据；打开哪个工程由用户决定。
- 拉起 EDA 属于启动本机 GUI 程序，须用户在当前会话明确同意（例如「帮我启动 EDA」），不默认执行。
- 握手成功才代表「在线设计模式就绪」；`--check-only` 未连接时只报告状态与下一步建议，不自动启动。
- 非 Windows 平台注册表不可用：必须 `--exe` 显式指定；平台不符且未指定 → BLOCKED（退出码 2）。
