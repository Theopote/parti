# BYOK LLM 真跑 runbook（增量 113–114）

Navi 2026-12-28 改向 Mlin 建议：BYOK llm 真跑准备第一。真跑本身等
Navi 提供 key；本页是 key 到位前就绪的入口、封顶、失败分类与留档
口径。**没有 key 时整单 blocked、不跑任何一例、不拿 rule 基线或
假 provider 冒充 LLM 结果。**

## 一键入口

```bash
# 1) 只看就绪与封顶计划（不触网、不打印 key）
python -m parti --byok-eval-plan --byok-max-calls 115
# 扩展集 intent-set-v2-extended（16 例、2 总图、最坏 230 次，
# 增量 142；默认 fixed=v1 8 例保留档可比）：
python -m parti --byok-eval-plan --byok-eval-set extended --byok-max-calls 230
# 探针集 channel-probe-set-v2-inc224-252（20 例、每例一轮、
# 最坏 138 次；v1 九通道判据 233 预写、正式真跑 2027-01-01 已跑 66/120、校园子集 2027-01-02 补跑 20/36，增量 249；
# 增量 253 加 building_footprint 配对判据预写、254 配对真跑 10/18（明确 brief_required、省略自发声明），只跑该配对用子集封顶 18）：
python -m parti --byok-eval-plan --byok-eval-set channel-probe --byok-max-calls 138
python -m parti --byok-eval-plan --byok-eval-set channel-probe \
  --byok-case-ids probe-building-footprint-explicit,probe-building-footprint-omitted \
  --byok-max-calls 18

# 2) 真跑（key 只经环境变量，绝不入仓、不入日志、不写进命令历史文件）
export PARTI_LLM_BASE_URL=...   # 例 https://api.example.com/v1
export PARTI_LLM_API_KEY=...    # Navi 的 BYOK key，只进环境
export PARTI_LLM_MODEL=...
# 可选：export PARTI_LLM_PROVIDER=openai_compatible|gemini|anthropic
# 可选：export PARTI_LLM_MAX_TOKENS=8192  # 输出上限（增量 234，默认 8192）
python -m parti --byok-eval-run --byok-max-calls 115 > byok-archive.json

# 3) 显式子集 + 费用封顶 + 留档落盘（增量 114；子集封顶按子集重算，
#    未知 case id 具名拒绝；archive-out 拒绝覆盖已有文件，真跑前先查）
python -m parti --byok-eval-plan \
  --byok-case-ids neo-chinese-courtyard-house,kyoto-machiya-cafe \
  --byok-max-calls 20 --byok-max-cost 1 \
  --byok-cost-per-call 0.05 --byok-currency USD
python -m parti --byok-eval-run \
  --byok-case-ids neo-chinese-courtyard-house,kyoto-machiya-cafe \
  --byok-max-calls 20 --byok-max-cost 1 \
  --byok-cost-per-call 0.05 --byok-currency USD \
  --byok-archive-out byok-archive-subset.json
```

`--byok-eval-run` 在就绪或封顶任一不 ready 时只打印 blocked 回执
（具名缺哪个变量 / 封顶差多少），不跑任何一例。输出是
`parti-byok-eval-archive-v1` 留档 JSON，存到仓外或明确的留档位置；
留档不含 key（连掩码都没有），含 key 的 payload 会被拒绝归档。

## 封顶（跑前声明，不事后解释）

- 固定意图集 8 例，llm 模式每例至多 5 轮设计（首轮、迭代轮、
  候选探针轮+后续轮、场地探针轮）。单体轮 1 次调用，LLM
  换风格时至多追加 1 次基因全文二次供给调用（增量 200，
  单体例最坏 10 次）；总图轮
  = 1 次 composition + 每栋 1 次定制程序（栋数 ≤8，至多 9 次，
  增量 137），总图例最坏 45 次。全集含 1 例总图，最坏
  7×10+45=115 次（扩展集 14×10+2×45=230 次）；计划按 masterplan_case_count 单独计价，
  CLI 自动统计所选例中的总图例。
- `--byok-max-calls` 必须显式声明且 ≥ 最坏次数；低于最坏值整单
  blocked——**不静默截断用例集去凑封顶**，要少跑就显式选子集
  （CLI `--byok-case-ids` 或 `POST /v1/eval/run` 的 `case_ids`）
  并按子集重算封顶；子集结果只覆盖所选例，留档 `case_selection`
  具名，不冒充全集。
- 费用：Parti 不知道任何供应商定价，不编造。费用封顶只有在同时
  声明单次调用费用上限与币种时才可核（`plan_byok_eval` 的
  `max_cost` + `declared_cost_per_call` + `currency`）；只声明
  总费用上限会被具名 `unverifiable` 并 blocked。只靠调用次数
  封顶时，费用状态如实记 `not_declared`。CLI 对应
  `--byok-max-cost` / `--byok-cost-per-call` / `--byok-currency`。

## 失败模式分类（四类 + 两类具名兜底）

`parti/byok_eval.py:classify_llm_failure`，留档中分列计数、永不
合并成总分：

| 类 | 含义 | 例 |
|---|---|---|
| connection 连接 | 到不了端点或响应被截断 | 不可达、超时、HTTP 429 限流、5xx；`incomplete_read`：读响应中途连接中断（`http.client.IncompleteRead`，增量 166 起具名包装、旧留档裸文本同法归类；llm 路径不自动重试——重试是另一次计费调用、会突破声明封顶，重跑由人定夺；providers 路径进其既有有界具名重试） |
| auth 鉴权 | key 被拒 | HTTP 401 / 403 |
| parse 解析 | 输出破契约 | 非 JSON、响应形状不对、ProgramParseError；`output_truncated`：输出被 token 上限截断（finish_reason=length，增量 234 起具名、不再读作通用解析失败，与连接截断 incomplete_read 分列） |
| discipline 纪律 | 跑通了但破纪律 | llm 模式静默回退 rule、自报越界记功 |
| config 配置 | 调用前被拒 | 缺/坏 PARTI_LLM_*；端点 4xx（多半模型/端点不匹配，具名「多半」不冒充已证） |
| unknown 未知 | 证据不足以归类 | 不猜、不硬塞进四类 |

## 留档格式与诚实边界

- 留档与 rule 基线**分列、永不混标**：`build_byok_archive` 拒绝
  把 `provenance.mode != "llm"` 的结果归档为 BYOK 结果。
- 维度汇总原样带入、分列不合成；失败类计数与维度分开。
- 连接截断率进账（增量 175）：留档带 `connection_truncation`
  ——被截断例数/逐例证据（case error 归 `incomplete_read`，或
  `fallback_reasons` 行带截断标记；该行同时含回退措辞、失败
  分类先命中 discipline，故截断标记单独扫）/实际尝试 LLM 的
  例数（not-consulted-by-design 排除分母并单列计数）/比率。
  比率是**逐例**不是逐调用（一例至多五轮、总图轮至多九次
  调用，逐调用截断未记录），是链路问题的下限不是调用失败率；
  无尝试例时比率为 null 不是零，blocked 留档同形。增量 175 前
  留档无此字段、不追算；第二 provider 对照并排带出，缺字段的
  旧臂为 null 不读作零截断。
- 就绪（ready）只证配置形状完整，不证端点接受 key/模型；blocked
  留档与真跑留档同 schema（`build_blocked_byok_archive`），
  `cases` 为空、失败计数全零、标签明说没跑过任何一例，可在 key
  到位前先落盘核对形状；就绪+封顶双 ready 时拒绝生成 blocked
  留档。`--byok-archive-out` 拒绝覆盖已有文件，且在任何调用
  花费之前先查。
- 真跑结果出来前，LLM 是否按简报推理、是否按自报证据语法陈述，
  一律未证实；假 provider 探针只证记录契约，不是 LLM 成绩。

## 第二 provider 对照（增量 143）

两家（或更多）provider 各自真跑留档后，用对照入口并排读：

```bash
python -m parti --byok-compare-archives byok-a.json,byok-b.json
```

- 维度与失败类计数**并排分列、永不合并、不宣布胜者**
  （`merged_score`/`winner` 恒为 null）；读维度，不读裁决。
- 可比性机检而非假设：各臂须同 eval 集版本（selection 回执与
  provenance 冲突即具名）、同 selected case ids、同预算最坏
  次数；任一不符、字段缺失或某臂 blocked，整单具名
  `not_comparable` 并逐条列因——blocked 臂不贡献分数、不是零分。
- 同 provider+model+host 的两臂直接拒绝：一家重跑不是第二家。
- `comparable` 只证纸面同集/同例/同封顶，不证跨代码版本 prompt
  逐字相同，更不证哪家更像建筑师。第二 provider 真跑仍等
  Navi 提供该家 key；对照口径先行，真跑后直接套用。
- 附带修正（增量 143）：`run_eval` provenance 的
  `eval_set_version` 此前恒写 `intent-set-v1`，扩展集真跑会被
  误标 v1；现由调用方声明集版本，未声明的自定义例集具名
  `caller_supplied_cases_undeclared_set_version`，不默认 v1。
