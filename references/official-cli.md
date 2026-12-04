# 嘉立创 EDA 官方 CLI 接入

嘉立创 EDA 专业版桌面客户端从 V4.1.70 起内置 CLI 与本地桥接。国内版可执行文件名为 `lceda-pro`，国际版为 `easyeda-pro`。使用这条通道时，由桌面客户端提供桥接服务。官方另提供 CLI Skill，用于跨平台发现安装位置和查用法。[官方 CLI 手册](https://prodocs.lceda.cn/cn/api/guide/cli.html) · [官方 AI 接入手册](https://prodocs.lceda.cn/public/storage/texts/api/guide/cli-for-ai.html) · [官方 CLI Skill](https://github.com/easyeda/easyeda-cli-skill)

## 探活与会话绑定

在 Windows PowerShell 中，把 `$skill` 设为本 Skill 的目录。首先探活和列会话。PATH 找不到时设置 `DVLCEDA_CLI_EXE` 为已安装的官方可执行文件绝对路径。

```powershell
python -B (Join-Path $skill 'scripts/bridge_client.py') cli-status
lceda-pro invoke --help
lceda-pro doc api --class-name DMT_SelectControl --method getCurrentDocumentInfo
```

看 `doctor.connected`、`versionMatch` 和会话列表。只有 `status: alive` 的会话可供选择。确定目标会话、工程和选中的 PCB 或原理图。需要新建会话时，使用用户允许打开的工程。首次尝试使用副本，只关闭为本次测试创建的会话。若 `open --path` 已返回会话但项目或活动文档为空，等项目树可读后选中目标文档，再读回检查。可在界面选中，也可用 `getCurrentProjectInfo()` 的文档 UUID 调 `dmt_EditorControl.openDocument(uuid)`。

```powershell
$session = '<从 session list 获取目标会话 ID>'
lceda-pro invoke --session $session --code 'const p = await eda.dmt_Project.getCurrentProjectInfo(); const d = await eda.dmt_SelectControl.getCurrentDocumentInfo(); return { project: p && p.friendlyName, doc: d };'
$env:DVLCEDA_CLI_SESSION = $session
$env:DVLCEDA_CLI_PROJECT_UUID = '<从目标文档 doc.parentProjectUuid 取得>'
```

绑定后，现有 `drc_check.py`、`export_gerber.py`、`export_bom_cpl.py` 通过同一个执行入口走 CLI。它在编辑器中逐次核对活动文档归属，再执行原有 API。步骤仍用原生返回、导出字节数、ZIP/CSV 检查和 G1–G5 证据做验收。完成后从当前终端移除这两个会话环境变量，可回到已配置的旧 Bridge。若显式选了 CLI 后出现故障或超时，先读回状态，再决定怎样重试。客户端等待超时后，编辑器端的代码可能仍在执行。

## 适用边界

- 官方 CLI 支持直接运行，也支持 MCP 模式。已有 Codex 终端时可直接运行。当前适配依赖终端，不修改 MCP 配置。
- `.eprj3` 文件夹工程有双向同步，复制工程时应复制整个工程目录。对 `.eprj2` 等旧格式也先开副本，核对软件读回和保存行为。
- API 先用本机 `doc api` 查实际版本。旧脚本认识的返回字段与新 Source API 的业务回执不同，分别核查外层状态和返回值。依赖新版落盘、画布同步接口时查最低版本与可用方法。
- 旧 Bridge 启动与握手由其专用流程处理。官方 CLI 和旧 Bridge 各自记录会话或窗口，避免两个写入者同时修改同一个工程。
- 现有订单接口与高风险导出接口检查对两条路径同时生效。外部平台和订单交接按项目授权执行。
