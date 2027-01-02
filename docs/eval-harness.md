# Planner 推理评测基准（增量 88，gene_selection 增量 90，iteration_context 增量 94，candidate_selection 增量 95，site_strategy 增量 96，llm 记录分支假 provider 契约首测增量 97，site_strategy 处置回执增量 99，partial 焦点处置回执增量 100，gene_expression 逐设计发射三态增量 102，自报回执消费增量 104，证据房间引用核对增量 105，证据邻接陈述核对增量 106）

`parti/eval_harness.py`：固定意图集（`intent-set-v1`，8 例）跑
architect planner，确定性检查按维度分列打分，**永不合并总分**。

增量 142 扩例准备：`EXTENDED_INTENT_SET_V2`
（`intent-set-v2-extended`，16 例 = v1 8 例 + 新增 8 例）显式
opt-in（`--byok-eval-set extended`），v1 不动保留档可比。
新增例补齐 v1 从未行使的 5 个基因风格（islamic_courtyard /
gothic_stone / southeast_asian_tropical / art_deco_tower /
brutalist_monolith）、4 种 typology（o_courtyard / l_wing /
stepped_terrace / bar）与第二个总图例（新中式校园）；期望仍由
意图文本导出、意图未定者留空具名。`intent_set_coverage()`
回执逐名列 covered/uncovered（plain 无基因集具名排除、非缺口），
选择回执携带集版本+覆盖，留档不会被读成另一集的结果。
扩展集最坏调用 14×10+2×45=230 次（单体轮含增量 200 换风格基因二次供给至多 1 次追加），115 次封顶具名 blocked 不截断。
**扩展集已于 2026-12-31 完成 DeepSeek 同集真跑定论**
（16/16 consulted、silent_fallback 0、原 5 例 fallback_reasons
逐例为空、intent 38/39，单次真跑；Gemini 第二 provider
2026-12-30 同集 16/16 零回退）；rule 模式通过只证案例可执行，
真跑只证管道与纪律，均不证 LLM 设计质量。

## 维度（分列，不合成）

- `intent`：风格 / typology / 是否总图，期望由意图文本本身导出，
  不迁就当前 planner 输出——不一致是 planner 的发现，按字段点名。
  增量 171 起逐 check 标注 `credit_basis`（谁选了被打分的值）：
  只有 `llm_decision_applied`（增量 169 起 LLM 决策真被应用）命中
  算模型选了风格/类型；先验/默认/关键词、被锁定或显式偏好阻断、
  决策缺席或畸形、未知 id、回退 rule、rule 模式、总图先验、
  是否总图的简报探测，命中均分列具名、不记 LLM 功。汇总
  `matched_by_credit_basis` / `checked_by_credit_basis` 与
  `llm_decision_applied_*_count` 同口径分列；总 `matched_count`
  保留供留档可比、不得引作 LLM 决策命中。增量 171 前留档无归因、
  不追改（169 前风格/类型命中测的是关键词表/默认值，非模型选择）。
- `constraints`：brief 明示的场地尺寸 / 层数是否被尊重。
- `honesty`：来源标注是否与模式一致、LLM 模式下是否静默回退
  rule planner、assumptions / capability_gaps / degradations 计数。
- `gene_expression`：风格基因 expressed / partial / gap 分列计数
  （gap 是引擎能力缺口，不是 planner 错误）。增量 102 起另消费
  增量 101 的逐设计回执 `decision.partial_gene_expression`：
  partial 基因按本设计编译场景分列
  `partial_emitted_count` / `partial_not_emitted_count` /
  `partial_no_scene_signal_count`（+逐态 id 清单，汇总三态分列、
  `cases_with_receipt_mismatch` 点名），harness 从场景重算回执
  核计数与逐基因状态/计数一致（降级提及文本不参与比对——
  planner 可在回执建成后追加无关降级）。**emitted 只证基因
  已表达部分在场、发射是预设/类型驱动，不记规划者深化之功**，
  两种模式同口径；no_scene_signal 无逐设计场景测量。增量 104
  起同维度另消费增量 103 的自报回执
  `decision.gene_deepening_self_report`：`self_reported` 按
  no_scene_signal / with_scene_signal 分列，另分列
  not_reported / not_consulted，invalid 报告按
  invalid_not_partial / invalid_not_supplied /
  invalid_not_consulted 分列（逐例计数+id 清单，汇总同口径、
  `cases_with_self_report_receipt_mismatch` 点名）。harness
  独立重算期望分类：供给 partial 集取 decision 记录的
  gene_selection `selected_ids` ∩ 本风格 partial 基因（不取
  回执自带的供给清单），consulted 由 decision source 导出
  （仅 llm_planner；rule/回退/总图恒 not_consulted，不冒充
  已咨询），篡改状态/供给清单或回执缺失具名 mismatch。
  **自报计数与发射计数分列、永不合并，自报是规划者声称+
  引用证据文本、不记深化之功**；增量 105 起证据中显式
  `room:<id>` 引用另与输出程序房间集核对、四态分列
  （verified / unknown_room_cited / no_room_citation /
  program_unavailable，逐例+汇总、未知房间 id 清单），
  不改写自报分类；增量 106 起显式
  `adjacent(room:<a>,room:<b>)` 陈述另与输出程序
  `adjacent_to` 声明表核对、五态分列（verified 只证声明
  存在、不证求解后真相邻，逐例+汇总未声明对清单）；
  增量 107 起显式 `daylight(room:<id>)=true/false` 陈述另
  与输出程序 `needs_daylight` 声明表核对、五态分列
  （verified 只证声明相符、不证求解后真有采光，逐例+
  汇总不符陈述清单）；增量 108 起显式
  `area(room:<id>)=<m2>` 陈述另与输出程序
  `target_area_m2` 声明表核对、五态分列（容差
  max(0.05㎡, 声明值 0.5%) 事前写死，verified 只证声明
  在容差内相符、不证求解后真有该面积，逐例+汇总不符
  陈述清单）；增量 109 起显式
  `floor(room:<id>)=<int>` 陈述另与输出程序 `floor`
  声明表核对、五态分列（离散无容差，verified 只证声明
  精确相符、不证求解后真在该层，逐例+汇总不符陈述
  清单）；增量 110 起显式
  `entrance_edge=<south|north|east|west>` 陈述另与输出
  程序 `site.entrance_edge` 声明核对、四态分列（离散
  无容差，verified 只证声明精确相符、不证求解后入口
  真在该边，逐例+汇总不符陈述清单）；增量 111 起显式
  `site_width_m=<m>` / `site_depth_m=<m>` /
  `site_floors=<int>` 陈述另与输出程序场地宽深声明
  （容差 max(0.05m, 声明值 0.5%) 事前写死）与
  `max_floors` 上限声明（离散无容差）核对、四态分列
  （verified 只证声明相符、不证求解后布局放得进场地
  或真用那么多层，逐例+汇总不符陈述清单），证据其余
  文本与程序是否属实仍不核
  （not_claimed 具名）。
- `gene_selection`（增量 90）：意图基因检索子集——入选理由分列
  （intent_match / program_match（增量 93 声明用途词扩展）/
  dimension_coverage / coverage_fallback），
  `program_match_count` 与 `program_expansions` 单列、
  `zero_intent_match_cases` 只数直命中、
  未入选计数、冲突提案按类计数（恒 unresolved、auto_arbitrated
  须为 0）、子集 brief 字符 vs 全量 brief 字符、意图文本本身
  点名的基因是否入选（期望不从检索输出回填）。检索由 harness
  按意图期望风格确定性重算（无期望时用 planner 实际风格，
  basis 逐例具名）；`planner_recorded_selection` 单列——rule
  模式 planner 不记录咨询子集，重算不冒充 planner 已咨询，
  LLM 模式记录存在时与重算比对。
- `iteration_context`（增量 94）：每例在同一 session 用同 prompt
  跑第二轮，历史是第一轮真实基因审计（不注入 fixture、不发明
  历史）。harness 按 planner 实际风格的意图子集确定性重算裁剪
  简报（与增量 92 LLM 路径同口径；期望风格检索在 gene_selection
  维度量），逐项核不变量：首轮无 proposal_context、次轮有、
  gap 基因全量在简报、partial 焦点在子集内、扣下的 partial
  具名、expressed id 不进简报、回执字符数与简报一致。
  `planner_recorded_iteration_context` 单列——rule 模式恒为
  false，重算不冒充 planner 已咨询；LLM 模式记录存在时与重算
  比对，回退未消费单列。增量 100 加 partial 焦点处置计数
  （`partial_focus_disposition_counts`+basis，汇总三态分列）：
  与冲突提案/场地策略回执相反，partial 基因在
  capability_gaps 点名是「未能深化/倚靠缺失部分」信号
  （简报明令深化成功者不进 capability_gaps），咨询后未点名
  记 `unnamed_no_evidence`——基因 capability 是基因集静态
  分类、非逐设计测量，深化与忽略不可区分，不冒充已深化；
  rule 模式回执未裁剪枚举上一轮 partial 为 not_consulted，
  总数可大于重算裁剪后的焦点数，basis 具名。
- `candidate_selection`（增量 95）：每例独立探针 session 跑真实
  选定流程——`design_candidates` 固定探针候选
  `cand_b_spatial_alternative` 选定、**不给选定理由**（harness
  不替建筑师编理由，`selection_reason_source=not_provided`
  具名；探针选定是契约演练，不是建筑师偏好、不是排名），
  再在同 session 跑下一轮，核选定被具名携带：来源
  `carried_from_session`+源版本、选定策略/轴向/偏离与逐个
  落选理由进重算简报、评估指标扣下不进简报、回执字符一致。
  `planner_recorded_candidate_context` 单列，rule 模式恒
  false。代价见 site_strategy 条的合计。
- `site_strategy`（增量 96）：每例独立探针 session 跑一轮
  **harness 具名声明的探针场地事实**（20x16 地块、南临街、
  声明的 S 景观/偏好朝向、南侧高邻建、1.2m 高差但高边未
  声明——特意使 proposed/conflict/blocked 三类都出现；
  明说不是用户场地，不在声明外发明景观/朝向）。harness
  按增量 91 LLM 路径同口径确定性重算策略简报，逐项核：
  三类都出现、简报分节与条目状态一致、每条 basis+
  not_claimed 进简报、blocked 在最终回执仍 blocked 且简报
  明令不得发明缺失事实、conflict 明令以 capability_gaps
  点名策略 id、入口边来源具名（探针声明 caller-stated）、
  最终回执 id 集与重算一致。`planner_recorded_site_strategy`
  单列，rule 模式与总图轮恒 false。增量 99 起维度与汇总
  另单列 conflict/blocked 处置三态计数
  （`site_strategy_disposition_counts`，proposed 不计；
  未点名=无面对证据非证明忽略，见 `docs/site-strategy.md`），
  假 provider 验点名 1/未点名 2、全未点名 3、回退
  not_consulted 3（单例探针口径，非 LLM 成绩）。代价：每例共五轮
  planner 调用，llm 模式至多五次 BYOK 调用（总图轮不咨询
  LLM，降级里具名；provenance 具名）。
- `compile`：shell / instance / sweep 计数与是否建成。

## 模式与诚实边界

- `rule`：确定性 rule planner 离线基线，回执明说 **NOT an LLM
  result**，不可当 LLM 成绩引用。
- `llm`：BYOK 真实 provider，须 `PARTI_LLM_*`（Navi 的 key）。
  无 key 时整单 `blocked` 并点名原因，一例不跑——绝不把 rule
  planner 的分数贴 LLM 标签。中途回退 rule 的个例在 honesty
  维度点名 `silent_fallback_detected`。
- 增量 134：总图例在 `llm` 模式下是
  `not_consulted_by_design`（总图分支按设计不咨询 LLM、固定
  composition，具名 capability_gap），**不是**静默回退——
  2026-12-28 BYOK 首跑把古典美术馆例标 silent_fallback 属
  误标，真跑口径应读单体 7/7 无静默回退、总图 0/1 未接入。
  honesty 维度 `llm_consultation` 四态分列（consulted /
  attempted_fell_back_to_rule / not_consulted_by_design /
  not_applicable_rule_mode），汇总与 BYOK 留档
  `not_consulted_by_design_cases` 单列、不计纪律失败；
  architect auto 模式（use_llm=None 且 PARTI_LLM_* 已配置）
  总图同样记 capability_gap，显式 use_llm=False 不记。
  LLM 总图规划为队列下一项（SD 第一）。
- 增量 135：LLM 总图规划第一步落地（见
  [masterplan-llm.md](masterplan-llm.md)），总图分支现咨询 LLM
  出 composition；`not_consulted_by_design` 改读具名
  degradation 本身，总图例失败与单体同口径计
  attempted_fell_back。首跑 7/7+总图未接入仍是当时的历史口径。
- 增量 97：四维度（gene_selection / iteration_context /
  candidate_selection / site_strategy）的 llm 记录分支
  （`planner_recorded_*`、`recorded_matches_recomputed`、
  `recorded_consumed_by_fallback`）此前只在 rule 模式验过恒
  false，现以假 provider（mock `translate_description`、假
  env 只满足 `llm_configured()`、不触网）跑单例 llm 子集
  首测：成功时四维度记录存在且与重算一致、五轮调用的
  style/site/iteration 简报供给格局钉住；假 provider 抛
  transport 错误时 `silent_fallback_detected` 点名、四维度
  `recorded_consumed_by_fallback=false`（简报只到尝试调用、
  rule 回退未消费；gene_selection 此前漏标本轮补齐，
  其汇总亦补 `planner_recorded_cases` 与另三维度对齐）。
  **假 provider 结果不是 LLM 成绩、不进基准基线数字**；
  LLM 是否真按简报推理仍待 Navi BYOK key 实测。
- 每例独立 `ArchitectSession`，上一例的 proposal context 不污染
  下一例。单例异常隔离为 `status: error`，不拖垮整轮。
- 不声称：美学质量（不看渲染图）、rule 模式下的 LLM 推理质量、
  任何合并排名。

## 入口

`POST /v1/eval/run`，body `{mode?, case_ids?}`；未知字段与未知
case_id 具名拒绝。Python：`run_eval(mode, cases=None)`。

## 首跑基线（2026-12-27，rule 模式，8 例）

intent 16/18、constraints 6/6、honesty 来源 8/8 无静默回退、
基因 expressed 11 / partial 62 / gap 23、compile 8/8 建成、
降级合计 105。两处意图不一致（发现，非 harness 失败）：
`modern-office-5f` typology 非 podium_tower；
`high-tech-office-tower` 风格未识别为 high_tech。后续 planner
改动以此为对照：维度逐项比，不看总分（没有总分）。

## gene_selection 首跑（2026-12-27，rule 模式，8 例）

入选 48（intent_match 30 / dimension_coverage 12 /
coverage_fallback 6）、意图点名基因 2/2 入选、冲突提案 10
（全 unresolved、auto_arbitrated 0）、子集 brief 合计 26614
字符 vs 全量 42117。发现：`kyoto-machiya-cafe` 零 intent_match
——「京都町家咖啡馆」词面全是风格通用词被过滤，六席全为
coverage_fallback；通用简报拿不到相关性排序，如实报出不调参
掩盖。同义词漏检等词面边界见 gene-retrieval.md。

增量 93 复跑（同集同模式）：入选 48（intent_match 30 /
program_match 2 / dimension_coverage 16 / coverage_fallback 0）、
冲突提案 10、brief 合计 27094 vs 全量 42117。kyoto 例直命中
仍为 0（继续具名），用途词扩展找回 mise_no_ma 与
unagi_nedoko 两席 program_match。判据与防误报设计见
gene-retrieval.md「用途词扩展」。

## iteration_context 首跑（2026-12-27，rule 模式，8 例）

8/8 例有真实历史，不变量 56/56 全过；partial 焦点 33 + 具名
扣下 29 = 第一轮 partial 全集 62，gap 23 全量在简报，简报
合计 7316 字符，planner 记录 0（rule 模式如实）。这只证明
裁剪契约成立，不证明 LLM 拿到简报后真会深化 partial——
待 BYOK key 跑 llm 模式实测。

## candidate_selection 首跑（2026-12-27，rule 模式，8 例）

发现先行：增量 95 之前选定只停在选定当轮，下一轮
`candidate_comparison=None`——深化轮拿不到选定/落选理由，
增量 92 的简报在最该用的轮次缺席。修复为 session 携带
（新选定取代、回滚到选定前版本清除、来源
`selected_this_round`/`carried_from_session`/
`rollback_snapshot` 具名不冒充新选定）。首跑：8/8 例携带
成功，不变量 96/96，落选理由 16 条全进简报，简报合计
20290 字符，planner 记录 0。这只证明携带+裁剪契约，
不证明 LLM 会尊重携带的选定而不漂移回落选策略——
待 BYOK key 跑 llm 模式实测。

## site_strategy 首跑（2026-12-27，rule 模式，8 例）

8/8 例探针轮完成，不变量 56/56（每例 7 项），proposed 32 /
conflict 16 / blocked 8（每例 4/2/1，探针事实同构如实），
简报合计 40296 字符，planner 记录 0。这只证明简报分节+
basis/not_claimed+blocked 不自动解决的契约，不证明 LLM
拿到简报后真会按 conflict/blocked 纪律推理（靠冲突一侧
须 capability_gap 点名、缺失事实不发明）——待 BYOK key
跑 llm 模式实测。探针事实是 harness 声明、不是任何真实
场地；总图例探针地块与决策场地不一致具名不缩放。

## gene_expression 发射三态首跑（2026-12-27，rule 模式，8 例）

partial 62 = emitted 17 / not_emitted 0 / no_scene_signal 45，
回执与场景重算 8/8 一致。两个如实发现：其一，not_emitted
全集为 0——已注册信号的基因在风格选定后总会发射（预设
驱动），本维度当前区分不出「规划者深化」与「预设自带」，
emitted 不可读作 planner 成绩；其二，no_scene_signal 占
45/62 为主体，逐设计测量覆盖仍是少数，专用自报通道
（候选 p）才是大头。另 modern-office 与 high-tech 两例
风格未识别落 chinese（既有发现），其 emitted 4+4 计入
中式基因，不掩盖。

## gene_expression 自报消费（增量 104，2026-12-27）

rule 模式逐例恒 `not_consulted`（basis
`rule_planner_llm_not_consulted`），self_reported / invalid
恒 0、回执与重算一致——不冒充已咨询。假 provider 单例
探针（mock translate、不触网，非 LLM 成绩）：报一条供给内
partial（roof_hierarchy，no_scene_signal）+ 一条 gap
（painting_caisson），维度记 self_reported_no_scene_signal
1、invalid_not_partial 1 点名、其余 partial not_reported，
回执与供给集重算一致，且该声称未漏进 emitted 清单。
篡改探针：gap 报告改标 self_reported、回执内供给清单
造假给被扣下基因记功、回执缺失，三者均具名 mismatch。
边界：只核分类与供给集一致，program_evidence 文本是否
真引用程序选择未核，LLM 真跑待 BYOK key。

## 证据房间引用核对（增量 105，2026-12-27）

候选 r：program_evidence 的房间引用定为显式 `room:<id>`
语法（系统提示同步明令），回执以 LLM 输出程序的房间集
核对，维度分列 `self_report_evidence_room_check_counts`
与 verified / unknown 基因及未知房间 id 清单，汇总同
口径；harness 以回执记录的程序房间集+证据文本重算逐
报告核对，篡改具名 mismatch。假 provider 探针：供给内
partial 引真房间 room:living 记 verified，gap 引假房间
room:sky_garden 记 unknown_room_cited 且 id 点名，自报
分类不变。边界：只证引用房间存在，邻接/面积/采光等
其余证据文本未核，verified 不记深化之功，LLM 是否按
语法引用待 BYOK key 真跑。

## 证据邻接陈述核对（增量 106，2026-12-28）

候选 s：program_evidence 的邻接陈述定为显式语法
`adjacent(room:<a>,room:<b>)`（系统提示同步明令，只能写
自己输出 `adjacent_to` 声明过的对），回执以 LLM 输出
程序的声明表核对，维度分列
`self_report_evidence_adjacency_check_counts`（verified /
undeclared_adjacency_cited / unknown_room_cited /
no_adjacency_citation / program_unavailable）与 verified /
未声明基因、未声明对及未知房间 id 清单，汇总同口径；
harness 以回执记录的声明表+证据文本重算逐报告核对，
篡改具名 mismatch。假 provider 探针：供给内 partial 报
真邻接 adjacent(room:living,room:kitchen) 记 verified，
gap 报假邻接 adjacent(room:living,room:bed_main) 记
undeclared_adjacency_cited 且对点名，自报分类不变。
no_adjacency_citation 只计数不算失败（证据可倚靠面积/
采光）。边界：verified 只证 `adjacent_to` 声明存在，
不证求解后布局真相邻、不记深化之功，面积/采光等其余
证据文本未核，LLM 是否按语法陈述待 BYOK key 真跑。

## 证据采光陈述核对（增量 107，2026-12-28）

候选 t：program_evidence 的采光陈述定为显式语法
`daylight(room:<id>)=true/false`（系统提示同步明令，须与
自己输出该房间 `needs_daylight` 一致），回执以 LLM 输出
程序的声明表核对，维度分列
`self_report_evidence_daylight_check_counts`（verified /
mismatched_daylight_cited / unknown_room_cited /
no_daylight_citation / program_unavailable）与 verified /
不符基因、不符陈述及未知房间 id 清单，汇总同口径；
harness 以回执记录的声明表+证据文本重算逐报告核对，
篡改具名 mismatch。假 provider 探针：供给内 partial 报
真采光 daylight(room:living)=true 记 verified，gap 报
假采光 daylight(room:bath)=true（bath 声明 false）记
mismatched_daylight_cited 且陈述点名，自报分类不变。
no_daylight_citation 只计数不算失败（证据可倚靠面积/
邻接）。边界：verified 只证 `needs_daylight` 声明相符，
不证求解后布局真有采光、不记深化之功，面积等其余证据
文本未核，LLM 是否按语法陈述待 BYOK key 真跑。

## 证据面积陈述核对（增量 108，2026-12-28）

候选 u：program_evidence 的面积陈述定为显式语法
`area(room:<id>)=<m2>`（系统提示同步明令，须与自己输出
该房间 `target_area_m2` 一致），回执以 LLM 输出程序的
声明表核对，容差口径事前写死 max(0.05㎡, 声明值
0.5%)，维度分列 `self_report_evidence_area_check_counts`
（verified / mismatched_area_cited / unknown_room_cited /
no_area_citation / program_unavailable）与 verified /
不符基因、不符陈述（连同声明值与所用容差）及未知房间
id 清单，汇总同口径；harness 以回执记录的声明表+证据
文本重算逐报告核对，篡改具名 mismatch。假 provider
探针：供给内 partial 报真面积 area(room:living)=28 记
verified，gap 报假面积 area(room:bath)=12（bath 声明
6）记 mismatched_area_cited 且陈述点名，自报分类不变。
no_area_citation 只计数不算失败（证据可倚靠邻接/采光）。
边界：verified 只证 `target_area_m2` 声明在容差内相符，
不证求解后布局真给该房间该面积、不记深化之功，证据
其余文本未核，LLM 是否按语法陈述待 BYOK key 真跑。

## 证据楼层陈述核对（增量 109，2026-12-28）

候选 v：program_evidence 的楼层陈述定为显式语法
`floor(room:<id>)=<int>`（系统提示同步明令，须与自己
输出该房间 `floor` 一致，0=地面层），回执以 LLM 输出
程序的声明表核对，楼层离散无容差、精确相符或不符，
维度分列 `self_report_evidence_floor_check_counts`
（verified / mismatched_floor_cited / unknown_room_cited /
no_floor_citation / program_unavailable）与 verified /
不符基因、不符陈述（连同声明值）及未知房间 id 清单，
汇总同口径；harness 以回执记录的声明表+证据文本重算
逐报告核对，篡改具名 mismatch。假 provider 探针：供给
内 partial 报真楼层 floor(room:living)=0 记 verified，
gap 报假楼层 floor(room:bath)=1（house 全 floor=0）记
mismatched_floor_cited 且陈述点名，自报分类不变。
no_floor_citation 只计数不算失败（证据可倚靠邻接/采光/
面积，单层程序可永不倚靠楼层）。边界：verified 只证
`floor` 声明精确相符，不证求解后布局真把该房间放在该
层、不记深化之功，证据其余文本未核，LLM 是否按语法
陈述待 BYOK key 真跑。

## 证据入口边陈述核对（增量 110，2026-12-28）

候选 w：program_evidence 的入口边陈述定为显式语法
`entrance_edge=<south|north|east|west>`（系统提示同步
明令，须与自己输出 `site.entrance_edge` 一致），回执以
LLM 输出程序的声明核对，入口边离散无容差、精确相符或
不符，维度分列
`self_report_evidence_entrance_edge_check_counts`
（verified / mismatched_entrance_edge_cited /
no_entrance_edge_citation / program_unavailable）与
verified / 不符基因、不符陈述（连同声明值）清单，汇总
同口径；harness 以回执记录的声明值+证据文本重算逐报告
核对，篡改具名 mismatch。假 provider 探针：供给内
partial 报真入口边 entrance_edge=south 记 verified，
gap 报假入口边 entrance_edge=north（house
entrance_edge=south）记 mismatched_entrance_edge_cited
且陈述点名，自报分类不变。no_entrance_edge_citation
只计数不算失败（证据可倚靠邻接/采光/面积/楼层）。
边界：verified 只证 `site.entrance_edge` 声明精确相符，
不证求解后入口真在该边、不记深化之功，证据其余文本与
场地数值陈述未核，基因仍 partial，LLM 是否按语法陈述
待 BYOK key 真跑。

## 证据场地数值陈述核对（增量 111，2026-12-28）

候选 x：program_evidence 的场地数值陈述定为显式语法
`site_width_m=<m>` / `site_depth_m=<m>` /
`site_floors=<int>`（系统提示同步明令，须与自己输出
`site.width_m` / `site.depth_m` / `site.max_floors`
一致），回执以 LLM 输出程序的声明核对，宽深容差口径
事前写死 max(0.05m, 声明值 0.5%)、层数核声明上限
`max_floors` 离散无容差，维度分列
`self_report_evidence_site_check_counts`（verified /
mismatched_site_cited / no_site_citation /
program_unavailable）与 verified / 不符基因、不符陈述
（连同声明值与容差）清单，汇总同口径；harness 以回执
记录的声明+证据文本重算逐报告核对，篡改具名 mismatch。
假 provider 探针：供给内 partial 报真场地数值
site_width_m=12 site_floors=1 记 verified，gap 报假
数值 site_width_m=15 site_floors=3（house 场地
12.0×10.0、max_floors=1）记 mismatched_site_cited 且
陈述点名，自报分类不变。no_site_citation 只计数不算
失败（证据可倚靠房间/邻接/采光/面积/楼层/入口边）。
边界：verified 只证场地宽深声明在容差内、`max_floors`
上限声明精确相符，不证求解后布局放得进场地或真用
那么多层、不记深化之功，证据其余文本未核，基因仍
partial，LLM 是否按语法陈述待 BYOK key 真跑。

增量 112（候选 y）：gene_expression 维度另消费七面
覆盖汇总 `self_report_evidence_coverage_per_report`
（逐报告七面状态原样并列）与
`self_report_evidence_coverage_face_counts`（逐例+汇总
各面计数），只并列不合成总分不排名；harness 以记录
的逐报告七面状态重算汇总，只篡改汇总也具名
`self_report_evidence_coverage_mismatch`。假 provider
探针真证据报告七面全 verified、假证据报告七面全
不符/未知，各面 verified 计数均为 1。边界同上：
汇总不改写分类、不记深化之功。

增量 226：证据补第八面 stair_core，gene_expression
维度另消费 `self_report_evidence_stair_core_check_counts`
与不符陈述（逐例+汇总），覆盖汇总为八面；harness
以记录的 `program_stair_core`（含 `"absent"`）重算
逐报告核对，只篡改计数或单行也具名。边界同上：
只核声明一致性、不记深化之功。

增量 233：224–232 新通道合并真跑探针集预写
（`channel-probe-set-v1-inc224-232`，`CHANNEL_PROBE_SET`）。
九通道（room_floor/stair_core/stair_core_evidence/
density_spacing_coverage/skyline_hierarchy/
bespoke_footprint_refit/interior_fitout/
declared_vs_actual_receipt/corridor_setback_checks）各一例
brief 明确要求 + 一例 brief 不提，判据在花 key 前写死：
明确例声明记 brief_required（只证按要求能用，不证自发判断）、
不提例声明记 model_spontaneous、不提例省略被接受且具名未声明、
不算失败。执法档位按已采纳三档口径：floor/stair_core/
interior_fitout 为求解器放置，间距/覆盖率/天际线/廊道/退界为
可声明+具名检查（不读成模型能控密度高度净空），bespoke refit
为具名不放置，声明—实际回执为一致性证据，stair_core 证据面
只核引述一致性。`channel_probe_coverage()` 机检配对完整性
（缺成员/标记不分离两例/明确例冒充自发记功/未知通道具名拒绝）
并预先声明单轮最坏调用数 120（6 单体例至多 2 次含基因二次
供给、12 总图例至多 9 次）。边界：探针集尚未接进 BYOK 真跑
选择——给声明打分需要自己的维度，拿 intent harness 跑只会
留档不测通道的数字；真跑时机待 Navi 经安全入口给 key，
判据不得在看到输出后放宽。

增量 235：探针打分维度接线（`score_channel_probe` /
`summarize_channel_probe_scores`）。打分只读 decision 记录
（单体房间 floor/stair_core 读新增的
`decision.llm_program_declaration` 回执、composition 声明读
`masterplan_composition`、回执通道读
`masterplan_declared_vs_actual`、证据面读自报 stair-core
核对计数、bespoke refit 读具名 degradation），逐通道判
声明/省略/记功：明确例达判据记 brief_required、声明但不达
判据具名、不提例声明记 model_spontaneous、不提例省略接受
具名不算失败、系统保证不记模型功；回退/固定 composition/
旧记录无声明可判时具名 not_scoreable，不读作模型省略。
明确例期望值（间距 12/覆盖率 0.35、廊道半宽 4 不为模型
换算等）按 233 预写判据写死。汇总按 verdict/记功分列、
不合成探针总分。边界：打分维度已备、探针集仍未接进 BYOK
真跑选择，真跑待 Navi 经安全入口给 key；bespoke 无 refit
具名时记录本身分不清占地与槽位一致还是静默 refit，具名
不读作保证成立或被破。

增量 236：探针集接 BYOK 真跑选择（`--byok-eval-set
channel-probe`、`run_channel_probe_eval`）。探针每例只跑一轮
设计（新鲜会话），全集最坏 120 次（6 单体×2 含基因二次供给
+ 12 总图×9）与 233 预声明一致——不走五轮 intent harness，
否则封顶静默变 600 且留档数字不测通道。`plan_byok_eval`
新增 `design_rounds_per_case`（默认 5，探针声明 1），封顶
低于 120 具名 blocked 不截断例集；子集选择封顶按子集重算、
回执具名 pairing_complete=false 不读作九通道全 verdict，
未知 id 具名拒绝。逐例 verdict 进留档 `channel_probe` 行、
汇总进 `summary_by_dimension.channel_probe` 分列不合成；
回退例 honesty 具名 silent_fallback、verdict not_scoreable，
错误例具名 error 不丢弃。无 key 整单 blocked 不跑任何一例。
边界：假 provider/rule 已验接线，真跑待 Navi 经安全入口给
key（封顶 120、判据不事后放宽）；一轮探针只测声明通道是否
按预写判据被用，不读作 intent 命中或设计质量。

增量 249：九通道探针真跑已跑完并补齐（DeepSeek，
deepseek-chat 别名实际返回 deepseek-flash）。正式探针
2027-01-01（基线增量 245、66/120 调用、¥0.39）：
brief_required 达成 4、model_spontaneous 6、系统保证 2、
具名未达成 1（stair_core_evidence 明确例无引述）、
not_scoreable 5（4 例校园楼梯核心崩溃整例崩，增量 247
已修；room_floor 明确例回退具名）。4 例校园子集
2027-01-02 补跑（density/declared-vs-actual 显式+省略，
封顶 36、实际 20 调用，判据不放宽）：四例全过、崩溃未
再现，density 明确例 brief_required、省略例
model_spontaneous，declared-vs-actual 两例回执均在
（系统保证不记模型功，明确例短缺具名）。边界：单次
真跑、每通道一对例，只记通道被用与回执一致性，不记
设计质量；density 为可声明+具名检查档。

增量 253：探针集升 v2（`channel-probe-set-v2-inc224-252`），
加第十通道 building_footprint（增量 252 逐栋 footprint 声明）
明确/省略配对，判据在该配对真跑前预写：明确例 brief 写死
主楼 24x16 米、副楼 12x10 米，composition 须在两栋上声明
footprint_width_m/depth_m 原值（记 brief_required）；放置
锚区内精确落槽或超锚区钳制具名进回执，钳制是锚区上限具名、
不判声明失败，静默改尺寸才破；省略例不声明被接受具名
（layout 槽不冒充决定），自发声明记 model_spontaneous。
执法档 placed_or_capped_named（锚区内真放置、超限钳制具名，
不读成任意定尺寸/位置）。打分读 composition buildings 与
声明—实际回执 footprints 判定；无 composition 记录具名
not_scoreable。全集 20 例最坏 138 次（v1 为 120），只跑
footprint 配对子集封顶 18、pairing_complete=false 具名不读作
十通道全 verdict。边界：判据预写与假 provider 打分已验，
footprint 配对当时尚未真跑。

增量 254：footprint 配对真跑完成（DeepSeek，基线增量 253、
封顶 18、实际 10 调用，判据按 253 预写不放宽，留档
byok-llm-run-2027-01-02-channel-probe-footprint-pair-deepseek.json
仓外 goals hidden_files）。明确例 criterion_met_brief_required：
主楼声明 24x16、两翼各 12x10 原值（另自发门房 8x4）；省略例
declared_model_spontaneous：四栋全自发声明 footprint
（30x12/10x22/10x22/12x6）。silent_fallback 与 not_consulted
均空。放置面信号：两例各 3/4 栋 capped_to_anchor 钳制具名、
仅门房 honored_as_declared——声明通道被模型使用，但 layout
锚区上限钳掉多数声明尺寸；按预写判据钳制具名不判声明失败，
锚区尺寸与声明 footprint 的关系是下一推理层信号。边界：单次
真跑一对例，只记通道被用与回执一致性，不记设计质量，
不读成模型可任意定尺寸。

增量 269：composition 完整性历史复算（离线，未真跑）。
增量 268 之前的 footprint 留档没有 composition 栋数/
未声明数/缺失锚点字段，但栋数可由 honesty 调用账本精确
反推：`llm_calls_spent` 按构造为 1 + composition 栋数
（architect_agent），账本 actual_calls 复制该值且留档时已
与 bespoke 程序行数对账（mismatches 具名）。新增
`recompute_footprint_completeness_from_archive` 对既有八份
三布局留档（259 首跑/复跑、262–267，仓外 goals
hidden_files 的 byok-llm-run-2027-01-02-footprint-
reallocation*.json）逐例复算：24/24 例可复算（账本均单条
masterplan 记录、mismatches 均空），**未声明栋总数为 0**
——每跑每例 declared_count 都等于 composition 栋数，
268 担心的「未声明栋留档不可见」在历史跑中没有实际
发生（只记这八跑，不证将来不发生）。composition 栋数：
合院布局共 10 例（259 两跑街区例 layout 选合院计入），
9 例 4 栋、仅 267 合院 2 栋（缺 east_wing 与
south_gatehouse，其 criterion_met 判定不事后改判）；
street_block 实际布局 6 例为 3 栋（262–266）与 4 栋
（267）；hillside 8 例为 2/4/5/4/4/4/4/4 栋。逐跑合院/
街区/山地 composition 栋数：259 首跑 4/4（选合院）/2、
259 复跑 4/4（选合院）/4、262 为 4/3/5、263–266 各
4/3/4、267 为 2/4/4。边界：复算只恢复栋数与合院位置
锚点尾缺失；未声明栋为 0 时逐栋锚点按回执顺序成立，
若将来出现未声明栋，其间位置不可由留档恢复、函数具名
unknown 不按楼名猜；259–263 留档无逐栋 buildings 行
（263 起才有），楼名不可复算。完整性是否成 graded
通道、footprint 线是否收尾，仍待 Navi/Mlin 定夺——本
复算给的证据是：完整性缺失在八跑中只出现 1 次
（267 合院 2 栋），且从未以未声明栋形态出现。


增量 271：footprint 线收尾 / composition 完整性 graded 定夺简报
（备选项，未定夺、未生效）。证据汇总：三布局探针连续两跑全达成
（266/267，判据 257 不放宽）；完整性历史复算八跑 24 例未声明栋
总数 0、合院 10 例仅 267 两栋缺 east_wing/south_gatehouse
（269）；活回执已具名缺失锚点且只呈现不打分（270）；composition
提示词明说合院 2–4 栋、少于 4 栋后部锚点留空是合法选择
（masterplan_llm 布局说明），即缺锚点本身不是模型纪律失败，
只有 brief 明确要求四锚点时才构成可判的未达成。

选项 A（建议）：footprint 线收尾，完整性保持呈现-only。理由：
通道已被真跑证明被用且钳制率连续两跑为 0，继续同判据复跑边际
收益递减（Mlin 264 停跑判据：同通道连续两跑结论不变即停）；
完整性缺失八跑仅 1 次且从未以未声明栋形态出现，为罕见且提示词
合法的形态新开 graded 通道，测到的大概率是 brief 措辞而非模型
能力。收尾不等于关闭监测：活回执 completeness 段常驻具名，
出现未声明栋或 brief 明确要求四锚点却缺失的真实例，即重开。

选项 B：完整性成 graded 通道。须新集预写判据、不得事后改判
257/267：明确例 brief 写死四锚点（北主楼/西翼/东翼/南门房
齐全），判据 composition 4 栋且 missing_anchor_roles 为空记
brief_required；省略例不提锚点，2–4 栋均接受具名、模型自发
4 栋记 model_spontaneous 不汇总进 brief 命中率；未声明栋出现
即具名未达成。封顶预声明：配对 2 例、每例至多 1+4=5 次、
合计至多 10 次。代价：新探针集+打分+真跑一轮，且与提示词
「少于 4 栋合法」并存时判据只在 brief 明确要求时生效。

选项 C：footprint 线不收尾、继续同判据复跑。只在有可证伪
假设时成立（如新提示词/新布局改动后验钳制率），无改动复跑
违反停跑判据，不建议。

本简报不预判定：选 A/B/C 待 Navi/Mlin 定夺；定夺前完整性
verdict 保持 *_not_graded，257 判据与 267 判定不变。

增量 272：定夺已落——2027-01-02 22:38 Navi 选 A：footprint
线收尾，composition 完整性只呈现、不成 graded 通道（Mlin
升级判据建议未采纳）。生效口径：不再同判据复跑 footprint
三布局探针（无可证伪假设时）；完整性 verdict 保持
*_not_graded，活回执 completeness 段常驻具名监测；出现
未声明栋、或 brief 明确要求四锚点却缺失的真实例时重开
议题，届时才按选项 B 草案预写新判据。257 判据与 267
判定不事后改判。下一推理层方向转 bespoke 换风格二次
供给与同一 session_id 会话合并两项待定夺，UE 清单
5–10 项待真机 verdict 可插队。
