# 基因自评闭环（增量 84，2026-12-27）

WP-1→WP-12 纲领队列走完后，按 Navi 定夺转 AI 建筑师推理层深化，
候选 a：critique 的基因自评（增量 54 `gene_audit`）此前只出现在
`/v1/critique` 回执里，设计会话本身不留痕、下一轮提案也不知道
上一轮哪些基因只是 partial、哪些是 gap。本增量把闭环接上。

## 做法

- `ArchitectSession.design()` 每次编译后对决策风格/类型跑
  `run_architectural_critique`，`gene_audit`（expressed/partial/gap
  分列、不合成总分）与确认门提案写入 `PartiDecision`
  （`gene_audit` / `critique_proposals`），随快照与 `design_log`
  进入决策记录，`DesignResult.to_dict()` 直接带出。
- 上一版审计蒸馏为下一轮 `proposal_context`（source_version、
  expressed/partial/gap id 列表、提案 id、gap_policy），在下一轮
  决策的 assumptions 里明说：partial 基因是可行动焦点，gap 基因
  是引擎能力缺口、无提案。
- 换风格时旧审计只作记录、不套用到新风格，assumptions 明说。
- masterplan 审计范围明说：只审决策风格 + Main Hall 类型，
  其余建筑未逐栋审计，不暗示全审。
- 守卫：任何提案若点名 gap 基因 id，扣下并以 capability_gap
  具名——switch_style/adjust_seed 关不掉引擎能力缺口，
  发出来就是假修复（critique 构造上本就不发，守卫防回归）。

## 博采众长（批判评估）

- 采纳：设计评审的「评审结论回流下一轮 brief」惯例（建筑方案
  评审意见逐条跟踪），落为结构化 proposal_context 而非自由文本，
  避免下一轮靠模型记忆猜上一轮结论。
- 拒绝：把 gene_audit 压成单一风格分驱动自动改版——违反不合并
  总分与确认门纪律；提案仍须架构师确认才执行。
- 拒绝：gap 基因生成「近似替代」提案——那是把能力缺口伪装成
  设计选择。

## 边界

- 审计仍是确定性基因能力表自评，不看渲染图（vision critique
  待 UE 实拍/BYOK）；partial 基因未逐条映射到本设计的具体
  几何证据，只列 id。
- proposal_context 原只进决策记录与 assumptions；增量 92
  （候选 f③）已与候选比较一起裁剪注入 LLM 提示词：
  partial 基因与意图检索子集取交集为本轮焦点、子集外
  partial 具名扣下、gap 基因永远全量（裁掉能力缺口正是
  模型造假的入口）、expressed 只报计数、候选只带选定者
  轴向与逐个落选理由（评估指标扣在决策记录、不合成
  排名），回执 `decision.iteration_context_prompt` 记
  来源/字符/扣下清单，LLM 失败回退明说未消费；换风格
  旧审计只作记录不套用。rule_planner 仍不据此自动改
  风格/类型；模型是否真深化 partial 待 BYOK key 用
  增量 88 基准实测。
