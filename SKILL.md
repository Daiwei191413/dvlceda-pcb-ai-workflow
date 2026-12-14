---
name: dvlceda-pcb-ai-workflow
description: 用嘉立创 EDA 专业版（LCEDA/EasyEDA Pro）与用户交互做板。从需求、方案、原理图、封装、布局布线到原生 ERC/DRC、Gerber/BOM/CPL 独立复核与封存。支持射频 EVB 的阻抗、回流、盘中孔及板边接口复核，也支持嘉立创 PCB 打样与 SMT 预审交接指导。用 G1–G5 绑定版本和确认记录。授权的平台预审单独执行，正式订单由用户提交。支持在同版 PCB 上设计和复核外壳、底座盲槽与装配。当用户要在嘉立创 EDA 做板、开展整机结构评审、验收交付或准备投板时使用。
license: MIT
metadata:
  compatibility: "Python>=3.8 for PCB checks; enclosure helpers require Python>=3.9. Stdlib only. Live editor tasks use the bundled desktop CLI (V4.1.70+) or the easyeda-api Bridge."
  version: "1.0.1"
  status: beta
  data_site: jlc.com
  data_retrieved: "2026-10-30"
---

# 嘉立创 EDA PCB 与结构设计工作流

工程流程从需求走到 G1–G5 和本地封存。用户要求打样交接或 SMT 预审时，用相应参考核对平台回执与订单状态。使用原生 EDA 时，按本机条件选择[官方内置 CLI](references/official-cli.md)或旧 Bridge，先只读核对活动工程、文档类型及版本。CLI 要显式绑定会话和工程。使用旧 Bridge 时先加载 `easyeda-api`，需要启动或等待扩展握手时读 [eda_launch](references/eda-launch.md)。

从头做板、接力或复盘时，先读[交互做板主流程](references/project-playbook.md)，配合[统一流程](references/universal-workflow.md)和[对话确认门](references/stage-approvals.md)。用[项目记录模板](assets/project-evidence.template.md)留存决定与证据。退出码 0 表示声明范围内无阻断，放行按实际证据判断。

## PCB 与结构联动

用户要设计外壳、底座或上罩，或核查接口、安装孔、限高、开槽与装配配合时，读[PCB 到外壳结构流程](enclosure/workflow.md)。先绑定一份保存过的 PCB 版本及坐标基准，再在副本上核对可编辑外壳、槽深与剩底、插拔路径和三维配合。结构影响板框、安装孔、接口、铜避空或层叠时，重新核对受影响的 PCB 及制造资料。只做 PCB 时走原 G1–G5 流程。

## v0.10.0 增强：拓扑、功能分区与实测 BBox 预审

原理图请读 [功能分区与走线通道](references/schematic-layout.md)，PCB 布局请读 [机械、朝向与 Keepout](references/pcb-placement.md)，证据输入见 [几何审计契约](references/geometry-evidence.md)。ESP32 专用规则仅在匹配项目时启用（data/profiles/esp32-board.json）。参考样图的模块框、短走线和独立标题栏是**风格目标**，并非固定电路模板。

新增 scripts/geometry_audit.py 只读 JSON 证据；**无法取代原生 ERC/DRC，也未完成真实 Bridge 图元自动采集或自动布局求解验证**。缺实测几何证据不得通过，严禁默认自动清板。

v0.11.0 原理图从 `assets/schematic-project.template.json` 建立模块、接口、分页和全量引脚规格，按上述原理图参考使用 `scripts/schematic_spec_check.py` 补充只读检查。未知脚不得自动转 NC，缺 Stub 不得冒充零冲突；PCB 与 G1–G5 行为不变。
## 红线（不可绕过）

1. **永不调用** `placePcbOrder / placeSmtComponentsOrder / placeComponentsOrder`（会真实开订单页）。`bridge_client.py` 发送前拦截。
2. `release.py` 仅封存本地文件。嘉立创网页试算、资料上传与 SMT 预审在[平台交接流程](references/factory-handoff.md)中另行处理，范围以用户本次授权为准。正式订单提交、签约及付款由用户操作。
3. 已知会卡死 EDA 的接口 `getPdfFile/getSvgFile/getPngFile/getDxfFile` 默认拦截（BR-06）。
4. 缺来源 / 缺工艺声明 / 缺证据 → **BLOCKED**，不得写 PASS 或 N/A。不猜工艺：`layers`、`copper_oz` 必须由用户声明。
5. 不为过检查而改网络、删器件、放宽规则；放宽规则须有工艺依据并留痕。
6. 写入类操作结尾必须 save 并回读对账（未 save 重启即丢整板）。
7. 单位/图层 ID 用常量表：[单位与 ID](references/units-and-ids.md)。
8. **禁止默认清板**；任何清除器件/铜皮的操作需备份、用户明确确认并校验板框/孔/Keepout。
9. **确认必须是用户的原话**：`workflow.py confirm --user-reply` 不得由 Agent 代填。

## 阶段 → 读什么

做射频评估板时，在确定接口、叠层和布局前读[射频 EVB 首板复核](references/rf-evb-review.md)。G4 用保存重开的 PCB 核对接地与馈线，G5 用待封存的 Gerber 复量实际铜形，记录仍需板厂回签和样板实测的项目。

[FW2204 完整案例复盘](references/fw2204-retrospective.md)记录从 R1 暂停到 R6A 封存及 SMT 预审的证据。跨会话交接、复盘或发现活动页被切换时，用[只读重建与单人接手](references/project-playbook.md#只读重建与单人接手)区分暂停现场、最终设计版与平台实际受理状态。案例的料值、孔阵和阻抗尺寸不作为下一块板的默认值。

| 阶段 | 做什么 | 读 |
|---|---|---|
| 环境准备 | 发现/拉起本机 EDA，等待扩展握手 | [eda-launch](references/eda-launch.md) |
| E1 A1 A2 | 工程保护、需求量化、工艺声明 | [universal-workflow](references/universal-workflow.md) |
| S1 选型 | C 编号、引脚/封装对照 datasheet | [library-selection](references/library-selection.md) |
| S2 S3 | 拓扑优先、功能分区、实测几何预审、ERC | [bridge-runtime](references/bridge-runtime.md)、[api-map](references/api-map.md) |
| 打开原理图 / 更换符号或封装 / 写入异常 | 分别验收桌面前台、画布实例、逐脚连通与原生检查；库更新或 API 成功回执不能替代验收 | [bridge-runtime](references/bridge-runtime.md)、[library-selection](references/library-selection.md) |
| P1–P4 | 机械约束、BBox、朝向、布局、布线、DRC | [pcb-rules](references/pcb-rules.md) |
| M1 M2 | Gerber / BOM / 坐标 导出与复核 | [gerber-export](references/gerber-export.md)、[bom-cpl](references/bom-cpl.md) |
| 终点 | 封存发布包 | [universal-workflow](references/universal-workflow.md) |
| 规范来源 | 数值从哪来、冲突与漂移 | [spec-provenance](references/spec-provenance.md) |
| 能力边界 | 能做 / 不能做 / 必须人工 | [capabilities](references/capabilities.md) |

## 快速调用（`$S` = 本 skill 目录；只依赖 Python 标准库）

```bash
# 流程（纯本地，不连 EDA）
python $S/scripts/workflow.py init <工程目录> --apply            # 建 workflow.json + process.json 模板
python $S/scripts/workflow.py status <工程目录>                  # 五道门禁状态(PENDING/CONFIRMED/STALE)
python $S/scripts/workflow.py confirm <工程目录> --gate G1 --choice 1 --user-reply "<用户原话>" --bind process.json
python $S/scripts/workflow.py plan --task list                   # 白名单任务清单
# 官方 CLI 在线准备（探活后依连接说明绑定会话和工程）
python $S/scripts/bridge_client.py cli-status
# 检查
python $S/scripts/rules_check.py --config rules.json --process process.json   # 设计规则不低于嘉立创工艺（离线）
python $S/scripts/geometry_audit.py --input evidence.json --json-out report.json # 只读几何粗审计（离线）
python $S/scripts/drc_check.py                                   # 原生 DRC（连 EDA，只读）
python $S/scripts/export_gerber.py --out <新.zip>                # 导出 Gerber（连 EDA，拒绝覆盖）
python $S/scripts/gerber_guard.py <zip> --process process.json   # Gerber 独立复核
python $S/scripts/export_bom_cpl.py --out-dir <目录> --prefix <名>  # 导出 BOM+坐标并规范化（连 EDA）
python $S/scripts/bom_cpl_guard.py check --bom b.csv --cpl c.csv --gerber <zip>
# 终点与维护
python $S/scripts/release.py <工程目录> --version V1.0 --gerber gerber.zip --bom bom.csv --cpl cpl.csv [--apply]
python $S/scripts/spec_drift.py                                  # 规范数值 vs 官方页面（联网，只报告）
python $S/tests/run_tests.py [--live]
python -B $S/tests/test_geometry_audit.py # 28 项合成测试                            # 缺陷注入与单元测试
```

工艺声明模板 `assets/process.template.json`。阈值只存在于 `data/*.json`，每条带来源与原文片段；脚本内不得出现裸阈值（测试 B07 检查）。

## 判定语义

`BLOCK` 低于官方极限；`WARN` 介于极限与建议之间（须写理由）；`PASS` 达建议值；`COST_TRIGGER` 命中官方“非常规/费用高”；`NEEDS_EVIDENCE` 缺实测值；`N/A` 板上无此类对象。

## 放行边界

- **线距、焊盘距、阻焊桥、孔环、板边等几何检查由 EDA 自身 DRC 负责**，本 skill 不重复实现；它保证的是“给 DRC 的尺子（设计规则）不低于嘉立创工艺”（`rules_check`）以及“导出文件本身没问题”（`gerber_guard`/`bom_cpl_guard`）。
- 几何 BBox 粗审计不检验非矩形板轮廓、实际 3D 装配、鼠线总长、可布线性评分；结果不得冒充 DRC。
- DRC 通过 ≠ 满足嘉立创工艺（规则可被放宽）；Gerber/BOM 文件存在 ≠ 内容正确；**C 编号与器件是否对应无法离线验证**，以嘉立创下单页匹配结果为准。
- 本 skill 不替代电路功能验证、SI/EMC/热分析与嘉立创自身的下单审核。数值抓取于 2026-10-30（国内站 jlc.com），出厂前跑 `spec_drift` 并人工抽查。
