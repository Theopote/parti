# 原子 Tool Calling + 通信架构 — 评估（第五份构思）

2026-12-24，Navi 转发第五份：UE C++ 插件与 Python 多智能体后端
通信架构 + 12 原子工具。对照既定路线（契约是 IR JSON、先
localhost HTTP、拒流式建模指令/LangGraph）评估，落地
`parti/tools.py` 工具注册表原型（标准库、mock 执行出回执）。

## 通信：WebSocket JSON-RPC 采纳为演进路线，区分信令与建模

- **信令流 vs 建模指令流**是关键区分。WebSocket 双向流适合
  信令：agent_thought_stream（真实步骤回执）、build_telemetry、
  critique_views_ready、user_directive。建模本身仍走版本化
  IR 快照 + 脏段哈希——流式下发几何指令不可回放、不可审计、
  与候选比选/手改锁定冲突，维持拒绝。
- 演进顺序：localhost HTTP/JSON 先行（简单、可测、无状态）→
  推演回放/评审真需要双向信令时上 WebSocket JSON-RPC。gRPC
  拒绝理由认同（UE 侧依赖与编译成本），但「UE 原生零依赖」
  需装机核实其 WebSocket 模块成熟度，不凭文档采信。
- 大图不走 Base64、走文件路径/HTTP PUT + WS 通知：**采纳**，
  这是源构思里无条件正确的一条。信封契约已落地
  （tools.envelope：msg_id/type/action/timestamp/payload）。
- 事件表基本采纳，改名对齐 Parti 语义：init_session→
  query_site_context 工具；build_telemetry→合规检查回执；
  spawn_visual_annotation→批注锚定降级/指标（推演回放时做，
  批注内容必须是真实回执不是表演）。

## 状态同步：全量快照 + 脏哈希，JSON Patch 只开小门

- Python 状态树 state_version_id：采纳（ToolSession.state_version，
  每次应用型工具 +1；回滚 = 回到旧快照重编译 + 通知）。
- JSON Patch RFC 6902：**只对 Style DNA 白名单路径开放**
  （patch_style_dna，replace/add、路径白名单、patch 后全量
  重校验）。对整个 IR 的 patch 流拒绝：补丁序列不可独立审计、
  与手改锁定冲突时无从归因。全量 IR 快照 + 段哈希 diff 的
  成本在 M1 规模可忽略，可复现性优先。
- UE 侧 FScopedTransaction + 设计资产 UPROPERTY + PostEditUndo
  重编译：采纳为 UE 端纪律（spike S4 验证），与手改锁定关系：
  撤销回滚到快照版本，锁定元素在快照内、随版本走，不另设通道。
  UTectonicDesignAsset 命名不采（品牌是 Parti），机制采。

## 12 原子工具映射

| 工具 | Parti 现状 | 本轮 |
|---|---|---|
| modify_structural_grid | 网格派生自房间边界，拉伸需重求解 | gap 出声（结构层队列） |
| update_level_heights | 层高是程序 | gap：需用户确认，Agent 不静默改 |
| sculpt_slab_massing | 单盒 massing | gap（多盒队列） |
| assign_spatial_zone | 语义派生自程序功能 | gap：功能改派=程序编辑+重求解，记录不应用 |
| place_semantic_anchor | 骨架锚点已派生 | 已实现（记录+回执） |
| switch_style_preset | translate_style 全回路 | 已实现 |
| patch_style_dna | 新增 | 已实现（白名单+重校验） |
| blend_style_dna | blend_styles | 已实现（dimension_weights 暂缓） |
| request_bespoke_genai_asset | 已拒绝 3D GenAI | **注册但拒绝执行**，回执指 ornament_node 正路 |
| query_site_context | skeleton site 语义 | 已实现（未知即 None） |
| run_physical_compliance_check | massing/openings 评估 | 已实现（明示非规范合规声称） |
| capture_critique_views | UE 侧 spike | gap（契约：固定机位+文件路径） |

增量 239 起导出 wire schema 与 `validate_tool_call` 边界机检对齐：
schema 许诺的可选声明参数（sculpt 的 `level_id`、zone 的
`function`/`daylight_priority`/`privacy_level`）在边界接受并在
gap 回执具名声明值与当前派生值（声明≠已应用）；axis/operation/
kind/daylight/privacy 的 enum 与 height_m 范围两侧同源，照
schema 发调用不再被「unknown arg」拒绝、越界值也不再靠回执回显
冒充已理解。

每工具 **reason 必填**采纳：无 reason 拒绝执行；设计日志 =
tool+reason+outcome 的真实轨迹。thought_stream 若做，播的是这份
日志，不是模型内心戏——表演性思考流拒绝，真实轨迹回放采纳。

## Pydantic vs 标准库强类型

不引入 Pydantic。Parti 核心纯标准库是既定纪律（零依赖、随 UE
插件分发无负担）；严格边界（wwr≤0.9、层高下限、t∈[0,1]、
patch 路径白名单）手写校验已实现且与 LLM 解析器同一纪律。
Pydantic 的价值在生态不在校验能力本身；等真出现跨进程 schema
共享需求再重估，届时先比 JSON Schema 导出。

## 本轮落地

`parti/tools.py`：12 工具注册表、信封契约、严格校验、mock 执行
（风格三工具真应用、感知真回答、骨架缺口出声、GenAI 拒绝）、
state_version 与设计日志。测试 tests/test_tools.py。
