# 风格基因按意图检索（增量 89）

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

借鉴与拒绝：采纳 RAG「先检索后推理」的分工；暂拒 embedding
相似度——需 provider/key、分数不可逐词审计，与 Parti
「回执须说清哪几个词把基因拉进来」的诚实门槛冲突。
词面检索的已知弱点（同义词漏检）写进每份回执 `not_claimed`。

## 冲突提案（不静默仲裁）

- `taboo_tension`：意图词与入选基因禁忌词面命中（≥3 词）——
  只是信号不是证明（「单向隐私」会命中禁忌「失去单向隐私」），
  提案给出 follow_gene / override_with_stated_reason /
  ask_user，状态恒 `unresolved_requires_choice`。
- `shared_field_reconciliation`：入选基因共享同一 StyleDNA
  字段时，最终取值须归因到某条基因并说明理由。
- `declared_conflict`：调用方声明的基因对冲突，两条基因
  强制入选、突破 max_genes 上限并具名——声明的冲突不被
  预算吞掉；未知基因 id 具名拒绝。

## 入口

- Python：`select_genes_for_intent(style_id, intent, ...)`，
  无基因集的风格返回 `None`（不借别家基因）。
- HTTP：`POST /v1/genes/select`，body
  `{style_id, intent?, max_genes?, max_chars?,
  declared_conflicts?: [{gene_a, gene_b, detail}]}`；
  未知字段/风格具名拒绝，无基因集返回 `selection: null`
  并说明原因。
- architect 决策记录新增 `gene_selection`（入选/未入选/
  冲突提案全量回执），assumptions 同步具名。

## 诚实边界

词面命中不是建筑判断；子集可能漏掉真正相关的基因（同义词、
隐喻说法），未入选清单就是为此而设。冲突提案只负责把取舍
摆到台面上，选哪边仍是 AI 建筑师（或用户）的决定，
本层不替它选。未进 UE 真机；LLM 真跑效果待 Navi 的 key
用增量 88 的评测基准对比全量 vs 子集。
