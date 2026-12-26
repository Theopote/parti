"""Culture genes for kyoto_machiya."""
from __future__ import annotations

from .types import StyleGene

_KYOTO_ORDINANCE = ("京都市《京町家の保全及び継承に関する条例》2017 "
                    "（kyo-machiya 定义：1950 建筑基准法前传统木构、"
                    "通り庭/坪庭/格子立面）")
_MACHIYA_PLAN = ("History Omakase《Kyoto Machiya》"
                 "https://www.historyomakase.com/en/culture/machiya/")
_MACHIYA_GUIDE = ("Akiya Japan《Machiya Guide: Kyoto Townhouses》"
                  "https://www.akiyajapan.com/articles/"
                  "machiya-kyoto-townhouse-guide")
_MACHIYA_FEATURES = ("Heritage Homes Japan《Machiya Architecture: "
                     "Key Features》https://heritagehomesjapan.co.jp/"
                     "machiya-architecture-key-features-of-kyotos-"
                     "traditional-townhouses-and-why-they-matter-today/")

KYOTO_MACHIYA_GENES = (
    StyleGene(
        id="unagi_nedoko",
        name_zh="鳗鱼寝床·窄面宽深进深",
        dimension="spatial",
        principle=("京町家的平面由地块经济决定：临街面宽只有两三间"
                   "（约 4–6m），进深却达 20–30m，房间沿纵深串联。"
                   "窄不是缺陷而是组织逻辑——公共到私密沿进深渐变，"
                   "越往里越安静。"),
        guidance=("面宽:进深约 1:4 至 1:6 量级，房间单列纵深排布",
                  "临街一间对外（店/玄关），居住与待客越往深处越私密",
                  "侧墙贴邻居不开窗，采光靠临街面与内庭解决"),
        taboos=("把町家做成宽面宽浅进深的普通住宅再贴格子立面",
                "深进深中段无采光手段却排主要房间"),
        variants=("大店（呉服商等）面宽可达五间以上，进深逻辑不变",
                  "现代转译：窄地块住宅/店铺保留纵深渐变，面宽可放宽"),
        ai_use=("场地窄深或用户点名町家时先定纵深序列与公私梯度，"
                "再排房间；场地宽浅时明说借的是梯度逻辑而非平面形。"),
        sources=(_KYOTO_ORDINANCE, _MACHIYA_PLAN),
        parti_fields=("symmetry", "symmetry_bias"),
        capability="partial",
        gap_note=("求解器无窄面宽深进深约束与公私梯度建模；"
                  "bar/l_wing 形制只能近似纵深串联。"),
    ),
    StyleGene(
        id="tori_niwa",
        name_zh="通り庭·土间贯通廊",
        dimension="spatial",
        principle=("一条土间（夯土地面）贯通廊从临街入口直通后院，"
                   "是町家的脊柱：货运、炊事、通行共用，房间分列其侧。"
                   "它把街道的公共性引进屋内深处，又以地面高差与"
                   "材料把生活区抬离。"),
        guidance=("贯通廊贴一侧墙走直通后院，不在中段被房间截断",
                  "生活房间地面抬高一阶（木地板/榻榻米），土间保持地面标高",
                  "入口格子门可开敞，土间是半室外的过渡带"),
        taboos=("把贯通廊做成普通室内走廊（同标高同材料）冒充通り庭",
                "廊在中段断头、后部房间只能穿房到达"),
        variants=("商家型土间兼作业场，民家型窄为通道",
                  "现代转译：入口土间玄关+纵深动线，材料与高差保留"),
        ai_use=("排平面时先放贯通动线再挂房间；程序里以 corridor "
                "表达时须报高差/材料未建模。"),
        sources=(_KYOTO_ORDINANCE, _MACHIYA_GUIDE),
        parti_fields=(),
        capability="gap",
        gap_note="Parti 无土间标高/材料与贯通廊布局层。",
    ),
    StyleGene(
        id="tsuboniwa",
        name_zh="坪庭·内庭采光井",
        dimension="spatial",
        principle=("深进深中段的答案是坪庭：小到一两平方米的内庭"
                   "把光、风与一株植物引进无外窗的房间。坪庭不是"
                   "装饰庭院而是采光通风器官，房间朝它开敞借景。"),
        guidance=("坪庭落在进深中段、紧贴主要房间与贯通廊",
                  "朝坪庭一侧大开敞（障子/玻璃），其余侧封闭",
                  "庭内只放石、苔、单株植物，留白即构图"),
        taboos=("把坪庭放大成中庭广场、房间反而背对它",
                "无坪庭又无侧窗，中段房间靠人工照明冒充成立"),
        variants=("奥庭（后院）与坪庭并置：中段借光、末端收景",
                  "现代转译：光井/天井带绿植，尺度可放大须明示"),
        ai_use=("深进深方案定平面时与房间同步定位坪庭；引擎放不下"
                "时报 gap 并给减进深/加天窗的替代判断。"),
        sources=(_KYOTO_ORDINANCE, _MACHIYA_FEATURES),
        parti_fields=(),
        capability="gap",
        gap_note=("typology 有 courtyard 围合形制，但无小尺度坪庭"
                  "采光井及其借光关系建模。"),
    ),
    StyleGene(
        id="mise_no_ma",
        name_zh="店の間·前店后住",
        dimension="facade",
        principle=("临街第一间是店の間：营业、工作与街道直接相接，"
                   "居住退到其后。町家是职住一体的城市住宅，立面"
                   "的开敞程度按进深递减——越临街越开放。"),
        guidance=("临街间可开敞营业（格子门全开），其后房间逐级封闭",
                  "店与住之间以障子/暖帘式软分隔，不砌死墙",
                  "招牌/暖帘只占临街面，不蔓延到居住段立面"),
        taboos=("临街做封闭私宅立面、店面退到进深中段",
                "前店后住被做成两个互不相通的单元仍宣称町家"),
        variants=("纯居住町家临街间为玄关+客间，开敞度降低",
                  "现代转译：底商/工作室+后住，软分隔保留"),
        ai_use=("用途含商业/工作室时先定临街间的开敞梯度；纯居住"
                "时说明降级为玄关逻辑。"),
        sources=(_MACHIYA_PLAN, _MACHIYA_GUIDE),
        parti_fields=("shading_apply_to_uses",),
        capability="partial",
        gap_note="程序层无前店后住的开敞梯度与软分隔建模。",
    ),
    StyleGene(
        id="koshi_lattice",
        name_zh="格子·单向隐私立面",
        dimension="facade",
        principle=("临街格子是町家的识别面，也是光学装置：细密竖"
                   "棂从亮街看只见暗影、从暗室内看清街道，通风、"
                   "采光、隐私三者合一。格子样式旧时还标识行业。"),
        guidance=("竖棂细密均匀（预设格栅间距 0.12m 为现代量级），"
                  "整面连续不做图案拼贴",
                  "格子后退一步留阴影带，入口段可开启",
                  "二层不开大窗，与一层格子形成明暗对比"),
        taboos=("格子当装饰贴在玻璃幕墙外、室内外一样透亮",
                "棂距粗到失去单向隐私仍宣称格子成立"),
        variants=("糸屋格子/酒屋格子等行业样式，密度各异",
                  "现代转译：竖向木格栅+内侧玻璃，隐私逻辑保留"),
        ai_use=("做临街立面时先定格子的隐私/通风职责再定密度；"
                "密度是 AI 按街道亮度与用途的判断。"),
        sources=(_MACHIYA_PLAN, _MACHIYA_FEATURES),
        parti_fields=("shading_type", "shading_spacing_m",
                      "shading_depth_m"),
        capability="partial",
        gap_note=("增量75 vertical_timber_louvers 已发竖棂杆件"
                  "（间距/孔隙率具名），但单向可见性与可开启"
                  "格子段未建模。"),
    ),
    StyleGene(
        id="mushiko_mado",
        name_zh="虫籠窓·低矮二层",
        dimension="facade",
        principle=("町家二层旧时受限于身份与防火，做成低矮的"
                   "つし二階，只开虫籠窓式的细缝小窗：立面重心压在"
                   "一层格子与屋檐，二层退后、克制。"),
        guidance=("二层层高明显低于一层，窗为横向细缝而非方窗",
                  "二层墙面灰泥素面，细部让给一层",
                  "三段比屋顶段与一层占主导（预设 0.10/0.70/0.20）"),
        taboos=("二层开满大窗与一层等高，立面变成普通两层住宅",
                "虫籠窓放大成装饰窗洞贴在高层立面"),
        variants=("明治后总二階町家二层升高、开窗变大，是时代变体",
                  "现代转译：上层退台或压低窗带，保留重心下沉"),
        ai_use=("定立面比例时先压二层再排窗；用户要高二层时说明"
                "这是总二階变体而非默认。"),
        sources=(_MACHIYA_PLAN, _MACHIYA_GUIDE),
        parti_fields=("window_sill_m", "window_height_m",
                      "tripartite_ratio"),
        capability="partial",
        gap_note="无分层层高与虫籠窓窗型建模，字段只是比例近似。",
    ),
    StyleGene(
        id="toribisashi_eave",
        name_zh="通り庇与瓦屋面",
        dimension="roof",
        principle=("临街一圈通り庇（浅披檐）护住格子与行人，主屋面"
                   "为缓坡瓦顶、深出檐：夏遮高阳、冬纳低阳，檐下"
                   "阴影带是立面的一部分而非屋顶的附属。"),
        guidance=("主屋面缓坡（预设 24°）+深出檐（预设 1.35m 量级）",
                  "通り庇在临街面单独成带，低于主檐",
                  "瓦色深灰（いぶし瓦），屋脊克制无脊饰堆砌"),
        taboos=("无出檐平屋顶贴格子冒充町家",
                "通り庇与主檐合并成一层大挑檐、层次消失"),
        variants=("入母屋造（歇山式）见于大型町家，切妻（悬山）为常",
                  "现代转译：单坡深檐+金属屋面，阴影带保留"),
        ai_use=("定屋面时同时报出檐的采光代价；通り庇有无由 AI 按"
                "临街关系判断。"),
        sources=(_MACHIYA_GUIDE, _MACHIYA_PLAN),
        parti_fields=("roof", "roof_pitch_deg", "eave_depth_m",
                      "roof_curve_concavity"),
        capability="partial",
        gap_note="massing 无出檐几何层，通り庇无参数。",
    ),
    StyleGene(
        id="timber_frame",
        name_zh="木构柱梁与真壁",
        dimension="structure",
        principle=("町家是柱梁木构：柱网决定开间，墙是柱间的填充"
                   "（真壁露出柱身、土壁退在柱间）。结构即立面节奏，"
                   "不另加装饰柱。"),
        guidance=("柱身外露、墙面退后一线（预设 reveal 0.25m 量级）",
                  "开间以间（ken）计数，柱位与格子/障子分格对位",
                  "木色深沉，柱梁同色系不涂装遮盖木纹逻辑"),
        taboos=("假柱贴面、柱位与开窗分格互不对位",
                "大跨度无柱空间仍宣称木构町家"),
        variants=("大壁造（柱藏入墙内）见于防火要求高的地区",
                  "现代转译：钢木混合保留柱网节奏，须明示材料替换"),
        ai_use=("排平面与立面时先定柱网再放分隔；跨度超木构量级"
                "时报结构判断而非硬套。"),
        sources=(_KYOTO_ORDINANCE, _MACHIYA_FEATURES),
        parti_fields=("structure_exposure", "column_shape",
                      "wall_reveal_depth_m", "rhythm_pattern"),
        capability="partial",
        gap_note="结构层 v0 有规则柱网，无榫卯/真壁构造层。",
    ),
    StyleGene(
        id="tatami_ken_module",
        name_zh="间与榻榻米模数",
        dimension="structure",
        principle=("房间以榻榻米张数计大小、以间（约 1.82m）为"
                   "模数：平面尺寸是模数的整数倍，障子、格子、柱距"
                   "共享同一把尺。模数是设计工具不是尺寸枷锁。"),
        guidance=("主要房间面积按叠数思考（六叠/八叠量级）再换算平方米",
                  "柱距、门窗分格取模数约数，不出现零碎尺寸",
                  "京间（1.91m）与江户间（1.76m）是地域变体，不混用"),
        taboos=("房间尺寸任意小数、模数只出现在文案里",
                "把榻榻米当地板贴图铺满非和室空间"),
        variants=("洋间混入（椅子座）是明治后变体，模数仍统辖柱网",
                  "现代转译：以 0.91m 半间为网格排平面"),
        ai_use=("定房间面积时先想叠数与模数再落平方米；与用户给定"
                "尺寸冲突时报出取舍。"),
        sources=(_MACHIYA_PLAN,),
        parti_fields=("panel_joint_module_m", "rhythm_pattern"),
        capability="partial",
        gap_note="程序层以平方米计面积，无叠数/间模数约束求解。",
    ),
    StyleGene(
        id="shoji_fusuma",
        name_zh="障子与襖·可变分隔",
        dimension="facade",
        principle=("室内分隔是可滑动的障子（透光）与襖（不透光）："
                   "房间可合并可拆分，光线经障子漫射。町家的平面"
                   "是可变状态集，不是固定墙体图。"),
        guidance=("相邻和室之间用可开敞分隔，合并后成连续空间",
                  "朝坪庭/临街侧用透光障子，私密侧用襖",
                  "分隔轨道与柱网对位，开启后不占房间净空"),
        taboos=("砌死墙分隔再贴障子纹样冒充可变",
                "障子用在需要隔音/防火的分隔上不报代价"),
        variants=("雪见障子（下部玻璃看庭）是借景变体",
                  "现代转译：推拉隔断+透光板，状态可变保留"),
        ai_use=("排房间关系时判断哪些分隔应可变；引擎只能表达"
                "固定墙时报 gap，不假装可变。"),
        sources=(_MACHIYA_GUIDE, _MACHIYA_FEATURES),
        parti_fields=(),
        capability="gap",
        gap_note=("无滑动分隔几何与可变状态建模；预设已把 shoji "
                  "列入 unsupported_traits 出声。"),
    ),
    StyleGene(
        id="machiya_materials",
        name_zh="土壁·杉·いぶし瓦材料分工",
        dimension="material",
        principle=("材料按部位分工且可呼吸：土壁（竹编+泥灰）调湿、"
                   "杉木格子与柱、桧木地板、いぶし瓦深灰屋面。色彩"
                   "是材料本色，不靠涂料模拟。"),
        guidance=("墙面灰泥/土壁暖灰，木作深杉色，屋面深灰三级明度",
                  "临街下部设駒寄せ（矮木栅）护墙，材料转换有构造理由",
                  "新材替换旧材时说明性能差异（调湿/防火）"),
        taboos=("高饱和涂料墙面冒充土壁",
                "未知材料静默换成默认材料"),
        variants=("西阵织屋等行业町家材料更讲究，逻辑不变",
                  "现代转译：硅藻土/木丝板代土壁，须明示"),
        ai_use=("选材按部位分工与呼吸性能判断；地域材料可替换但"
                "要说明替换的是哪一层逻辑。"),
        sources=(_MACHIYA_FEATURES, _MACHIYA_GUIDE),
        parti_fields=("materials", "material_roughness"),
        capability="expressed",
    ),
    StyleGene(
        id="wabi_weathering",
        name_zh="侘寂·做旧与留白",
        dimension="ornament",
        principle=("町家的装饰极少：美在材料老化、阴影层次与留白。"
                   "苔、木色变深、灰泥斑驳是时间层，不是破败；"
                   "新建筑做旧须克制，假古董比新更糟。"),
        guidance=("装饰密度低（预设 0.15），细部集中在格子与檐下",
                  "做旧只在贴地/檐下等真实风化位置（预设苔高 0.4m）",
                  "暖光（预设 2400K）打檐下与格子后，夜景靠透光不靠霓虹"),
        taboos=("满墙做旧贴图、均匀污渍冒充时间",
                "以装饰堆砌弥补空间逻辑缺失"),
        variants=("茶屋町家更素，商家町家临街稍华",
                  "现代转译：新材本色+真实风化预留，不预做旧"),
        ai_use=("收尾阶段判断做旧程度；默认克制，用户要新净时"
                "明说放弃时间层。"),
        sources=(_MACHIYA_FEATURES,),
        parti_fields=("weathering_moss_height_m",
                      "weathering_edge_wear", "ornament_density",
                      "lighting_wash_temp_k"),
        capability="partial",
        gap_note="做旧顶点色契约已有，UE 材质层未验收。",
    ),
)

