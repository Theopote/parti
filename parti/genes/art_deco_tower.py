"""Culture genes for art_deco_tower (WP-8, increment 72)."""
from __future__ import annotations

from .types import StyleGene

_DECO = ("Wikipedia《Art Deco》"
         "https://en.wikipedia.org/wiki/Art_Deco")
_DECO_CHRYSLER = ("Wikipedia《Chrysler Building》"
                  "https://en.wikipedia.org/wiki/Chrysler_Building")
_DECO_EMPIRE = ("Wikipedia《Empire State Building》"
                "https://en.wikipedia.org/wiki/Empire_State_Building")
_DECO_MIAMI = ("Wikipedia《Miami Beach Architectural District》"
               "https://en.wikipedia.org/wiki/"
               "Miami_Beach_Architectural_District")
_DECO_STREAM = ("Wikipedia《Streamline Moderne》"
                "https://en.wikipedia.org/wiki/Streamline_Moderne")
_DECO_ZONING = ("Wikipedia《1916 Zoning Resolution》"
                "https://en.wikipedia.org/wiki/1916_Zoning_Resolution")

# "Art Deco tower" here is the 1920s-30s skyscraper tradition
# whose massing was shaped as much by the 1916 New York zoning
# envelope (setbacks for light/air) as by taste: tripartite
# base/shaft/crown, vertical piers, narrow tall windows, a
# stepped crown, and geometric ornament concentrated at the
# lobby and crown. Streamline Moderne is its horizontal,
# machine-age sibling branch, named as a variant rather than
# blended in. Sunburst applique on a generic box -- the theme-
# park version -- is the opposite of the logic recorded here.

ART_DECO_TOWER_GENES = (
    StyleGene(
        id="zoning_setback_envelope",
        name_zh="退台信封·区划法塑造的形体",
        dimension="spatial",
        principle=("1916 年纽约区划法为街道采光通风设退台信封："
                   "临街墙高受限、其上逐层收分退台，塔楼轮廓"
                   "先是法规与采光的产物，其次才是造型。退台"
                   "深度与街道宽度、朝向一起定，不是阶梯装饰。"),
        guidance=("先定街道退距与退台起始高度再排塔身平面",
                  "每次收分对应真实楼层/露台，不做假退台贴面",
                  "退台露台的用途与排水和收分一起设计"),
        taboos=("立面画阶梯线条冒充退台、平面从未收分",
                "无街道无采光理由的任意阶梯造型",
                "退台只做正立面、侧面仍是直墙压街"),
        variants=("纽约式区划退台（克莱斯勒/帝国大厦）",
                  "迈阿密海滩低层版（退台弱、三段式与檐口为主）",
                  "现代转译：日照信封求解，须报法规依据"),
        ai_use=("高层临街先画退台信封再定塔身；引擎预设不驱动"
                "逐层收分时明示，形体层退台须另行声明。"),
        sources=(_DECO_ZONING, _DECO_EMPIRE),
        parti_fields=("composition", "tripartite_ratio",
                      "base_plinth_height_m"),
        capability="partial",
        gap_note=("预设三段式只分基座/塔身/塔冠比例，逐层收分"
                  "退台未由预设驱动（StyleDNA 无退台参数）；"
                  "形体层可用 podium_tower/stepped_terrace 或"
                  "多盒退台表达，须另行声明，不以腰线冒充退台。"),
    ),
    StyleGene(
        id="tripartite_tower_order",
        name_zh="三段式·基座塔身塔冠",
        dimension="spatial",
        principle=("塔楼借古典柱式三段：基座贴街道尺度（零售/"
                   "门厅层高与开窗更大）、塔身是重复标准层、"
                   "塔冠收分并集中装饰与灯光。三段比例随高度"
                   "变化，塔身越长、基座与塔冠越要克制。"),
        guidance=("基座高度与街道尺度对应，不照搬比例数字",
                  "塔身开间重复成系统，变化只在基座与塔冠",
                  "塔冠收分与退台/设备层一起定，不悬空造型"),
        taboos=("全楼同一开窗同一线脚、无基座无塔冠",
                "基座占半楼高、塔身被压成装饰带",
                "塔冠只贴一圈纹样、形体不收分"),
        variants=("纽约摩天楼三段（基座裙房+塔身+阶梯塔冠）",
                  "迈阿密低层三段（基座/标准层/檐口带）",
                  "现代转译：裙房塔楼原型，须报比例依据"),
        ai_use=("定塔楼先分三段比例再排开间；引擎三段比例已"
                "消费时核对分区边界真落在楼层上。"),
        sources=(_DECO, _DECO_CHRYSLER),
        parti_fields=("composition", "tripartite_ratio",
                      "base_plinth_height_m"),
        capability="expressed",
        gap_note="",
    ),
    StyleGene(
        id="lobby_ritual_sequence",
        name_zh="门厅仪式·街道到电梯的序列",
        dimension="spatial",
        principle=("装饰艺术塔楼的室内重心是门厅：街道—雨棚—"
                   "高门洞—大理石/金属门厅—电梯厅的压缩与释放"
                   "序列，材质与灯光在此最浓，标准层反而克制。"
                   "门厅是公共仪式空间，不是放大版走廊。"),
        guidance=("入口轴线与电梯厅对位，序列有压缩有释放",
                  "贵重材料集中门厅与电梯厅，标准层从简",
                  "门洞高度与基座层高对应，不做小门大楼"),
        taboos=("入口只是塔身开间里的一扇普通门",
                "门厅贴满纹样却无空间序列与层高变化",
                "复古主题乐园式门厅与办公平面无关"),
        variants=("纽约塔楼大理石门厅+金属电梯门",
                  "迈阿密酒店门厅（室内外过渡、庭院衔接）",
                  "现代转译：共享大堂，须报序列与材料分工"),
        ai_use=("排首层先定入口—门厅—电梯序列再分功能；引擎"
                "只声明入口强调时明示室内序列未建。"),
        sources=(_DECO_CHRYSLER, _DECO),
        parti_fields=("lighting_accent_targets", "ornament_nodes",
                      "base_plinth_height_m"),
        capability="partial",
        gap_note=("预设以入口灯光强调与阶梯门洞锚点声明门厅"
                  "仪式，但室内门厅/电梯厅序列未建（室内后置），"
                  "不冒充已生成门厅空间。"),
    ),
    StyleGene(
        id="stepped_crown_silhouette",
        name_zh="阶梯塔冠·天际线轮廓",
        dimension="roof",
        principle=("塔冠是天际线签名：逐层收分的阶梯轮廓、尖塔"
                   "或放射状收尾把设备层与退台收成可识别的"
                   "剪影，夜里靠灯光再确认一次。轮廓先于纹样，"
                   "远观读的是收分节奏不是细节。"),
        guidance=("收分级数与塔身高度对应，级差读得出来",
                  "塔冠形体与退台/设备层同构，不另贴帽子",
                  "尖塔/收尾只在轴线与结构允许处出现"),
        taboos=("平屋顶贴阶梯山花薄片冒充塔冠收分",
                "塔冠轮廓与塔身开间毫无关系",
                "每栋都加尖塔、天际线变成主题乐园"),
        variants=("克莱斯勒式弧形阶梯尖塔",
                  "帝国大厦式退台塔冠+系泊桅杆",
                  "迈阿密式檐口带+小塔楼收尾（低层分支）"),
        ai_use=("定塔冠先画剪影收分再谈纹样；引擎无塔冠轮廓"
                "几何时报 capability_gap，不用檐口线脚冒充。"),
        sources=(_DECO_CHRYSLER, _DECO_EMPIRE),
        parti_fields=(),
        capability="gap",
        gap_note=("unsupported trait 'stepped crown and spire "
                  "silhouette'：无阶梯塔冠/尖塔轮廓几何，"
                  "平屋顶+檐口不冒充塔冠收分。"),
    ),
    StyleGene(
        id="steel_frame_masonry_skin",
        name_zh="钢框架与石材表皮·装饰与结构",
        dimension="structure",
        principle=("塔楼是钢框架承重、石材/砖表皮围护：竖向壁柱"
                   "对应柱列、窗间墙对应梁与防火分隔，装饰集中"
                   "在柱头/檐口/门洞等节点。表皮不承重但须诚实"
                   "表达框架节奏，假柱贴皮与真壁柱是两回事。"),
        guidance=("壁柱间距与结构柱网/开间模数对位",
                  "石材分格与楼层/开间对应，接缝成系统",
                  "装饰密度随高度与节点变化，塔身克制"),
        taboos=("承重墙平面贴竖线条冒充框架壁柱",
                "石材贴皮分格与开间楼层无关",
                "满墙浮雕、框架节奏被纹样淹没"),
        variants=("纽约石灰岩/砖表皮+钢框架",
                  "迈阿密灰泥表皮+混凝土框架（低层分支）",
                  "现代转译：幕墙竖梃对应柱列，须明示替换"),
        ai_use=("排立面先落柱网模数再分壁柱与窗；引擎柱为"
                "声明参数时明示非结构计算。"),
        sources=(_DECO_EMPIRE, _DECO),
        parti_fields=("structure_exposure", "column_shape",
                      "corner_treatment"),
        capability="partial",
        gap_note=("预设以 concealed 框架+方柱+实心转角壁柱声明"
                  "表皮逻辑，但无钢框架求解与壁柱几何发射"
                  "保证，非结构计算。"),
    ),
    StyleGene(
        id="vertical_pier_rhythm",
        name_zh="竖向壁柱·开间韵律与竖向性",
        dimension="facade",
        principle=("竖向性是塔楼立面的组织原则：壁柱连续上升、"
                   "窗在柱间成竖带、水平线脚只在分段处出现，"
                   "眼睛被引向塔冠。开间韵律（宽窄交替）与"
                   "转角实墙收口让重复不单调。"),
        guidance=("壁柱连续跨层，水平划分只在三段边界",
                  "开间宽窄成韵律图案重复，不逐间随意",
                  "转角以实墙/壁柱收口，不做转角玻璃"),
        taboos=("每层一条腰线把竖向切成水平条纹",
                "竖线条贴皮与开间/柱网无关",
                "转角落地玻璃与壁柱逻辑自相矛盾"),
        variants=("纽约式密壁柱竖带窗",
                  "迈阿密式壁柱+水平檐口带（竖横并置）",
                  "现代转译：竖梃幕墙，须报模数与柱列关系"),
        ai_use=("定立面先定壁柱模数与韵律再开窗；引擎韵律"
                "开间已消费时核对转角收口。"),
        sources=(_DECO, _DECO_EMPIRE),
        parti_fields=("rhythm_pattern", "relief_depth_m",
                      "emphasis"),
        capability="expressed",
        gap_note="",
    ),
    StyleGene(
        id="narrow_tall_windows",
        name_zh="窄高窗·深洞口与金属窗扇",
        dimension="facade",
        principle=("标准层窗是柱间窄高洞口：宽受开间限制、高"
                   "争取采光，洞口退深形成阴影、金属窗扇细"
                   "分格。窗墙比克制（石材表皮为主），大玻璃"
                   "幕墙是另一套逻辑。"),
        guidance=("窗宽与开间模数匹配，窗高与层高对应",
                  "洞口退深与表皮厚度一致，阴影真实",
                  "窗扇分格细而竖向，不做整块大玻璃"),
        taboos=("整面玻璃幕墙贴竖线条冒充窄高窗",
                "窗洞浅贴、退深只靠深色描边",
                "窗墙比照搬现代办公楼、表皮消失"),
        variants=("纽约式钢窗扇窄高窗",
                  "迈阿密式遮阳眉+窄窗（气候分支）",
                  "现代转译：高性能窄窗，须报采光与能耗依据"),
        ai_use=("定窗先核开间与退深再定窗墙比；引擎无金属窗扇"
                "分格几何时明示只声明洞口。"),
        sources=(_DECO_EMPIRE, _DECO_MIAMI),
        parti_fields=("window_widths_m", "window_height_m",
                      "wall_reveal_depth_m",
                      "opening_aspect_ratio"),
        capability="partial",
        gap_note=("预设窄窗宽/高窗/深洞口已设，但金属窗扇细"
                  "分格与遮阳眉几何未建，只声明洞口尺寸。"),
    ),
    StyleGene(
        id="streamline_variant",
        name_zh="流线型变体·机器时代的水平分支",
        dimension="facade",
        principle=("1930 年代流线型是装饰艺术的水平分支：圆角"
                   "转角、水平速度线、舷窗式洞口，灵感来自"
                   "交通工具的空气动力学。它与竖向塔楼是两条"
                   "分支，混搭须有理由，不能既竖又横地贴符号。"),
        guidance=("选流线型先定水平组织与圆角转角，再谈纹样",
                  "速度线与檐口/窗带同构，不另贴线条",
                  "低层交通/商业建筑优先，高层塔楼慎用"),
        taboos=("竖向塔楼贴水平速度线只为复古感",
                "圆角只做贴面、平面仍是直角盒子",
                "舷窗洞口与室内功能无关"),
        variants=("迈阿密流线型酒店（圆角+水平带）",
                  "交通建筑流线型（车站/加油站分支）",
                  "现代转译：圆角体量，须报构造与造价代价"),
        ai_use=("任务书提流线型先确认分支再改参数；本预设为"
                "竖向分支时明示流线型未表达。"),
        sources=(_DECO_STREAM, _DECO_MIAMI),
        parti_fields=("emphasis", "corner_treatment",
                      "rhythm_pattern"),
        capability="partial",
        gap_note=("本预设是竖向塔楼分支（emphasis 0.9/实心转角"
                  "壁柱），流线型水平线条与圆角转角未由本预设"
                  "表达；选用须改参数并明示分支，不混搭贴皮。"),
    ),
    StyleGene(
        id="stone_metal_palette",
        name_zh="石材与金属·材料系统",
        dimension="material",
        principle=("材料分工明确：石灰岩/砖作塔身表皮、大理石"
                   "与古铜/镍金属作门厅与门窗、陶土/金属作塔冠"
                   "收尾。材料诚实指分格与构造真实，仿石贴皮"
                   "与金属色涂料冒充是两回事。"),
        guidance=("材料按部位分工：表皮/门厅/塔冠各有系统",
                  "石材分格模数与开间楼层对位",
                  "金属用在门/格栅/灯具等触摸节点"),
        taboos=("全楼一种仿石涂料无部位分工",
                "金属色贴膜冒充古铜格栅",
                "贵重材料满铺塔身、门厅反而简陋"),
        variants=("纽约石灰岩+砖+不锈钢塔冠",
                  "迈阿密灰泥+彩色陶土饰件（气候分支）",
                  "现代转译：干挂石材，须报分格与维护"),
        ai_use=("配材料先定部位分工与分格模数再选色；引擎"
                "材料只是槽位名时明示无质感验证。"),
        sources=(_DECO_CHRYSLER, _DECO_MIAMI),
        parti_fields=("materials", "panel_joint_module_m",
                      "panel_joint_groove_m"),
        capability="partial",
        gap_note=("预设材料槽位与石材分格模数已设，但无材质"
                  "后端，质感与耐久未经真机渲染验收。"),
    ),
    StyleGene(
        id="night_lighting_crown",
        name_zh="夜景灯光·塔冠与门厅的暖光",
        dimension="material",
        principle=("装饰艺术塔楼为夜景设计：塔冠洗墙、门厅透光、"
                   "竖向光带强化轮廓，暖色光与石材/金属呼应。"
                   "灯光是构图的一部分，不是建成后加的彩灯；"
                   "克制与分级先于亮度。"),
        guidance=("塔冠与入口为灯光等级最高处，塔身克制",
                  "色温与材料呼应，暖光配石材金属",
                  "光带沿壁柱/收分走，不另画图案"),
        taboos=("全楼均匀洗墙、塔冠与塔身同亮",
                "彩色追逐灯把塔楼变广告牌",
                "灯光图案与形体无关、只为夜景照片"),
        variants=("纽约塔冠泛光（克莱斯勒式）",
                  "迈阿密霓虹招牌分支（商业街语境）",
                  "现代转译：低眩光洗墙，须报光污染约束"),
        ai_use=("定灯光先分等级再定色温；引擎无灯光后端时"
                "明示色温只是声明，未经夜景验收。"),
        sources=(_DECO_CHRYSLER, _DECO),
        parti_fields=("lighting_wash_temp_k",
                      "lighting_accent_targets"),
        capability="partial",
        gap_note=("预设暖色洗墙色温与入口/立面强调已声明，但"
                  "无灯光后端与夜景渲染验收。"),
    ),
    StyleGene(
        id="sunburst_chevron_bands",
        name_zh="放射纹与锯齿纹饰带·几何纹样系统",
        dimension="ornament",
        principle=("几何纹样（放射纹、锯齿纹、阶梯纹）是系统"
                   "不是贴纸：集中在门洞、檐口、塔冠与窗间墙"
                   "节点，尺度随观看距离分级，题材与建筑"
                   "功能/时代意象（速度、机器、阳光）对应。"),
        guidance=("纹样集中节点，塔身大面素面",
                  "纹样尺度分级：远观轮廓、近观细节",
                  "题材与功能对应，不乱拼异域符号"),
        taboos=("满墙放射纹贴图冒充装饰系统",
                "纹样贴在玻璃幕墙上与构造无关",
                "复古主题乐园式纹样拼贴"),
        variants=("纽约石雕/陶土饰带",
                  "迈阿密灰泥浮雕带+彩色饰件",
                  "现代转译：节点构件几何化，图案从简"),
        ai_use=("定纹样先定节点与等级再定密度；引擎无纹样"
                "几何时报 capability_gap，不用贴图冒充。"),
        sources=(_DECO, _DECO_MIAMI),
        parti_fields=(),
        capability="gap",
        gap_note=("unsupported trait 'sunburst and chevron "
                  "ornament bands'：无放射纹/锯齿纹饰带几何，"
                  "装饰密度参数不冒充纹样。"),
    ),
    StyleGene(
        id="metal_grille_relief_sculpture",
        name_zh="金属格栅与浮雕·门厅的工艺节点",
        dimension="ornament",
        principle=("门厅的金属格栅、电梯门、浮雕壁画与鹰翼/太阳"
                   "放射雕塑是工艺与象征的集中点：格栅兼通风"
                   "与分隔，浮雕讲企业/城市叙事，位置在入口"
                   "与塔冠节点。它们是订制工艺，不是批量贴件。"),
        guidance=("格栅与通风/分隔功能合一，不做假格栅",
                  "浮雕题材与建筑叙事对应，位置在节点",
                  "雕塑只在入口/塔冠，数量克制"),
        taboos=("假格栅贴在实墙上无空气路径",
                "浮雕壁画贴图冒充石雕工艺",
                "鹰翼雕塑作通用复古贴纸到处贴"),
        variants=("纽约古铜格栅+大理石浮雕门厅",
                  "迈阿密灰泥浮雕+金属招牌分支",
                  "现代转译：订制金属构件，须报工艺与造价"),
        ai_use=("需要格栅浮雕先定节点与功能；引擎无格栅/雕塑"
                "几何时报 capability_gap，不用贴图冒充。"),
        sources=(_DECO_CHRYSLER, _DECO),
        parti_fields=(),
        capability="gap",
        gap_note=("unsupported trait 'metal grille lobby and "
                  "relief sculpture'：无金属格栅门厅/浮雕壁画/"
                  "鹰翼太阳放射雕塑几何。"),
    ),
)
