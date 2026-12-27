# 风格基因按意图检索（增量 89，用途词扩展增量 93，冲突处置回执增量 98）

`parti/gene_retrieval.py`：LLM 建筑师提示词不再全量塞入风格的
12 条文化基因（约 5k 字），而是按本次意图检索相关子集（默认
6 条），未入选基因具名扣下、需要时应索取而非假设。

## 检索方法（确定性词面检索，明说不是语义理解）

- 意图词 = 中文二元组 + 拉丁词；基因按字段权重打分
  （名/id 3、原理/调用 2、做法/禁忌/变体 1），回执逐条列命中词。
- 在过半基因中出现的词（如京都集里的「町家」）是通用词，
  从打分剔除并具名；但出现在基因名中的词例外——简报明说
  「格子」就是在点名那条基因。
- 覆盖不变量：相关性入选若会挤掉某个维度（spatial/roof/
  structure/facade/material/ornament）的唯一声音则延后，
  覆盖填充后再回填；屋顶重的简报仍保留空间/材料/装饰各一席。
- 意图零命中时是具名的维度覆盖回退，不冒充相关性，
  也不静默回退全量塞入。

## 用途词扩展（增量 93）

增量 90 评测发现：`kyoto-machiya-cafe`「京都町家咖啡馆」零
intent_match——风格名是通用词被正确过滤，用途词「咖啡馆」
又无一条基因原文复述（商业基因说的是「商业/营业/店铺」），
六席全为 coverage_fallback。诊断：简报给的信号是「风格 +
用途」，用途是真实信号，只是词面不对齐；降通用词门槛让
「町家」（10/12 基因命中）打分只会伪造相关性，拒绝。

改法是声明式用途词表 `PROGRAM_EXPANSIONS`（借 IR 的 query
expansion，限于可逐行争议的分类声明，与 architect_agent
`_PROGRAM_KEYWORDS` 的 cafe/office 口径对齐，另加零售/美术馆
两类）：咖啡馆/茶馆/餐厅…→商业/营业/店铺，商店/零售…→
商业/店铺/营业，办公室/办公楼…→办公/工作室，美术馆/
博物馆/museum…→美术馆。判据防误报：

- 经扩展命中的基因理由单列 `program_match`，命中词带
  `咖啡馆→商业` 溯源，永不并入直命中 `intent_match`；
  直命中与扩展同在时直命中主导。
- canonical 词过同一通用词过滤（过半基因命中即剔除具名）；
  意图已直命中的 canonical 词（如「办公楼」的「办公」）
  不重复计分并具名 `already_direct_terms`。
- 禁忌张力只用直命中词算，扩展不能制造简报没说过的冲突。
- 用途词命中但本集基因无人覆盖（如中式集的「咖啡馆」）：
  用途具名、选择仍是 coverage_fallback，不发明相关性。
- 词表未覆盖的用途（住宿/学校/医院等）不扩展——宁可漏检
  具名，不猜映射。

效果（rule 评测 8 例）：kyoto 例 program_match 2
（mise_no_ma 店の間、unagi_nedoko）+ dimension_coverage 4，
coverage_fallback 全集 6→0，直命中 intent_match 仍为 0
并继续具名在 `zero_intent_match_cases`——信号找回了，
但不冒充直相关性。子集 brief 合计 26614→27094 字符
（扩展注记入回执的代价）vs 全量 42117。

借鉴与拒绝：采纳 RAG「先检索后推理」的分工；暂拒 embedding
相似度——需 provider/key、分数不可逐词审计，与 Parti
「回执须说清哪几个词把基因拉进来」的诚实门槛冲突。
自由同义词扩展同样拒绝，只接受声明词表。词面检索的已知
弱点（词表外同义词漏检）写进每份回执 `not_claimed`。

## 冲突提案（不静默仲裁）

- `taboo_tension`：意图词与入选基因禁忌词面命中（≥3 词）——
  只是信号不是证明（「单向隐私」会命中禁忌「失去单向隐私」），
  提案给出 follow_gene / override_with_stated_reason /
  ask_user，状态恒 `unresolved_requires_choice`。
- `shared_field_reconciliation`：入选基因共享同一 StyleDNA
  字段时，最终取值须归因到某条基因并说明理由。
- `declared_conflict`：调用方声明的基因对冲突，两条基因
  强制入选、突破 max_genes 上限并具名——声明的冲突不被
  预算吞掉；未知基因 id 具名拒绝，同一基因对重复声明
  （含反序）也具名拒绝——会铸出相同 proposal_id 互相遮蔽。

## 冲突处置回执（增量 98）

此前冲突提案没有 id，LLM 回执里点没点名无人核：提案摆上
台面，但规划者是否面对过它没有证据。现每条提案有确定性
`proposal_id` = `kind:基因[+基因][:subject]`，shared_field
的 subject 是共享的 StyleDNA 字段——地中海例同一基因对
（juliet_balconies_iron + restrained_trim_weathering）共享
ornament_density 与 relief_depth_m 两字段，只用 kind+基因
必然碰撞，实证后才加 subject。简报逐条渲染 `[proposal_id]`
并明令：处置须在 capability_gaps 中点名 proposal_id 并说明
选定选项与理由（或向用户提问），未点名视为未处置；llm.py
系统提示同步同口径。

architect 决策记录新增 `conflict_disposition`，逐提案三态分列
不合并：`addressed_by_name`（capability_gaps 点名 id）/
`unresolved_not_addressed`（咨询过但未点名）/ `not_consulted`
（rule/回退/总图/回滚，basis 具名；这些轮次检索只为记录
枚举提案，gene_selection 仍为 None，不冒充规划者咨询过子集）。
点名只是面对过的证据，不是选得对的证明；提案状态恒
`unresolved_requires_choice`，回执不仲裁。eval gene_selection
维度与汇总同步三态计数，rule 模式全部 not_consulted。

## 入口

- Python：`select_genes_for_intent(style_id, intent, ...)`，
  无基因集的风格返回 `None`（不借别家基因）。
- HTTP：`POST /v1/genes/select`，body
  `{style_id, intent?, max_genes?, max_chars?,
  declared_conflicts?: [{gene_a, gene_b, detail}]}`；
  未知字段/风格具名拒绝，无基因集返回 `selection: null`
  并说明原因。
- architect 决策记录新增 `gene_selection`（入选/未入选/
  冲突提案全量回执）与 `conflict_disposition`（增量 98，
  逐提案处置三态），assumptions 同步具名。

## 诚实边界

词面命中不是建筑判断；子集可能漏掉真正相关的基因（同义词、
隐喻说法），未入选清单就是为此而设。冲突提案只负责把取舍
摆到台面上，选哪边仍是 AI 建筑师（或用户）的决定，
本层不替它选。未进 UE 真机；LLM 真跑效果待 Navi 的 key
用增量 88 的评测基准对比全量 vs 子集。
