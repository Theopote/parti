"""Culture genes for mediterranean_villa."""
from __future__ import annotations

from .types import StyleGene

_MED_TUSCAN = ("ArchTene《Tuscan Farmhouse Architecture: History, "
               "Features & Interiors》"
               "https://archtene.com/tuscan-farmhouse-architecture/")
_MED_ANATOMY = ("Toscana Houses《The Tuscan Farmhouse: Anatomy of "
                "a Rural Building》（引托斯卡纳大区 PIT 历史乡村"
                "景观类型）https://blog.toscanahouses.com/blog/"
                "tuscan-farmhouse-anatomy-rural-building")
_MED_CLIMATE = ("EverydayGeo《The Significance of Mediterranean "
                "Climate in Shaping Regional Architectural Styles》"
                "https://everydaygeo.com/article/the-significance-"
                "of-mediterranean-climate-in-shaping-regional-"
                "architectural-styles/")
_MED_COOLING = ("CARLO《Natural Cooling: 8 Ways Without Air "
                "Conditioning》https://www.carlodesign.com/en/"
                "insights/natural-cooling-keeping-a-home-cool-"
                "without-air-conditioning")

# "Mediterranean" is a basin, not one style: Cycladic whitewash,
# Andalusian patios and Tuscan farmhouses diverge legitimately.
# This set serves the mediterranean_villa preset (Tuscan-leaning
# courtyard villa); variants name the divergences so the AI does
# not flatten the basin into one beige template.

MEDITERRANEAN_VILLA_GENES = (
    StyleGene(
        id="courtyard_core",
        name_zh="院落核心·向内生活",
        dimension="spatial",
        principle=("生活绕院落组织：托斯卡纳 casa a corte 的建筑围"
                   "共享庭院与打谷场（aia）、井，围墙与大门收口；"
                   "安达卢西亚 patio 同理。院落同时是私密户外房"
                   "间、采光通风井与微气候——阴影与蒸发让院内比"
                   "街道凉，前提是比例与朝向成立，设计不当的院"
                   "落可以更热。"),
        guidance=("主要房间朝院开敞、临街面相对收紧，院落是日常"
                  "生活面不是观赏中庭",
                  "院落高宽比与朝向按遮阳判断：太宽失阴影、太窄"
                  "失光与通风",
                  "水/植物只作蒸发与阴影的辅助并报维护与用水代价，"
                  "干旱地区不硬造喷泉"),
        taboos=("院落只剩入口摆设、房间全朝外仍宣称院落生活",
                "把院落微气候当无条件承诺，不看比例朝向"),
        variants=("希腊岛屿式小天井/露台代替大院（用地紧凑）",
                  "现代转译：L/U 形围合半院，私密与景观兼顾，"
                  "须明示围合程度降级"),
        ai_use=("用地允许且气候炎热干燥时先定院落再排房间；用地"
                "或气候不成立时明说改用凉廊/露台，不硬围。"),
        sources=(_MED_ANATOMY, _MED_CLIMATE, _MED_COOLING),
        parti_fields=("composition", "symmetry", "symmetry_bias"),
        capability="partial",
        gap_note=("typology 有 courtyard 围合形制，但无朝院开敞、"
                  "院落微气候与 aia 生活语义建模。"),
    ),
    StyleGene(
        id="loggia_threshold",
        name_zh="凉廊·半户外门槛",
        dimension="spatial",
        principle=("凉廊（loggia）是室内外的门槛层：有顶、侧面开"
                   "敞的拱廊/柱廊，托斯卡纳农舍常在外楼梯顶端或"
                   "底层门廊上层出现。它给的是可信赖的阴影——"
                   "不随太阳移动的户外房间，吃饭、劳作、晾晒都"
                   "在此发生。"),
        guidance=("凉廊朝向避开西晒、面院或面景，深度够摆桌椅"
                  "（一跨量级起）",
                  "凉廊与相邻房间同层连通，是动线的一部分不是"
                  "贴在立面上的廊子",
                  "拱/柱节奏与开间对位（拱几何见 arched_openings）"),
        taboos=("浅到站不下人的假凉廊只作立面装饰",
                "凉廊封玻璃成阳光房仍宣称半户外成立"),
        variants=("底层门廊+上层凉廊叠置（Leopoldine 式）",
                  "现代转译：深挑檐下的开敞平台，阴影逻辑保留、"
                  "拱取消须明示"),
        ai_use=("排平面时把凉廊当一间房排（功能、朝向、深度），"
                "引擎无此几何时报 gap，不用阳台冒充。"),
        sources=(_MED_TUSCAN, _MED_ANATOMY),
        parti_fields=("loggia_depth_m", "shading_type",
                      "shading_depth_m"),
        capability="partial",
        gap_note=("增量68：loggia_depth_m=1.8 内凹凉廊已落地"
                  "（南向开间外口/后墙窗/侧颊/楼板顶棚/上层栏杆，"
                  "form+体积两路径）；面院/西向凉廊、家具植物与"
                  "平面同层连通语义未建。"),
    ),
    StyleGene(
        id="grown_asymmetry",
        name_zh="生长式不对称与三段式",
        dimension="spatial",
        principle=("农舍是几百年分期长出来的：塔屋、加建翼、鸽舍"
                   "塔、谷仓按需叠加，体量因此不对称而有机；"
                   "Leopoldine 等规划型农舍与别墅则取规整三段式。"
                   "预设 composition tripartite、symmetry "
                   "preferred/bias 0.55 是两者之间：有秩序、"
                   "不强迫镜像。"),
        guidance=("主体量规整、附属体量（翼/塔/附属房）错落生长，"
                  "不对称须有功能理由",
                  "三段式分段（预设 tripartite 0.18/0.67/0.15）"
                  "管立面秩序，不等于平面镜像",
                  "底层劳作/储藏、上层居住是 mezzadria 的历史"
                  "分工，现代项目按功能转译不照搬阶级布局"),
        taboos=("为不对称而随机错台、无功能理由的体量拼贴",
                "把农舍做成左右镜像的郊区豪宅仍宣称托斯卡纳"
                "乡土"),
        variants=("别墅式规整三段（对称加强）",
                  "现代转译：主体规整+一翼错落，生长逻辑保留"),
        ai_use=("定体量时先判别墅还是农舍性格再定对称强度；"
                "附属体量逐个给功能理由。"),
        sources=(_MED_ANATOMY, _MED_TUSCAN),
        parti_fields=("composition", "tripartite_ratio",
                      "symmetry", "symmetry_bias"),
        capability="partial",
        gap_note="composition/对称只是声明，求解器无生长式体量约束。",
    ),
    StyleGene(
        id="low_pitch_terracotta_roof",
        name_zh="缓坡陶瓦屋顶与深檐",
        dimension="roof",
        principle=("低坡陶瓦顶是气候选择：筒瓦/板瓦（coppi）下"
                   "的空气层带走热量，缓坡配深出檐给墙面投下"
                   "阴影线。预设四坡 20°、出檐 0.75m 即此量级；"
                   "坡度再陡就离开地中海、进入北欧。"),
        guidance=("坡度取缓坡量级（预设 20°），四坡或双坡按体量"
                  "性格选",
                  "出檐深度按墙面遮阳判断（预设 0.75m），檐下"
                  "露椽尾/木构是构造痕迹不是贴饰",
                  "陶瓦色泽不均与风化是材料本色，不追求整齐划一"
                  "的工业红"),
        taboos=("陡坡顶+陶瓦色贴图冒充地中海",
                "缓坡在多雪/暴雨气候照搬不报排水与雪载代价"),
        variants=("希腊岛屿平屋顶（白墙立方体，另一分支）",
                  "现代转译：缓坡金属/陶板屋面，阴影线保留、"
                  "瓦的空气层逻辑降级明示"),
        ai_use=("定屋面时坡度/出檐/材料三者一起判，并核对当地"
                "气候是否允许缓坡。"),
        sources=(_MED_TUSCAN, _MED_CLIMATE),
        parti_fields=("roof", "roof_pitch_deg", "eave_depth_m",
                      "materials"),
        capability="partial",
        gap_note="massing 有缓坡屋面面片，无筒瓦几何与檐下椽尾构造层。",
    ),
    StyleGene(
        id="thick_masonry_thermal_mass",
        name_zh="厚墙蓄热·时间换凉爽",
        dimension="structure",
        principle=("石/砖厚墙（托斯卡纳常见 0.5–1m，北塞浦路斯"
                   "乡土实测 0.3–0.5m 量级）靠热惰性工作：白天"
                   "吸热、夜里释放，室内温度贴近日平均。厚墙"
                   "不制冷只买时间——热浪连夜不凉时墙会蓄满"
                   "反吐，必须配合夜间通风与遮阳。"),
        guidance=("墙厚取砌体量级并让洞口深度可读（预设 reveal "
                  "0.35m、基座 0.45m）",
                  "蓄热与夜间通风/外遮阳成套设计，缺一环就报"
                  "性能降级",
                  "厚墙的造价/占地/抗震代价随方案报；现代项目"
                  "多以保温砌块/夹心墙转译并明示构造已变"),
        taboos=("薄墙贴石皮冒充厚墙蓄热",
                "宣称厚墙在任何气候都冬暖夏凉、无需通风遮阳"),
        variants=("土坯/夯土厚墙（安达卢西亚/北非分支）",
                  "现代转译：重质内叶+外保温，蓄热逻辑保留、"
                  "外观墙厚降级明示"),
        ai_use=("定结构时判断蓄热策略与当地昼夜温差是否成立；"
                "不成立时建议保温路线而非仿厚墙。"),
        sources=(_MED_TUSCAN, _MED_CLIMATE, _MED_COOLING),
        parti_fields=("structure_exposure", "wall_reveal_depth_m",
                      "base_plinth_height_m", "climate_affinity"),
        capability="partial",
        gap_note="结构层 v0 是柱网模型，无承重砌体/蓄热模拟与评估。",
    ),
    StyleGene(
        id="small_deep_openings",
        name_zh="小窗深洞与外遮阳",
        dimension="facade",
        principle=("窗小而深、带木百叶/外遮阳：少玻璃少得热，"
                   "深洞口自带遮阳，百叶在玻璃外截断阳光同时"
                   "透气透光。预设窗墙比南 0.30/北 0.18/西 0.16、"
                   "窗宽 0.9–1.5m、窗高 1.6m、sill 0.9m 即此"
                   "逻辑——朝向分化而非满墙一刀切。"),
        guidance=("窗墙比按朝向分配，西向最克制（预设 wwr 分"
                  "朝向）",
                  "洞口退在墙厚之内（预设 reveal/shading "
                  "deep_reveal 0.35m），百叶可开合才算数",
                  "对流通风路径与窗位一起排，夜间通风是蓄热"
                  "策略的一环（见厚墙基因）"),
        taboos=("落地大玻璃+假百叶（关不上的装饰百叶）冒充"
                "地中海",
                "小窗导致采光不达标却排主要功能、无补救说明"),
        variants=("凉廊后的大开口（阴影已解决时可放大）",
                  "现代转译：外遮阳卷帘/穿孔板代木百叶，截阳"
                  "逻辑保留"),
        ai_use=("定洞口时按朝向与遮阳判断而非立面均布；采光"
                "规范冲突时报出并给凉廊/天井等替代。"),
        sources=(_MED_CLIMATE, _MED_COOLING, _MED_TUSCAN),
        parti_fields=("wwr_by_orientation", "window_ratio_target",
                      "window_widths_m", "window_height_m",
                      "window_sill_m", "wall_reveal_depth_m",
                      "shading_type", "shading_depth_m"),
        capability="partial",
        gap_note="洞口/朝向字段已有，无百叶几何与逐房间采光通风校验。",
    ),
    StyleGene(
        id="arched_openings",
        name_zh="拱券洞口与拱廊节奏",
        dimension="facade",
        principle=("拱是砌体结构的诚实形式：门、窗、凉廊以半圆"
                   "或缓拱跨越厚墙，拱的推力由墙体自重平衡。"
                   "预设 arch_rise_ratio 0.45 声明了拱高比，"
                   "但拱成立靠砌筑与跨度，不是立面贴的弧线。"),
        guidance=("拱只用在砌体跨越处（门/凉廊/大窗），小窗可"
                  "平拱/石过梁",
                  "拱高比与跨度匹配（预设 0.45 为缓拱量级），"
                  "连续拱廊节奏与开间对位",
                  "拱脚石/拱心石是构造节点，装饰从属于它"),
        taboos=("薄墙上贴拱形贴纸/泡沫拱冒充砌体拱",
                "满墙大小拱无跨度逻辑地堆砌"),
        variants=("马蹄拱（安达卢西亚摩尔分支）",
                  "现代转译：平拱/钢过梁保留洞口比例，拱取消"
                  "须明示"),
        ai_use=("判断每处拱的跨度与墙体是否成立；hybrid 已发真拱"
                "窗洞，凉廊拱与拱门仍报 gap。"),
        sources=(_MED_TUSCAN, _MED_CLIMATE),
        parti_fields=("opening_shape", "arch_rise_ratio",
                      "corner_treatment"),
        capability="partial",
        gap_note=("增量67：round_arch 真拱窗洞已进 hybrid 两路径"
                  "（阶梯 spandrel）；凉廊/门拱、拱推力与砌筑"
                  "构造仍未建，solver 路径洞口仍矩形。"),
    ),
    StyleGene(
        id="juliet_balconies_iron",
        name_zh="锻铁朱丽叶阳台与窗栅",
        dimension="facade",
        principle=("锻铁小阳台/窗栅/大门是地中海立面的细部层："
                   "朱丽叶阳台只够站一人开窗凭栏，铁艺同时是"
                   "防护与遮阳的格栅。它成立靠手工锻造的杆件"
                   "逻辑，不是贴图花纹。"),
        guidance=("朱丽叶阳台对位上层主要窗，深度克制、不冒充"
                  "可用阳台",
                  "铁艺杆件疏密按防护与采光判断，花纹从属于"
                  "杆件",
                  "锈蚀维护代价随方案报，海边环境加速"),
        taboos=("塑料/铝仿锻铁花纹冒充手工铁艺",
                "朱丽叶阳台当真阳台宣传可用面积"),
        variants=("整层铁艺长阳台（西班牙城市住宅分支）",
                  "现代转译：简洁钢格栅代锻铁花纹，防护逻辑保留"),
        ai_use=("收尾细部时判断铁艺是否值得其维护代价；引擎无"
                "此几何时报 gap。"),
        sources=(_MED_TUSCAN, _MED_CLIMATE),
        parti_fields=("ornament_density", "relief_depth_m"),
        capability="gap",
        gap_note=("无锻铁阳台/窗栅几何；预设已把 wrought iron "
                  "juliet balconies 列入 unsupported_traits 出声。"),
    ),
    StyleGene(
        id="external_stair_dovecote",
        name_zh="外楼梯与鸽舍塔",
        dimension="facade",
        principle=("外楼梯直达上层居住层、顶端常带小凉廊；鸽舍"
                   "塔（colombaia）立于中央或立面轴线、四坡顶"
                   "收头。两者都是农舍功能的化石：上下分工与"
                   "养鸽，如今是体量性格的来源，引用须知其来历。"),
        guidance=("外楼梯只在上下分工/独立出入成立时用，雨雪"
                  "气候报代价",
                  "塔体量克制（一间见方量级）、位置有轴线或转角"
                  "理由",
                  "无功能时塔内须给真实用途（楼梯间/书房），不做"
                  "空心布景塔"),
        taboos=("无功能布景塔+假外楼梯堆出乡土感",
                "把鸽舍塔当通用地中海符号到处复制"),
        variants=("塔屋式主体（中世纪塔屋分支，塔即住宅）",
                  "现代转译：楼梯塔/观景塔，功能真实、形制简化"),
        ai_use=("体量需要竖向重音时判断塔/外梯功能是否成立；"
                "不成立时明说放弃，不为识别度硬加。"),
        sources=(_MED_ANATOMY, _MED_TUSCAN),
        parti_fields=("emphasis", "composition"),
        capability="gap",
        gap_note="Parti 无外楼梯/鸽舍塔形制与竖向重音评估。",
    ),
    StyleGene(
        id="pergola_vine_shade",
        name_zh="藤架与植物遮阳",
        dimension="spatial",
        principle=("藤架（pergola）以木/石柱与横梁承葡萄藤等落叶"
                   "植物：夏季浓荫、冬季落叶透光，是随季节工作"
                   "的遮阳构件。植物在此是建筑材料而非绿化"
                   "装饰，前提是有人维护、根系与防水处理成立。"),
        guidance=("藤架面院/面南布置，柱距与开间对位",
                  "选落叶攀援植物实现季相遮阳，常绿则冬季代价"
                  "明示",
                  "维护/修剪/落叶清理与根系代价随方案报"),
        taboos=("塑料藤蔓/假绿植冒充植物遮阳",
                "藤架只剩架子无植物仍宣称遮阳成立"),
        variants=("石柱藤架（别墅式）/木杆简易棚（农舍式）",
                  "现代转译：可调遮阳百叶代藤架，季相逻辑保留、"
                  "植物取消须明示"),
        ai_use=("户外空间需要季相阴影时判断藤架与维护条件；"
                "无维护时建议凉廊/遮阳构件替代。"),
        sources=(_MED_TUSCAN, _MED_COOLING),
        parti_fields=("shading_depth_m", "eave_depth_m"),
        capability="gap",
        gap_note="Parti 无藤架/植物遮阳元素与季相评估。",
    ),
    StyleGene(
        id="warm_stucco_materials",
        name_zh="暖色灰泥与本地材料",
        dimension="material",
        principle=("材料就地取材：石灰灰泥/粉刷（暖白、赭石、"
                   "土黄）覆砌体，石材用于基座/门窗套/转角，"
                   "陶土用于屋顶与地面，老木用于梁与百叶。浅色"
                   "表面反射阳光是物理，暖色调是地域——希腊"
                   "白墙蓝门是另一分支的答案。"),
        guidance=("墙 warm_stucco、顶 terracotta_tile、地 "
                  "travertine、点缀 aged_timber（预设材料分工）",
                  "石材出现在受力/耐磨处（基座、套、转角），"
                  "不整墙贴石皮",
                  "未知材料不静默回退（与各站共同纪律）；灰泥"
                  "维护/重刷周期报出"),
        taboos=("泡沫基底仿石/仿灰泥冒充砌体材料",
                "把暖赭色当普适地中海色、无视地域分支"),
        variants=("希腊白石灰+蓝（岛屿分支）",
                  "现代转译：矿物涂料代石灰灰泥，透气性差异明示"),
        ai_use=("选材时按地域分支与当地材料判断色调；预算迫使"
                "仿制时建议转译而非贴皮。"),
        sources=(_MED_CLIMATE, _MED_TUSCAN, _MED_COOLING),
        parti_fields=("materials", "material_roughness",
                      "climate_affinity"),
        capability="expressed",
    ),
    StyleGene(
        id="restrained_trim_weathering",
        name_zh="克制线脚与风化接受",
        dimension="ornament",
        principle=("装饰克制而集中：檐口线脚、门窗石套、基座"
                  "（预设 ornament 0.25、molding 0.45、relief "
                  "0.25m、基座 0.45m），墙面素面。风化被接受"
                  "为时间痕迹——陶瓦色差、灰泥斑驳、边角磨损"
                  "（预设 weathering edge 0.35/rain 0.2）是"
                  "性格不是缺陷，前提是构造防水成立。"),
        guidance=("线脚集中在檐口与洞口套，墙面留素面",
                  "暖光点缀入口与檐下（预设 2700K、entrance/"
                  "under_eave），不洗亮整墙",
                  "风化与渗漏分开：斑驳可接受，漏水与盐析必须"
                  "修并报维护"),
        taboos=("装饰满墙、线脚与构造节点无关",
                "以做旧涂装冒充真实风化、掩盖构造缺陷"),
        variants=("别墅式线脚加强（接近古典）",
                  "现代转译：只保留檐口阴影线与石套，风化靠"
                  "材料本色"),
        ai_use=("收尾时按农舍/别墅性格定线脚密度；风化程度与"
                "维护承诺一起摆给用户。"),
        sources=(_MED_TUSCAN, _MED_CLIMATE),
        parti_fields=("ornament_density", "molding_complexity",
                      "relief_depth_m", "cornice_profile_2d",
                      "weathering_edge_wear",
                      "weathering_rain_streak",
                      "lighting_wash_temp_k",
                      "lighting_accent_targets"),
        capability="partial",
        gap_note="密度/风化字段已有，无线脚几何后端与风化模拟验收。",
    ),
)

