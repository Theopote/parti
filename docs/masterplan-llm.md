# LLM 总图规划（增量 135 第一步、136 供给上下文、137 每栋定制程序、139 composition 基因自报、227 composition 密度声明、252 逐栋 footprint 声明）

## 为什么

2026-12-28 BYOK 首跑归因（增量 134）：总图分支根本不咨询 LLM，
固定 4 栋 composition 与 brief 无关——AI 建筑师只在单体层思考，
与纲领 SD（总图/场地）第一的顺序相反。Navi 2026-12-29 定夺：
先修回退标签（134），再把 LLM 总图规划排队列头。本增量是第一步。

## 形状（与单体同构）

- LLM 推理层（`parti/masterplan_llm.py`）：读 brief + 场地尺寸 +
  风格基因子集，输出 composition 意图——layout 选择、建筑清单
  （放置顺序即语义：合院北主厅/西翼/东翼/南门房、街区自西向东、
  山地自下而上）、每栋 typology/style_id/program_template 与
  逐栋 rationale、整图 rationale、capability_gaps。
- 确定性校验执行层（`solve_masterplan`，未改）：槽位锚点、间距、
  覆盖率、溢出全部实测具名。LLM 不放几何。
- 严格解析（镜像 `parse_program_json`）：未知字段、未知
  layout/typology/style/template、重名、栋数越界（合院 2–4、
  单地块 1、街区/山地 1–8，即求解器不走具名跳过路径的界）全部
  收集报错，不猜不修不截断。表达不了的意图走 capability_gaps。
- 接线（`architect_agent` 总图分支）：`use_llm=True` 或 auto
  已配置且 prompt 非空时咨询；成功 `source="llm_planner"`、
  composition 全文进 `decision.masterplan_composition`、LLM 选的
  layout 覆盖规则解析值并具名；失败/空 prompt 具名回退固定
  composition（degradation + capability_gaps 双记）；
  `use_llm=False` 不调用、无 gap（调用方选规则规划）。
- eval honesty：`not_consulted_by_design` 改为读具名 degradation
  本身，不再按例形状假设；总图 llm 例失败与单体同口径计
  attempted_fell_back。
- 每栋定制程序（增量 137）：composition 落地后逐栋走单体
  `translate_description`，简报带整图立意、本栋角色、兄弟建筑
  清单与被替换的模板名，风格基因按本栋 style 取子集；逐栋
  失败具名回退该栋示例模板（degradation + capability_gaps
  双记），不拖垮整图。回执
  `decision.masterplan_building_programs` 逐栋记
  llm_bespoke/template_fallback_named 与本轮实际花费调用数。
  调用封顶先算清：一次总图设计 = 1 composition + 每栋 1 次
  （栋数界 ≤8），至多 9 次；eval 每例 5 轮，总图例最坏
  45 次、固定集全集最坏 115 次（单体例含增量 200 二次供给最坏 10 次），BYOK 计划按
  `masterplan_case_count` 单独声明计价（CLI 自动从所选例
  统计），封顶不足整单 blocked 不截断。
- composition 基因自报通道（增量 139）：composition 可带
  `gene_deepening_reports`（与单体增量 103 同形状），只报供给
  过的 partial 基因在总图层面的深化，证据须显式引用
  `layout=<layout>` 与 `building:[<name>]`（方括号因栋名带
  空格）。回执与单体同单
  （`decision.gene_deepening_self_report`，basis
  `masterplan_llm_gene_deepening_reports_checked_against_supplied_partial_genes`）：
  gap/未供给基因具名 invalid 不记功，证据引用核对单列
  `evidence_composition_check`（verified 只证引用栋/layout
  真在输出 composition，不证深化属实），七个 program 面读
  program_unavailable 并具名不适用；逐栋定制自报仍只计数
  不记功（不同 prompt、不同供给集）。

- composition 密度声明（增量 227）：`MasterplanSpec` 自求解器落地起
  就有 `min_building_spacing_m`（合院/街区/山地锚点放置间距 +
  两两检查）与 `max_coverage_ratio`（覆盖率检查上限），但
  composition 契约无此二字段，LLM 规划的建筑群恒静默跑默认
  4.0m/0.55，brief 说「密集街墙」或「宽松校园」都无处表达。现
  composition 可选声明二者，提示词明说密度是总图规划者的决定、
  省略记未声明且默认生效不冒充模型决定；解析严格校验
  （bool/字符串/非有限/越界具名收集不强转，范围与求解器 spec
  校验同口径），声明值经 `composition_to_spec` 进求解器，
  `decision.masterplan_composition` 与 assumptions 具名声明/默认。
  覆盖率仍只是检查上限不是放置执法：超限具名降级、建筑不被
  缩小迁就；`single_plot` 声明间距无楼对可管，具名记录不应用。

- composition 天际线层级声明（增量 228）：求解器自 WP-2 起就支持
  `skyline_gradient`/`principal_lead_m`（合院/山地按角色封顶楼层 +
  主殿檐口须领先的绝对高程检查），但 composition 契约无此二字段，
  rationale 谈层级从无执法、等高檐口也分不清是决定还是没想。现
  composition 可选声明二者：`skyline_gradient=true` 触发封顶与檐口
  领先检查（`principal_lead_m` 省略走默认 1.5m 并具名），
  `false` 是已决定的等高构图、与省略（记未声明、恒不封顶）分列；
  解析严格校验（`1`/`"true"` 不强转成真值去封顶模型没要求封的
  楼层，lead 非有限/为负具名收集）。只声明 lead 不声明梯度、
  `single_plot` 声明梯度均无物可管，具名记录不应用；`street_block`
  不封顶沿用求解器既有具名。声明经 `composition_to_spec` 进求解器，
  `decision.masterplan_composition` 与 assumptions 具名声明/未声明。

- bespoke 声明 footprint refit 具名（增量 229）：逐栋 bespoke
  程序自带模型声明的 `site.width_m/depth_m`，但 `_place_slot`
  把每栋程序 refit 到布局槽位时静默覆盖声明尺寸——模型说
  12×10m、求解器放 26×20.8m，回执只字不提。模板程序的 site
  尺寸是占位、同样被 refit，但无人声明过它，具名会把占位
  误报成决定。现 `composition_to_spec` 把 bespoke 栋名记入
  `MasterplanSpec.bespoke_program_buildings`（未知/重复/非字符串
  标记在求解入口具名拒绝），`_place_slot` 对标记栋在声明与
  槽位差超 0.01m（只吸收槽位舍入）时逐栋具名 degradation
  （声明尺寸、槽位尺寸、房间按槽位求解、声明 footprint 未按
  声明放置）；声明与槽位一致不报，模板栋不报。bespoke 简报
  同步事先告诉模型槽位由求解器按 layout/场地分配、refit 会
  具名、房间设计须能承受邻近 footprint。边界（增量 252 前）：
  只具名不改变放置；逐栋定 footprint 已由增量 252 打开
  （见下），直接构造 spec 而不标记的调用方仍不具名。

- composition 室内深化声明（增量 230）：`MasterplanSpec` 一直有
  `interior_fitout`（默认关、壳体快速体块，开启逐栋求解房间隔断），
  但 composition 契约无此字段——LLM 规划的建筑群恒壳体模式，brief
  说「可走入、要房间布局」无处表达，已决定的壳体与没想过室内也
  分不清。现 composition 可选声明 `interior_fitout`：`true` 逐栋
  求解程序房间，`false` 是已决定的壳体模式，省略记未声明
  （null）且壳体默认生效不冒充模型决定；提示词明说室内深度是
  规划者决定、谈室内不声明即无执法。解析严格校验（`1`/`"true"`
  具名拒绝不强转），声明经 `composition_to_spec` 进求解器，
  `decision.masterplan_composition` 与 assumptions 具名声明/未声明。
  边界：全栋统一开关、不能逐栋声明室内深度；声明不进
  eval/推敲链分列。

- 声明 vs 实际回执（增量 231）：LLM composition 求解后，
  `decision.masterplan_declared_vs_actual` 与 assumptions
  并列间距/覆盖率/天际线三通道的声明值（省略 null）、
  生效值与依据（declared/solver_default）、求解实测实际
  与判定（判定口径镜像求解器检查，短缺指向具名
  degradation 不另判）；single_plot/street_block 等声明
  管不到的通道保留未应用判定，未声明/声明等高记
  no_check_ran 且实际领先量仍可见，单栋间距实际记 null
  不冒充 0m。固定 composition 无声明者、回执为 null。
  边界：interior_fitout 不并列（逐栋房间求解无单一实际）；
  回执不进 eval/推敲链分列。

- composition 检查规则声明（增量 232）：审计
  `MasterplanSpec` 其余字段——`corridor_half_width_m`
  （视线廊道保护半宽）与 `setback_height_factor`
  （高度相关采光/私密退界系数）是规划者声明的检查规则、
  求解器已支持，但 composition 无字段：山地廊道恒跑默认
  3.0m、高度退界检查对 LLM 建筑群永远跑不了。现可选声明
  二者：廊道半宽只管 hillside 视线脊（合院礼仪轴终点在
  主殿、永不判侵入，其他 layout 声明具名不应用），省略
  默认 3.0m 生效记未声明；退界系数声明后逐对要求间距
  ≥ 系数×较高檐高（不低于最小间距）、短缺逐对具名，
  省略不跑检查（不发明规范系数），single_plot 声明具名
  不应用。两者只检查具名、不移动不缩小建筑；声明—实际
  回执同步并列廊道侵入数与退界具名短缺数（退界判定只说
  「无具名短缺」、不冒充全达标，因已败于普通间距的楼对
  不重复报）。`street_edge`/`north_offset_deg` 不开
  composition 字段：是场地事实非规划者决定、且 layout
  尚未执法非默认值，开成声明会让模型陈述求解器随后假设
  掉的事实；提示词明说冲突走 capability_gaps。

- composition 逐栋 footprint 声明（增量 252，承 229 边界）：
  每栋可选声明 `footprint_width_m`/`footprint_depth_m`（双字段
  同现或同省，半个 footprint 具名拒绝；bool/字符串/null/非有限/
  非正具名不强转）。layout 公式仍定每栋锚区（可坐落范围），
  声明尺寸在锚区内精确落槽、贴锚区所框公共空间边（街区贴
  临街线、合院贴广场边、山地贴视线脊、单栋贴北留前院）；
  声明大于锚区逐轴钳到锚区并具名 degradation，不侵占邻栋
  锚区、不静默缩小。省略记未声明、layout 公式槽生效不冒充
  模型决定。bespoke 简报带声明尺寸要求程序 site 恰按此声明
  设计（未声明栋沿用 229 槽位分配口径）；声明—实际回执逐栋
  并列声明/实际与判定（honored_as_declared / capped 具名 /
  not_declared）。执法档：锚区内真放置执法、超锚区钳制具名，
  不读成模型可任意定尺寸或位置。边界：锚区本身仍由 layout
  公式定、声明不改变栋数/顺序/锚区划分，subdivision 路径
  不接受声明；假 provider/单元已验、真跑未验此通道。
  增量 255（承 254 真跑两例各 3/4 栋被锚区钳制）：审计实证
  默认 48x42m 场地公式广场（44%x42%）只给北主楼约 6.2m 深
  锚区、两翼约 7.4m 宽，合理声明必然被钳；courtyard 声明
  超公式锚区时锚区再分配——广场让地（下限 8x6m、门房带
  下限具名）优先满足声明的主楼深/翼宽/翼深，主楼与门房
  锚区可按声明加宽，再分配本身具名进 degradations，场地
  仍放不下的逐栋钳制具名不变；无超限声明时公式锚区逐字
  不变。street_block/hillside 锚区仍公式定、超限钳制具名，
  是否同法再分配待真跑数据。提示词同步告知模型。
  增量 256 同法扩到 street_block/hillside：审计实证街区等宽
  细胞（默认 48m 场地 4 栋每格 8m）与山地等高行同样按公式
  钳制合理声明；声明宽从未声明细胞取临街面（下限 6m）、
  声明深向后花园扩展（下限 6m），山地声明行深从未声明行
  取步距（下限 5.5m 深）、声明宽向视线脊加宽但不进受保护
  廊道，再分配具名、仍放不下逐栋钳制具名，无超限公式
  锚区逐字不变。未真跑复验（259 三布局复跑已验：山地
  钳制率 0、合院 2/4、街区 layout 选合院未达成）。
  增量 260（承 259 合院信号）：审计账——主楼深 16+翼深
  10+自发门房深 6=32m，默认场地可用纵深只有 30m（42-4m
  边距-2x4m 间距），必有一带让地；现行优先级主楼>门房
  预留>翼/广场深取余，翼钳到 8m。改序（翼优先于门房）
  只会把钳制转到门房且翼仍差 0.5m（门房下限 4.5m 预留
  时广场深 9.5m），钳制率更差，故不改序；改提示词告知
  模型纵深预算公式与优先级（brief 定死主楼/翼深时门房
  按残余定尺寸，未声明门房仍预留 4.5m 带），回执在翼
  让地时具名预算算术。提示词告知是否改变模型定尺寸
  未真跑验证。

## 诚实边界
- ~~总图 prompt 未供给场地策略与迭代上下文~~ 增量 136 已供给：
  与单体同口径派生/裁剪/回执（`site_strategy_prompt` /
  `iteration_context_prompt`），处置回执转真核对实际供给条目；
  无 site_context / 无上一轮时缺席具名、不发明；回退固定
  composition 时双回执标 `consumed_by_fallback=False`。
- ~~composition 无基因自报通道~~ 增量 139 已建（见上）；
  自报是声称+引用核对，不记深化之功、基因仍 partial，
  场景差分记功仍须信号严格高于同风格基线。
- 回滚不重跑 LLM、composition 不随快照重导：回退固定
  composition（既有 rollback 具名口径覆盖）。
- 真实 LLM 总图已随扩展集真跑（2026-12-31 DeepSeek 同集
  定论、2026-12-30 Gemini 第二 provider 同集零回退，总图例
  与单体同口径计分）；只证管道与纪律，不构成设计质量结论。

## 下一步候选

1. ~~BYOK 真跑扩例含总图例~~ 已于 2026-12-31 定论关闭
   （见上；全集封顶口径见 runbook）。
2. WP-9 .uasset 契约余项 / UE 欠账可独立落地步。
