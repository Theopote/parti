"""Culture genes for nordic_timber."""
from __future__ import annotations

from .types import StyleGene

_NORDIC_LAFT = ("Tyngdekraft《Log building in Norway / history of "
                "log building》https://tyngdekraft.com/en/"
                "log-building/blog/history-of-log-building")
_NORDIC_FALU = ("Smithsonian Magazine《Why Are All Swedish "
                "Cottages Painted Red?》2020 "
                "https://www.smithsonianmag.com/travel/"
                "why-are-all-swedish-cottages-painted-red-"
                "180975914/")
_NORDIC_TURF = ("Wikipedia《Sod roof》"
                "https://en.wikipedia.org/wiki/sod_roofs")
_NORDIC_LIGHT = ("LivingLifeOne《Designing with Cold in Mind — "
                 "Sweden Guide》https://livinglifeone.com/"
                 "sweden-guide/")
_NORDIC_STABBUR = ("Nordge《Stabbur, the Norwegian breadbasket》"
                   "https://www.nordge.fr/en/"
                   "inspirations-scandinavie/traditions/"
                   "stabbur-le-grenier-norvegien/")
_NORDIC_SAUNA = ("UNESCO 2020 列入人类非物质文化遗产代表作名录"
                 "的芬兰桑拿文化（综述见 "
                 "https://ruvarowellness.com/w/index.php?"
                 "title=Finnish_sauna_culture&oldid=4762）")

# "Nordic" is not one style either: Norwegian laft log valleys,
# Swedish Falu-red boarded farms, Finnish hirsi + sauna, Icelandic
# turf and Danish half-timber diverge legitimately, and the Alpine
# chalet the preset keywords also match is a different culture
# (stone base, shallow-pitch wide eaves, balcony galleries). This
# set serves the nordic_timber preset; variants name the branches.

NORDIC_TIMBER_GENES = (
    StyleGene(
        id="compact_heat_core",
        name_zh="紧凑体量与热核心",
        dimension="spatial",
        principle=("寒冷长冬的第一性原理是少散热：体量紧凑、"
                   "表面积/体积比低，炉灶/壁炉居中作热核心，"
                   "烟囱走屋脊附近少弯折。早期 årestue 是中央"
                   "明火+屋顶排烟，后演变为中央砌体炉体。"
                   "预设 composition plain、emphasis -0.2 的"
                   "克制体量与此一致。"),
        guidance=("主体量规整紧凑，翼部/凸窗每加一处都报"
                  "散热与造价代价",
                  "热核心居中、主要房间绕核心排，服务空间作"
                  "北侧缓冲带",
                  "hybrid 编译已为 nordic_timber 生成砌体烟囱，"
                  "位置应与平面热核心对位而非只作立面符号"),
        taboos=("摊大饼式平面+四处凸窗仍宣称北欧节能",
                "烟囱贴在山墙外侧作装饰、室内无热核心"),
        variants=("现代转译：紧凑体量+热泵/地暖，热核心改为"
                  "设备与竖井核心，紧凑逻辑保留",
                  "夏季别墅（hytte/mökki）可更开敞，须明示"
                  "是季节性使用而非常住热工逻辑"),
        ai_use=("定体量时先算紧凑度与核心位置，再谈造型；"
                "用户要大玻璃摊开平面时把热工代价摆明。"),
        sources=(_NORDIC_LIGHT, _NORDIC_LAFT),
        parti_fields=("composition", "emphasis", "symmetry_bias"),
        capability="partial",
        gap_note=("无表面积/体积比与热工评估，平面求解器不"
                  "认识热核心；烟囱几何与平面核心未对位校验。"),
    ),
    StyleGene(
        id="low_sun_south_light",
        name_zh="低太阳角·南向采光",
        dimension="spatial",
        principle=("高纬度冬日太阳极低（斯德哥尔摩冬至正午约"
                   "7°、夏至约 55°）：南向大窗在冬季是采暖"
                   "设备、夏季靠檐口遮阳，北向小窗只取漫射"
                   "光。朝向先于窗墙比——北墙 40% 玻璃只会"
                   "更冷更暗。"),
        guidance=("主要房间与大玻璃朝南至西南，北向收小并"
                  "放服务空间",
                  "南向檐深按冬夏太阳角差判断：放进低冬阳、"
                  "挡住高夏阳",
                  "室内浅色木面反光是采光系统的一部分，"
                  "不是装修偏好"),
        taboos=("四面等窗墙比、主房间朝北再靠加大玻璃补救",
                "把南向大玻璃照搬到低纬度/炎热气候不报"
                "过热代价"),
        variants=("极昼/极夜地区朝向逻辑弱化，景观与避风"
                  "优先，须明示",
                  "现代转译：三玻低辐射+高得热系数南窗，"
                  "朝向逻辑保留、构造已变"),
        ai_use=("排平面先定朝向与房间面宽；预设已设朝向"
                "分化（南 0.42/北 0.15，增量 52），纬度或"
                "气候不同时主动调整并说明。"),
        sources=(_NORDIC_LIGHT,),
        parti_fields=("wwr_by_orientation",
                      "window_ratio_target", "eave_depth_m"),
        capability="partial",
        gap_note=("预设已设 wwr_by_orientation（南 0.42/"
                  "东 0.28/西 0.30/北 0.15，均值 0.2875 "
                  "近目标 0.30，增量 52 补 station 6 照出"
                  "的缺口）；仍无日照/采光模拟验收，数值"
                  "为瑞典中部量级示意、非模拟结论。"),
    ),
    StyleGene(
        id="tun_farmstead_cluster",
        name_zh="农庄组团·tun 与 stabbur",
        dimension="spatial",
        principle=("传统挪威农庄不是一栋大房子，而是绕院心"
                   "（tun）的一组小建筑：主屋、畜棚、"
                   "stabbur（柱上粮仓，防鼠防潮、兼财富"
                   "象征）、桑拿/作坊各司其职。分栋本身是"
                   "防火、防潮与功能分工的结论。"),
        guidance=("附属功能优先分栋成小体量绕院组织，不全塞"
                  "进主体量",
                  "stabbur 抬离地面（柱+防鼠石帽）是构造逻辑，"
                  "转译时保留抬升与通风间隙",
                  "组团朝向顺地形与避风，不强求轴线对称"),
        taboos=("一栋巨型主体量+贴 stabbur 造型的车库冒充"
                "农庄组团",
                "把 stabbur 只当装饰小屋、不报其储藏与防潮"
                "逻辑"),
        variants=("瑞典/芬兰农庄组团构成不同（红板仓、桑拿"
                  "临水），逐地命名不混用",
                  "现代转译：主屋+独立桑拿/客舍小栋，组团"
                  "逻辑保留"),
        ai_use=("用地允许时先问分栋还是合栋；引擎无组团"
                "形制时报 gap，不用单体量冒充。"),
        sources=(_NORDIC_STABBUR, _NORDIC_LAFT),
        parti_fields=("composition",),
        capability="gap",
        gap_note=("masterplan 无 tun 农庄组团形制，无 stabbur"
                  "抬升储藏体量类型。"),
    ),
    StyleGene(
        id="entry_airlock_sauna",
        name_zh="门斗气闸与桑拿程序",
        dimension="spatial",
        principle=("入口不是一道门而是一道气闸：vindfang 门斗"
                   "存雪具、换鞋、挡冷风直灌。芬兰桑拿是"
                   "程序核心而非奢侈品——2020 年列入 UNESCO"
                   "非遗，传统 savusauna 烟熏桑拿为独立原木"
                   "小栋，löyly 蒸汽与降温（湖/雪）成套。"),
        guidance=("入口设门斗过渡，冷风不直达起居空间",
                  "桑拿按程序排：更衣/淋浴/桑拿/降温动线"
                  "成套，临水或临院",
                  "烟熏桑拿与电热桑拿是两种构造与体验，"
                  "选用须明示"),
        taboos=("大门直开起居室、雪具无处放仍宣称北欧生活",
                "把桑拿塞进卫生间角落当设备、不给降温与"
                "更衣程序"),
        variants=("挪威/瑞典项目桑拿权重低，门斗与柴房/"
                  "雪具间优先",
                  "现代转译：门斗兼 mudroom，桑拿独立小栋"
                  "临水"),
        ai_use=("排程序时把门斗与桑拿当房间排（面积、"
                "动线、朝向），引擎无此程序语义时报 gap。"),
        sources=(_NORDIC_SAUNA, _NORDIC_LIGHT),
        parti_fields=(),
        capability="gap",
        gap_note=("平面程序无门斗气闸与桑拿房间类型，"
                  "无桑拿热工/防水构造层。"),
    ),
    StyleGene(
        id="steep_snow_gable",
        name_zh="陡坡双坡顶与雪",
        dimension="roof",
        principle=("陡坡双坡顶是雪与雨的结论：预设 38° 双坡、"
                   "出檐 0.45m。坡度、屋面材料与雪的去向"
                   "（滑落还是滞留保温）须成套判断——入口与"
                   "人行道上方滑雪是事故不是风情。"),
        guidance=("坡度取陡坡量级（预设 38°），山墙朝向与"
                  "主立面关系先定",
                  "出檐保护木墙面，檐下滴水线离开墙脚",
                  "入口避开屋面滑雪面或设挡雪，方案中明示"
                  "雪的去向"),
        taboos=("缓坡/平顶贴木皮冒充北欧，不报雪载与排水",
                "把阿尔卑斯 chalet 的浅坡大挑檐与阳台廊"
                "混进来仍称 nordic"),
        variants=("沿海多雨区更陡更重檐，内陆多雪区重雪载",
                  "现代转译：立边金属屋面（预设 standing_"
                  "seam_grey）替木瓦/石板，坡度逻辑保留"),
        ai_use=("定屋面时坡度/出檐/材料/雪去向一起判，"
                "并核对当地雪载是否允许所选坡度。"),
        sources=(_NORDIC_TURF, _NORDIC_LAFT),
        parti_fields=("roof", "roof_pitch_deg", "eave_depth_m",
                      "materials"),
        capability="partial",
        gap_note=("massing 有陡坡双坡面片，无雪载/滑雪评估、"
                  "挡雪构造与檐口细部后端。"),
    ),
    StyleGene(
        id="turf_birchbark_roof",
        name_zh="草皮屋顶·桦树皮防水",
        dimension="roof",
        principle=("torvtak 草皮顶的防水层不是草而是多层桦树"
                   "皮（neve），草皮（约 15cm、约 250kg/m²）"
                   "压住桦树皮、保温并以自重压紧原木墙。"
                   "19 世纪末前是挪威乡间原木房最常见屋顶，"
                   "寿命约 30 年需重铺。"),
        guidance=("草皮顶只配缓坡与能承重的结构，重量与"
                  "维护周期随方案报",
                  "檐口挡土木（torvstokk）与排水是构造组成，"
                  "不是装饰边",
                  "现代转译用防水卷材+排水层替桦树皮须明示"
                  "构造已变"),
        taboos=("陡坡顶贴绿色贴图冒充草皮顶",
                "宣称草皮顶免维护、不用报 250kg/m² 量级"
                "荷载"),
        variants=("冰岛/法罗草皮墙屋一体（另一分支）",
                  "现代转译：景天/草皮绿化屋面，生态逻辑"
                  "保留、桦树皮构造降级明示"),
        ai_use=("用户要草皮顶时先核坡度与结构承重；引擎"
                "无此屋面系统时报 gap，不用绿色材质冒充。"),
        sources=(_NORDIC_TURF,),
        parti_fields=("roof", "materials"),
        capability="gap",
        gap_note=("无草皮/桦树皮屋面系统、荷载与排水建模；"
                  "预设屋面为立边金属。"),
    ),
    StyleGene(
        id="laft_log_walls",
        name_zh="原木叠墙 laft·角部咬合",
        dimension="structure",
        principle=("挪威 laft（芬兰 hirsi）是水平原木逐层叠"
                   "砌、角部刻槽咬合（nov）、纵槽填苔密封的"
                   "承重墙系统，墙自重锁紧节点、无需钉子；"
                   "维京时代传入、中世纪起为挪威民居主流"
                   "数百年。墙即结构即保温即立面，三者不可"
                   "拆。"),
        guidance=("原木墙的水平层理与角部出头是构造痕迹，"
                  "转译时保留层理节奏",
                  "墙脚原木（sill）抬离地面排水，木材不直接"
                  "触土",
                  "原木干缩沉降影响门窗洞口与层高，现代项目"
                  "须报沉降处理"),
        taboos=("框架墙贴半圆木皮冒充 laft 承重墙",
                "把美式 log cabin 的圆木出头造型当北欧"
                "原样照搬不加区分"),
        variants=("瑞典 timmer 多外覆竖板（见板墙基因），"
                  "原木不外露",
                  "现代转译：胶合木/ CLT 实木墙，层理与角部"
                  "逻辑保留、沉降问题降级明示"),
        ai_use=("定结构时先判真原木、板覆原木还是现代实木"
                "转译；引擎无原木墙时报 gap，不用贴图冒充。"),
        sources=(_NORDIC_LAFT,),
        parti_fields=("structure_exposure", "materials"),
        capability="gap",
        gap_note=("结构层 v0 是柱网模型，无原木叠墙/角部"
                  "咬合/沉降建模；预设 timber_cladding 是"
                  "覆板不是原木墙。"),
    ),
    StyleGene(
        id="raised_stone_plinth",
        name_zh="石基座抬升·木不触土",
        dimension="structure",
        principle=("木建筑寿命的第一条是干：石基座/石墩把"
                   "木墙脚抬离地面与积雪，防潮、防腐、通风。"
                   "stabbur 的柱上抬升是同一逻辑的极端版。"
                   "预设基座 0.45m（增量 52 补 station 6 "
                   "照出的缺口）。"),
        guidance=("墙脚抬升量级按积雪与地形判断，基座材料"
                  "与木墙分明",
                  "坡地用石墩/矮墙顺地形，不大挖大填硬做"
                  "平台",
                  "基座通风间隙与排水随方案报，不封死"),
        taboos=("木墙直接落地、墙脚埋进土或积雪线以下",
                "整片混凝土地坪冒充石基座不报构造差异"),
        variants=("沿海石基座更高防浪溅与风雨",
                  "现代转译：混凝土条基+防潮层，抬升逻辑"
                  "保留、材料明示"),
        ai_use=("定剖面时先定墙脚标高与基座，再排平面；"
                "预设 0.45m 是积雪/溅水线量级，坡地与"
                "沿海主动调整并说明。"),
        sources=(_NORDIC_STABBUR, _NORDIC_LAFT),
        parti_fields=("base_plinth_height_m", "materials"),
        capability="partial",
        gap_note=("预设 base_plinth_height_m 0.45（增量 "
                  "52）；仍无石墩/通风间隙几何与防潮评估，"
                  "massing 无基座几何、apply_style 照报 "
                  "capability_gap。"),
    ),
    StyleGene(
        id="vertical_board_rhythm",
        name_zh="竖板墙节奏·压条板",
        dimension="facade",
        principle=("瑞典/挪威板覆木屋的立面节奏来自竖向板材"
                   "本身：宽板+压条（locklist）或企口板逐块"
                   "拼，板宽即模数，阴影缝随日照移动。预设"
                   "unsupported_traits 明示 vertical board "
                   "rhythm 未支持，与本基因对应。"),
        guidance=("板宽取实木板量级并与窗宽/开间对位，压条"
                  "节奏全立面一致",
                  "转角与窗边收口板是构造收边，不是贴饰线脚",
                  "板墙方向（竖/横）按地区与建筑类型选，"
                  "不混搭"),
        taboos=("光滑墙面贴竖线贴图冒充板墙节奏",
                "板宽随意缩放成巨型面板仍称乡土板墙"),
        variants=("挪威沿海横板（weatherboard）分支",
                  "现代转译：预制木挂板/纤维水泥竖板，"
                  "节奏保留、材料明示"),
        ai_use=("做立面时把板宽当模数排窗与转角；引擎无"
                "板墙几何时报 gap（预设已声明此缺口）。"),
        sources=(_NORDIC_FALU, _NORDIC_LAFT),
        parti_fields=("rhythm_pattern", "panel_joint_module_m",
                      "relief_depth_m"),
        capability="gap",
        gap_note=("预设 unsupported_traits: vertical board "
                  "rhythm；无板材拼缝/压条几何后端，"
                  "relief_depth_m 0.05 不是板墙。"),
    ),
    StyleGene(
        id="small_paned_deep_windows",
        name_zh="小格窗与深窗洞",
        dimension="facade",
        principle=("传统北欧窗小而分格：玻璃昂贵、热损失大，"
                   "小格（spröjs）既是构造也是立面比例；"
                   "深窗洞来自厚墙。预设窗宽 0.9/1.5/1.8m、"
                   "窗台 0.6m、窗高 1.8m、窗墙比 0.30 是"
                   "现代放大版，须与传统小窗区分。"),
        guidance=("窗宽取预设量级并与板墙模数/开间对位",
                  "窗框与墙面色彩关系（白框配红墙等）成套"
                  "判断",
                  "大玻璃只给南向与景观面，其余面收小并报"
                  "热工理由"),
        taboos=("四面落地玻璃仍宣称传统北欧木屋",
                "假分格贴在整块玻璃上冒充小格窗构造"),
        variants=("现代北欧大玻璃分支（景观小屋）与传统"
                  "小窗是两种逻辑，不可混称",
                  "丹麦/瑞典城镇木屋窗比例更规整接近古典"),
        ai_use=("排窗时先定朝向分化与模数对位；用大玻璃"
                "时明示是现代分支。"),
        sources=(_NORDIC_LIGHT, _NORDIC_FALU),
        parti_fields=("window_ratio_target", "window_widths_m",
                      "window_sill_m", "window_height_m"),
        capability="expressed",
    ),
    StyleGene(
        id="falu_red_weathering_wood",
        name_zh="Falu 红与木材风化",
        dimension="material",
        principle=("瑞典红木屋的 Falu 红来自法伦铜矿的铁氧化"
                   "物副产品，面粉+亚麻籽油调制，17 世纪先"
                   "是仿红砖的富贵色、19 世纪普及乡间；"
                   "它透气护木、老化粉化可直接刷覆重涂。"
                   "颜色是工业副产品+社会等级+护木功能三者"
                   "叠加，不是天生乡土。"),
        guidance=("红墙配白窗框/转角是成套关系，单改墙色"
                  "不算成立",
                  "裸木银灰风化、焦油黑、Falu 红是三条合法"
                  "路线，按地区与维护意愿选",
                  "涂料维护周期与重涂方式随方案报"),
        taboos=("把 Falu 红当通用北欧色刷遍挪威/冰岛项目"
                "不分地区",
                "塑料感亮红漆冒充矿物颜料的哑光粉化质感"),
        variants=("挪威沿海白漆木屋、内陆焦油/裸木分支",
                  "芬兰红（punamulta）同源不同名，逐地命名"),
        ai_use=("定材料时先问地区分支再定色；预设只有"
                "timber_cladding 通用名，方案须点名具体"
                "路线。"),
        sources=(_NORDIC_FALU,),
        parti_fields=("materials", "weathering_rain_streak",
                      "weathering_edge_wear"),
        capability="partial",
        gap_note=("材料调色板只有 timber_cladding 通用名，"
                  "无 Falu 红/焦油/银灰风化路线与粉化老化"
                  "建模。"),
    ),
    StyleGene(
        id="restrained_craft_ornament",
        name_zh="克制装饰·工艺在构造处",
        dimension="ornament",
        principle=("北欧民居装饰克制（预设 ornament_density "
                   "0.05）：雕刻集中在门框、stabbur 廊柱、"
                   "山墙封檐板等构造节点，是工艺与财富的"
                   "点状宣示，不是满墙纹样。龙头与木雕是"
                   "板式教堂（stavkirke）的语言，不属于"
                   "民居。"),
        guidance=("装饰只落在门、檐口、廊柱等节点，密度"
                  "保持低位",
                  "封檐板/窗套的线型来自锯木工艺，不贴"
                  "古典线脚",
                  "室内浅色木面与织物是氛围层，与外立面"
                  "克制成套"),
        taboos=("把板式教堂龙头/多层陡顶搬到住宅冒充北欧",
                "满墙雕花+克制宣称并存"),
        variants=("瑞典达拉纳等地区门框雕刻更繁，属地区"
                  "分支须点名",
                  "现代转译：零装饰靠板墙节奏与比例，"
                  "克制逻辑保留"),
        ai_use=("定装饰时先问节点在哪；无节点理由的装饰"
                "直接删，不靠密度参数凑氛围。"),
        sources=(_NORDIC_STABBUR, _NORDIC_LAFT),
        parti_fields=("ornament_density", "relief_depth_m",
                      "molding_complexity"),
        capability="partial",
        gap_note=("密度/浮雕字段已有，无门框雕刻/封檐板"
                  "线型几何后端。"),
    ),
)


