"""Culture genes for ando_concrete."""
from __future__ import annotations

from .types import StyleGene

_ANDO_FACADE = ("Studio Matrx《Tadao Ando's Façade Signature: Silky "
                "Off-Form Concrete and the Tie-Hole Grid》"
                "https://www.studiomatrx.org/guides/"
                "tadao-ando-facade-design")
_ANDO_CHURCH = ("Concrete Design《Formwork Joints at Church of "
                "the Light》https://www.concretedesignblog.com/posts/"
                "church-of-the-light-ibaraki-tadao-ando-formwork/")
_ANDO_WORKS = ("Studio Matrx《Tadao Ando》"
               "https://www.studiomatrx.org/architects/tadao-ando")

# Named for the preset it serves. "Ando" here means distilled from
# Tadao Ando's built work as design knowledge, not his endorsement
# and not a licence to copy signature forms (the cruciform slit
# above all) as decoration.

ANDO_CONCRETE_GENES = (
    StyleGene(
        id="enclosed_courtyard_void",
        name_zh="围合中庭·向内开放",
        dimension="spatial",
        principle=("对外封闭、对内开放：住吉长屋（1976）在狭长地块"
                   "中切出露天中庭，房间绕庭排布，日常动线必须穿过"
                   "庭院与天空相遇。庭院不是剩余空地而是住宅的"
                   "中心器官，光、雨、风经它进入。"),
        guidance=("外墙少开洞或不开洞，主要房间朝中庭开敞",
                  "中庭尺度克制（一间到一跨量级），是光井而非广场",
                  "动线穿庭而过时明确报出无遮蔽代价（雨天、寒冬）"),
        taboos=("中庭加盖成室内大厅仍宣称露天中庭成立",
                "把住吉式不便当作普适优点强加给所有住户"),
        variants=("美术馆式大中庭（光与动线组织）",
                  "现代转译：中庭加可开启屋盖，保留向内开放、"
                  "放弃淋雨动线，须明示取舍"),
        ai_use=("场地嘈杂/临街面差或用户要静谧内向空间时先定中庭"
                "再排房间；舒适代价摆给用户判断，不替他浪漫化。"),
        sources=(_ANDO_WORKS,),
        parti_fields=("symmetry", "symmetry_bias"),
        capability="partial",
        gap_note=("typology 有 courtyard 围合形制，但无露天动线、"
                  "朝庭开敞与外墙封闭的语义建模。"),
    ),
    StyleGene(
        id="pure_geometry_grid",
        name_zh="纯几何与网格秩序",
        dimension="spatial",
        principle=("平面与体量由方、圆、矩形等纯几何在网格上组合："
                   "光之教堂（1989）是三个约 5.9m 立方体串联，再由"
                   "一面 15° 斜墙切入打破正交。秩序先成立，偏离"
                   "才有意义——斜墙的可读性来自网格作参照。"),
        guidance=("体量先取整几何与整模数（预设 panel 模数 1.8m），"
                  "房间尺寸落网格约数",
                  "一处有理由的偏离（斜墙/切角）胜过处处微调",
                  "对称是秩序工具不是目的（预设 symmetry preferred、"
                  "bias 0.5，克制于古典的 0.9）"),
        taboos=("几何只剩外观方盒、平面尺寸任意小数",
                "无理由的斜切/错位冒充构成"),
        variants=("圆形/三角形母题体量（地中美术馆、亚洲大学"
                  "现代美术馆）",
                  "现代转译：网格统辖平面，体量可退台"),
        ai_use=("定体量时先选母题几何与网格，再决定唯一偏离点及"
                "理由；偏离无理由时删掉它。"),
        sources=(_ANDO_CHURCH, _ANDO_WORKS),
        parti_fields=("composition", "symmetry", "symmetry_bias",
                      "panel_joint_module_m"),
        capability="partial",
        gap_note="求解器无母题几何/网格吸附约束，composition 只是声明。",
    ),
    StyleGene(
        id="sequence_compression_release",
        name_zh="路径序列·压缩与释放",
        dimension="spatial",
        principle=("空间靠路径叙事：低矮幽暗的入口压缩、转折后"
                   "释放到高敞明亮的主空间，光与景在序列末端兑现。"
                   "这是时间性的设计，平面图上看不见，行走中成立。"),
        guidance=("入口段压低层高/收窄面宽，主空间在序列末端打开",
                  "转折处给一处光或景的预告，不一次给完",
                  "序列长度与建筑尺度成比例，小建筑一压一放即可"),
        taboos=("入口直通主空间、无压缩无转折仍宣称序列成立",
                "为叙事把日常动线绕到不便（住吉中庭是上限警示）"),
        variants=("美术馆长坡道序列（动线即展线）",
                  "住宅版：玄关压缩→中庭释放"),
        ai_use=("排平面时同时想行走顺序；引擎表达不了序列时在"
                "方案说明中写明并报 gap，不假装平面即体验。"),
        sources=(_ANDO_WORKS,),
        parti_fields=(),
        capability="gap",
        gap_note="Parti 无路径序列/压缩释放建模与评估。",
    ),
    StyleGene(
        id="flat_roof_slab",
        name_zh="平屋顶板与无檐收头",
        dimension="roof",
        principle=("屋顶退化为一块混凝土板：无出檐、无屋脊、无"
                   "女儿墙造型，墙面直上至板底收头。轮廓是几何体"
                   "的边，不是屋顶的形——与中式屋顶等级语言、古典"
                   "檐口线恰成对照。"),
        guidance=("平屋顶（预设 roof flat、eave 0），收头靠板厚与"
                  "阴影缝",
                  "屋面设备/排水避开轮廓边，不破坏几何体读法",
                  "采光靠中庭与切缝，不靠天窗堆砌"),
        taboos=("加出檐/坡顶/装饰女儿墙后仍宣称极简混凝土盒",
                "平屋顶排水坡度与防水代价不报"),
        variants=("屋顶庭院/水盘（板上再造一层自然）",
                  "现代转译：深色金属板收头，几何读法保留"),
        ai_use=("定屋面时先保几何轮廓；气候/防水迫使改形时说明"
                "与母题几何的取舍。"),
        sources=(_ANDO_CHURCH,),
        parti_fields=("roof", "eave_depth_m"),
        capability="partial",
        gap_note="massing 有平屋面面片，无板厚收头/阴影缝几何层。",
    ),
    StyleGene(
        id="wall_as_structure",
        name_zh="墙即结构·厚墙深洞",
        dimension="structure",
        principle=("混凝土墙同时是结构、围护与表面：光之教堂墙厚"
                   "约 38cm，洞口因此是深洞，光经深洞被塑形。"
                   "没有柱网与填充墙的分工，也没有贴面——墙的"
                   "厚度本身是设计参数。"),
        guidance=("承重墙厚取结构量级并让洞口深度可读（预设 "
                  "wall_reveal 0.5m、relief 0.3m 为深洞量级）",
                  "大跨度靠墙与板，不假装无柱大空间免费",
                  "保温/结露代价必须报：单层混凝土墙热工差，"
                  "现代项目多需内保温或夹心构造并说明表面变化"),
        taboos=("薄墙贴混凝土质感冒充厚墙深洞",
                "宣称清水混凝土墙热工/防水无代价"),
        variants=("夹心保温墙（表面仍清水，构造已变，须明示）",
                  "预制混凝土板墙（接缝逻辑随之改变）"),
        ai_use=("定结构体系时判断墙承重是否成立；热工代价与构造"
                "替换摆给用户，不静默。"),
        sources=(_ANDO_CHURCH, _ANDO_FACADE),
        parti_fields=("structure_exposure", "wall_reveal_depth_m",
                      "relief_depth_m"),
        capability="partial",
        gap_note="结构层 v0 是柱网模型，无承重墙/深洞构造层。",
    ),
    StyleGene(
        id="formwork_tiehole_grid",
        name_zh="模板分格与螺栓孔网格",
        dimension="facade",
        principle=("唯一的装饰是施工痕迹的秩序：模板板约 1.8×0.9m"
                   "（榻榻米比例），每板六个对拉螺栓孔（两列三行）"
                   "拆模后保留成均匀点阵。分格线与孔位是浇筑前"
                   "设计好的坐标系，洞口与之对位——光之教堂十字"
                   "缝正落在模板接缝上。"),
        guidance=("墙面尺寸取 1.8m 模数约数（预设 panel_joint "
                  "1.8m、缝宽 0.01m），避免零碎裁板",
                  "洞口边与分格线对位，孔阵不被洞口随机切断",
                  "孔是凹入的构造痕迹，尺度小而深，不做贴图圆点"),
        taboos=("螺栓孔当墙纸图案贴在任意材料上",
                "分格与洞口各行其是、孔阵被切得七零八落"),
        variants=("大模板/钢模板分格放大，模数逻辑不变",
                  "现代转译：只保留分格缝、封堵孔洞，须明示放弃"
                  "痕迹层"),
        ai_use=("排立面与洞口时先铺模数网格再放洞；引擎无孔阵"
                "几何时报 gap，不用贴图冒充。"),
        sources=(_ANDO_FACADE, _ANDO_CHURCH),
        parti_fields=("panel_joint_module_m",
                      "panel_joint_groove_m"),
        capability="gap",
        gap_note=("只有分格模数/缝宽字段，无模板分格与螺栓孔"
                  "几何；预设已把 formwork tie-hole grid 列入 "
                  "unsupported_traits 出声。"),
    ),
    StyleGene(
        id="slit_openings_low_wwr",
        name_zh="切缝洞口与低窗墙比",
        dimension="facade",
        principle=("开窗是切割而非排布：窄竖缝、横长缝、整面退后"
                   "的玻璃，洞口少而准，墙面保持完整。预设窗墙比"
                   "目标 0.18、窗宽 0.6/1.8m 两档、窗高 2.4m 落地"
                   "（sill 0）——光被当作稀缺材料分配。"),
        guidance=("每面墙洞口数量克制，先定光从哪来再切缝",
                  "缝宽取模数约数并与分格对位（见螺栓孔基因）",
                  "低窗墙比的采光/通风代价逐房间报，不靠加大玻璃"
                  "静默补救"),
        taboos=("满墙方窗排布冒充切缝逻辑",
                "暗房间无采光手段却排主要功能"),
        variants=("整面玻璃退在混凝土框后（框是主角）",
                  "现代转译：缝宽放大满足规范采光，须明示"),
        ai_use=("定洞口时按光的分配判断而非立面构图；规范采光"
                "不达标时报出并给放大/中庭等替代。"),
        sources=(_ANDO_CHURCH, _ANDO_FACADE),
        parti_fields=("window_ratio_target", "window_widths_m",
                      "window_height_m", "window_sill_m",
                      "opening_aspect_ratio"),
        capability="partial",
        gap_note="洞口字段已有，无切缝洞口几何与逐房间采光校验。",
    ),
    StyleGene(
        id="frameless_glass",
        name_zh="无框玻璃与消隐边界",
        dimension="facade",
        principle=("朝中庭/景观一侧玻璃尽量无框：结构框退到混凝土"
                   "之后，室内外只隔一层几乎不可见的面。消隐的"
                   "是边界，不是结构——玻璃的支撑与密封代价真实"
                   "存在。"),
        guidance=("玻璃面退在墙/板之后一线，框料藏入构造",
                  "大面玻璃只对中庭或私密景观，不对街道",
                  "热工/眩光/鸟撞代价随方案报出"),
        taboos=("粗框玻璃幕墙冒充无框消隐",
                "无框当作无构造、无代价宣称"),
        variants=("结构胶/点支式玻璃（构造外露是另一种逻辑）",
                  "现代转译：细框落地窗，消隐程度降级明示"),
        ai_use=("定朝庭/朝景面时判断消隐是否值得其代价；引擎无"
                "玻璃构造层时报 gap。"),
        sources=(_ANDO_WORKS,),
        parti_fields=("window_widths_m", "window_height_m"),
        capability="gap",
        gap_note=("无无框玻璃构造几何；预设已把 frameless glass "
                  "detail 列入 unsupported_traits 出声。"),
    ),
    StyleGene(
        id="geometric_motif_voids",
        name_zh="几何母题虚空（十字/圆/三角）",
        dimension="facade",
        principle=("墙或板上切出纯几何虚空——十字缝、圆洞、三角"
                   "切口——让光或景成为母题。光之教堂的十字不是"
                   "贴上的符号而是切穿 38cm 墙的缝，光本身构成"
                   "十字；母题成立靠切割与光，不靠造型描摹。"),
        guidance=("母题只用一处且与空间主轴/光向绑定",
                  "切口边与模板分格对位，尺度取整模数",
                  "宗教母题（十字）只用于相应功能，不作通用装饰"),
        taboos=("把十字缝复制到住宅/商业立面当安藤风格贴纸",
                "母题虚空切在非主轴墙面、无光无景只剩形状"),
        variants=("圆洞框景（借景而非光）",
                  "现代转译：矩形切缝代替具象母题，逻辑保留"),
        ai_use=("判断母题是否与功能/光向成立；不成立时明说放弃，"
                "不为风格识别硬加。"),
        sources=(_ANDO_CHURCH,),
        parti_fields=("emphasis",),
        capability="gap",
        gap_note=("无母题切口几何；预设已把 geometric motif voids "
                  "列入 unsupported_traits 出声。"),
    ),
    StyleGene(
        id="nature_water_sky",
        name_zh="自然元素入局（水·天·风）",
        dimension="spatial",
        principle=("水面、天空、风是建筑材料：水之教堂（1988）"
                   "十字立于水池、玻璃全开向自然；中庭把天引进"
                   "住宅。自然不是景观背景而被几何框定后进入"
                   "空间秩序。"),
        guidance=("水/天只经几何框（中庭、切缝、水盘边）进入，"
                  "框越克制自然越强",
                  "水面贴建筑边作反射面，不作远景装饰池",
                  "维护/蚊虫/结冰/防水代价随方案报"),
        taboos=("绿化堆砌冒充自然入局",
                "水景与建筑几何无关地摆在场地上"),
        variants=("屋顶水盘、坡地草坡屋面（地中美术馆式埋入）",
                  "现代转译：中庭单株植物+天光，维护量级降级明示"),
        ai_use=("场地有水/景/天空条件时判断哪种自然入局；无条件"
                "时不硬造水景。"),
        sources=(_ANDO_WORKS,),
        parti_fields=(),
        capability="gap",
        gap_note="Parti 无水体/景观元素与框景关系建模。",
    ),
    StyleGene(
        id="fair_faced_concrete",
        name_zh="清水混凝土·材料即表面",
        dimension="material",
        principle=("结构面即完成面：不粉刷、不贴砖，模板品质决定"
                   "表面品质。光滑如丝来自整条工法链（模板、水灰"
                   "比、振捣、养护），不是材料名称——普通混凝土"
                   "浇筑达不到这个表面，造价与工期代价真实。"),
        guidance=("墙/顶清水混凝土、地面抛光混凝土、点缀黑钢"
                  "（预设材料分工），色彩只剩灰阶与木/钢的本色",
                  "选清水即承诺工法与造价，方案中明示量级",
                  "未知材料不静默回退（与各站共同纪律）"),
        taboos=("涂料仿清水纹理冒充浇筑表面",
                "宣称清水混凝土便宜省工"),
        variants=("预制清水板（工厂品质、现场接缝）",
                  "现代转译：灰泥/微水泥代清水，表面逻辑降级明示"),
        ai_use=("选材时把工法/造价/碳排放代价与表面效果一起摆"
                "给用户；预算不成立时建议转译而非仿制。"),
        sources=(_ANDO_FACADE, _ANDO_CHURCH),
        parti_fields=("materials", "material_roughness"),
        capability="expressed",
    ),
    StyleGene(
        id="zero_ornament_shadow",
        name_zh="零装饰与阴影即装饰",
        dimension="ornament",
        principle=("装饰密度为零（预设 ornament 0、线脚 0）："
                  "墙面的全部事件是分格、孔阵、切缝与光影随时间"
                  "的移动。阴影是唯一会动的装饰，前提是光被"
                  "设计过——无光的极简只是空。"),
        guidance=("细部预算全投在分格/洞口/收头的精度上",
                  "一处光事件（切缝光斑/中庭天光）胜过满墙肌理",
                  "家具/陈设克制，空间留白是构图的一部分"),
        taboos=("零装饰变成零设计：无光事件、无分格秩序的空盒",
                "以装饰堆砌弥补空间与光的缺失"),
        variants=("木作/钢作一处暖色点缀（脚手板长椅式）",
                  "现代转译：保留零装饰，放宽家具色彩"),
        ai_use=("收尾时检查光事件是否成立；不成立先补光与分格，"
                "不加装饰。"),
        sources=(_ANDO_FACADE, _ANDO_WORKS),
        parti_fields=("ornament_density", "molding_complexity",
                      "lighting_wash_temp_k"),
        capability="partial",
        gap_note="密度字段已有，无光影事件模拟与评估；UE 光照未验收。",
    ),
)

