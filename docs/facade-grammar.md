# WP-7 Split-Grammar 立面分划引擎 v0

`parti/facade_grammar.py`：仅靠 StyleDNA 参数（不靠 `if style == X`）
决定立面分划，form 编译器（`compile_form_recipe_hybrid`）逐墙段消费，
typology/masterplan 体积编译器（增量 66）逐 `MassingVolume` 消费。

## 两次 split

- **垂直**：`tripartite_ratio`（base/shaft/crown）按最大余数法分摊到
  整楼层；正比例分区至少占一层（从最大分区借），声明的顶冠不会
  被四舍五入吞掉。非平凡比例在 <3 层时无法成三段，逐节点/体积具名
  降级、全层用 shaft 比例，不假装一层小屋有顶冠。分区改变洞口
  比例：base 洞高 ×1.15 且窗台 ≤0.45m（拱廊感），crown ×0.80，
  shaft ×1.0。
- **水平**：`rhythm_pattern` 字母为开间宽度级（A 最宽，权重
  1.30/0.85/0.65/0.55，与 `geometry.layout_wall_windows` 的
  A 1.5m/B 0.9m 级宽同源），整图案重复（不截断，保住收尾 A）
  取平均开间最接近模块（max(最大窗宽+0.8, 3.0)m）的重复数；
  洞口宽随开间级成比例。无图案保持原均匀开间与原洞口公式不变。
- **转角收口**：`solid_pier`/`chamfered_pilaster` 转角洞口 ×0.60
  （实墙收口）；`wrapped_glass` 转角洞口延伸至距角 0.15m；
  `plain` 不动。跨度 <2.2m 墙段保持实墙（原阈值）。

## String course（增量 65）

分区边界即腰线位置：`string_course_boundaries` 给出每个
base→shaft / shaft→crown 交界所在的楼层标高（classical 6 层：
1 层与 5 层标高两道），`string_course_profile_cm` 按
`molding_complexity` 定断面（突出 6–18cm、高 12–24cm，classical
0.7 → 14.4×20.4cm，与旧固定 12×18cm 同量级；点序
与既有 string-course profile 一致）。form 编译器发射 Channel B
sweep：未 carve 为闭合周圈（随节点旋转），carve 后逐立面段——
外立面整段、内院面裁剪到实际临空的 void 范围（不沿分解缝在
实体内部跑带），内院段走向反转使断面向院内突出（沿用外立面
约定，UE 侧未真机验证）。平凡比例 (0,1,0) 无分区即无腰线；
<3 层无交界、回执继续具名未发射。借鉴古典腰线对齐构图分界的
做法（风格基因 classical「腰线对齐楼层与窗台，不任意划线」），
改造为参数缩放断面；拒绝「固定第 1 层一道、比例不用」的做法
（增量 66 已从 masterplan/体积路径移除，与 form 路径同规则）。

## 真拱/尖券洞口（增量 67）

`StyleDNA.opening_shape`（rectangular/round_arch/pointed_arch，
嵌套 schema 的 `opening_shape.type` 不再被静默忽略，未知值具名
拒绝）+ `arch_rise_ratio`（rise=ratio×洞宽/2，既有语义不改；
尖券须 ratio>1 即 rise 超半圆，校验具名拒绝假尖券；矩形+ratio>0
矛盾具名拒绝）。`arch_opening_profile` 给出洞口轮廓与阶梯
spandrel 分解：8 列填充盒底面取该列曲线最高点，填充永不侵入
洞口（刻面而非平滑拱面，如实边界）；rise 上限洞高 80% 保直
门框，触顶具名。圆拱为椭圆弧（与 geometry.arch_points 同源），
尖券为双心拱（两弧圆心向对侧门框偏移、冠部成尖，借鉴哥特
构造几何；拒绝旧「矩形洞+拱饰线+两块 cheek」假拱与贴图拱）。
form 与体积/masterplan 两路径墙体分解同消费，体积路径饰线
sweep 沿同一轮廓；kit_tag 分 window_arched/window_pointed_arch。
classical/mediterranean 预设声明 round_arch，基因
arched_openings 两站 gap→partial。边界：入口门仍矩形具名、
form 路径饰线 sweep 未发具名、solver 平面路径洞口仍矩形、
帕拉第奥窗/拱廊未建、未进 UE 真机。

## 内凹 loggia（增量 68）

`StyleDNA.loggia_depth_m`（0=无，[0,3]m；mediterranean 预设
1.8m）驱动南向开间的内凹凉廊：外墙开间洞口即 loggia 口
（落地至头梁下 0.35m，拱形风格口部同走阶梯 spandrel），
进深内发楼板/顶棚/两侧颊墙，后墙承载原开间窗（窗台/洞高/
拱形不变，窗实例移到后墙），上层口部加栏杆实例、底层为
门槛无栏杆；入口开间仍是门。form 与体积/masterplan 两路径
同消费（`loggia_recess_plan`）；体积路径声明 loggia 时不再
叠加外挑阳台与底层外廊。深度纪律：<0.9m 站不下人具名拒绝
不发（基因禁忌「浅到站不下人的假凉廊」），进深须留后墙后
1.8m 室内、超限封顶具名，层高使口部净高 <1.9m 具名不发。
借鉴地中海基因 loggia_threshold（有顶半户外门槛、深度够摆
桌椅、节奏对位开间）采纳，改造为参数进深+开间复用；拒绝
把外挑阳台改名 loggia、拒绝浅凹槽装饰冒充。边界：仅南向
（面院/其他朝向具名）、家具植物与平面同层连通语义未建、
solver 平面路径无 loggia 空间具名、未进 UE 真机。基因
loggia_threshold gap→partial。

## 斜撑（增量 74）

`cantilever_strategy="diagonal_struts"`（high_tech 预设）驱动
南北立面交替斜撑：`diagonal_strut_plan` 按与外露柱相同的
3.6m 结构开间分跨、逐开间换向使节点落楼层线，form 与
体积/masterplan 两路径同消费，发射 Channel B
`diagonal_strut` sweep（0.18m 方断面、中心线离墙面 0.15m）。
角度纪律：开间×层高斜角须在 25–65°，跨度 <2.4m 或角度
出界具名拒绝、不钳制成装饰斜线。南面底层入口开间斜撑
跳过具名（门保持净空，门居节点时相邻两根都跳）；体积
路径声明斜撑时南阳台/外廊抑制并具名（会与杆件相交，
同 loggia 先例）；form 路径 carve 实体不发斜撑具名
（杆件会悬跨院落）。借鉴蓬皮杜牛腿框架/汇丰悬吊桁架的
受力立面逻辑与 diagrid 基因的低层斜撑框架转译采纳，
改造为参数开间+角度纪律；拒绝幕墙贴斜线图案冒充桁架、
菱形贴图冒充 diagrid。边界：仅南北立面，东/西立面、
桁架、拉杆、牛腿节点未建，断面只是量级非结构计算、
不作悬挑承重声称，`transfer_beam` 仍具名未发射，
未进 UE 真机。基因 exposed_trusses_tie_rods gap→partial
（diagrid_perimeter_shell 仍 gap：斜撑≠周圈斜交外壳）。

`plan_facade(...)` 返回 `FacadePlan`（分区、开间、string course
边界、降级，
`opening_span_ratio` 是洞宽/跨度，明确不是 WWR——各分区洞高不同，
叫 WWR 就是撒谎），`to_dict()` 可 JSON 化供后续端点使用。

## 借鉴与取舍

借鉴 Esri CityEngine CGA 的 split 规则思想（采纳分划语义），改造为
受楼层结构约束、短缺具名降级（CGA 的 scope 静默收缩拒绝）；拒绝
CGA 贴图式立面操作与任何立面合并总分。开间级宽与既有
`geometry.py` 韵律排窗对齐，避免两套韵律语义漂移。

## 诚实边界

- 本模块只定分划与洞口比例，不发几何；form 编译器逐分解墙段消费，
  被 carve 实体的韵律在每个分解段重新起算（非整立面连续韵律）。
- masterplan/体积路径（增量 66）与 form 同消费：韵律开间、分区
  洞口比例、边界腰线，不再报均匀/固定腰线具名；但分区按单个
  体积楼层分摊——裙房+塔楼叠置时各带自己的 base/shaft/crown，
  非整栋统一构图，叠置体积逐个具名；<3 层体积具名无法成三段。
  入口门只从地面层（base_floor=0）体积发射。
- `composition='tripartite'` 但比例平凡 (0,1,0) 时无分区边界、
  无腰线，具名不静默（旧固定腰线已全路径移除）。
- 檐廊（增量 77）/斗拱（76）/格栅/斜撑已落地（75/74）；loggia 仅南向内凹
  （WP-7 余项）；拱洞为阶梯 spandrel 刻面、门洞矩形；未进 UE 真机。

## 格栅 v0（增量 75）

`lattice_screen_plan(opening_w, opening_h, spacing, depth, kind)`
（kind=vertical/horizontal/grid）按声明间距排真实杆件，整根
杆件适配洞口、实际间距与孔隙率（porosity）具名报告；
`vertical_timber_louvers`/`horizontal_fins`/`perforated_screen`
三类遮阳在 form 与体积/masterplan 两路径同消费发射
`lattice_screen` sweep（0.04m 杆宽量级、中心线离墙面
0.15m），取代旧体积路径「每窗一个 token louver、spacing
未用」与 form 路径「shading louvers 未发射」具名。间距纪律：
<0.06m（杆件吃掉洞口）或 >0.45m（稀疏翅片非格栅）或声明
格栅却无间距/深度，具名拒绝不钳制、不发明密度；门洞与
loggia 湾不设格栅并具名，拱洞上格栅保持矩形具名。借鉴
mashrabiya/jali 与町家格子的间距即隐私/遮阳决策采纳，
改造为平面杆件+孔隙率量级报告；拒绝格栅贴图、token
louver 冒充声明间距。边界：平面杆件非车木/型材断面，
格栅后可开启扇、下密上疏密度梯度、凸窗体量、单向可见性
与通风/采光模拟未建，孔隙率只是量级，未进 UE 真机。
neo_chinese 的 `lattice screens` 自 unsupported_traits 移除；
基因 mashrabiya_screen/koshi_lattice/facade_bay_detail 边界
同步更新（仍 partial，残留具名）。

## 斗拱 v0（增量 76）

`cantilever_strategy="stepped_brackets"`（neo_chinese 预设）驱动
檐下抽象分层托架：`eave_bracket_plan` 按与外露柱相同的 3.6m
开间模数把托架落在南北柱头线（含转角位），每副斗（栌斗量级
竖块）+两跳——每跳一根出跳华栱方向杆件、尖端一根横栱方向
杆件，出跳逐跳加深（0.55→1.0 倍投影），form 与体积/masterplan
两路径同消费发射 `eave_bracket` sweep（0.14m 断面量级），取代
旧体积路径「每副一个 token instance、无杆件」与 form 路径
「eave brackets 未发射」具名。投影纪律：投影 = 檐深−0.25m、
上限 0.90m 封顶具名（余下出檐由屋面结构承担，不冒充托架
承托）；檐深 <0.45m 声明托架具名拒绝（无出檐可承、托架即
墙面贴花，基因禁忌），跨度 <2.4m 具名拒绝。深檐本身不再
推断斗拱——southeast_asian 1.8m 深檐无 stepped_brackets
声明即不发（深檐≠斗拱）。借鉴中式基因 dougong_bracket 的
层层出跳收回柱头、檐下最密阴影层次采纳，改造为抽象分层
杆件；拒绝斗拱贴花、token 冒充、宣称历史铺作制度。边界：
仅南北柱头线，东西/转角铺作、昂/耍头、彩画未建，断面量级
非木作尺寸、不作承重声称，carve 实体不发具名，未进 UE
真机。基因 dougong_bracket 仍 partial（边界更新）。WP-7
WP-7 余项剩檐廊，增量 77 落地（下节），WP-7 收口。

## 檐廊 v0（增量 77）

`StyleDNA.gallery_depth_m`（0=无）声明驱动：
`perimeter_gallery_plan(span, depth, floor_height)` 按与外露柱
相同的 3.6m 开间模数排柱位，form 与体积/masterplan 两路径同
消费发射地面南/东/西三面檐廊——甲板条、檐梁与真实柱
`perimeter_gallery` sweep（0.18m 断面量级），入口开间柱位
避让具名。预设声明：neo_chinese 1.8m、southeast_asian 1.8m、
kyoto_machiya 0.9m（缘侧半间量级）。深度纪律：<0.9m 站人
下限具名拒绝（浅于站人深度只是檐廊装饰，基因禁忌）、>2.4m
封顶具名（再深是房间）、跨度 <3.0m 或梁下净高 <2.1m 具名
拒绝；与 loggia/斜撑同声明冲突具名、檐廊让行。深檐本身
不再推断檐廊——classical 三段式深檐无声明即不发（深檐≠
柱廊，取代旧体积路径推断+token 柱与 form 路径未发射具名）。
借鉴 engawa/serambi/回廊的阈限逻辑（站人深度、柱列、檐下
灰空间）采纳，改造为声明深度+模数柱位；拒绝深檐推断、
token 柱冒充、浅条带冒充檐廊。边界：北向环绕、上层廊、
环院连接各房的回廊布局、家具/活动语义未建，断面量级非
木作尺寸、不作承重声称，carve 实体不发具名，未进 UE
真机。基因 corridor_gallery gap→partial、veranda_threshold
边界更新（仍 partial）。WP-7 收口，下一 WP-9 材质/
TectonicKit（WP-6 UE EdMode 待真机轮次）。
