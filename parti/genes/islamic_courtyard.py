"""Culture genes for islamic_courtyard (WP-8, increment 69)."""
from __future__ import annotations

from .types import StyleGene

_ISL_GULF = ("Al-Habaibeh《Traditional architecture offers relief "
             "from soaring temperatures in the Gulf》(The "
             "Conversation 转载) https://theecologist.org/2015/"
             "11/08/traditional-architecture-offers-relief-"
             "soaring-temperatures-gulf")
_ISL_IWAN = ("Wikipedia《Iwan / Four-iwan plan》"
             "https://en.wikipedia.org/wiki/Four-iwan_plan")
_ISL_COOLING = ("《A Systematic Review of Passive Cooling "
                "Strategies…in Arid Urban Environments》"
                "http://jouleheist.org/raw/articles/2026-08-15-"
                "passive-cooling-systematic-review/")

# "Islamic architecture" spans Arab, Persian, Turkish, Mughal and
# Andalusian worlds over fourteen centuries; this set serves the
# islamic_courtyard preset (hot-arid courtyard house / madrasa
# logic: sahn, iwan, riwaq, mashrabiya). Variants name the
# divergences; religious programme (qibla, mihrab, minaret) is
# deliberately not a style gene -- it is a building-type decision
# the AI must not smuggle in as decoration.

ISLAMIC_COURTYARD_GENES = (
    StyleGene(
        id="sahn_courtyard_core",
        name_zh="萨恩院落核心·向内采光",
        dimension="spatial",
        principle=("建筑向内组织：房间绕中央院落（sahn）布置，"
                   "临街面收紧、朝院面开敞。院落是采光井、通风"
                   "烟囱与私密户外房间——高墙遮阴、夜间辐射冷"
                   "却、热空气上升被房间凉空气补入，前提是院落"
                   "高宽比成立；过宽失阴影、过窄失光。"),
        guidance=("先定院落比例与朝向再排房间，主要房间朝院开洞",
                  "临街开窗小而高，采光与景观主要来自院落一侧",
                  "水池/树木只作蒸发与遮阴辅助并报用水与维护代价"),
        taboos=("房间全朝外、院落只剩入口摆设仍宣称院落逻辑",
                "把院落降温当无条件承诺，不看比例与朝向"),
        variants=("波斯四伊万院落（轴线强、伊万占四边中点）",
                  "摩洛哥 riad（小天井、房间层层朝内）",
                  "现代转译：U/L 形半围合，须明示围合降级"),
        ai_use=("干热气候且用地允许时先围院再排房；用地或气候"
                "不成立时明说改用深遮阳/凉廊，不硬围假院。"),
        sources=(_ISL_GULF, _ISL_COOLING),
        parti_fields=("composition", "symmetry", "symmetry_bias",
                      "wwr_by_orientation"),
        capability="partial",
        gap_note=("typology 有 o/u_courtyard 围合形制，但无朝院"
                  "开敞语义、院落微气候与通风模拟；降温数字"
                  "不作承诺。"),
    ),
    StyleGene(
        id="iwan_threshold",
        name_zh="伊万·三面围合的拱形厅",
        dimension="spatial",
        principle=("伊万（iwan）是三面有墙、一面全开的拱顶厅，"
                   "坐在院落轴线上：深凹的阴影是夏季白天的起居"
                   "与接待空间，开口的尖券是它的嘴、深度才是"
                   "它的本体。源于伊斯兰之前的伊朗，经塞尔柱"
                   "四伊万平面进入清真寺/经学院/商队驿站。"),
        guidance=("伊万要有可占用深度（一跨以上），不是贴在墙上"
                  "的拱形门框",
                  "主伊万对院落主轴、可大于其余三面，等级差要有"
                  "功能理由（接待/教学/礼拜）",
                  "伊万后接封闭房间，形成亮院→阴厅→暗室的梯度"),
        taboos=("浅门框加尖券饰线冒充伊万（那是 pishtaq 门楼，"
                "见 pishtaq_portal gap）",
                "四面伊万等大等深只为对称、无功能等级"),
        variants=("住宅单伊万（巴格达宅院夏季厅）",
                  "四伊万经学院/清真寺（宗教功能须由建筑类型"
                  "决定，不作风格贴皮）"),
        ai_use=("排院落平面时把伊万当一间房排（深度、朝向、"
                "后接房间）；引擎只有内凹 loggia 近似时报 "
                "partial，不宣称拱顶厅已建成。"),
        sources=(_ISL_IWAN, _ISL_GULF),
        parti_fields=("loggia_depth_m", "opening_shape",
                      "arch_rise_ratio"),
        capability="partial",
        gap_note=("增量68 内凹 loggia（预设 2.4m）+增量67 尖券"
                  "洞口可近似伊万的凹厅与开口，但无筒拱顶、"
                  "无整跨全开面、无四伊万轴线求解。"),
    ),
    StyleGene(
        id="privacy_gradient",
        name_zh="私密梯度·由街到院",
        dimension="spatial",
        principle=("从街道到家庭院落是一串梯度：入口门厅转折"
                  "（视线不能直穿）、半公共接待在前、家庭生活"
                  "在后。私密不是关窗，而是动线与视线组织；"
                  "mashrabiya 让室内看得见街、街看不见室内。"),
        guidance=("入口设转折或门厅，杜绝街→院的直视线",
                  "接待/客用空间靠入口，家庭房间靠院落深处",
                  "临街窗小、高、带格栅；朝院窗可大"),
        taboos=("大门正对院落、街上一眼望穿仍宣称私密梯度",
                "用贴膜玻璃代替动线与格栅的私密组织"),
        variants=("商队驿站/经学院：梯度弱化、院落半公共",
                  "现代转译：玄关转折+格栅屏风，逻辑保留"),
        ai_use=("排平面与入口时先画视线梯度再定房间；引擎无"
                "视线分析时在方案说明中明示未验证。"),
        sources=(_ISL_GULF, _ISL_COOLING),
        parti_fields=("window_ratio_target", "wwr_by_orientation",
                      "shading_type"),
        capability="partial",
        gap_note=("预设以低窗墙比+朝向分档表达收紧的临街面，"
                  "但无入口转折求解与视线（isovist）验证。"),
    ),
    StyleGene(
        id="flat_roof_parapet",
        name_zh="平屋顶与女儿墙·屋面生活",
        dimension="roof",
        principle=("干热地区平屋顶是可用空间：夜间辐射冷却、"
                   "晾晒与睡眠，女儿墙给私密与遮阴。屋顶的"
                   "逻辑是热工与生活，不是造型缺席。"),
        guidance=("平屋顶配女儿墙与排水坡度，屋面按可上人或"
                  "不上人明示",
                  "屋顶开口（采光/通风井）与院落系统一起考虑"),
        taboos=("平屋顶无女儿墙无排水、只剩一个盖子",
                "在多雨气候照搬平屋顶不报排水与防水代价"),
        variants=("带穹顶的平屋顶组合（见 dome_on_squinches）",
                  "现代转译：屋顶花园+遮阳棚，须报荷载与用水"),
        ai_use=("干热气候默认平屋顶+女儿墙；气候多雨时先质疑"
                "再决定，不按风格惯性硬套。"),
        sources=(_ISL_GULF, _ISL_COOLING),
        parti_fields=("roof",),
        capability="expressed",
        gap_note="",
    ),
    StyleGene(
        id="dome_on_squinches",
        name_zh="穹顶与帆拱过渡",
        dimension="roof",
        principle=("方形房间上架穹顶靠帆拱（squinch）或钟乳石"
                   "过渡把方转圆；穹顶同时是空间中心与天际线"
                   "标志。穹顶的成立在过渡构造，不在半球轮廓。"),
        guidance=("穹顶只罩主要空间（厅/礼拜/墓室），尺度与"
                  "房间等级对应",
                  "过渡层（帆拱/鼓座）要占真实高度，不把半球"
                  "直接扣在方盒子上"),
        taboos=("半球贴皮扣在任意盒体上冒充穹顶建筑",
                "住宅每个房间都扣小穹顶作装饰"),
        variants=("波斯双层穹顶（外壳高耸、内壳贴房间）",
                  "奥斯曼浅穹顶群（主穹+半穹层级）"),
        ai_use=("需要穹顶时先定它罩的空间与过渡层；预设无法"
                "声明穹顶时报 capability_gap，不用平顶冒充。"),
        sources=(_ISL_IWAN,),
        parti_fields=(),
        capability="gap",
        gap_note=("unsupported trait 'dome on squinches'：form "
                  "节点有 dome 屋顶（增量61），但 StyleDNA "
                  "roof 偏好无 dome、帆拱过渡未建，预设不能"
                  "声明穹顶。"),
    ),
    StyleGene(
        id="thick_masonry_thermal_mass",
        name_zh="厚砌体蓄热·买时间不制冷",
        dimension="structure",
        principle=("40–60cm 级厚土坯/石/砖墙白天吸热、夜间放热，"
                   "把室内温度峰值推迟数小时。蓄热不制冷只买"
                   "时间：连夜不凉的热浪里墙体会蓄满反吐，须"
                   "配夜间通风。"),
        guidance=("墙厚与洞口深凹一起设计，深洞口自带遮阳",
                  "蓄热配夜间通风与院落冷空气，不单独承诺降温",
                  "浅色灰泥反射与蓄热分工：外表面反射、墙体蓄热"),
        taboos=("薄墙贴仿石皮宣称厚墙蓄热",
                "把蓄热写成无条件冬暖夏凉"),
        variants=("土坯/夯土（内陆干旱）",
                  "石砌（地中海沿岸）",
                  "现代转译：重质内墙+外保温，热工逻辑保留"),
        ai_use=("干热且昼夜温差大时用厚墙+夜通风；温差小或"
                "湿热气候先质疑蓄热收益。"),
        sources=(_ISL_COOLING, _ISL_GULF),
        parti_fields=("wall_reveal_depth_m", "relief_depth_m"),
        capability="partial",
        gap_note=("预设以 0.45m 深洞口表达厚墙量级，但无墙体"
                  "热工模拟，蓄热收益未验证、不作数字承诺。"),
    ),
    StyleGene(
        id="pointed_arch_structure",
        name_zh="尖券洞口·构造与比例",
        dimension="structure",
        principle=("尖券（双心拱）把荷载更陡地导向两侧，允许"
                   "更高更窄的洞口；四心拱（波斯拱）起券平缓、"
                   "券顶微尖。拱形是构造选择，比例随地区与"
                   "时代分化，不是统一贴纸。"),
        guidance=("尖券高宽比与墙厚、跨度一起定，rise 不脱离"
                  "构造量级",
                  "门窗拱形全楼一致或有等级理由，不混搭圆拱尖券"
                  "只为丰富"),
        taboos=("矩形洞口加尖券饰线冒充尖券构造",
                "拱券比例照搬哥特教堂用于低层住宅"),
        variants=("双心尖券（阿拉伯/马穆鲁克）",
                  "四心波斯拱（伊朗）",
                  "马蹄拱（安达卢西亚，券脚内收）"),
        ai_use=("定洞口时先选拱形家族并全楼贯彻；引擎尖券为"
                "阶梯 spandrel 近似时如实标注。"),
        sources=(_ISL_IWAN,),
        parti_fields=("opening_shape", "arch_rise_ratio",
                      "opening_aspect_ratio"),
        capability="partial",
        gap_note=("增量67 尖券轮廓+阶梯填充已落地（form/体积"
                  "两路径），但四心拱/马蹄拱未建、门洞仍矩形"
                  "具名、非结构计算。"),
    ),
    StyleGene(
        id="mashrabiya_screen",
        name_zh="马什拉比亚格栅·看与被看",
        dimension="facade",
        principle=("木格栅凸窗（mashrabiya/shanashil）同时做"
                   "四件事：遮阳、通风、隐私（看得见街、街看"
                   "不见室内）、立面表情。格栅密度随朝向与"
                   "高度变化——下密上疏是隐私与光的梯度。"),
        guidance=("格栅上临街上层房间，密度下密上疏",
                  "格栅后留可开启窗扇，通风路径真实存在",
                  "凸出量级与街道宽度、邻里视线一起判断"),
        taboos=("格栅图案贴图冒充可通风的木格栅",
                "格栅封死在玻璃外、无开启扇仍宣称通风"),
        variants=("巴格达 shanashil（整面凸窗）",
                  "石/陶 jali 格栅（印度）",
                  "现代转译：穿孔金属屏，须报维护与眩光"),
        ai_use=("临街上层需要隐私与遮阳时用格栅；引擎无格栅"
                "几何时报 gap，不用百叶或贴图冒充。"),
        sources=(_ISL_GULF, _ISL_COOLING),
        parti_fields=("shading_type", "shading_spacing_m",
                      "shading_depth_m"),
        capability="partial",
        gap_note=("预设声明 perforated_screen 遮阳（间距/深度"
                  "已设），但编译器明示无格栅几何、只报具名"
                  "降级；凸窗体量与密度梯度未建。"),
    ),
    StyleGene(
        id="small_street_openings",
        name_zh="临街小窗·朝院大窗",
        dimension="facade",
        principle=("立面分工明确：临街面小窗、高窗、深洞口，"
                   "把热与视线挡在外；朝院面大开洞，把光与风"
                   "从院里引进来。窗墙比低不是保守，是朝向"
                   "分工的结果。"),
        guidance=("窗墙比按朝向分档，西向最收紧",
                  "高窗通风、低窗采光分工，不全做一种窗",
                  "深洞口+浅色墙面，洞口阴影本身是立面表情"),
        taboos=("临街整面玻璃幕墙仍宣称伊斯兰庭院逻辑",
                "四面同窗墙比、不分街院与朝向"),
        variants=("奥斯曼住宅：上层凸窗临街、下层收紧",
                  "现代转译：临街格栅大窗，隐私靠格栅不靠小窗，"
                  "须明示逻辑替换"),
        ai_use=("定窗墙比时先分街/院/朝向三档再给数字；单一"
                "全楼窗墙比只作汇总不作设计。"),
        sources=(_ISL_GULF, _ISL_COOLING),
        parti_fields=("window_ratio_target", "wwr_by_orientation",
                      "window_sill_m", "window_height_m"),
        capability="partial",
        gap_note=("预设窗墙比 0.16+朝向分档已设，但街/院面"
                  "区分未建模，朝院大窗未单独表达。"),
    ),
    StyleGene(
        id="pishtaq_portal",
        name_zh="皮什塔克门楼·矩形框的宣告",
        dimension="facade",
        principle=("pishtaq 是高出屋面的矩形门楼框，框内是伊万"
                   "或入口的尖券；它宣告等级与入口位置。框与"
                   "厅是两件事：有框无厅只是门楼，有厅无框是"
                   "素面伊万。"),
        guidance=("门楼只给主入口/主伊万，高度等级与功能对应",
                  "框内券洞、框面装饰带、框顶收口三层分明"),
        taboos=("每个门都加门楼框、等级宣告失效",
                "门楼框贴在实墙上、框后无厅无门"),
        variants=("波斯瓷砖门楼（伊斯法罕）",
                  "马穆鲁克石雕门楼（开罗）"),
        ai_use=("需要宣告主入口时用门楼；引擎无此几何时报 "
                "gap，不用放大门洞冒充。"),
        sources=(_ISL_IWAN,),
        parti_fields=(),
        capability="gap",
        gap_note=("unsupported trait 'pishtaq portal frame'："
                  "无门楼框几何、无入口等级宣告层。"),
    ),
    StyleGene(
        id="lime_plaster_tile_material",
        name_zh="石灰灰泥与釉面砖·材料分工",
        dimension="material",
        principle=("材料按部位分工：大面浅色石灰灰泥反射阳光，"
                   "釉面砖（绿松石/钴蓝）只用在门楼、穹顶、"
                   "水景等宣告部位，石/木用于门窗与格栅。"
                   "色彩的克制与集中是它的表情。"),
        guidance=("浅色大面+深色/彩色小面，彩色面积有预算",
                  "釉面砖用在可触摸与宣告部位，不整楼贴砖",
                  "灰泥维护周期与雨痕如实报，不假装免维护"),
        taboos=("整楼绿松石贴砖冒充伊斯兰风格",
                "塑料仿木格栅、泡沫仿石冒充传统材料"),
        variants=("波斯釉面砖主导（清真寺/经学院）",
                  "阿拉伯石灰白墙主导（住宅/riads）",
                  "奥斯曼伊兹尼克砖（室内墙裙）"),
        ai_use=("配材料时先定大面/宣告面比例再选色；引擎材料"
                "只是槽位名时明示无真实质感验证。"),
        sources=(_ISL_GULF, _ISL_IWAN),
        parti_fields=("materials", "ornament_density",
                      "molding_complexity"),
        capability="partial",
        gap_note=("预设材料槽位已设（石灰灰泥/砂岩/绿松石釉面"
                  "砖），但无材质后端与贴砖图案，质感未经"
                  "真机渲染验收。"),
    ),
    StyleGene(
        id="girih_muqarnas_ornament",
        name_zh="几何纹样与钟乳石·装饰即构造",
        dimension="ornament",
        principle=("girih 几何纹样以多边形镶嵌生成无限图案，"
                   "muqarnas 钟乳石以小龛层叠完成方圆过渡与"
                   "光影碎化。两者都不是贴纸：纹样有生成规则，"
                   "钟乳石有构造位置（券脚、穹顶过渡、门楼顶）。"),
        guidance=("纹样密度与观看距离对应，远看大几何、近看"
                  "细镶嵌",
                  "muqarnas 只在过渡部位出现，不满天花乱铺",
                  "书法带是文字内容，须有真实文本与出处，不作"
                  "无意义纹理"),
        taboos=("随机阿拉伯纹样贴图铺满立面",
                "无文本的伪书法装饰带"),
        variants=("波斯 girih 瓷砖镶嵌",
                  "马穆鲁克石雕 muqarnas",
                  "安达卢西亚灰泥雕刻（阿尔罕布拉）"),
        ai_use=("需要纹样/钟乳石时先定生成规则与构造位置；"
                "引擎无后端时报 gap，不用贴图冒充。"),
        sources=(_ISL_IWAN,),
        parti_fields=(),
        capability="gap",
        gap_note=("unsupported traits 'girih geometric "
                  "tilework' 与 'muqarnas vaulting'：无纹样"
                  "生成与钟乳石几何后端。"),
    ),
)
