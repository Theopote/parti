# Partial 基因深化自报通道（增量 103，证据房间引用核对增量 105，证据邻接陈述核对增量 106，证据采光陈述核对增量 107，证据面积陈述核对增量 108，证据楼层陈述核对增量 109，证据入口边陈述核对增量 110，证据场地数值陈述核对增量 111，2026-12-27 至 12-28）

AI 建筑师推理层候选 p。增量 101 盘点出 87 条 partial 基因中
68 条无编译场景发射信号，增量 102 首跑证 `no_scene_signal`
占 partial 45/62、为逐设计测量的主要缺口。本增量落地专用
自报通道：LLM 在程序输出里声明它深化了哪些 partial 基因、
证据是哪些程序选择，系统校验后记入决策记录。

## 通道契约

- LLM 输出新增可选字段 `gene_deepening_reports`：
  `[{gene_id, deepening, program_evidence}]`。
  `program_evidence` 必须引用本次输出里的具体程序选择，
  房间须显式写 `room:<room_id>`（用自己 rooms 输出里的 id，
  增量 105 起系统提示明令），倚靠的邻接须显式写
  `adjacent(room:<a>,room:<b>)` 且只能写自己输出
  `adjacent_to` 真声明过的对（增量 106 起系统提示明令），
  倚靠的采光事实须显式写 `daylight(room:<id>)=true/false`
  且须与自己输出该房间的 `needs_daylight` 一致（增量 107
  起系统提示明令），倚靠的面积须显式写
  `area(room:<id>)=<m2>` 且须与自己输出该房间的
  `target_area_m2` 一致（增量 108 起系统提示明令，容差
  max(0.05㎡, 声明值 0.5%) 事前写死），倚靠的楼层须显式
  写 `floor(room:<id>)=<int>` 且须与自己输出该房间的
  `floor` 一致（增量 109 起系统提示明令，0=地面层、离散
  无容差），倚靠的入口边须显式写
  `entrance_edge=<south|north|east|west>` 且须与自己输出
  的 `site.entrance_edge` 一致（增量 110 起系统提示明令，
  离散无容差），倚靠的场地数值须显式写
  `site_width_m=<m>` / `site_depth_m=<m>` /
  `site_floors=<int>` 且须与自己输出的 `site.width_m` /
  `site.depth_m` / `site.max_floors` 一致（增量 111 起
  系统提示明令，宽深容差 max(0.05m, 声明值 0.5%) 事前
  写死、层数离散无容差）。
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

## 证据房间引用核对（增量 105，候选 r）

自由文本不可解析为证据，故房间引用定为显式语法
`room:<id>`。回执新增 `program_room_ids`（LLM 本轮实际
输出程序的房间 id；未咨询时为 None）与逐报告
`evidence_room_check`，计数单列
`evidence_room_check_counts`，四态分列：

- `verified`：引用的房间 id 全部真在输出程序里；
- `unknown_room_cited`：引用了程序里没有的房间，id 逐个
  列出（记功的声称另成具名 degradation）；
- `no_room_citation`：证据无 `room:` 引用，无法解析为
  房间证据，具名不静默放行；
- `program_unavailable`：调用方拿不出程序房间集，不冒充
  已核。

核对结果**不改写自报分类**（引假房间的声称仍记
self_reported、旁边具名），**不记深化之功**；eval 维度
同口径消费并重算比对，篡改核对结果具名 mismatch，假
provider 探针报真房间（room:living）与假房间
（room:sky_garden）各一验证点名。

## 证据邻接陈述核对（增量 106，候选 s）

增量 105 只证引用房间存在，证据仍可声称两个真房间相邻而
程序从未声明。邻接陈述定为显式语法
`adjacent(room:<a>,room:<b>)`（括号式而非连字符拼接，
带连字符的房间 id 不歧义）。回执新增
`program_adjacencies`（LLM 本轮实际输出程序的
`adjacent_to` 声明表；未咨询时为 None）与逐报告
`evidence_adjacency_check`，计数单列
`evidence_adjacency_check_counts`，五态分列、与房间核对
分开计：

- `verified`：引用的每一对都在输出程序 `adjacent_to`
  里声明过（任一方向）；只证声明存在，不证求解后布局
  真把两房间摆相邻；
- `undeclared_adjacency_cited`：两房间都真、但该对从未
  声明（自邻接同此态，程序契约禁止声明），对逐个列出，
  记功的声称另成具名 degradation；
- `unknown_room_cited`：对里有程序没有的房间，id 列出；
- `no_adjacency_citation`：证据没作邻接陈述——不是失败
  （证据可倚靠面积/采光），只计数不降级；自由文本声称
  相邻而不用语法同此态，具名不可解析；
- `program_unavailable`：作了邻接陈述但调用方拿不出
  声明表，不冒充已核。

核对不改写自报分类、不记深化之功；eval 维度同口径消费
并重算比对（逐例+汇总未声明对清单），篡改具名 mismatch，
假 provider 探针报真邻接 adjacent(room:living,room:kitchen)
与假邻接 adjacent(room:living,room:bed_main) 各一验证点名。

## 证据采光陈述核对（增量 107，候选 t）

增量 105/106 只证引用房间存在、邻接对已声明，证据仍可
声称某房间需要（或不需要）采光而程序声明恰恰相反。采光
陈述定为显式语法 `daylight(room:<id>)=true/false`。回执
新增 `program_daylight`（LLM 本轮实际输出程序的
`needs_daylight` 声明表；未咨询时为 None）与逐报告
`evidence_daylight_check`，计数单列
`evidence_daylight_check_counts`，五态分列、与房间/邻接
核对分开计：

- `verified`：每条陈述都与输出程序该房间
  `needs_daylight` 声明一致；只证声明相符，不证求解后
  布局真给该房间采光；
- `mismatched_daylight_cited`：陈述与声明相反（同一房间
  两向都报同此态，必有一条与声明相反），不符陈述连同
  声明值逐个列出，记功的声称另成具名 degradation；
- `unknown_room_cited`：陈述里有程序没有的房间，id 列出；
- `no_daylight_citation`：证据没作采光陈述——不是失败
  （证据可倚靠面积/邻接），只计数不降级；自由文本声称
  采光而不用语法同此态，具名不可解析；
- `program_unavailable`：作了采光陈述但调用方拿不出
  声明表，不冒充已核。畸形声明表（非 bool 值、含程序外
  房间）具名拒绝。

核对不改写自报分类、不记深化之功；eval 维度同口径消费
并重算比对（逐例+汇总不符陈述清单），篡改具名 mismatch，
假 provider 探针报真采光 daylight(room:living)=true 与
假采光 daylight(room:bath)=true（bath 声明 false）各一
验证点名。

## 证据面积陈述核对（增量 108，候选 u）

增量 105–107 只证引用房间存在、邻接对已声明、采光声明
相符，证据仍可倚靠一个程序从未为该房间声明的面积。面积
陈述定为显式语法 `area(room:<id>)=<m2>`（`m2` 后缀可
选）。回执新增 `program_areas`（LLM 本轮实际输出程序的
`target_area_m2` 声明表；未咨询时为 None）与逐报告
`evidence_area_check`，计数单列
`evidence_area_check_counts`，五态分列、与房间/邻接/采光
核对分开计。容差口径事前写死：`|陈述−声明| ≤
max(0.05㎡, 声明值×0.5%)`——0.05㎡ 覆盖一位小数复述
舍入，0.5% 使大房间不因比例上微不足道的复述舍入失败；
不按规划者输出拟合。

- `verified`：每条陈述都在容差内与输出程序该房间
  `target_area_m2` 声明相符；只证声明相符，不证求解后
  布局真给该房间该面积；
- `mismatched_area_cited`：陈述超出容差（同一房间报两个
  相距超容差的面积同此态，必有一条不符），不符陈述连同
  声明值与所用容差逐个列出，记功的声称另成具名
  degradation；
- `unknown_room_cited`：陈述里有程序没有的房间，id 列出；
- `no_area_citation`：证据没作面积陈述——不是失败
  （证据可倚靠邻接/采光），只计数不降级；自由文本声称
  面积而不用语法同此态，具名不可解析；
- `program_unavailable`：作了面积陈述但调用方拿不出
  声明表，不冒充已核。畸形声明表（bool/非正/非有限值、
  含程序外房间）具名拒绝。

核对不改写自报分类、不记深化之功；eval 维度同口径消费
并重算比对（逐例+汇总不符陈述清单），篡改具名 mismatch，
假 provider 探针报真面积 area(room:living)=28 与假面积
area(room:bath)=12（bath 声明 6）各一验证点名。

## 证据楼层陈述核对（增量 109，候选 v）

增量 105–108 只证引用房间存在、邻接对已声明、采光/面积
声明相符，证据仍可倚靠一个程序从未为该房间声明的楼层
（典型多层声称：卧室在楼上、厅在地面）。楼层陈述定为
显式语法 `floor(room:<id>)=<int>`。回执新增
`program_floors`（LLM 本轮实际输出程序的 `floor` 声明表；
未咨询时为 None）与逐报告 `evidence_floor_check`，计数
单列 `evidence_floor_check_counts`，五态分列、与房间/
邻接/采光/面积核对分开计。楼层是离散声明（int≥0，
0=地面层），无容差、精确相符或不符。

- `verified`：每条陈述都与输出程序该房间 `floor` 声明
  精确相符；只证声明相符，不证求解后布局真把该房间放
  在该层；
- `mismatched_floor_cited`：陈述与声明不符（同一房间报
  两个楼层同此态，必有一条不符；负楼层永不相符），不符
  陈述连同声明值逐个列出，记功的声称另成具名
  degradation；
- `unknown_room_cited`：陈述里有程序没有的房间，id 列出；
- `no_floor_citation`：证据没作楼层陈述——不是失败
  （证据可倚靠邻接/采光/面积，单层程序证据可永不倚靠
  楼层），只计数不降级；自由文本声称在楼上而不用语法
  同此态，具名不可解析；
- `program_unavailable`：作了楼层陈述但调用方拿不出
  声明表，不冒充已核。畸形声明表（bool/非 int/负值、
  含程序外房间）具名拒绝。

核对不改写自报分类、不记深化之功；eval 维度同口径消费
并重算比对（逐例+汇总不符陈述清单），篡改具名 mismatch，
假 provider 探针报真楼层 floor(room:living)=0 与假楼层
floor(room:bath)=1（house 全 floor=0）各一验证点名。

## 证据入口边陈述核对（增量 110，候选 w）

增量 105–109 只证引用房间存在、邻接对已声明、采光/面积/
楼层声明相符，证据仍可倚靠一个程序从未声明的入口边
（典型临街声称：入口院在南侧街道）。入口边陈述定为
显式语法 `entrance_edge=<south|north|east|west>`。回执
新增 `program_entrance_edge`（LLM 本轮实际输出程序的
`site.entrance_edge` 声明；未咨询时为 None）与逐报告
`evidence_entrance_edge_check`，计数单列
`evidence_entrance_edge_check_counts`，四态分列、与房间/
邻接/采光/面积/楼层核对分开计。入口边是离散声明，
无容差、精确相符或不符。

- `verified`：每条陈述都与输出程序 `site.entrance_edge`
  声明精确相符；只证声明相符，不证求解后入口真在该边；
- `mismatched_entrance_edge_cited`：陈述与声明不符（同一
  报告报两个不同入口边同此态，必有一条不符），不符陈述
  连同声明值逐个列出，记功的声称另成具名 degradation；
- `no_entrance_edge_citation`：证据没作入口边陈述——不是
  失败（证据可倚靠邻接/采光/面积/楼层），只计数不降级；
  自由文本声称入口在南侧而不用语法、大写值、带前缀的
  `site_entrance_edge=` 同此态，具名不可解析、不冒充；
- `program_unavailable`：作了入口边陈述但调用方拿不出
  声明，不冒充已核。畸形声明值（非四值字符串、非字符串
  类型）具名拒绝。

核对不改写自报分类、不记深化之功；eval 维度同口径消费
并重算比对（逐例+汇总不符陈述清单），篡改具名 mismatch，
假 provider 探针报真入口边 entrance_edge=south 与假入口边
entrance_edge=north（house entrance_edge=south）各一
验证点名。

## 证据场地数值陈述核对（增量 111，候选 x）

增量 105–110 只证引用房间存在、邻接对已声明、采光/面积/
楼层/入口边声明相符，证据仍可倚靠程序从未声明的场地
尺寸或层数（典型窄地块声称：12 米面宽决定 parti）。
场地数值陈述定为显式语法 `site_width_m=<m>` /
`site_depth_m=<m>` / `site_floors=<int>`。回执新增
`program_site`（LLM 本轮实际输出程序的 `site.width_m` /
`site.depth_m` / `site.max_floors` 声明；未咨询时为
None）与逐报告 `evidence_site_check`，计数单列
`evidence_site_check_counts`，四态分列、与房间/邻接/
采光/面积/楼层/入口边核对分开计。宽深容差口径事前
写死 max(0.05m, 声明值 0.5%)（同面积核对形状，不按
规划者输出拟合）；`site_floors` 核的是声明上限
`max_floors`，离散无容差。

- `verified`：每条陈述都与输出程序场地声明相符（宽深在
  容差内、层数精确）；只证声明相符，不证求解后布局真
  放得进场地、也不证真用了那么多层（max_floors 是上限
  声明）；
- `mismatched_site_cited`：陈述超出容差或与层数上限不符
  （同一字段报两个相距超容差的值同此态，必有一条不
  符），不符陈述连同声明值与所用容差逐个列出，记功的
  声称另成具名 degradation；
- `no_site_citation`：证据没作场地数值陈述——不是失败
  （证据可倚靠房间/邻接/采光/面积/楼层/入口边），只
  计数不降级；自由文本声称 12×10 地块而不用语法、带
  前缀的 `lot_site_width_m=`、小数 `site_floors=1.5`
  同此态，具名不可解析、不冒充；
- `program_unavailable`：作了场地数值陈述但调用方拿不出
  声明，不冒充已核。畸形声明（缺/多键、bool/非正/非
  有限宽深、非 int 或 <1 的 max_floors）具名拒绝。

核对不改写自报分类、不记深化之功；eval 维度同口径消费
并重算比对（逐例+汇总不符陈述清单），篡改具名 mismatch，
假 provider 探针报真场地数值 site_width_m=12
site_floors=1 与假数值 site_width_m=15 site_floors=3
（house 场地 12.0×10.0、max_floors=1）各一验证点名。
证据六面（房间/邻接/采光/面积/楼层/入口边）加场地
数值至此齐。

## 证据七面覆盖汇总（增量 112，候选 y）

增量 105–111 每面单独核对、单独计数，但同一份报告的
七面状态此前无处并列。回执新增 `evidence_coverage`
（`evidence_coverage_summary`）：逐报告把房间/邻接/
采光/面积/楼层/入口边/场地数值七面状态原样并列，
并给各面状态计数汇总。汇总只并列：不合成总分、不
排名、不给 pass/fail——一面 verified 不说明另一面，
no_citation 面只计数不是失败声称；不改写自报分类、
不记深化之功（七面全不符的声称仍记 self_reported，
与此前逐面口径一致）。畸形行（缺面、状态不在该面
词表、gene_id 重复/缺失）具名拒绝，不绕着汇总。
eval 维度同口径消费逐例+汇总各面计数，harness 以
记录的逐报告七面状态重算汇总比对——只篡改汇总、
不动任何一面核对，也具名
`self_report_evidence_coverage_mismatch`；假 provider
探针已有七面真/假陈述各一，验汇总并列与计数。

## 增量 117：自报绑场景差分

队列第 3 项（Mlin 2026-12-27 规则：自报通道须绑可机检
场景差分，否则不记功）。增量 101 已确立场景发射是预设/
类型驱动，所以信号在当前场景「在场」本身不记功；
`self_report_scene_diff_receipt` 只记一种功：
`diff_bound_signal_increased`——基因有注册信号、供给了
同风格基线表达回执、且信号计数严格高于基线。其余
self_reported 声称逐条具名不记功：
`unbindable_no_scene_signal`（无注册信号可差分，68 条
no-signal 基因再诚实也绑不了）、`unbound_no_baseline`、
`unbound_baseline_style_mismatch`（跨风格计数不可比）、
`signal_present_no_diff`（基线已有，在场是预设的功）、
`signal_absent_in_current_scene`、`signal_decreased`；
invalid 报告记 `not_self_reported_no_diff_credit`，永不
差分进功。自报分类不改写、不合成总分。architect 接线：
基线取本 session 上一版快照的
`partial_gene_expression`（当前设计尚未入快照），无上一版
具名 `no_previous_snapshot_in_session`；回执进
`decision.gene_self_report_scene_diff` 与 design_log，
有报告时 assumptions 具名记功数与基线。

边界：即便 diff-bound 增加也不证明是规划者造成的——
brief、场地、类型、种子在两版之间也可能变了，
`baseline_basis` 把基线是什么写在回执里，判断不被
暗示替代；no-signal 基因的深化仍不可测，LLM 真跑
待 BYOK key。

## 增量 118：eval 维度消费场景差分回执

`gene_expression` 维度在发射与自报计数旁分列消费增量
117 回执，两轮分开、永不合并：第一轮 eval 是全新
session、无上一版快照，声称只能读
`unbound_no_baseline` / `unbindable_no_scene_signal`、
记功恒 0，基线缺席具名
`no_previous_snapshot_in_session`；第二轮同 prompt
同 session，以第一轮表达回执为真实基线差分，只有
`diff_bound_signal_increased` 记功。harness 以记录的
自报回执 + 自己从编译场景重算的表达回执独立重算两轮
差分（不信回执自带计数），逐报告比对状态/记功/当前
计数/基线计数/delta；回执缺失、基线不可重算、计数或
逐行篡改都具名 mismatch（`scene_diff_*` /
`scene_diff_second_round_*`），汇总按状态分列两轮计数
与 `cases_with_scene_diff_mismatch`。假 provider 探针
的 roof_hierarchy 无注册信号，两轮都
`unbindable_no_scene_signal`、gap 报告
`not_self_reported_no_diff_credit`，记功 0。

边界：eval 第二轮与第一轮同 prompt，信号计数通常不变，
`signal_present_no_diff` / `signal_absent_in_current_scene`
是预期读数、不是规划者失败；diff-bound 增加仍不证明
规划者造成。LLM 真跑待 BYOK key，届时两轮差分才有
真实声称可绑。

## 证据楼梯核心陈述核对（增量 226）

增量 225 给 LLM 契约加了 `stair_core` 通道，但证据
仍只有七面，模型引述核心锚边/宽深无人核对；省略
`stair_core` 时求解器默认东侧条带并具名
`stair_core_defaulted`，引述东侧会冒充未做出的声明。
现补第八面：引述核心事实须写
`stair_core_anchor=<east|west>` /
`stair_core_width_m=<m>` / `stair_core_depth_m=<m>`，
与输出程序声明核对（锚边精确、宽深事前容差
max(0.05 米, 0.5%)）。声明三态：已声明、省略
`"absent"`（任何引述具名
`mismatched_stair_core_cited`、默认条带不验证引述）、
无法具名 None（`program_unavailable`）。回执逐报告
`evidence_stair_core_check`、计数分列、覆盖汇总扩为
八面仍不合成；单体与 bespoke 两调用方透传实际声明，
eval 复算与维度同步。不符具名降级、无引述只计数
不降级、自报分类不改写。边界：verified 只证声明
相符，不证求解后楼梯可用、不记深化之功。

## 诚实边界

- 自报是**规划者的声称 + 引用的程序证据文本**，不是测量：
  增量 105–111 只核显式 `room:<id>` 引用是否存在于
  输出程序、显式 `adjacent(...)` 陈述是否真在
  `adjacent_to` 声明过、显式 `daylight(...)=true/false`
  陈述是否与 `needs_daylight` 声明相符、显式
  `area(...)=<m2>` 陈述是否在事前容差内与
  `target_area_m2` 声明相符、显式 `floor(...)=<int>`
  陈述是否与 `floor` 声明精确相符、显式
  `entrance_edge=<edge>` 陈述是否与 `site.entrance_edge`
  声明精确相符、显式 `site_width_m` / `site_depth_m` /
  `site_floors` 陈述是否与场地宽深声明在事前容差内、
  与 `max_floors` 上限声明精确相符、增量 226 起显式
  `stair_core_anchor` / `stair_core_width_m` /
  `stair_core_depth_m` 陈述是否与 `stair_core` 声明
  相符（省略核心时任何引述不符，默认条带不算声明）；
  证据其余文本仍不
  独立核对与程序/场景是否属实，邻接 verified 不证求解
  后真相邻，采光 verified 不证求解后真有采光，面积
  verified 不证求解后真有该面积，楼层 verified 不证
  求解后真在该层，入口边 verified 不证求解后入口真在
  该边，场地 verified 不证求解后布局真放得进场地或
  真用了那么多层，楼梯核心 verified 不证求解后楼梯
  真可用。
- 基因能力不升级（仍 partial）、增量 100 的
  `unnamed_no_evidence` 处置不改写、增量 101 的场景发射
  回执不改写；八条证据线分列，不合成总分。
- 假 provider / 旧两元组 transport 不带报告时记为无声称，
  不发明。LLM 是否真按通道自报、证据是否属实，待 BYOK
  key 真跑。
