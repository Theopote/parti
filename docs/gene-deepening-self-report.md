# Partial 基因深化自报通道（增量 103，2026-12-27）

AI 建筑师推理层候选 p。增量 101 盘点出 87 条 partial 基因中
68 条无编译场景发射信号，增量 102 首跑证 `no_scene_signal`
占 partial 45/62、为逐设计测量的主要缺口。本增量落地专用
自报通道：LLM 在程序输出里声明它深化了哪些 partial 基因、
证据是哪些程序选择，系统校验后记入决策记录。

## 通道契约

- LLM 输出新增可选字段 `gene_deepening_reports`：
  `[{gene_id, deepening, program_evidence}]`。
  `program_evidence` 必须引用本次输出里的具体程序选择
  （房间 id、邻接、采光标记、入口边、场地数值）。
- 系统提示明令：只报上下文里供给过的 partial 基因、只报
  真用程序选择深化了的；gap 基因、未供给基因、自己不控制
  的几何/材料/预设行为不许报；报了深化不取消该基因缺失
  部分的 `capability_gaps` 点名。字段缺席或为空 = 无声称。
- 解析严格（`parti/llm.py`）：未知字段、空字符串、重复
  gene_id、形状错误全部收集报错，与既有契约同口径。
  `parse_program_json` / `translate_description` 返回
  `ProgramTranslation`，迭代仍是 `(program, capability_gaps)`
  两值解包，自报挂具名属性 `gene_deepening_reports`，
  不被旧两元组形状静默丢弃。

## 校验回执

`gene_deepening_self_report_receipt(style_id, reports,
consulted=…, basis=…, supplied_partial_ids=…)`（
`parti/gene_expression.py`），每次 design 写入
`decision.gene_deepening_self_report`、assumptions 一行汇总、
`design_log`：

- `self_reported`：基因是本风格 partial **且**在本轮实际
  供给 LLM 的意图子集 partial 集合内。计数再分
  `self_reported_no_scene_signal`（本通道补的缺口）与
  `self_reported_with_scene_signal`，不合并。
- `invalid_not_partial`：gap / expressed / 未知 id——gap
  基因永远不能自报深化；`invalid_not_supplied`：partial
  但本轮被扣下未供给；`invalid_not_consulted`：本轮没咨询
  规划者却有报告。无效报告逐条具名并成为 degradation，
  不记功。
- `not_reported` = 没作声称，不证明基因被忽略；
  `not_consulted` 按 basis 具名（rule / 回退 / 总图 /
  回滚 / 空 prompt），与其它处置回执同口径。

## 诚实边界

- 自报是**规划者的声称 + 引用的程序证据文本**，不是测量：
  本增量不独立核对证据文本与程序/场景是否属实（那是后续
  eval 消费与证据核对的活）。
- 基因能力不升级（仍 partial）、增量 100 的
  `unnamed_no_evidence` 处置不改写、增量 101 的场景发射
  回执不改写；三条证据线分列，不合成总分。
- 假 provider / 旧两元组 transport 不带报告时记为无声称，
  不发明。LLM 是否真按通道自报、证据是否属实，待 BYOK
  key 真跑（eval 消费本回执为下一候选）。
