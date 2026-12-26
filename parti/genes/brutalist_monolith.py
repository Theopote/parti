"""Culture genes for brutalist_monolith (WP-8, increment 73)."""
from __future__ import annotations

from .types import StyleGene

_BRUT = ("Wikipedia《Brutalist architecture》"
         "https://en.wikipedia.org/wiki/Brutalist_architecture")
_BRUT_UNITE = ("Wikipedia《Unité d'habitation》"
               "https://en.wikipedia.org/wiki/"
               "Unit%C3%A9_d%27habitation")
_BRUT_ROBIN = ("Wikipedia《Robin Hood Gardens》"
               "https://en.wikipedia.org/wiki/Robin_Hood_Gardens")
_BRUT_BARBICAN = ("Wikipedia《Barbican Estate》"
                  "https://en.wikipedia.org/wiki/Barbican_Estate")
_BRUT_BOSTON = ("Wikipedia《Boston City Hall》"
                "https://en.wikipedia.org/wiki/Boston_City_Hall")
_BRUT_TRELLICK = ("Wikipedia《Trellick Tower》"
                  "https://en.wikipedia.org/wiki/Trellick_Tower")

# "Brutalist monolith" here is the 1950s-70s social-housing and
# civic megastructure tradition: repeated dwelling units stacked
# at urban scale, beton brut (raw board-formed concrete left
# unfinished), deep recessed openings, cantilevered volumes, a
# public ground or roof layer, and sculptural external service
# cores. It is NOT ando_concrete: Ando's smooth fair-faced
# concrete serves minimalist contemplation at house/museum
# scale, while brutalism's rough formwork concrete serves
# collective housing and civic programmes at megastructure
# scale. Concrete-look cladding on a generic box -- the
# dystopian-filter version -- is the opposite of the logic
# recorded here. Adopted: unit repetition plus public-layer
# logic and material honesty. Adapted: megastructure scale must
# report its street relationship and daylight, never sold as
# beauty through oppression. Rejected: concrete veneer, ruin
# aesthetics, dystopian narrative, quantified claims without
# simulation.

BRUTALIST_MONOLITH_GENES = (
    StyleGene(
        id="repeated_unit_megastructure",
        name_zh="巨构尺度·重复单元的集体逻辑",
        dimension="spatial",
        principle=("粗野主义的尺度来自集体程序：社会住宅/市政"
                   "巨构把重复居住单元叠成城市尺度的体量，单元"
                   "模数决定开间、层高与立面网格。巨构不是把"
                   "小房子放大，重复是社会组织方式而非纹理。"),
        guidance=("先定居住单元模数再叠体量，网格与单元对位",
                  "重复中以服务核/公共层打断，不无限复制",
                  "体量长度与街道/采光一起报，不以压迫感为美"),
        taboos=("通用盒子贴混凝土皮冒充巨构",
                "重复单元与平面户型毫无关系",
                "以尺度压迫感本身当作设计价值"),
        variants=("马赛公寓式板式巨构（单元+公共层）",
                  "巴比肯式台地巨构群（住宅+文化公共层）",
                  "现代转译：模块化住宅，须报单元与公共配比"),
        ai_use=("定体量先排单元模数与公共层再谈造型；引擎网格"
                "构图与韵律已消费时核对单元对位。"),
        sources=(_BRUT, _BRUT_UNITE),
        parti_fields=("composition", "rhythm_pattern", "emphasis"),
        capability="expressed",
        gap_note="",
    ),
    StyleGene(
        id="social_housing_public_ground",
        name_zh="社会住宅·公共层与街道层",
        dimension="spatial",
        principle=("巨构的社会承诺落在公共层：底层架空或街道层"
                   "商业/社区、中间层公共走廊、屋顶花园，把"
                   "集体生活从单元里拿出来共享。公共层缺席的"
                   "巨构只剩尺度，社会逻辑即告失效。"),
        guidance=("公共层位置与街道/入口关系先定再排单元",
                  "街道层界面报采光与步行关系，不做封闭基座",
                  "公共配比写进任务书，不靠渲染图暗示"),
        taboos=("巨构底层是封闭停车基座却称社会住宅",
                "公共层只在效果图里有、平面无此功能",
                "以反乌托邦叙事代替公共程序设计"),
        variants=("马赛公寓中间层商业街+屋顶花园",
                  "Robin Hood Gardens 空中街道与绿地庭院",
                  "现代转译：社区公共层，须报运营与配比依据"),
        ai_use=("排平面先定公共层与街道关系再分单元；引擎只"
                "声明抬高基座时明示公共功能未建。"),
        sources=(_BRUT_UNITE, _BRUT_ROBIN),
        parti_fields=("base_plinth_height_m", "composition"),
        capability="partial",
        gap_note=("预设以抬高基座与网格构图声明街道层关系，但"
                  "公共层/街道层功能与室内序列未建（室内后置），"
                  "不冒充已生成公共空间；巨构尺度须另报街道"
                  "关系与采光。"),
    ),
    StyleGene(
        id="streets_in_the_sky_service_cores",
        name_zh="空中街道·外置雕塑服务核",
        dimension="spatial",
        principle=("楼梯/电梯塔外置成雕塑性服务核，空中街道"
                   "（宽走廊连廊）把入户变成街道生活：服务核"
                   "是立面与天际线的重音，位置由疏散与单元"
                   "分组决定，不是贴在盒子外的混凝土塔。"),
        guidance=("服务核位置先满足疏散与单元分组再塑形",
                  "空中街道宽度按社交空间定，不按走廊下限",
                  "服务核与主体量材料/构造关系交代清楚"),
        taboos=("假楼梯塔贴皮、内部并无楼梯电梯",
                "空中街道只剩窄走廊却称街道生活",
                "服务核位置与疏散距离无关"),
        variants=("Trellick Tower 独立服务塔+连桥",
                  "Robin Hood Gardens 空中街道入户",
                  "现代转译：外置核心筒，须报疏散与造价代价"),
        ai_use=("需要服务核/空中街道先定疏散与分组；引擎无此"
                "几何时报 capability_gap，不用体量贴块冒充。"),
        sources=(_BRUT_TRELLICK, _BRUT_ROBIN),
        parti_fields=(),
        capability="gap",
        gap_note=("unsupported trait 'external sculptural service "
                  "cores and streets in the sky'：无外置雕塑"
                  "服务核/空中街道连廊几何，主体量不冒充。"),
    ),
    StyleGene(
        id="flat_roof_public_terrace",
        name_zh="平屋顶·屋顶公共层",
        dimension="roof",
        principle=("平屋顶在巨构里是公共层而非收尾：屋顶花园、"
                   "跑道、幼儿园把地面还给集体。女儿墙与设备"
                   "体量按同一混凝土逻辑塑形，屋顶轮廓读的"
                   "是公共程序与服务核，不是坡顶符号。"),
        guidance=("屋顶用途先定再排设备与女儿墙",
                  "屋顶公共层与服务核直达关系交代清楚",
                  "排水与防水构造与平屋顶一起设计"),
        taboos=("平屋顶只做设备堆场却称屋顶花园",
                "女儿墙贴薄片冒充混凝土体量",
                "屋顶公共层无直达交通"),
        variants=("马赛公寓屋顶花园+跑道",
                  "巴比肯台地屋顶平台群",
                  "现代转译：屋顶共享层，须报荷载与运营"),
        ai_use=("定屋顶先定公共用途再谈轮廓；引擎只声明平屋顶"
                "时明示屋顶公共层未建。"),
        sources=(_BRUT_UNITE, _BRUT_BARBICAN),
        parti_fields=("roof",),
        capability="partial",
        gap_note=("预设声明平屋顶，但屋顶花园/公共设施与女儿墙"
                  "体量几何未建，不冒充已生成屋顶公共层。"),
    ),
    StyleGene(
        id="cantilever_transfer_megastructure",
        name_zh="悬挑体量·转移结构",
        dimension="structure",
        principle=("巨构的悬挑与倒阶梯体量来自转移结构：上部"
                   "单元层层出挑、底层退让还给街道，或市政厅"
                   "式倒金字塔把公共层压在下方。悬挑深度由"
                   "结构跨度与街道退让共同决定，不是造型贴块。"),
        guidance=("悬挑先算结构转移路径再定出挑深度",
                  "出挑与街道退让/采光收益一起报",
                  "转移梁/桁架位置与公共层净高对位"),
        taboos=("无结构路径的悬空体量贴块",
                "悬挑只做正立面、侧面构造交代不清",
                "以悬挑压迫感为美、不报街道采光代价"),
        variants=("波士顿市政厅倒阶梯悬挑",
                  "社会住宅层层出挑阳台带",
                  "现代转译：转移桁架，须报结构与造价依据"),
        ai_use=("需要悬挑先定转移结构与街道关系；引擎无此几何"
                "时报 capability_gap，不用体量错位冒充。"),
        sources=(_BRUT_BOSTON, _BRUT),
        parti_fields=(),
        capability="gap",
        gap_note=("unsupported trait 'megastructure cantilever "
                  "and transfer structure'：无巨构悬挑/转移"
                  "结构几何与求解，体量错位不冒充悬挑。"),
    ),
    StyleGene(
        id="deep_recessed_openings",
        name_zh="深凹窗洞·低窗墙比与厚墙阴影",
        dimension="facade",
        principle=("窗是厚混凝土墙上的深洞：洞口退深形成强阴影"
                   "网格，窗墙比克制，阳台/凹廊与窗洞同构。"
                   "深洞口同时是遮阳与构造（墙厚/预制单元），"
                   "描边阴影与真退深是两回事。"),
        guidance=("洞口退深与墙厚/单元构造一致，阴影真实",
                  "窗宽与单元开间模数匹配，成网格重复",
                  "窗墙比克制，大玻璃幕墙是另一套逻辑"),
        taboos=("整面玻璃幕墙贴混凝土框冒充深洞口",
                "洞口浅贴、退深只靠深色描边",
                "窗洞位置与单元户型无关"),
        variants=("马赛公寓深阳台洞口网格",
                  "巴比肯粗犷混凝土窗洞+木窗扇",
                  "现代转译：深洞口遮阳，须报采光依据"),
        ai_use=("定窗先核开间模数与退深再定窗墙比；引擎深洞口"
                "已消费时核对阴影与墙厚关系。"),
        sources=(_BRUT_UNITE, _BRUT_BARBICAN),
        parti_fields=("wall_reveal_depth_m", "window_widths_m",
                      "window_height_m", "shading_type"),
        capability="expressed",
        gap_note="",
    ),
    StyleGene(
        id="repeated_bay_relief_grid",
        name_zh="重复开间·深浮雕网格",
        dimension="facade",
        principle=("立面秩序来自单元重复：开间网格、阳台凹凸、"
                   "预制构件接缝共同形成深浮雕，水平带与竖向"
                   "服务核互相打断。浮雕深度是构造深度，"
                   "表面纹理贴图替代不了。"),
        guidance=("开间韵律与单元模数对位，重复成系统",
                  "浮雕深度与阳台/凹廊构造对应",
                  "接缝模数与预制构件尺寸一致"),
        taboos=("浮雕只靠贴图法线、体量仍是平盒子",
                "开间韵律与户型模数无关",
                "满墙随机凹凸冒充单元重复"),
        variants=("社会住宅阳台带深浮雕网格",
                  "市政巨构预制构件格构立面",
                  "现代转译：模块化立面，须报构件模数"),
        ai_use=("定立面先定单元模数与浮雕深度再开窗；引擎只"
                "声明韵律浮雕时明示阳台几何未建。"),
        sources=(_BRUT, _BRUT_BOSTON),
        parti_fields=("rhythm_pattern", "relief_depth_m",
                      "panel_joint_module_m"),
        capability="partial",
        gap_note=("预设开间韵律/浮雕深度/接缝模数已设，但阳台"
                  "凹廊与预制单元几何未建，只声明网格参数。"),
    ),
    StyleGene(
        id="horizontal_mass_emphasis",
        name_zh="水平延展·体量分段",
        dimension="facade",
        principle=("板式巨构以水平延展组织：长条体量、水平阳台"
                   "带与分段错动把重复单元收成可读的段落，"
                   "转角实墙收口。水平性服务于街道界面与"
                   "单元采光，不是把楼拉长贴横线。"),
        guidance=("体量分段与服务核/公共层位置对应",
                  "水平带与楼层/阳台构造同构，不另贴线条",
                  "长体量对街道的采光影响随分段一起报"),
        taboos=("竖向塔楼贴水平线条冒充板式巨构",
                "体量无限延展、无分段无服务核打断",
                "转角落地玻璃与实墙网格自相矛盾"),
        variants=("板式社会住宅水平阳台带",
                  "台地巨构水平平台分段",
                  "现代转译：长条模块体量，须报街道关系"),
        ai_use=("定体量先定分段与服务核再谈水平带；引擎只声明"
                "水平 emphasis 时明示分段几何未驱动。"),
        sources=(_BRUT_ROBIN, _BRUT),
        parti_fields=("emphasis", "corner_treatment",
                      "molding_complexity"),
        capability="partial",
        gap_note=("预设水平 emphasis 与实心转角已声明，但体量"
                  "分段/错动未由预设驱动，形体层须另行声明，"
                  "不以水平线条冒充板式巨构。"),
    ),
    StyleGene(
        id="beton_brut_honesty",
        name_zh="béton brut·材料诚实",
        dimension="material",
        principle=("béton brut 是拆模后不加修饰的粗混凝土：模板"
                   "痕迹、浇筑分层与材料本身即完成面，诚实"
                   "指构造与表面一致。与安藤清水混凝土的精致"
                   "光面/冥想氛围不同，粗野主义的粗糙来自"
                   "集体建造的经济与直接。"),
        guidance=("材料按构造分工：主体混凝土/窗扇/公共层各异",
                  "分格模数与浇筑/预制单元对位",
                  "粗糙度服务于尺度阅读，不做废墟滤镜"),
        taboos=("混凝土贴皮/涂料仿粗面冒充 béton brut",
                "把安藤式光面清水混凝土当粗野主义",
                "材料粗糙只为反乌托邦氛围照片"),
        variants=("马赛公寓粗模板混凝土+彩色阳台面",
                  "巴比肯凿毛混凝土+木/玻璃窗扇",
                  "现代转译：低碳混凝土，须报碳排与维护依据"),
        ai_use=("配材料先定构造分工与分格模数再选面层；引擎"
                "材料只是槽位名时明示无质感验证。"),
        sources=(_BRUT, _BRUT_UNITE),
        parti_fields=("materials", "material_roughness",
                      "panel_joint_module_m"),
        capability="partial",
        gap_note=("预设材料槽位/高粗糙度/接缝模数已设，但无材质"
                  "后端，粗模板质感与耐久未经真机渲染验收；"
                  "混凝土贴皮拒绝。"),
    ),
    StyleGene(
        id="board_formed_texture",
        name_zh="模板木纹·拉杆孔肌理",
        dimension="material",
        principle=("模板木纹与对拉螺杆孔是浇筑工艺的直接记录："
                   "木纹方向、板缝与拉杆孔网格随模板系统走，"
                   "尺度与浇筑分段对应。它是工艺痕迹不是"
                   "装饰图案，贴图木纹与真模板面是两回事。"),
        guidance=("木纹方向与模板排布/浇筑分段对应",
                  "拉杆孔网格与模板模数一致，不随机撒点",
                  "肌理尺度随观看距离与体量尺度分级"),
        taboos=("木纹贴图贴在任意盒子上冒充模板面",
                "拉杆孔作装饰圆点随机分布",
                "肌理与浇筑分段/接缝互相矛盾"),
        variants=("粗锯木模板面（早期粗野主义）",
                  "光面模板+拉杆孔网格（后期市政巨构）",
                  "现代转译：预制模板肌理，须报工艺依据"),
        ai_use=("需要模板肌理先定模板系统与分段；引擎无肌理"
                "几何时报 capability_gap，不用贴图冒充。"),
        sources=(_BRUT, _BRUT_BARBICAN),
        parti_fields=(),
        capability="gap",
        gap_note=("unsupported trait 'board-formed formwork "
                  "texture and tie holes'：无模板木纹/拉杆孔"
                  "肌理几何，粗糙度参数不冒充工艺痕迹。"),
    ),
    StyleGene(
        id="weathering_rain_streaks",
        name_zh="做旧·雨痕与时间痕迹",
        dimension="ornament",
        principle=("混凝土的时间痕迹（雨痕、泛碱、边角磨损）是"
                   "排水与维护的记录：滴水线、坡度与接缝决定"
                   "痕迹走向。做旧是构造逻辑的副产品，废墟"
                   "美学滤镜把维护失败浪漫化，与本套逻辑相反。"),
        guidance=("雨痕走向与滴水/排水构造对应",
                  "做旧强度与朝向/暴露程度分级",
                  "维护策略与做旧预期一起写明"),
        taboos=("均匀脏污贴图冒充时间痕迹",
                "废墟美学滤镜掩盖排水构造缺失",
                "新建筑预做破败只为氛围"),
        variants=("雨痕分明的市政巨构立面",
                  "维护良好、痕迹克制的巴比肯式混凝土",
                  "现代转译：耐久设计，须报维护周期"),
        ai_use=("定做旧先定排水与维护再定强度；引擎无做旧后端"
                "时明示雨痕只是声明，未经渲染验收。"),
        sources=(_BRUT, _BRUT_BARBICAN),
        parti_fields=("weathering_rain_streak",
                      "weathering_edge_wear",
                      "weathering_moss_height_m"),
        capability="partial",
        gap_note=("预设雨痕/边角磨损/青苔高度已声明，但无做旧"
                  "后端与渲染验收；废墟美学滤镜拒绝。"),
    ),
    StyleGene(
        id="no_ornament_sculptural_mass",
        name_zh="无装饰·雕塑性体量即装饰",
        dimension="ornament",
        principle=("粗野主义拒绝附加装饰：雕塑性来自体量本身"
                   "（服务核、悬挑、深洞口网格与混凝土塑形），"
                   "线脚与纹样退场。无装饰不是无设计，体量"
                   "比例与浮雕深度承担全部表达。"),
        guidance=("表达集中体量/洞口/服务核，不加纹样",
                  "线脚克制到构造收口，不做装饰带",
                  "雕塑性与结构/程序对应，不悬空塑形"),
        taboos=("混凝土盒子贴纹样冒充粗野主义",
                "无装饰等于无比例无分段的平盒子",
                "雕塑体量与结构程序无关"),
        variants=("市政巨构雕塑性混凝土体量",
                  "社会住宅深网格立面（装饰退场）",
                  "现代转译：体量表达，须报程序依据"),
        ai_use=("定表达先定体量与浮雕再谈收口；引擎只声明低"
                "线脚与浮雕深度时明示雕塑构件未建。"),
        sources=(_BRUT_BOSTON, _BRUT),
        parti_fields=("molding_complexity", "relief_depth_m",
                      "ornament_density"),
        capability="partial",
        gap_note=("预设零装饰密度/低线脚/深浮雕已声明，但雕塑性"
                  "预制构件与混凝土浮雕几何未建，只声明参数。"),
    ),
)
