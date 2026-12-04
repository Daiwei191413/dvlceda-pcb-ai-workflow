# Bridge 运行要点

本页用于 Run API Gateway 与 Node Bridge 的连接方式。客户端内置连接见官方 CLI（见 `SKILL.md` 的入口）。旧通道配置与 API 字典见 `easyeda-api`。按本页核对桥接、窗口和活动文档。通道不可用时，`bridge_client.py` 报 `BLOCKED` 并停止原生写入，保留可用的只读和离线核对。

## 调用方式（统一走 `scripts/bridge_client.py`）

```bash
python $S/scripts/bridge_client.py health               # 探活 + EDA 窗口
python $S/scripts/bridge_client.py exec code.js --out r.json   # 执行 JS，结果完整写文件（不截断）
python $S/scripts/bridge_client.py save                  # 保存原理图 + PCB
```

代码在 EDA 浏览器运行时里以 `async function(eda){...}` 执行：必须 `return` 结果；`console.log` 不回传；无 Node API；所有返回 Promise 的方法都要 `await`。

## 固化的规则（均来自实测，见 `data/known-pitfalls.json`）

| 规则 | 原因 |
|---|---|
| 只返回原始类型/裁剪后的字段，**不要 return EDA 对象** | 循环引用 → 序列化失败 → HTTP 500（BR-02） |
| HTTP 500 **必须读 body** | 真实错误（如 timed out）在 body，状态码会误导（BR-01） |
| 先 `openDocument(pageUuid)` 再操作该页 | 否则 `create` 直接 30s 超时（BR-01） |
| 分批：器件 ≤12、导线 ≤15–20 | 单次过重超时（BR-03） |
| 结尾 save，并回读计数对账 | 不 save 重启即丢整板（ST-01） |
| 取回大结果不截断 | 通用脚本 `[:8000]` 会切坏 base64（FL-01） |
| BETA 接口先 `typeof` 判断 | 版本差异：autoRouting/autoLayout 在 3.2.149 为 undefined（EV-01） |
| 默认超时 900s | 官方 autoRouting 内部另有 900s 硬上限，超时中间结果不提交（BR-04） |
| 升级 easyeda-api 后复查 `REQUEST_TIMEOUT_MS` | 升级会覆盖你对 bridge-server.mjs 的 30s→900s 补丁（BR-05） |

## 红线

`bridge_client.guard()` 在发送前扫描代码，命中 `placePcbOrder / placeSmtComponentsOrder / placeComponentsOrder` 直接拒绝（已有测试 B-*）。这些接口会真实打开订单页并产生订单数据。

## 打开工程与桌面验收

1. **先用已有窗口**。按 `easyeda-api` 只读查看 Bridge 窗口列表、原生版本和当前文档；多窗口通过 `windowId` 显式指定执行目标，或先 `POST /eda-windows/select` 再回查。绑定窗口、父工程 UUID、页 UUID、文档类型及工程版次；导入副本可能沿用同一个页 UUID，不能只匹配页名或页 UUID。
2. **先保存再切换**。原生保存后核对未保存标记和预期内容，再打开目标工程及原理图页；任何一次回读不符或保存失败，停止切换，不强关窗口。切换后重新读回身份；写入前同样复核，避免多窗口串写。
3. **后台激活不等于用户可见**。用户要求“打开让我看看”时，在已授权且可用的桌面通道把目标窗口置前台，核对标题、原理图标签和可读画布；以实际桌面图或用户确认作为可见证据。仅有 API 返回、进程、后台标签或导出图时，只报告对应状态，例如“目标页已激活，桌面前台未核实”。黑图不能用于验收；能执行的步骤先执行，仅在确有阻断时交给用户一次最小操作。
4. **启动只诊断已授权的本机通道**。Windows 出现 Electron 进程存活但没有 GUI 时，检查是否继承 `ELECTRON_RUN_AS_NODE=1`；确认是该原因后，由已批准的启动方式仅清理本次启动环境中的变量，勿改用户/系统配置。启动受权限限制时如实报告，不换通道绕过，也不批量关闭现有窗口。
5. 开发期 EDA 4.1.93 上 `autoRouting`/`autoLayout`/`importChanges` 可用，但调用前仍须 `typeof` 判断，并记录实际运行版本；方法存在、返回非空或成功状态均不代表语义正确。

## 写入异常与候选包恢复

- 单次最小原生调用超时、返回成功但内容未变，或写后对象消失：暂停后续写入并先只读对账。超时不能视为零写入；不盲目重试、不靠延长超时、不先删除已连线器件来试建。优先用受支持的原生替换方式，在获准的独立副本验证；生产原件及最近可用版本保持不变。
- **ZD5408 复盘（2026-11-30，在线写入异常见于 3.2.212）**：`sch_PrimitiveComponent.create()` 挂起，`setDocumentSource` 返回成功但新增 `COMPONENT` 未保留。R3 把引脚方向改反导致短线离框，R4 以原生送审符号修正。首次 R5 因把页面已有引用误判为文档已存在，漏了符号文档，U1 显示零脚；R5V2 补齐依赖后原生读回九脚和新实例封装引用，保留 25 条命名导线，但不是 ERC 或 PCB 放行证据。
- **离线重建是最后备选、非稳定 API**。仅在有可读取的原生快照且获得候选副本授权后使用：保护并记录基线包 SHA-256，另存新版本；按本版本实际 `.epro2` 容器和 `.epru` 的 `DOCHEAD` 边界解析，先构建并验证 `SYMBOL`、`FOOTPRINT`、`DEVICE` 文档，再改 `SCH_PAGE` 的目标实例引用。按文档头和项目元数据判断依赖是否存在，不能用页面属性判断。对照基线检查文档/标识唯一性、引用能否解析、非目标记录/归档成员是否意外变化；解析不到或结构未知即停止。
- 导入为独立的新工程，不能覆盖原件；若会创建云项目，先取得该动作授权。案例中 `importProjectByProjectFile` 的文件类型实参 `EasyEDA Pro` 成功，`JLCEDA Pro` 返回空；这只适用于所测运行时，复用前要检查本版签名。导入返回 UUID 后仍须核对正确窗口、父工程、活动页，保存重开并做原生实例验收；未通过保留基线，不切换正式交付版。
