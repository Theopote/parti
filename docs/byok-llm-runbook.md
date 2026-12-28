# BYOK LLM 真跑 runbook（增量 113）

Navi 2026-12-28 改向 Mlin 建议：BYOK llm 真跑准备第一。真跑本身等
Navi 提供 key；本页是 key 到位前就绪的入口、封顶、失败分类与留档
口径。**没有 key 时整单 blocked、不跑任何一例、不拿 rule 基线或
假 provider 冒充 LLM 结果。**

## 一键入口

```bash
# 1) 只看就绪与封顶计划（不触网、不打印 key）
python -m parti --byok-eval-plan --byok-max-calls 40

# 2) 真跑（key 只经环境变量，绝不入仓、不入日志、不写进命令历史文件）
export PARTI_LLM_BASE_URL=...   # 例 https://api.example.com/v1
export PARTI_LLM_API_KEY=...    # Navi 的 BYOK key，只进环境
export PARTI_LLM_MODEL=...
# 可选：export PARTI_LLM_PROVIDER=openai_compatible|gemini|anthropic
python -m parti --byok-eval-run --byok-max-calls 40 > byok-archive.json
```

`--byok-eval-run` 在就绪或封顶任一不 ready 时只打印 blocked 回执
（具名缺哪个变量 / 封顶差多少），不跑任何一例。输出是
`parti-byok-eval-archive-v1` 留档 JSON，存到仓外或明确的留档位置；
留档不含 key（连掩码都没有），含 key 的 payload 会被拒绝归档。

## 封顶（跑前声明，不事后解释）

- 固定意图集 8 例，llm 模式每例至多 5 次 BYOK 调用（首轮、迭代
  轮、候选探针轮、场地探针轮；总图轮不咨询 LLM），最坏 40 次。
- `--byok-max-calls` 必须显式声明且 ≥ 最坏次数；低于最坏值整单
  blocked——**不静默截断用例集去凑封顶**，要少跑就显式选子集
  （`POST /v1/eval/run` 的 `case_ids`）并按子集重算封顶。
- 费用：Parti 不知道任何供应商定价，不编造。费用封顶只有在同时
  声明单次调用费用上限与币种时才可核（`plan_byok_eval` 的
  `max_cost` + `declared_cost_per_call` + `currency`）；只声明
  总费用上限会被具名 `unverifiable` 并 blocked。只靠调用次数
  封顶时，费用状态如实记 `not_declared`。

## 失败模式分类（四类 + 两类具名兜底）

`parti/byok_eval.py:classify_llm_failure`，留档中分列计数、永不
合并成总分：

| 类 | 含义 | 例 |
|---|---|---|
| connection 连接 | 到不了端点 | 不可达、超时、HTTP 429 限流、5xx |
| auth 鉴权 | key 被拒 | HTTP 401 / 403 |
| parse 解析 | 输出破契约 | 非 JSON、响应形状不对、ProgramParseError |
| discipline 纪律 | 跑通了但破纪律 | llm 模式静默回退 rule、自报越界记功 |
| config 配置 | 调用前被拒 | 缺/坏 PARTI_LLM_*；端点 4xx（多半模型/端点不匹配，具名「多半」不冒充已证） |
| unknown 未知 | 证据不足以归类 | 不猜、不硬塞进四类 |

## 留档格式与诚实边界

- 留档与 rule 基线**分列、永不混标**：`build_byok_archive` 拒绝
  把 `provenance.mode != "llm"` 的结果归档为 BYOK 结果。
- 维度汇总原样带入、分列不合成；失败类计数与维度分开。
- 就绪（ready）只证配置形状完整，不证端点接受 key/模型；blocked
  留档只证没跑过任何一例。
- 真跑结果出来前，LLM 是否按简报推理、是否按自报证据语法陈述，
  一律未证实；假 provider 探针只证记录契约，不是 LLM 成绩。
