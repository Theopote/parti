# 风格文化基因 · 京都町家（第二站）

2026-12-25 增量 46。继中式（第一站，增量 43）之后按现有预设序
做 kyoto_machiya。本文是 `parti/style_genes.py` 中
`KYOTO_MACHIYA_GENES` 的人类可读镜像，条目以代码为事实源，
测试钉住两者不漂移。12 条基因：expressed 1 / partial 8 / gap 3
（通り庭、坪庭、障子襖无引擎后端，依赖时必须报
capability_gap，不许用格栅或贴图冒充）。

## 来源与批判评估

- 京都市《京町家の保全及び継承に関する条例》（2017）给
  kyo-machiya 的官方定义（1950 建筑基准法前传统木构、通り庭/
  坪庭/格子立面）——采纳为定义边界，不把条例当设计规范照抄。
- History Omakase《Kyoto Machiya》
  https://www.historyomakase.com/en/culture/machiya/ 与
  Akiya Japan《Machiya Guide》
  https://www.akiyajapan.com/articles/machiya-kyoto-townhouse-guide
  及 Heritage Homes Japan《Machiya Architecture》
  https://heritagehomesjapan.co.jp/machiya-architecture-key-features-of-kyotos-traditional-townhouses-and-why-they-matter-today/
  提供平面序列、格子光学、材料分工——改造采纳：比例写成量级/
  区间供 AI 判断，不写死尺寸；来源为二手整理，数字（面宽
  4–6m、进深 20–30m）只作量级示意，未作实测声称。
- 拒绝：把町家简化为「格子+瓦顶」的立面贴皮（空间逻辑才是
  基因）；拒绝无来源的「精确比例」声称。

## gene_brief 接入 AI 建筑师（本增量）

基因不再只是文档：`ArchitectSession.design` 在走 LLM 规划时，
按已解析风格取基因简报（`gene_brief_for_style`）注入
`translate_description(style_context=...)` 的系统提示词，并要求
模型依赖 partial/gap 基因时以 capability_gaps 点名基因 id。
decision.assumptions 记录本轮咨询了哪套基因（或该风格尚无基因
集——不借别家基因冒充）。规则规划路径不咨询基因，也不声称
咨询过。这是方向校正（AI 建筑师大脑为核心、规则层守底线）的
落地：基因是供 AI 推理的知识，不是写死进求解器的模板。

## 基因条目


### unagi_nedoko · 鳗鱼寝床·窄面宽深进深（spatial，partial）

原理：京町家的平面由地块经济决定：临街面宽只有两三间（约 4–6m），进深却达 20–30m，房间沿纵深串联。窄不是缺陷而是组织逻辑——公共到私密沿进深渐变，越往里越安静。

- 做法：面宽:进深约 1:4 至 1:6 量级，房间单列纵深排布
- 做法：临街一间对外（店/玄关），居住与待客越往深处越私密
- 做法：侧墙贴邻居不开窗，采光靠临街面与内庭解决
- 禁忌：把町家做成宽面宽浅进深的普通住宅再贴格子立面
- 禁忌：深进深中段无采光手段却排主要房间
- 变体：大店（呉服商等）面宽可达五间以上，进深逻辑不变
- 变体：现代转译：窄地块住宅/店铺保留纵深渐变，面宽可放宽

调用：场地窄深或用户点名町家时先定纵深序列与公私梯度，再排房间；场地宽浅时明说借的是梯度逻辑而非平面形。

引擎边界（partial）：求解器无窄面宽深进深约束与公私梯度建模；bar/l_wing 形制只能近似纵深串联。

来源：京都市《京町家の保全及び継承に関する条例》2017 （kyo-machiya 定义：1950 建筑基准法前传统木构、通り庭/坪庭/格子立面）；History Omakase《Kyoto Machiya》https://www.historyomakase.com/en/culture/machiya/

映射字段：symmetry, symmetry_bias


### tori_niwa · 通り庭·土间贯通廊（spatial，gap）

原理：一条土间（夯土地面）贯通廊从临街入口直通后院，是町家的脊柱：货运、炊事、通行共用，房间分列其侧。它把街道的公共性引进屋内深处，又以地面高差与材料把生活区抬离。

- 做法：贯通廊贴一侧墙走直通后院，不在中段被房间截断
- 做法：生活房间地面抬高一阶（木地板/榻榻米），土间保持地面标高
- 做法：入口格子门可开敞，土间是半室外的过渡带
- 禁忌：把贯通廊做成普通室内走廊（同标高同材料）冒充通り庭
- 禁忌：廊在中段断头、后部房间只能穿房到达
- 变体：商家型土间兼作业场，民家型窄为通道
- 变体：现代转译：入口土间玄关+纵深动线，材料与高差保留

调用：排平面时先放贯通动线再挂房间；程序里以 corridor 表达时须报高差/材料未建模。

引擎边界（gap）：Parti 无土间标高/材料与贯通廊布局层。

来源：京都市《京町家の保全及び継承に関する条例》2017 （kyo-machiya 定义：1950 建筑基准法前传统木构、通り庭/坪庭/格子立面）；Akiya Japan《Machiya Guide: Kyoto Townhouses》https://www.akiyajapan.com/articles/machiya-kyoto-townhouse-guide

映射字段：（无）


### tsuboniwa · 坪庭·内庭采光井（spatial，gap）

原理：深进深中段的答案是坪庭：小到一两平方米的内庭把光、风与一株植物引进无外窗的房间。坪庭不是装饰庭院而是采光通风器官，房间朝它开敞借景。

- 做法：坪庭落在进深中段、紧贴主要房间与贯通廊
- 做法：朝坪庭一侧大开敞（障子/玻璃），其余侧封闭
- 做法：庭内只放石、苔、单株植物，留白即构图
- 禁忌：把坪庭放大成中庭广场、房间反而背对它
- 禁忌：无坪庭又无侧窗，中段房间靠人工照明冒充成立
- 变体：奥庭（后院）与坪庭并置：中段借光、末端收景
- 变体：现代转译：光井/天井带绿植，尺度可放大须明示

调用：深进深方案定平面时与房间同步定位坪庭；引擎放不下时报 gap 并给减进深/加天窗的替代判断。

引擎边界（gap）：typology 有 courtyard 围合形制，但无小尺度坪庭采光井及其借光关系建模。

来源：京都市《京町家の保全及び継承に関する条例》2017 （kyo-machiya 定义：1950 建筑基准法前传统木构、通り庭/坪庭/格子立面）；Heritage Homes Japan《Machiya Architecture: Key Features》https://heritagehomesjapan.co.jp/machiya-architecture-key-features-of-kyotos-traditional-townhouses-and-why-they-matter-today/

映射字段：（无）


### mise_no_ma · 店の間·前店后住（facade，partial）

原理：临街第一间是店の間：营业、工作与街道直接相接，居住退到其后。町家是职住一体的城市住宅，立面的开敞程度按进深递减——越临街越开放。

- 做法：临街间可开敞营业（格子门全开），其后房间逐级封闭
- 做法：店与住之间以障子/暖帘式软分隔，不砌死墙
- 做法：招牌/暖帘只占临街面，不蔓延到居住段立面
- 禁忌：临街做封闭私宅立面、店面退到进深中段
- 禁忌：前店后住被做成两个互不相通的单元仍宣称町家
- 变体：纯居住町家临街间为玄关+客间，开敞度降低
- 变体：现代转译：底商/工作室+后住，软分隔保留

调用：用途含商业/工作室时先定临街间的开敞梯度；纯居住时说明降级为玄关逻辑。

引擎边界（partial）：程序层无前店后住的开敞梯度与软分隔建模。

来源：History Omakase《Kyoto Machiya》https://www.historyomakase.com/en/culture/machiya/；Akiya Japan《Machiya Guide: Kyoto Townhouses》https://www.akiyajapan.com/articles/machiya-kyoto-townhouse-guide

映射字段：shading_apply_to_uses


### koshi_lattice · 格子·单向隐私立面（facade，partial）

原理：临街格子是町家的识别面，也是光学装置：细密竖棂从亮街看只见暗影、从暗室内看清街道，通风、采光、隐私三者合一。格子样式旧时还标识行业。

- 做法：竖棂细密均匀（预设格栅间距 0.12m 为现代量级），整面连续不做图案拼贴
- 做法：格子后退一步留阴影带，入口段可开启
- 做法：二层不开大窗，与一层格子形成明暗对比
- 禁忌：格子当装饰贴在玻璃幕墙外、室内外一样透亮
- 禁忌：棂距粗到失去单向隐私仍宣称格子成立
- 变体：糸屋格子/酒屋格子等行业样式，密度各异
- 变体：现代转译：竖向木格栅+内侧玻璃，隐私逻辑保留

调用：做临街立面时先定格子的隐私/通风职责再定密度；密度是 AI 按街道亮度与用途的判断。

引擎边界（partial）：增量75 vertical_timber_louvers 已发竖棂杆件（间距/孔隙率具名），但单向可见性与可开启格子段未建模。

来源：History Omakase《Kyoto Machiya》https://www.historyomakase.com/en/culture/machiya/；Heritage Homes Japan《Machiya Architecture: Key Features》https://heritagehomesjapan.co.jp/machiya-architecture-key-features-of-kyotos-traditional-townhouses-and-why-they-matter-today/

映射字段：shading_type, shading_spacing_m, shading_depth_m


### mushiko_mado · 虫籠窓·低矮二层（facade，partial）

原理：町家二层旧时受限于身份与防火，做成低矮的つし二階，只开虫籠窓式的细缝小窗：立面重心压在一层格子与屋檐，二层退后、克制。

- 做法：二层层高明显低于一层，窗为横向细缝而非方窗
- 做法：二层墙面灰泥素面，细部让给一层
- 做法：三段比屋顶段与一层占主导（预设 0.10/0.70/0.20）
- 禁忌：二层开满大窗与一层等高，立面变成普通两层住宅
- 禁忌：虫籠窓放大成装饰窗洞贴在高层立面
- 变体：明治后总二階町家二层升高、开窗变大，是时代变体
- 变体：现代转译：上层退台或压低窗带，保留重心下沉

调用：定立面比例时先压二层再排窗；用户要高二层时说明这是总二階变体而非默认。

引擎边界（partial）：无分层层高与虫籠窓窗型建模，字段只是比例近似。

来源：History Omakase《Kyoto Machiya》https://www.historyomakase.com/en/culture/machiya/；Akiya Japan《Machiya Guide: Kyoto Townhouses》https://www.akiyajapan.com/articles/machiya-kyoto-townhouse-guide

映射字段：window_sill_m, window_height_m, tripartite_ratio


### toribisashi_eave · 通り庇与瓦屋面（roof，partial）

原理：临街一圈通り庇（浅披檐）护住格子与行人，主屋面为缓坡瓦顶、深出檐：夏遮高阳、冬纳低阳，檐下阴影带是立面的一部分而非屋顶的附属。

- 做法：主屋面缓坡（预设 24°）+深出檐（预设 1.35m 量级）
- 做法：通り庇在临街面单独成带，低于主檐
- 做法：瓦色深灰（いぶし瓦），屋脊克制无脊饰堆砌
- 禁忌：无出檐平屋顶贴格子冒充町家
- 禁忌：通り庇与主檐合并成一层大挑檐、层次消失
- 变体：入母屋造（歇山式）见于大型町家，切妻（悬山）为常
- 变体：现代转译：单坡深檐+金属屋面，阴影带保留

调用：定屋面时同时报出檐的采光代价；通り庇有无由 AI 按临街关系判断。

引擎边界（partial）：massing 无出檐几何层，通り庇无参数。

来源：Akiya Japan《Machiya Guide: Kyoto Townhouses》https://www.akiyajapan.com/articles/machiya-kyoto-townhouse-guide；History Omakase《Kyoto Machiya》https://www.historyomakase.com/en/culture/machiya/

映射字段：roof, roof_pitch_deg, eave_depth_m, roof_curve_concavity


### timber_frame · 木构柱梁与真壁（structure，partial）

原理：町家是柱梁木构：柱网决定开间，墙是柱间的填充（真壁露出柱身、土壁退在柱间）。结构即立面节奏，不另加装饰柱。

- 做法：柱身外露、墙面退后一线（预设 reveal 0.25m 量级）
- 做法：开间以间（ken）计数，柱位与格子/障子分格对位
- 做法：木色深沉，柱梁同色系不涂装遮盖木纹逻辑
- 禁忌：假柱贴面、柱位与开窗分格互不对位
- 禁忌：大跨度无柱空间仍宣称木构町家
- 变体：大壁造（柱藏入墙内）见于防火要求高的地区
- 变体：现代转译：钢木混合保留柱网节奏，须明示材料替换

调用：排平面与立面时先定柱网再放分隔；跨度超木构量级时报结构判断而非硬套。

引擎边界（partial）：结构层 v0 有规则柱网，无榫卯/真壁构造层。

来源：京都市《京町家の保全及び継承に関する条例》2017 （kyo-machiya 定义：1950 建筑基准法前传统木构、通り庭/坪庭/格子立面）；Heritage Homes Japan《Machiya Architecture: Key Features》https://heritagehomesjapan.co.jp/machiya-architecture-key-features-of-kyotos-traditional-townhouses-and-why-they-matter-today/

映射字段：structure_exposure, column_shape, wall_reveal_depth_m, rhythm_pattern


### tatami_ken_module · 间与榻榻米模数（structure，partial）

原理：房间以榻榻米张数计大小、以间（约 1.82m）为模数：平面尺寸是模数的整数倍，障子、格子、柱距共享同一把尺。模数是设计工具不是尺寸枷锁。

- 做法：主要房间面积按叠数思考（六叠/八叠量级）再换算平方米
- 做法：柱距、门窗分格取模数约数，不出现零碎尺寸
- 做法：京间（1.91m）与江户间（1.76m）是地域变体，不混用
- 禁忌：房间尺寸任意小数、模数只出现在文案里
- 禁忌：把榻榻米当地板贴图铺满非和室空间
- 变体：洋间混入（椅子座）是明治后变体，模数仍统辖柱网
- 变体：现代转译：以 0.91m 半间为网格排平面

调用：定房间面积时先想叠数与模数再落平方米；与用户给定尺寸冲突时报出取舍。

引擎边界（partial）：程序层以平方米计面积，无叠数/间模数约束求解。

来源：History Omakase《Kyoto Machiya》https://www.historyomakase.com/en/culture/machiya/

映射字段：panel_joint_module_m, rhythm_pattern


### shoji_fusuma · 障子与襖·可变分隔（facade，gap）

原理：室内分隔是可滑动的障子（透光）与襖（不透光）：房间可合并可拆分，光线经障子漫射。町家的平面是可变状态集，不是固定墙体图。

- 做法：相邻和室之间用可开敞分隔，合并后成连续空间
- 做法：朝坪庭/临街侧用透光障子，私密侧用襖
- 做法：分隔轨道与柱网对位，开启后不占房间净空
- 禁忌：砌死墙分隔再贴障子纹样冒充可变
- 禁忌：障子用在需要隔音/防火的分隔上不报代价
- 变体：雪见障子（下部玻璃看庭）是借景变体
- 变体：现代转译：推拉隔断+透光板，状态可变保留

调用：排房间关系时判断哪些分隔应可变；引擎只能表达固定墙时报 gap，不假装可变。

引擎边界（gap）：无滑动分隔几何与可变状态建模；预设已把 shoji 列入 unsupported_traits 出声。

来源：Akiya Japan《Machiya Guide: Kyoto Townhouses》https://www.akiyajapan.com/articles/machiya-kyoto-townhouse-guide；Heritage Homes Japan《Machiya Architecture: Key Features》https://heritagehomesjapan.co.jp/machiya-architecture-key-features-of-kyotos-traditional-townhouses-and-why-they-matter-today/

映射字段：（无）


### machiya_materials · 土壁·杉·いぶし瓦材料分工（material，expressed）

原理：材料按部位分工且可呼吸：土壁（竹编+泥灰）调湿、杉木格子与柱、桧木地板、いぶし瓦深灰屋面。色彩是材料本色，不靠涂料模拟。

- 做法：墙面灰泥/土壁暖灰，木作深杉色，屋面深灰三级明度
- 做法：临街下部设駒寄せ（矮木栅）护墙，材料转换有构造理由
- 做法：新材替换旧材时说明性能差异（调湿/防火）
- 禁忌：高饱和涂料墙面冒充土壁
- 禁忌：未知材料静默换成默认材料
- 变体：西阵织屋等行业町家材料更讲究，逻辑不变
- 变体：现代转译：硅藻土/木丝板代土壁，须明示

调用：选材按部位分工与呼吸性能判断；地域材料可替换但要说明替换的是哪一层逻辑。

来源：Heritage Homes Japan《Machiya Architecture: Key Features》https://heritagehomesjapan.co.jp/machiya-architecture-key-features-of-kyotos-traditional-townhouses-and-why-they-matter-today/；Akiya Japan《Machiya Guide: Kyoto Townhouses》https://www.akiyajapan.com/articles/machiya-kyoto-townhouse-guide

映射字段：materials, material_roughness


### wabi_weathering · 侘寂·做旧与留白（ornament，partial）

原理：町家的装饰极少：美在材料老化、阴影层次与留白。苔、木色变深、灰泥斑驳是时间层，不是破败；新建筑做旧须克制，假古董比新更糟。

- 做法：装饰密度低（预设 0.15），细部集中在格子与檐下
- 做法：做旧只在贴地/檐下等真实风化位置（预设苔高 0.4m）
- 做法：暖光（预设 2400K）打檐下与格子后，夜景靠透光不靠霓虹
- 禁忌：满墙做旧贴图、均匀污渍冒充时间
- 禁忌：以装饰堆砌弥补空间逻辑缺失
- 变体：茶屋町家更素，商家町家临街稍华
- 变体：现代转译：新材本色+真实风化预留，不预做旧

调用：收尾阶段判断做旧程度；默认克制，用户要新净时明说放弃时间层。

引擎边界（partial）：做旧顶点色契约已有，UE 材质层未验收。

来源：Heritage Homes Japan《Machiya Architecture: Key Features》https://heritagehomesjapan.co.jp/machiya-architecture-key-features-of-kyotos-traditional-townhouses-and-why-they-matter-today/

映射字段：weathering_moss_height_m, weathering_edge_wear, ornament_density, lighting_wash_temp_k
