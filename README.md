# dvlceda-pcb-ai-workflow

[下载 V1.0.1 ZIP](https://raw.githubusercontent.com/Daiwei191413/dvlceda-pcb-ai-workflow/main/dvlceda-pcb-ai-workflow-V1.0.1.zip) · [固定下载入口](https://raw.githubusercontent.com/Daiwei191413/dvlceda-pcb-ai-workflow/main/dvlceda-pcb-ai-workflow.zip) · [v0.12.3 历史 ZIP](https://github.com/Daiwei191413/dvlceda-pcb-ai-workflow/blob/main/dvlceda-pcb-ai-workflow-v0.12.3-%E5%AE%98%E6%96%B9CLI%E6%8E%A5%E5%85%A5.zip) · [v0.12.0 历史 ZIP](https://github.com/Daiwei191413/dvlceda-pcb-ai-workflow/blob/main/dvlceda-pcb-ai-workflow-v0.12.0-%E5%AE%8C%E6%95%B4%E6%8A%80%E8%83%BD%E5%8C%85.zip)

官方 CLI 接入见[连接说明](references/official-cli.md)。可用 `scripts/bridge_client.py cli-status` 只读探活，再为导出和检查脚本绑定目标会话及工程。

本地射频优化版基于[上游项目](https://github.com/jackwang988/jlceda-pcb-ai-workflow)。

> 嘉立创 EDA 专业版做板 Skill，覆盖需求、PCB 设计、外壳结构与装配复核、制造资料封存、打样和 SMT 预审交接。
> An AI-agent skill that wraps a *design-to-fabrication-files* workflow for JLCEDA / EasyEDA Pro with JLCPCB-process gates.

状态：**1.0.1 beta** · 许可：MIT（第三方引文见 [LICENSE](LICENSE)） · PCB 检查需 **Python ≥ 3.8**，结构辅助脚本需 **Python ≥ 3.9**，均只用标准库

---

## 中文

### V1.0.1 PCB 到外壳结构设计

从[结构流程入口](enclosure/workflow.md)选择板框与安装基准、上下壳与底座盲槽、接口开口和三维装配复核。工具支持按同一版 PCB 核对脚网，生成限定几何条件下的离线挖槽候选，以及从毫米制三角化 OBJ 取样核对槽深和剩底。复杂结构用当前客户端或合适的 CAD 进行验证。

原有 PCB 流程继续使用 G1–G5。结构辅助脚本需要 Python 3.9 及以上版本，均只用标准库。离线正反例通过仅说明脚本在所测输入上的结果。嘉立创原生外壳应在授权副本上保存重开并核对，实物装配另行验收。

### v0.12.0：从交互做板到工厂交接

用 `$dvlceda-pcb-ai-workflow` 开始。先读[交互做板主流程](references/project-playbook.md)和[项目记录模板](assets/project-evidence.template.md)。平台准备工作读[打样和 SMT 预审交接](references/factory-handoff.md)。具体返工和证据边界见[FW2204 复盘](references/fw2204-retrospective.md)。

### v0.11.0：原理图项目规格与模块检查

先从 `assets/schematic-project.template.json` 声明本项目模块、接口、页面、版式及全量引脚状态。规则与证据格式集中在[原理图规格说明](references/schematic-layout.md)。新工具只读归一化 JSON，检查模块框重叠、长标签越框、未知引脚、跨页作用域和缺失通道证据，不自动改图或替代原生 ERC/读图。

    python scripts/schematic_spec_check.py --spec schematic-project.json --evidence schematic-readback.json --json-out spec-report.json
    python -B tests/test_schematic_spec_check.py

模板未填会报告缺证据。支持嵌套模块、多点接口和多单元符号；没有已验证的自动采集/布局求解器。PCB、共享执行脚本与 G1–G5 保持不变，原单页 geometry_audit 用法仍可用。

### v0.10.0：原理图版式与几何预审

参考用户给出的 ESP32 最小系统原理图风格：按功能域分区、模块内部短而正交的导线、清晰跨模块网络标记、统一文字、独立标题栏。**仅提炼布局规律，未复制图片、商标、具体引脚和电路参数。**

- [原理图拓扑与版式](references/schematic-layout.md)
- [PCB 机械/朝向/Keepout 审计](references/pcb-placement.md)
- [审计输入 JSON 契约](references/geometry-evidence.md)
- 可选 ESP32 规则：data/profiles/esp32-board.json

运行示例：

    python scripts/geometry_audit.py --input evidence.json --json-out geometry-report.json
    python -B tests/test_geometry_audit.py

新增审计只读取 JSON 图元测量值，不能替代 ERC/DRC、真实非矩形板轮廓、3D 装配或制造文件检查；**当前不包含已验证的自动 Bridge 证据采集和全自动布局求解器**。继续执行原有 G1–G5 门禁，且不得默认清空已有 PCB。
### 它是什么
一套给 AI 编程助手用的 skill：**AI 负责设计与判断，脚本只负责在声明范围内独立复核**，用户用编号答复通过 5 道门禁，最后封存成带哈希清单的发布包。
本地脚本封存工程资料。网页预审以用户授权为准，正式提交订单与付款由用户操作。缺少当前阶段必需的工艺声明或证据时，将该阶段标为 `BLOCKED` 并列出缺项。

### 它能做什么 / 不能做什么

| 能做 | 不能做 |
|---|---|
| 把嘉立创制板工艺（线宽线距、过孔、孔径、板厚、阻焊、丝印、板边…）做成**带官方原文与来源**的规范库，三档判定（极限 / 建议 / 成本触发） | 判断电路功能是否正确；SI / EMC / 热 / 阻抗求解 |
| 核对 EDA **设计规则本身**不低于嘉立创工艺（DRC 的“尺子”） | 线距、焊盘距、阻焊桥、孔环、板边等**设计实际值**：这些交给 EDA 自身 DRC |
| 导出 Gerber，并**直接读文件**独立复核（结构、板框闭合、最小线宽/孔径/槽宽…） | 验证 C 编号与器件是否对应（离线做不到，以嘉立创下单页匹配为准） |
| 导出 BOM/坐标，转 UTF-8 逗号 CSV，按官方格式规范复核（位号、数量、单位、层、旋转、两边位号一致、坐标不超板） | 判断极性/旋转是否正确（需人工看 2D 图） |
| G1–G5 对话确认：必须带用户原话、按序、绑定文件哈希、文件一变自动失效 | 下单、上传、CAM/DFM 外部复核、样机、ECO |

### 依赖与兼容

| 项 | 要求 |
|---|---|
| Python | ≥ 3.8，**仅标准库**（无需 `pip install`） |
| 离线部分 | 无需 EDA：`gerber_guard` `bom_cpl_guard` `rules_check` `spec_check` `workflow` `release` `spec_drift` `geometry_audit` `schematic_spec_check` |
| 连 EDA 的部分 | `drc_check` `export_gerber` `export_bom_cpl`：可用嘉立创 EDA 专业版桌面端 ≥ 4.1.70 的[官方 CLI](references/official-cli.md)，或 [`easyeda-api`](https://github.com/easyeda/easyeda-api-skill) 的 Node Bridge 与 `run-api-gateway` 扩展 |
| 已验证版本 | 官方 CLI 在 Windows EDA 4.1.105 上验证连接、工程回读、原生 DRC、Gerber 和 BOM/CPL 导出；旧 Bridge 在 EDA 4.1.93 上验证端到端；Gerber 解析的上述实测范围为双层板 |
| 数据口径 | 国内站 jlc.com；数值抓取于 2026-10-30 |

### 安装到 AI Agent（全新用户）

先安装 `dvlceda-pcb-ai-workflow`（工作流、检查和门禁）。在线执行可选择内置 CLI。使用旧 Bridge 时另装上游 [`easyeda-api`](https://github.com/easyeda/easyeda-api-skill)。离线文件检查只需本 Skill。

**方式 A｜交给支持本地文件操作的 Agent 安装（推荐）**

复制下面的指令，安装到支持本地 Skills 的 AI 工具：

> 请从本地优化包安装 `dvlceda-pcb-ai-workflow` 到当前 AI 工具的用户级 Skills 目录。检查安装后目录根部直接包含 `SKILL.md`、`scripts/`、`data/`、`references/`。运行 `python tools/validate_skill.py .`、`python tools/privacy_scan.py .` 和 `python -B tests/run_tests.py`。连接 EDA 时先跑官方 CLI 只读探活，选好目标会话和工程。旧 Bridge 按下面的备用连接方式配置。不要自动下单、上传制造文件或替用户确认门禁。

**方式 B｜手工安装到 Codex（Windows PowerShell）**：解压发布包之后，在 `dvlceda-pcb-ai-workflow` 文件夹内打开 PowerShell：

```powershell
$dest = Join-Path $HOME '.agents/skills/dvlceda-pcb-ai-workflow'
New-Item -ItemType Directory -Force $dest | Out-Null
Get-ChildItem -Force | Copy-Item -Destination $dest -Recurse -Force
python "$dest/tools/validate_skill.py" "$dest"
python "$dest/tools/privacy_scan.py" "$dest"
python -B "$dest/tests/run_tests.py"
```

最终结构应为 `$HOME/.agents/skills/dvlceda-pcb-ai-workflow/SKILL.md`，而**不是**再嵌套一个同名目录。其他支持 Agent Skills 标准的 AI 工具请改用它们各自的 Skills 路径。Codex 可通过 `/skills` 或 `$dvlceda-pcb-ai-workflow` 调用；未识别时重启会话。<https://learn.chatgpt.com/docs/build-skills>

**通过官方 CLI 连接嘉立创 EDA**。桌面端版本符合要求时，按[连接说明](references/official-cli.md)探活、列会话、绑定工程。Node Bridge 和扩展是旧通道的依赖。

**使用旧 Bridge 连接嘉立创 EDA**

1. 在与嘉立创EDA运行于**同一台电脑**的环境中安装 Node.js 22 LTS+、Python 3.8+；安装上游 `easyeda-api` Skill 后，在该目录执行 `npm install`（非本项目目录）。
2. 按官方文档启动上游 `node scripts/bridge-server.mjs`（须保持运行或后台运行）；它只监听本机 `127.0.0.1` 的 49620–49629 端口。
3. 在嘉立创EDA专业版安装并启用官方适配的 [`run-api-gateway` 扩展](https://jlc-ext.com/item/oshwhub/run-api-gateway)，启用允许外部交互，保持 EDA 已打开目标工程。
4. 执行 `python scripts/bridge_client.py health`，确认旧 Bridge 在线且 `edaConnected=true`，再用 DRC 和导出脚本。

> 也可用本 skill 的一键脚本代起 Bridge、拉起本机嘉立创EDA并等待扩展握手（扩展本身仍需先人工安装）：`python scripts/eda_launch.py --start-bridge`。方法与实测坑见 `references/eda-launch.md`。

遇到连接断开或 API 版本差异，先查本机 CLI 或上游 Bridge 文档。首次连接具体工程时先在副本上核对活动文档与实际回执。

### 使用场景（直接对 Agent 说）

- 「用 dvlceda-pcb-ai-workflow 检查这个双层 1oz Gerber 是否满足嘉立创打样条件，先让我填写工艺声明，不要下单。」
- 「用 dvlceda-pcb-ai-workflow 核对当前 EDA 规则与 PCB DRC，异常先报告再让工程师确认。」
- 「用 dvlceda-pcb-ai-workflow 检查 BOM 和贴片坐标的一致性，任何缺证据项不得自动通过。」

### 快速开始

```bash
S="/absolute/path/to/dvlceda-pcb-ai-workflow"  # 替换成你的 Skill 目录
# 1) 建工程目录与工艺声明模板（layers / copper_oz 必须由你填写，不会被猜）
python $S/scripts/workflow.py init ./myboard --apply

# 2) 对已有的 Gerber / BOM / 坐标做离线复核（不需要 EDA）
python $S/scripts/gerber_guard.py board_gerber.zip --process ./myboard/process.json
python $S/scripts/bom_cpl_guard.py check --bom bom.csv --cpl cpl.csv --gerber board_gerber.zip

# 3) 设计规则是否低于嘉立创工艺（用官方预设自测）
python $S/scripts/rules_check.py --preset "JLCPCB Capability(Two Layers Board)" --process ./myboard/process.json

# 4) 全部门禁确认后封存（默认只预览，--apply 才写入；不上传、不下单）
python $S/scripts/release.py ./myboard --version V1.0 --gerber gerber.zip --bom bom.csv --cpl cpl.csv
```
全节点与规则图表见 [`docs/workflow.html`](docs/workflow.html)；完整流程见 [`references/universal-workflow.md`](references/universal-workflow.md)；能力边界见 [`references/capabilities.md`](references/capabilities.md)。

### 输出术语对照（运行时输出为中文）

| 输出 | English |
|---|---|
| 【阻断级】/ BLOCK | blocker – below the process limit, must fix |
| 【中风险】/ WARN | warning – between limit and recommended value |
| PASS | meets the recommended value |
| 【待证据】/ NEEDS_EVIDENCE | rule applies but no measured value was provided |
| N/A | no such objects on the board |
| COST_TRIGGER ⚑ | falls in a range the fab flags as "unusual / extra cost" |
| `BLOCKED`（退出码 2） | cannot conclude: missing declaration / evidence / unparsable input / gate not confirmed |
| 退出码 0 / 1 / 2 | no blocker in declared scope / blocker found / BLOCKED |
| G1–G5 | gates: schematic · library & footprint · placement · PCB · export release |
| STALE | a confirmed gate whose bound file has changed since → must re-confirm |

> 退出码 0 只代表“声明范围内无阻断”，**不代表电路正确，也不代表可以生产**。

### 测试与可信度

```bash
python -B tests/run_tests.py         # 离线，全部使用合成夹具
python -B tests/run_tests.py --live     # 额外连 EDA 检查原生 DRC 和 Gerber（需已配置连接）
python tools/make_fixtures.py --check   # 夹具必须与生成器逐字节一致
python tools/privacy_scan.py .          # 扫描常见密钥、邮箱、敏感路径与内网地址
```
- 夹具全部由 `tools/make_fixtures.py` 生成，**不含任何真实设计**。解析器在真实导出上验证过，但真实文件不能随包分发；如果你有自己的导出文件，设置环境变量 `JLCEDA_REAL_FIXTURES=<目录>` 可追加真实文件回归（见 `tests/run_tests.py` 顶部说明）。
- `tests/trigger_cases.md` 的 22 条触发用例**尚未实测**。

### 维护
- 规范数值抓取于 2026-10-30。出厂前运行 `python scripts/spec_drift.py`（联网，只报告不改库），并人工抽查原文片段；`jlc-pcb.com` 对程序化访问返回 403，需手动核对。
- 新增规则只改 `data/*.json`（须带来源、抓取日期、原文片段），再跑 `python scripts/spec_check.py --validate-data` 与测试。脚本内**禁止出现裸阈值**（测试 B07 检查）。
- 踩坑登记簿：[`data/known-pitfalls.json`](data/known-pitfalls.json)。

---

## English (summary)

**What**: a skill for AI coding agents that drives a *requirements → schematic → PCB → Gerber + BOM + pick-and-place → sealed release* workflow in JLCEDA / EasyEDA Pro (Professional edition), with gates derived from JLCPCB's published process capabilities.

**Design rules**: fail-closed (missing process declaration / evidence ⇒ `BLOCKED`, never a silent pass) · every threshold lives in `data/*.json` with a source URL, retrieval date and the verbatim quote · scripts contain no hard-coded thresholds · the agent never fills in user confirmations · **never places an order, never uploads anything**.

**Requirements:** Python ≥ 3.8 (stdlib only). Offline checks need only Python. Live checks use the bundled [desktop CLI](references/official-cli.md) from V4.1.70 or the legacy Bridge from [`easyeda-api`](https://github.com/easyeda/easyeda-api-skill).

**Limits**: rule data is for the **domestic site (jlc.com)** only; verified on 2-layer boards and EDA 3.2.149/4.1.93; cannot verify that an LCSC part number matches the component, nor polarity/rotation; geometric DRC (clearance, annular ring, mask bridge…) is left to the EDA's own DRC — this skill only checks that your *rule settings* are not looser than the fab's limits. Runtime messages are Chinese (see the glossary above).

**Not affiliated** with JLCPCB / 嘉立创 / EasyEDA. Short quotations in `data/*.json` remain the property of their sources.
