# 风格文化基因 · 哥特石构（第九站，WP-8 第二套新传统）

2026-12-26 增量 70。WP-8 扩充全球建筑传统的第二套：
`gothic_stone` 预设 + 12 条基因。本文是
`parti/genes/gothic_stone.py` 的人类可读镜像，条目以代码为
事实源，测试钉住两者不漂移。12 条基因：expressed 2 /
partial 7 / gap 3（expressed+partial 占 75%，达 WP-8 验收
线）；gap 三条（飞扶壁、肋拱顶、尖塔与小尖塔）与预设
unsupported_traits 三项对应，依赖时必须报 capability_gap，
不许用斜撑装饰、筒拱或屋脊饰件冒充。复用既有几何：尖券
洞口（增量 67）、开间韵律（增量 64）、陡坡双坡顶；窗棂/
玫瑰窗只声明密度量级、无石条分格几何，具名 partial。

范围说明：「哥特」横跨 12 世纪法兰西岛到 16 世纪英国垂直式
及 19 世纪复兴，本站服务石构开间体系（尖券/肋拱/飞扶壁/
柳叶窗光线），变体字段逐条点名分支。教堂功能（中殿/唱诗/
玫瑰窗的礼仪象征）是建筑类型决定，不作风格基因贴皮；同一
结构逻辑可迁移到大厅、图书馆、会议厅。

## 来源与批判评估

- Wikipedia《Gothic architecture》https://en.wikipedia.org/wiki/Gothic_architecture
  给开间体系、尖券/肋拱/飞扶壁三件套与地区变体——采纳为
  结构逻辑框架，地区差异逐条写进 variants，不合成单一
  「哥特模板」。
- Wikipedia《Flying buttress》https://en.wikipedia.org/wiki/Flying_buttress
  与《Rib vault》https://en.wikipedia.org/wiki/Rib_vault
  给推力路径与骨架/填充分离——采纳，并据此把两者定为 gap：
  无推力求解时画斜撑只是符号。
- Viollet-le-Duc《Dictionnaire raisonné》(1854–68)
  https://fr.wikisource.org/wiki/Dictionnaire_raisonn%C3%A9_de_l%E2%80%99architecture_fran%C3%A7aise_du_XIe_au_XVIe_si%C3%A8cle
  给构造理性主义解读——改造采纳：其「形式全由结构决定」
  是 19 世纪的投射、修复实践亦有自创成分，只取构造分析，
  不取决定论；光线与象征维度由 vertical_light_gradient
  并列，不被结构叙事吞掉。
- 批判保留：以上为二手整理（非一手测绘）；拒绝暗黑城堡
  氛围、尖券贴纸、仿石贴皮、满墙浮雕贴图、宗教符号贴纸。

## 基因条目


### bay_system_rhythm · 开间体系·结构单元即韵律（spatial，expressed）

原理：哥特建筑由重复的开间（bay）组成：每开间是一个结构单元（柱/扶壁—肋拱—窗），立面韵律就是结构分工的外显，不是贴上去的节奏图案。开间宽度决定拱跨、窗宽与扶壁间距，三者同源。

做法：先定开间模数再排窗与扶壁，窗心对开间中心；开间等距或有等级理由（入口/转角开间可变），不变距只为立面丰富；转角以实墙墩收口，韵律在转角处明确终止。

禁忌：立面贴等距尖券窗、内部结构与开间无关；开间忽宽忽窄只为构图、拱跨随之乱变。

变体：早期哥特四分肋拱开间（拉昂）；英国垂直式（开间更宽、窗占满开间）；现代转译：框架开间+填充窗，须明示结构替换。

调用：排平面与立面时先定开间模数，窗/墩/拱同模数派生；引擎韵律只排洞口时报 partial 边界。

来源：Wikipedia《Gothic architecture》https://en.wikipedia.org/wiki/Gothic_architecture；Viollet-le-Duc《Dictionnaire raisonné de l'architecture française》(1854–68, Wikisource) https://fr.wikisource.org/wiki/Dictionnaire_raisonn%C3%A9_de_l%E2%80%99architecture_fran%C3%A7aise_du_XIe_au_XVIe_si%C3%A8cle。


### vertical_light_gradient · 竖向与光·高窗引光入深处（spatial，partial）

原理：竖向不是造型偏好：尖券与肋拱把荷载收束到墩上，墩间墙面得以开高窗，光从高处进入深空间。彩色玻璃把直射光过滤为漫射色光，明暗梯度（低处暗、高窗亮）是空间秩序。

做法：窗高与层高/开间一起定，高窗优先于宽窗；主要空间光从高处来，低处保持石墙重量感；彩色玻璃只给主要空间，辅助空间素玻璃。

禁忌：矮胖窗加尖券顶冒充哥特光线；整面落地玻璃仍宣称哥特竖向逻辑；用暗黑滤镜/阴森氛围代替光的组织。

变体：法国盛期哥特（高侧窗+玫瑰窗）；英国哥特（窗更宽、光更均匀）；现代转译：高侧窗+素色玻璃，逻辑保留。

调用：定窗高与窗墙比时先问光从多高进入、落到哪里；引擎无光模拟与彩色玻璃后端时明示未验证。

引擎边界（partial）：预设以竖向 emphasis 0.9+高窗 2.4m 表达，但无采光模拟、无彩色玻璃材质后端，明暗梯度未经验证。依赖此基因时必须报 capability_gap。

来源：Wikipedia《Gothic architecture》https://en.wikipedia.org/wiki/Gothic_architecture。


### steep_pitched_roof · 陡坡顶·排水与轮廓（roof，expressed）

原理：高纬多雨雪地区陡坡顶（45–60°量级）快速排水排雪，坡面本身成为立面的一部分；屋面材料（石板/铅皮/瓦）与坡度匹配，缓坡材料用在陡坡上会漏。

做法：坡度与屋面材料一起定，石板/铅皮配陡坡；檐口收水（滴水/排水沟）与墙面保护一起设计；坡顶与山墙/尖塔轮廓统一，不各行其是。

禁忌：陡坡顶用缓坡瓦材只为造型；陡坡无檐口收水、雨水直冲石墙。

变体：法国陡坡+尖塔（flèche）；英国铅皮缓坡（坡度明显更缓，勿混）；现代转译：金属立边陡坡，须报积雪滑落风险。

调用：多雨雪气候默认陡坡并核对材料；干热气候先质疑陡坡的热工代价再决定。

来源：Wikipedia《Gothic architecture》https://en.wikipedia.org/wiki/Gothic_architecture。


### spire_and_pinnacles · 尖塔与小尖塔·轮廓的收束（roof，gap）

原理：尖塔（spire/flèche）与小尖塔（pinnacle）不是装饰插针：小尖塔压在扶壁顶上增加竖向荷载、帮助抵抗拱推力，尖塔标记空间中心与城市方位。轮廓的竖向收束有结构与城市理由。

做法：小尖塔只压在扶壁/转角墩顶，位置与推力对应；主尖塔只给空间中心，一栋一个等级秩序；尖塔高度与主体比例一起定，不无限拔高。

禁忌：每个转角插小尖塔只为哥特味；尖塔贴在平屋顶盒子上、无结构与空间对应。

变体：法国石尖塔（沙特尔）；英国木构铅皮尖塔（索尔兹伯里）；现代转译：轮廓收束构件，须明示无推力作用。

调用：需要尖塔/小尖塔时先定它压的墩与标记的中心；引擎无此几何时报 capability_gap，不用屋脊饰件冒充。

引擎边界（gap）：unsupported trait 'spire and pinnacles'：无尖塔/小尖塔几何，ridge_ornament 不冒充。依赖此基因时必须报 capability_gap。

来源：Wikipedia《Gothic architecture》https://en.wikipedia.org/wiki/Gothic_architecture；Wikipedia《Flying buttress》https://en.wikipedia.org/wiki/Flying_buttress。


### pointed_arch_thrust · 尖券·推力更陡、跨度更自由（structure，partial）

原理：双心尖券的推力线更陡、水平分力更小，同一跨度可更高、不同跨度可同高——这是矩形开间肋拱成立的前提。券形是构造选择：早期尖券钝、盛期均衡、晚期火焰式多心。

做法：券的高宽比与跨度、墙厚一起定；全楼券形家族一致或有等级理由；门窗券与结构拱同源，不门窗尖、结构圆。

禁忌：矩形洞加尖券饰线冒充尖券构造；尖券比例照搬教堂用于低层小跨住宅。

变体：等边尖券（盛期哥特）；四心都铎拱（英国晚期，券顶平缓）；火焰式多心拱（法国晚期）。

调用：定洞口先选券形家族并全楼贯彻；引擎尖券为阶梯 spandrel 近似时如实标注，非结构计算。

引擎边界（partial）：增量67 尖券轮廓+阶梯填充已落地（form/体积两路径），但门洞仍矩形具名、多心拱未建、非结构计算。依赖此基因时必须报 capability_gap。

来源：Wikipedia《Gothic architecture》https://en.wikipedia.org/wiki/Gothic_architecture；Viollet-le-Duc《Dictionnaire raisonné de l'architecture française》(1854–68, Wikisource) https://fr.wikisource.org/wiki/Dictionnaire_raisonn%C3%A9_de_l%E2%80%99architecture_fran%C3%A7aise_du_XIe_au_XVIe_si%C3%A8cle。


### flying_buttress · 飞扶壁·把推力送出墙外（structure，gap）

原理：飞扶壁以斜拱把高侧窗层肋拱的水平推力越过侧廊屋顶送到外侧扶壁墩上，墙面因此可以开窗。它的成立在推力路径：拱脚对准肋拱起券点、墩有足够重量与深度。

做法：飞扶壁只出现在有侧向推力的高墙开间；斜拱角度与起券点对齐，不任意倾斜；扶壁墩深度与高度成比例，墩顶小尖塔压重。

禁忌：无推力的低层建筑贴飞扶壁作哥特符号；斜撑角度随意、拱脚不对推力点。

变体：单层飞扶壁（早期）；双层飞扶壁（亚眠/科隆）；现代转译：外露斜撑，须真传力并明示。

调用：高大空间需要侧向支撑时先画推力路径再定飞扶壁；引擎无此几何时报 capability_gap，不用斜撑装饰冒充。

引擎边界（gap）：unsupported trait 'flying buttresses'：无飞扶壁几何、无推力路径求解。依赖此基因时必须报 capability_gap。

来源：Wikipedia《Flying buttress》https://en.wikipedia.org/wiki/Flying_buttress；Viollet-le-Duc《Dictionnaire raisonné de l'architecture française》(1854–68, Wikisource) https://fr.wikisource.org/wiki/Dictionnaire_raisonn%C3%A9_de_l%E2%80%99architecture_fran%C3%A7aise_du_XIe_au_XVIe_si%C3%A8cle。


### ribbed_vault_bay · 肋拱顶·骨架与填充分离（structure，gap）

原理：肋拱顶把屋顶荷载集中到肋、肋集中到墩，肋间填充（web）只围护不承重——骨架与填充分离是哥特结构的核心，矩形开间因此可同高起券。肋的图案（四分/六分/扇形）是结构分工图，不是天花装饰。

做法：肋图案与开间形状对应，矩形开间用四分肋；肋起券点与墩/飞扶壁对齐成完整推力链；填充面材料轻于肋，构造分工明示。

禁忌：平天花贴肋图案冒充肋拱顶；肋图案与开间/墩位无关、只为好看。

变体：四分肋拱（盛期）；扇形拱（英国垂直式，肋同曲率）；现代转译：骨架+轻质填充，逻辑保留。

调用：大跨石顶先定肋与墩的推力链；引擎无肋拱几何时报 capability_gap，不用筒拱或平顶冒充。

引擎边界（gap）：unsupported trait 'ribbed stone vault'：form 节点有 barrel_vault 筒拱，但肋拱骨架与填充分离未建，预设不能声明。依赖此基因时必须报 capability_gap。

来源：Wikipedia《Rib vault》https://en.wikipedia.org/wiki/Rib_vault；Viollet-le-Duc《Dictionnaire raisonné de l'architecture française》(1854–68, Wikisource) https://fr.wikisource.org/wiki/Dictionnaire_raisonn%C3%A9_de_l%E2%80%99architecture_fran%C3%A7aise_du_XIe_au_XVIe_si%C3%A8cle。


### lancet_window_grouping · 柳叶窗组·窄高洞口成组（facade，partial）

原理：柳叶窗（lancet）窄而高，常两三扇成组共用一个大券（plate tracery 早期形态），组与组之间是石墩。窄高是石过梁/券跨的构造结果加竖向光线选择，不是把普通窗拉长。

做法：单扇宽 0.6–0.9m 量级、成组出现，组间留墩；窗高与开间/层高比例一起定；深洞口（墙厚）与窄窗一起设计，洞口阴影成形。

禁忌：单扇宽窗拉高加尖顶冒充柳叶窗；柳叶窗满墙无墩、石墙逻辑消失。

变体：早期哥特单柳叶窗（西多会）；盛期双联/三联窗组；现代转译：窄高窗组+深洞口，材料可换。

调用：定窗时先定组与墩的节奏再定单扇尺寸；引擎窗组分格未建时如实标注单扇近似。

引擎边界（partial）：预设窄窗宽+高窗+尖券已设，但双联/三联窗组分格与共用大券未建，单扇近似。依赖此基因时必须报 capability_gap。

来源：Wikipedia《Gothic architecture》https://en.wikipedia.org/wiki/Gothic_architecture。


### tracery_and_rose_window · 窗棂与玫瑰窗·石的镂空（facade，partial）

原理：窗棂（tracery）是石构件在窗洞内分格承托玻璃的结构，先有 plate（石板挖洞）后有 bar（石条拼格）；玫瑰窗把放射窗棂放在山墙/耳堂端墙中心。图案几何（圆与弧的交切）有生成规则，不是贴花。

做法：窗棂分格与玻璃尺寸、风荷载一起定；玫瑰窗只给端墙中心，一栋至多主次分明；窗棂图案密度与观看距离对应。

禁忌：玻璃贴窗棂图案冒充石窗棂；每面墙开玫瑰窗、等级秩序失效。

变体：几何式窗棂（盛期，圆与三叶）；火焰式窗棂（法国晚期）；英国垂直式窗棂（竖向分格）。

调用：需要窗棂/玫瑰窗先定分格规则与位置等级；引擎无窗棂几何时报 gap 边界，不用贴图冒充。

引擎边界（partial）：预设以窗墙比与装饰密度声明量级，但无窗棂分格几何、无玫瑰窗后端，图案未经生成。依赖此基因时必须报 capability_gap。

来源：Wikipedia《Gothic architecture》https://en.wikipedia.org/wiki/Gothic_architecture；Viollet-le-Duc《Dictionnaire raisonné de l'architecture française》(1854–68, Wikisource) https://fr.wikisource.org/wiki/Dictionnaire_raisonn%C3%A9_de_l%E2%80%99architecture_fran%C3%A7aise_du_XIe_au_XVIe_si%C3%A8cle。


### deep_reveal_wall_pier · 深洞口与墙墩·石墙的重量（facade，partial）

原理：哥特石墙虽开大窗，墩与洞口侧壁仍是厚重石作：深洞口（0.4m 量级以上）让光线在侧壁上渐变，墙墩的宽度读得出推力。墙的重量感与窗的通透互为前提。

做法：洞口深度与墙厚一致，不做薄墙深框假象；墩宽与开间/推力对应，转角墩最实；基座台基抬高首层，防潮与等级一起解决。

禁忌：薄墙贴深框冒充厚石墙；转角全玻璃仍宣称石墩逻辑。

变体：法国盛期（墩细、窗大）；英国早期（墙厚、窗小）；现代转译：深洞口+实转角，材料可换。

调用：定墙面时先定墩宽与洞深再开窗；引擎洞深为参数表达时明示非真实墙厚构造。

引擎边界（partial）：预设深洞口 0.5m+实转角墩+台基已设，但无真实墙厚/墩推力模型，重量感为参数近似。依赖此基因时必须报 capability_gap。

来源：Wikipedia《Gothic architecture》https://en.wikipedia.org/wiki/Gothic_architecture。


### ashlar_limestone_material · 方石砌体·材料与风化（material，partial）

原理：方石（ashlar）石灰岩按层砌筑，石层高度、灰缝与转角咬合是立面尺度；石材随地区变（巴黎石灰岩、英国砂岩、砖哥特），风化、雨痕与苔藓是时间层。材料逻辑是砌筑与维护，不是灰色贴图。

做法：石层模数与开间/窗台线对齐；屋面石板/铅皮与墙石分工，色彩克制；风化与维护周期如实报，不假装免维护。

禁忌：泡沫/树脂仿石贴皮冒充方石砌体；全楼统一灰色无石层尺度。

变体：石灰岩方石（法国）；砂岩（英国北部）；砖哥特（北德/波兰，石材稀缺地区）。

调用：配材料先定砌筑模数与地区石材再选色；引擎材料只是槽位名时明示无质感验证。

引擎边界（partial）：预设材料槽位已设（石灰岩/石板/铅条玻璃），但无材质后端与石层砌筑图案，质感未经真机渲染验收。依赖此基因时必须报 capability_gap。

来源：Wikipedia《Gothic architecture》https://en.wikipedia.org/wiki/Gothic_architecture；Viollet-le-Duc《Dictionnaire raisonné de l'architecture française》(1854–68, Wikisource) https://fr.wikisource.org/wiki/Dictionnaire_raisonn%C3%A9_de_l%E2%80%99architecture_fran%C3%A7aise_du_XIe_au_XVIe_si%C3%A8cle。


### carved_ornament_program · 石雕装饰·位置与等级（ornament，partial）

原理：哥特石雕（柱头叶饰、门楣、滴水兽 gargoyle）有位置语法：柱头、券脚、门洞层层退进的archivolt、排水口的滴水兽兼做落水。装饰密度随等级与观看距离变化，不是满墙雕刻。

做法：装饰集中在门洞、柱头、檐口等构造节点；滴水兽先是排水构件，其次才是形象；雕刻题材与建筑功能对应，不乱用宗教符号。

禁忌：满墙浮雕贴图冒充石雕；滴水兽只作恐怖装饰、无排水功能；宗教符号作无意义风格贴纸。

变体：盛期自然主义叶饰（兰斯）；英国僵硬叶饰（stiff-leaf）；现代转译：节点构件精细化，题材从简。

调用：定装饰先定节点与等级再定密度；引擎无雕刻后端时报 gap 边界，不用贴图冒充。

引擎边界（partial）：预设装饰密度与线脚复杂度已设，但无石雕生成后端，柱头/门楣/滴水兽未建。依赖此基因时必须报 capability_gap。

来源：Wikipedia《Gothic architecture》https://en.wikipedia.org/wiki/Gothic_architecture；Viollet-le-Duc《Dictionnaire raisonné de l'architecture française》(1854–68, Wikisource) https://fr.wikisource.org/wiki/Dictionnaire_raisonn%C3%A9_de_l%E2%80%99architecture_fran%C3%A7aise_du_XIe_au_XVIe_si%C3%A8cle。
