# 本机接入、回读和重开

## 先识别窗口

在[官网下载页](https://lceda.cn/page/download)选择与操作系统及处理器相符的专业版桌面客户端。要求可运行本机命令的 Codex。采用本地工程，首次练习优先半离线。按客户端提示完成必要的账号步骤，勿替用户切换账号或模式。桌面版内置 CLI，不另配插件或网关。网页版没有这里的本地会话。

以下是国内版 Windows PowerShell 示例。与[官方 CLI 文档](https://prodocs.lceda.cn/cn/api/guide/cli.html)有差异时查安装版本的帮助。命令找不到时重开终端，或把 `$eda` 换成已核实的客户端可执行文件绝对路径。其他发行版不能照抄程序名。

```powershell
$eda = (Get-Command lceda-pro -CommandType Application -ErrorAction Stop).Source
& $eda --help
& $eda doctor
& $eda session list
& $eda invoke --help
& $eda doc api --class-name PCB_PrimitiveComponent --method-name getAllPinsByPrimitiveId
& $eda doc format --class-name TPcbShellEntity
```

先打开允许测试的本地副本和一个具体图页。检查 doctor 的 ok、value.connected 与版本匹配状态，session list 中选对应的存活会话。connected 是返回字段。多窗口先用路径和工程名消歧。设置 `$sid` 为选定 sessionId，以下调用只读取当前页。若 PowerShell 无输出，用 Python subprocess.run 参数列表捕获 stdout、stderr 和退出码，别凭空白输出判成功。

```powershell
$probe = 'const p=await eda.dmt_Project.getCurrentProjectInfo();const d=await eda.dmt_SelectControl.getCurrentDocumentInfo();return {project:p?.friendlyName,uuid:d?.uuid,kind:d?.documentType,parent:d?.parentProjectUuid};'
& $eda invoke --session $sid --code $probe
```

核对当前画布、页签及 UUID。页名不在回包时，在项目树选中目标页并与文档清单对照。不能只认窗口标题。切页需用户授权。未连通时仍可离线核对脚表和已存板。帮助、格式验证成功都不证明已连到画布。

## 只在副本上往返一次

1. 用 EDA 另存本地工程副本，或在已关闭且无未保存更改的本地工程上复制整个目录和相对资源。不要单独复制 .eprj3 索引。不要同时开两个相同身份副本，检查云同步与目标路径。编辑时用原生操作，禁止与打开的编辑器抢写磁盘文件。
2. 下列变量须从实际工作区填写。$index 是副本 .eprj3 路径，$pcb 是同一工程选定的 .epcb2，$work 是另设检查目录。已在目标页的可见会话跳过 open。只在帮助支持时为未打开的副本新建后台会话。

```powershell
& $eda format validate --file $pcb
& $eda open --path $index --headless
```

验证结果同时看外层 ok、value.ok、summary、problems。跨文档引用不可验证时，在整工程检查索引和目标页。open 的 value.path、headless 和 sessionId 全对上后，更新 $sid。先用[离线核查](board.md)读出 $uuid，再从返回工程路径和当前工程信息核准 $project。若后台未激活板页，只在刚创建且确定归属的后台窗口执行以下操作。不要对用户窗口试切。

```powershell
$activate = 'const p=await eda.dmt_Project.getCurrentProjectInfo();if(p?.friendlyName!==__CLI__.args.project)throw Error("project");const e=eda.dmt_EditorControl;const t=await e.openDocument(__CLI__.args.uuid);if(!t)throw Error("tab");await e.activateDocument(t);return await eda.dmt_SelectControl.getCurrentDocumentInfo();'
$argJson = @{project=$project;uuid=$uuid} | ConvertTo-Json -Compress
& $eda invoke --session $sid --args $argJson --code $activate
& $eda invoke --session $sid --code $probe
```

若 Windows PowerShell 对 JSON 引号转义不正确，使用 Python 的参数数组并以 json.dumps 生成 --args，或在用户许可下从编辑器打开副本的指定 PCB。不要绕过身份核对。

3. 记录未占用的输出路径。用 [capture.py](../scripts/capture.py) 发送 [readback.js](../scripts/readback.js) 的 async 函数体。它用 __CLI__.args 核实工程和板，读取安装面及所有焊盘，调用 pcb_Drc.checkDetailed()。不会保存设计。运行检查可能刷新编辑器检查面板，必要时仅用后台副本。需要本机支持 --code-file、--args 及对应 API。回读包含内部网络，勿公开。

```powershell
$snap = Join-Path $work 'after-reopen.json'
python -B scripts/capture.py --exe "$eda" --session "$sid" --project "$project" --uuid "$uuid" --output "$snap"
python -B scripts/audit.py "$pcb" --source "$source" --snapshot "$snap"
```

4. 修改仅用用户允许的副本。通过编辑器保存，等写入完成，关闭**自己创建且已经保存的后台会话**可用 `& $eda session close --session $sid`。用户窗口不代关。再次打开副本，重新取会话和页身份，换未占用文件名回读。记录时间和板文件散列，防止拿旧 JSON 代替新回读。校对 DRC 的状态、失败数、违规清单及启用规则。超时可能仍在执行，先读现状再决定是否重试。无法使用 API 时用原生界面逐脚、网络高亮和规则面板复核，注明手工覆盖范围。后台截图不能证明真实前台。
