"""Style culture genes — design knowledge the AI architect calls on.

Increment 43 (2026-12-25, Navi): a style is not only a parameter
preset (``parti/style.py`` StyleDNA). Behind the parameters sits a
culture: where the forms come from, what spatial logic they serve,
which proportions and details are conventional, what is taboo, and
where the variants legitimately diverge. This module records that
layer as typed, sourced entries the AI architect can consult while
designing — guidance for judgement, not a template that decides.

Stations: Chinese (中式, increment 43), Kyoto machiya
(京都町家, increment 46), classical (古典, increment 47),
ando_concrete (清水混凝土, increment 48) and
mediterranean_villa (地中海/托斯卡纳, increment 49),
nordic_timber (北欧木屋, increment 50) and high_tech
(高技派, increment 51 — the last preset station; plain has
no style and gets no genes). Chinese was distilled from FormaCraft's Chinese
building work (Theopote/FormaCraft_Mod @ d0b90f0, docs cited per
gene). FormaCraft speaks in Minecraft blocks; Parti speaks in metres
and UE geometry. What transfers is the *logic* — its three-layer
split （风格 / 单体类型 / 群落布局）, its roof-form distinctions, its
courtyard organisation, and its discipline that an unknown variant
is refused by name rather than silently degraded, and that a
block-level approximation is never sold as historical restoration.
What does not transfer is any block count: proportions here are
stated as ratios/ranges for the AI to apply at real scale.

Honesty contract, same as the rest of Parti: every gene names how
much of it the current engine can actually express
(``expressed`` / ``partial`` / ``gap``). A ``gap`` gene is design
knowledge the AI may reason with and must surface as a
capability_gap if a design leans on it — never fake it with a
texture or a renamed preset. ``gene_brief`` renders the entries
into the compact text an LLM architect reads; if a character
budget forces omission, omitted genes are named, not dropped
silently.
"""
from __future__ import annotations

from dataclasses import dataclass, fields

from .style import StyleDNA

DIMENSIONS = ("spatial", "roof", "structure", "facade", "material",
              "ornament")
CAPABILITIES = ("expressed", "partial", "gap")

_FC_PLAN = ("FormaCraft docs/architecture/"
            "CHINESE_ARCHITECTURE_DEVELOPMENT_PLAN.md")
_FC_HALL = "FormaCraft docs/architecture/CHINESE_HALL_ACCEPTANCE.md"
_FC_COURTYARD = ("FormaCraft docs/architecture/"
                 "CHINESE_COURTYARD_ACCEPTANCE.md")
_DPM_ROOF = "故宫博物院《紫禁城宫殿屋顶式样》dpm.org.cn/building/talk/223583"


@dataclass(frozen=True)
class StyleGene:
    """One culture gene: principle, conventions, taboos, variants.

    ``guidance`` holds proportion/detail conventions as ranges or
    ratios the AI applies with judgement; ``taboos`` are the moves
    that break the culture's logic (not mere taste); ``variants``
    name legitimate divergences so the AI does not flatten regional
    or era differences into one "Chinese style". ``ai_use`` states
    when to invoke the gene and what decision stays with the AI.
    ``parti_fields`` maps the gene onto StyleDNA fields that exist
    today (validated); ``capability``/``gap_note`` state plainly
    what the engine cannot yet do.
    """
    id: str
    name_zh: str
    dimension: str
    principle: str
    guidance: tuple
    taboos: tuple
    variants: tuple
    ai_use: str
    sources: tuple
    parti_fields: tuple = ()
    capability: str = "gap"
    gap_note: str = ""


CHINESE_GENES = (
    StyleGene(
        id="axis_courtyard",
        name_zh="轴线与院落组织",
        dimension="spatial",
        principle=("礼制与家族秩序外化为空间：中轴对称、主房居北朝南、"
                   "厢房分列两侧、门楼在轴线入口，院落是围合出的"
                   "露天房间而非建筑之间的剩余空地。FormaCraft 三层"
                   "模型把这层归为群落布局，与单体类型、风格分开。"),
        guidance=("一进院落四体围合：正房/左右厢房/门楼，各房朝院内"
                  "开门，屋脊平行入口立面",
                  "轴线路径门楼→院心→正房保持通畅净空，院心留露天",
                  "主次靠位置与屋型分级，不靠放大装饰"),
        taboos=("把院落当停车场式剩余空间、建筑各自朝外开门",
                "轴线被子体或回廊切断仍宣称院落成立",
                "以一座大殿冒充寺庙/院落群落"),
        variants=("多进院（纵深递进、等级递增）",
                  "园林式自由布局（轴线让位于游线与借景，与礼制院落"
                  "是两种逻辑，不可混用同一套规则）",
                  "江南民居小天井（围合更紧、采光通风优先）"),
        ai_use=("做群落/院落类方案时先定轴线与主次，再放单体；"
                "单体方案只借对称与朝向，不硬套院落。是否礼制轴线"
                "还是园林游线由 AI 按用途判断并说明。"),
        sources=(_FC_PLAN, _FC_COURTYARD),
        parti_fields=("symmetry", "symmetry_bias"),
        capability="partial",
        gap_note=("masterplan 有 courtyard_complex 布局与轴线，但"
                  "正房/厢房/门楼的礼制分级与朝院开门未建模；"
                  "单体平面无院落围合。"),
    ),
    StyleGene(
        id="south_orientation",
        name_zh="南向采光与朝向",
        dimension="spatial",
        principle=("坐北朝南是气候与礼制共同的结论：南面迎光纳阳、"
                   "北面少开洞御寒，东西面控制西晒。朝向先于立面"
                   "构图决定开窗多少。"),
        guidance=("南向窗墙比显著高于北向（neo_chinese 预设南 0.48 / "
                  "北 0.22 / 东西 0.30，是量级示意非定式）",
                  "主要房间占南向面宽，服务空间让到北侧"),
        taboos=("四面等窗墙比、把主房间放到北向再靠加大玻璃补救",),
        variants=("南方湿热地区加大出檐与通风洞口，北向亦可开窗",
                  "临街/景观面可与南向冲突，须显式取舍不静默"),
        ai_use=("定平面时先排朝向与房间面宽，再谈立面；与场地街道/"
                "景观冲突时把取舍摆给用户。"),
        sources=(_FC_COURTYARD, "Parti docs/site-context.md"),
        parti_fields=("wwr_by_orientation", "window_ratio_target"),
        capability="expressed",
    ),
    StyleGene(
        id="roof_hierarchy",
        name_zh="屋顶形制与等级",
        dimension="roof",
        principle=("屋顶是中式建筑的等级语言：庑殿>歇山>悬山>硬山"
                   "（官式序位），形式本身携带身份信息，不是四种"
                   "可互换的造型。FormaCraft 四型逐一实现并区分："
                   "硬山止于山墙、悬山端部外挑、歇山端坡+上部山墙、"
                   "庑殿四坡无山墙。"),
        guidance=("选型先问建筑身份与用途，再问好看：民居/厢房硬山、"
                  "重要单体歇山、最高等级庑殿",
                  "院落内主房屋型高于厢房，形成可读的主次",
                  "屋脊平行入口立面，脊向即建筑的朝向声明"),
        taboos=("给普通民居/附属房上庑殿顶冒充等级",
                "未知屋型静默降级成别的屋顶（FormaCraft 与 Parti "
                "共同纪律：点名拒绝或报 capability_gap）"),
        variants=("重檐（副檐环带）用于更高等级或楼阁",
                  "攒尖用于亭阁塔的收分顶点",
                  "江南民居硬山+马头墙是地域变体，不是官式降级"),
        ai_use=("AI 按用途与主次选屋型并说明等级理由；引擎不支持的"
                "形制必须报 gap，不许用 hip 冒充歇山。"),
        sources=(_FC_PLAN, _DPM_ROOF),
        parti_fields=("roof", "roof_pitch_deg", "ridge_ornament"),
        capability="partial",
        gap_note=("StyleDNA 屋顶枚举只有 flat/gable/hip：hip 近似"
                  "庑殿、gable 近似硬山/悬山，歇山与攒尖无枚举、"
                  "重檐无几何层。"),
    ),
    StyleGene(
        id="roof_curve_eave",
        name_zh="举折曲面、出檐与翘角",
        dimension="roof",
        principle=("屋面下缓上陡的凹曲（举折）与深出檐、角部起翘"
                   "共同构成中式屋顶的轻盈感：出檐护墙遮阳，曲面"
                   "把排水与轮廓合一。FormaCraft 以归一化坡程幂函数"
                   "近似曲率并明示不是历史举折算法。"),
        guidance=("出檐深度与墙高成比例（neo_chinese 1.8m 为现代"
                  "转译量级），檐下形成连续阴影带",
                  "曲率克制：下缓上陡可读即可，翘角只在歇山/庑殿"
                  "四角渐变抬升，不做孤立装饰块"),
        taboos=("直坡大平板冒充中式屋面",
                "翘角脱离屋面结构单独贴角饰",
                "出檐深到压暗室内却不报采光代价"),
        variants=("北方官式曲面平缓庄重，南方民居翘角更飞扬",
                  "现代转译可只保留出檐阴影、放弃曲面，须明示取舍"),
        ai_use=("定屋面时同时报出檐的采光/遮阳代价；曲率与翘角"
                "强度由 AI 按地域气质选，不套固定值。"),
        sources=(_FC_PLAN, _FC_HALL),
        parti_fields=("eave_depth_m", "roof_curve_concavity"),
        capability="partial",
        gap_note=("举折公式已在 geometry 验证、massing 面片仍平面；"
                  "翘角无参数。neo_chinese 已把举折列入 "
                  "unsupported_traits 出声。"),
    ),
    StyleGene(
        id="bay_grid",
        name_zh="开间柱网",
        dimension="structure",
        principle=("木构逻辑：柱网先行，墙是填充。面阔以开间计数"
                   "（奇数开间、明间居中最大），柱位决定门窗位置——"
                   "窗只占柱间、不切柱。FormaCraft 契约：总尺寸与"
                   "开间冲突必须报告，不无提示改用户尺寸。"),
        guidance=("开间数取奇数，入口占明间；柱距均匀量化、每开间"
                  "留净空",
                  "立面节奏 A-B-A-B-A 与开间对位，不另 invent 节奏"),
        taboos=("窗洞切穿柱位", "偶数开间导致入口偏心却不声明",
                "尺寸与开间冲突时静默改尺寸"),
        variants=("减柱造/移柱造（内部抽柱换大空间，辽金做法）",
                  "现代转译保留柱网节奏、墙体可为玻璃"),
        ai_use=("排平面与立面时先定开间数与柱距，再放门窗；冲突"
                "时报出并给选项。"),
        sources=(_FC_PLAN,),
        parti_fields=("rhythm_pattern", "panel_joint_module_m",
                      "structure_exposure"),
        capability="partial",
        gap_note=("结构层 v0 有规则柱网与洞口-柱线冲突点名，但柱网"
                  "尚不反约束平面求解，开间计数未进程序层。"),
    ),
    StyleGene(
        id="dougong_bracket",
        name_zh="斗拱铺作与檐下承托",
        dimension="structure",
        principle=("斗拱是结构与装饰的合一：层层出跳把屋檐荷载"
                   "收回柱头，同时形成檐下最密的阴影层次。时代越"
                   "早铺作越大越真承重，晚期趋装饰。FormaCraft "
                   "做紧凑柱顶承托并明示不对应历史铺作层数。"),
        guidance=("承托只出现在柱头与檐口之间，止于屋面以下、"
                  "不穿出屋面",
                  "现代转译可用抽象分层托架（abstracted_dougong）"
                  "表达出跳逻辑，不必复刻构件"),
        taboos=("把斗拱当贴花贴在墙面任意位置",
                "宣称参数化托架等于历史铺作制度"),
        variants=("唐宋大铺作（结构主角）/ 明清小斗拱（装饰化）",
                  "江南民居多不用斗拱，以牛腿/撑拱代之"),
        ai_use=("决定檐下层次时调用；AI 选抽象程度并说明，引擎"
                "只有锚点接口时报 gap。"),
        sources=(_FC_PLAN, _FC_HALL),
        parti_fields=("cantilever_strategy", "ornament_nodes",
                      "column_shape"),
        capability="partial",
        gap_note=("仅 ornament_nodes 的 abstracted_dougong 锚点与"
                  "stepped_brackets 策略名，无斗拱几何后端。"),
    ),
    StyleGene(
        id="plinth_tripartite",
        name_zh="台基与三段式",
        dimension="facade",
        principle=("建筑坐落在台基上而非直接落地：台基抬升身份、"
                   "防潮、组织台阶；立面自下而上台基/屋身/屋顶"
                   "三段，屋顶段占比大是中式轮廓的识别特征。"),
        guidance=("台基高与建筑等级成比例（neo_chinese 0.9m 现代"
                  "量级；官式更高）",
                  "三段比屋顶段不小于约四分之一（预设 "
                  "0.15/0.60/0.25）",
                  "台阶对齐明间入口，不移动建筑中心锚点"),
        taboos=("无台基直接落地又宣称官式",
                "屋顶段压成薄盖子、三段比例失衡"),
        variants=("民居台基低矮近于散水", "坛庙台基多层叠涩为礼制核心"),
        ai_use=("定体量时先分三段再细化；台基高度是身份判断，"
                "由 AI 按用途定。"),
        sources=(_FC_PLAN, _FC_HALL),
        parti_fields=("base_plinth_height_m", "tripartite_ratio",
                      "composition"),
        capability="partial",
        gap_note=("字段进 IR 且校验，但无立面分带/台基几何层，"
                  "apply 时 gap 出声。"),
    ),
    StyleGene(
        id="facade_bay_detail",
        name_zh="立面开间细部与格扇",
        dimension="facade",
        principle=("立面按开间重复组织：每开间窗台/窗楣/檐枋成组，"
                   "格扇门窗以棂格划分光影，入口开间保持通道净空。"
                   "FormaCraft V1 立面层次：挑出窗台窗楣+连续檐枋，"
                   "入口开间只设窗楣不设阻挡窗台。"),
        guidance=("细部跟随开间重复，入口开间豁免阻挡构件",
                  "棂格/格栅密度与采光需求平衡，南面可密、北面从简"),
        taboos=("细部跨开间乱贴、入口被窗台/栏杆堵住",
                "格扇纹样当墙纸满铺无开间逻辑"),
        variants=("北方格扇厚重保暖，江南长窗通透",
                  "现代转译以竖向木格栅（vertical_timber_louvers）"
                  "代棂格"),
        ai_use=("做立面时按开间排细部并保入口净空；格栅密度由 "
                "AI 按朝向与隐私判断。"),
        sources=(_FC_PLAN,),
        parti_fields=("shading_type", "shading_spacing_m",
                      "molding_complexity", "cornice_profile_2d"),
        capability="partial",
        gap_note=("遮阳/线脚字段与锚点已有，格扇几何未建；"
                  "neo_chinese 把 lattice screens 列入 "
                  "unsupported_traits。"),
    ),
    StyleGene(
        id="corridor_gallery",
        name_zh="回廊与灰空间",
        dimension="spatial",
        principle=("廊是中式建筑的过渡器官：檐下回廊连接各房、"
                   "遮阳避雨、形成室内外之间的灰空间，院心保持"
                   "露天。FormaCraft 实体回廊：柱列避让连接口与"
                   "轴线，连接段廊顶低于房屋檐口，空间不足明确"
                   "拒绝而不穿房。"),
        guidance=("廊宽以柱间净宽计（通行净高优先），环路连续、"
                  "转角闭合",
                  "廊顶低于主房檐口，主次可读"),
        taboos=("回廊穿房或堵死轴线路径",
                "空间不足时硬塞回廊压缩院心至消失"),
        variants=("园林曲廊（随地形转折、框景）",
                  "现代转译为深挑檐下的半室外带"),
        ai_use=("院落/群落方案决定连接方式时调用；放不下就明说"
                "放弃或改布局，不硬塞。"),
        sources=(_FC_PLAN, _FC_COURTYARD),
        parti_fields=(),
        capability="gap",
        gap_note="Parti 无回廊/灰空间几何与布局层。",
    ),
    StyleGene(
        id="material_palette",
        name_zh="材料与色彩惯例",
        dimension="material",
        principle=("材料按部位分工：灰瓦屋面、白墙或灰砖墙、木柱梁、"
                   "石台基；色彩克制，彩画只在檐下构件点缀。材料"
                   "错误不静默回退（FormaCraft：未知材料点名拒绝，"
                   "不变成空气墙）。"),
        guidance=("屋面深灰/青灰、墙面白或灰、木作深色，构成"
                  "明度三级",
                  "彩色只出现在檐下/脊饰等小面积构件"),
        taboos=("大面积高饱和墙面冒充中式",
                "未知材料静默换成默认材料"),
        variants=("官式黄/绿琉璃瓦为等级专属，民居禁用",
                  "徽派粉墙黛瓦、江南青砖是地域配色"),
        ai_use=("选材时按部位分工与等级约束；地域配色由 AI 按"
                "项目地点判断。"),
        sources=(_FC_PLAN, _FC_HALL),
        parti_fields=("materials", "material_roughness"),
        capability="expressed",
    ),
    StyleGene(
        id="ridge_ornament",
        name_zh="脊饰与鸱吻",
        dimension="ornament",
        principle=("屋脊两端与垂脊的兽件既是瓦作收头也是等级与"
                   "辟邪的符号；现代转译保留抽象轮廓即可，位置"
                   "逻辑（脊端/檐角）比造型细节更重要。"),
        guidance=("饰件只落在脊端、垂脊、檐角等构造节点",
                  "尺度与屋面成比例（预设 abstracted_chiwen 0.8m）"),
        taboos=("饰件贴到墙面/屋面中部",
                "用生成资产冒充参数化构件（Parti 拒绝 GenAI "
                "装饰节点）"),
        variants=("官式吻兽完整序列 / 民居简化脊头",
                  "现代建筑可只以脊线收头暗示"),
        ai_use=("收尾屋顶时决定是否加脊饰及抽象程度。"),
        sources=(_FC_PLAN,),
        parti_fields=("ridge_ornament", "ornament_nodes",
                      "ornament_density"),
        capability="partial",
        gap_note="仅锚点接口（roof_ridge_end），无脊饰几何后端。",
    ),
    StyleGene(
        id="painting_caisson",
        name_zh="彩画与藻井",
        dimension="ornament",
        principle=("彩画绘于梁枋斗拱、藻井收于室内顶心，都是"
                   "结构构件的表面秩序而非独立装饰层。FormaCraft "
                   "最新增量新增额枋彩画、藻井天花、飞椽构件支持，"
                   "且彩画依附斗拱端帽、关斗拱则彩画实际为关——"
                   "反馈报实际状态不报请求状态。"),
        guidance=("彩画跟随梁枋/额枋走向，藻井对位明间顶心",
                  "室内顶面秩序与平面明间对位"),
        taboos=("彩画脱离构件满墙涂绘",
                "请求了彩画就宣称已生成（实际状态为准）"),
        variants=("官式和玺/旋子/苏式彩画等级分明",
                  "现代转译以木色分段代替彩绘"),
        ai_use=("室内与檐下细化阶段调用；引擎无后端时明确报 "
                "gap，不用贴图冒充。"),
        sources=(_FC_HALL, "FormaCraft HEAD d0b90f0 提交说明"),
        parti_fields=("lighting_accent_targets",),
        capability="gap",
        gap_note="无彩画/藻井几何与材质层；仅檐下灯光锚点沾边。",
    ),
)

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
        gap_note=("vertical_timber_louvers 是格栅近似，无格子几何"
                  "与单向可见性建模。"),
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

_VITRUVIUS = "Vitruvius《De architectura》c.30-15 BC（Book III-V 柱式与比例）"
_VIGNOLA = "Vignola《Regola delli cinque ordini》1562（五柱式模数体系）"
_PALLADIO = "Palladio《I quattro libri dell'architettura》1570"
_ORDER_ANATOMY = ("The Textbook of Architecture《The Anatomy of an "
                  "Order》https://textbookofarchitecture.com/chapter/"
                  "anatomy-of-an-order")
_PALLADIAN = ("The Textbook of Architecture《Palladian》"
              "https://textbookofarchitecture.com/style/palladian")

CLASSICAL_GENES = (
    StyleGene(
        id="axial_symmetry",
        name_zh="轴线对称与主次",
        dimension="spatial",
        principle=("古典建筑的秩序先是空间的：一条主轴组织平面与立面，"
                   "房间沿轴成对、入口居中、主空间在轴线尽端或中心。"
                   "Vitruvius 的 symmetria 原意是各部分可通约于同一"
                   "模数，镜像对称是其空间后果，不是贴在立面上的图案。"),
        guidance=("主轴先定：入口→前厅→主空间成序列，两侧房间成对排布",
                  "对称强度按用途分级（预设 symmetry_bias 0.9 为纪念性"
                  "量级；住宅可降）",
                  "不对称只出现在次要体量，并以体量退让说明主次"),
        taboos=("立面镜像、平面却无轴线序列（假对称）",
                "入口偏心又无体量理由，轴线名存实亡"),
        variants=("希腊神庙式四面柱廊（轴线双向）",
                  "帕拉第奥别墅四面等值（Villa Rotonda，场地四向开放时）",
                  "现代转译：保留轴线序列，放松镜像到体量平衡"),
        ai_use=("定平面时先定轴与序列再排房间；场地或功能迫使偏轴时"
                "把取舍说出来，不硬凑镜像。"),
        sources=(_VITRUVIUS, _PALLADIO, _PALLADIAN),
        parti_fields=("symmetry", "symmetry_bias", "emphasis"),
        capability="partial",
        gap_note=("求解器无轴线序列约束，symmetry 只是风格声明；"
                  "房间成对与入口居中靠 AI 规划与评估出声。"),
    ),
    StyleGene(
        id="harmonic_room_ratios",
        name_zh="房间比例的谐和比",
        dimension="spatial",
        principle=("帕拉第奥把房间尺寸系于简单比：正方形、1:√2、3:4、"
                   "2:3、3:5、1:2 共七种平面形，层高取长宽的算术/"
                   "几何/调和平均。比例是房间之间互相回答的系统，"
                   "不是单个房间好看即可。"),
        guidance=("主要房间长宽比优先取 1:1、3:4、2:3、1:2 量级",
                  "相邻房间比例成族（同分母递进），层高与平面比呼应",
                  "窗宽约房间面宽的 1/5–1/4、高约宽的 2⅙（帕拉第奥"
                  "量级，供判断非定式）"),
        taboos=("房间尺寸任意小数、比例只出现在文案里",
                "为凑比例静默改用户给定的面积/尺寸"),
        variants=("文艺复兴宫殿的连续等比房间串（enfilade）",
                  "现代转译：只约束主空间比例，服务空间自由"),
        ai_use=("定房间面积时先想比例族再落平方米；与程序面积冲突时"
                "报出偏差与取舍，不无声拉伸。"),
        sources=(_PALLADIO, _PALLADIAN),
        parti_fields=(),
        capability="gap",
        gap_note="程序层以平方米计面积，求解器无比例族约束与偏差报告。",
    ),
    StyleGene(
        id="tripartite_piano_nobile",
        name_zh="三段式与主层（piano nobile）",
        dimension="facade",
        principle=("立面自下而上分基座层/主层/檐部层：底层服务、粗重，"
                   "主层（piano nobile）抬升并最精致，顶层收分。"
                   "三段是功能等级的外化，不是三条横线。"),
        guidance=("三段比预设 0.20/0.65/0.15 为量级示意，主层占主导",
                  "主层窗最高、装饰最富；上层窗逐层收小（帕拉第奥："
                  "上一层低 1/6 量级）",
                  "入口台阶把人送上主层，基座层不开主入口大门"),
        taboos=("三层等高同窗、只画分段线冒充三段式",
                "主入口落在基座层、主层反成次要"),
        variants=("巨柱式（giant order）一柱贯通两层统一立面",
                  "新古典把三段压平为基座+柱廊+山花"),
        ai_use=("定体量与层高时先分三段与主层位置；单层建筑说明"
                "三段如何压缩，不硬套。"),
        sources=(_PALLADIO, _PALLADIAN),
        parti_fields=("composition", "tripartite_ratio",
                      "base_plinth_height_m"),
        capability="partial",
        gap_note=("字段进 IR 且校验，但无立面分带几何层，apply 时 "
                  "gap 出声；分层层高未建模。"),
    ),
    StyleGene(
        id="column_orders",
        name_zh="柱式（五种 order）",
        dimension="structure",
        principle=("柱式是整套比例系统：柱（柱础/柱身/柱头）+檐部"
                   "（额枋/中楣/檐口）全由柱径模数 D 推出。托斯卡纳"
                   "7D、多立克 8D、爱奥尼 9D、科林斯/混合 10D"
                   "（Vignola 体系）；柱式性格（粗壮→纤细华丽）"
                   "须与建筑身份匹配。"),
        guidance=("先选柱式性格再定尺寸：公共/纪念选多立克或科林斯，"
                  "住宅从简（托斯卡纳/爱奥尼）",
                  "柱身收分（顶径约底径 5/6）+卷杀（entasis）微膨，"
                  "不做直筒",
                  "柱头形式与柱式绑定：多立克 echinus、爱奥尼涡卷、"
                  "科林斯莨苕叶，不混搭"),
        taboos=("把柱子当贴面装饰贴在墙上任意位置、柱头柱身错配",
                "宣称锚点 volute_capital 等于已生成柱式"),
        variants=("希腊多立克无柱础、柱高仅约 5.5D（帕特农）——"
                  "与 Vignola 罗马体系是两种口径，不可混引",
                  "壁柱（pilaster）是柱式的墙面转译，比例从柱式"),
        ai_use=("决定是否用柱式、用哪种时调用并说明性格理由；引擎"
                "只有锚点时报 gap，不用圆柱冒充柱式。"),
        sources=(_VITRUVIUS, _VIGNOLA, _ORDER_ANATOMY),
        parti_fields=("ornament_nodes", "column_shape",
                      "column_entasis", "column_radius_ratio"),
        capability="gap",
        gap_note=("仅 ornament_nodes 的 volute_capital 锚点，无柱式"
                  "几何后端；预设已把 column orders 列入 "
                  "unsupported_traits 出声。"),
    ),
    StyleGene(
        id="intercolumniation_bay",
        name_zh="柱距与开间节奏",
        dimension="structure",
        principle=("柱距（intercolumniation）以柱径计：Vitruvius 分"
                   "密柱式 1.5D、2D、优柱式 2.25D、3D、疏柱式更宽。"
                   "开间节奏决定立面呼吸，也与中楣三陇板对位绑定——"
                   "节奏是结构与装饰共同的约束。"),
        guidance=("开间数取奇数、入口占中央开间（预设 A-B-A-B-A）",
                  "柱距与柱式性格匹配：粗壮柱式配密距，纤细配疏距",
                  "窗洞居开间中央，不切柱、不贴柱"),
        taboos=("窗洞切穿柱位或与开间节奏各行其是",
                "偶数开间入口偏心却不声明"),
        variants=("中央开间加宽强调入口（罗马凯旋门式）",
                  "现代转译：结构柱网节奏保留，柱式细部放弃"),
        ai_use=("排立面时先定开间数与柱距再放窗；与平面柱网冲突时"
                "报出并给选项。"),
        sources=(_VITRUVIUS, _ORDER_ANATOMY),
        parti_fields=("rhythm_pattern", "panel_joint_module_m"),
        capability="partial",
        gap_note=("结构层 v0 有规则柱网与洞口-柱线冲突点名，但柱距"
                  "不以柱径模数表达，开间未反约束平面。"),
    ),
    StyleGene(
        id="entablature_cornice",
        name_zh="檐部与线脚层级",
        dimension="facade",
        principle=("檐部是木构屋顶的石构转译：额枋是梁、中楣是梁头"
                   "（三陇板）、檐口是出檐滴水。线脚自下而上逐级"
                   "出挑，阴影层次即构造逻辑；Vignola 定檐部高为"
                   "柱高 1/4、柱座 1/3。"),
        guidance=("线脚出挑逐级递增，檐口出挑最深并形成滴水阴影带",
                  "门窗套线脚宽约洞口宽 1/6（帕拉第奥量级），主层"
                  "更富、上下层递减",
                  "腰线（string course）对齐楼层与窗台，不任意划线"),
        taboos=("线脚当贴纸贴在任意高度、与楼层/洞口不对位",
                "檐口不出挑、无阴影带仍宣称古典檐部"),
        variants=("多立克中楣三陇板/陇间板交替，爱奥尼齿饰檐口",
                  "现代转译：只保留檐口出挑与腰线，细部抽象化"),
        ai_use=("做立面收口时定线脚层级与出挑；复杂度由 AI 按"
                "建筑等级选，不套满。"),
        sources=(_VIGNOLA, _ORDER_ANATOMY, _PALLADIAN),
        parti_fields=("cornice_profile_2d", "molding_complexity",
                      "relief_depth_m"),
        capability="partial",
        gap_note="cornice 剖面字段已有，无线脚几何生成层。",
    ),
    StyleGene(
        id="pediment_portico",
        name_zh="山花门廊（temple front）",
        dimension="roof",
        principle=("神庙式门廊是古典建筑的身份声明：柱廊+三角山花"
                   "标示入口与主轴，台阶抬升仪式感。帕拉第奥把神庙"
                   "立面移植到住宅，别墅由此获得公共建筑的尊严——"
                   "移植的前提是入口确为主轴。"),
        guidance=("门廊居中对轴、宽度与中央开间组对位，不偏置",
                  "山花坡度与主屋面呼应，山花内留白或只放一处徽饰",
                  "台阶宽度与门廊同宽，仪式序列完整"),
        taboos=("山花贴在偏心入口或车库门上冒充门廊",
                "山花与屋面坡度各行其是、比例失调"),
        variants=("弧形/断裂山花是巴洛克变体，与古典克制是两种逻辑",
                  "现代转译：深挑檐+柱列暗示门廊，不做三角山花"),
        ai_use=("定入口形态时判断建筑身份是否配得上门廊；不配时"
                "明说降级为雨棚/凹入口。"),
        sources=(_PALLADIO, _PALLADIAN),
        parti_fields=("roof", "eave_depth_m"),
        capability="gap",
        gap_note="无山花/门廊几何层，roof 枚举只有 flat/gable/hip。",
    ),
    StyleGene(
        id="low_pitch_roof",
        name_zh="缓坡屋面与檐口收头",
        dimension="roof",
        principle=("古典屋面退居幕后：缓坡（预设 30°量级）藏在檐口"
                   "之后，立面以檐口线收头而非屋顶造型。屋顶是"
                   "排水构造，不是造型主角——与中式屋顶的等级语言"
                   "恰成对照。"),
        guidance=("屋面坡度克制、檐口出挑（预设 0.6m 量级）收头",
                  "四坡（hip）用于独立体量，双坡山墙只对次要面",
                  "烟囱/设备避开主立面轴线，不破坏檐口线"),
        taboos=("陡坡大屋顶压过立面三段、檐口线被打断",
                "屋面材料高饱和抢主层风头"),
        variants=("地中海缓坡陶瓦（mediterranean 预设 20°）是地域亲缘",
                  "新古典平屋顶+女儿墙，檐口线保留"),
        ai_use=("定屋面时先保檐口线完整；气候需陡坡时说明与古典"
                "克制的取舍。"),
        sources=(_VITRUVIUS, _PALLADIO),
        parti_fields=("roof", "roof_pitch_deg", "eave_depth_m"),
        capability="partial",
        gap_note="massing 有坡屋面面片，无出檐几何层。",
    ),
    StyleGene(
        id="arched_openings",
        name_zh="拱券洞口与帕拉第奥窗",
        dimension="facade",
        principle=("拱是罗马的结构发明进入立面语言：半圆拱洞口、"
                   "拱廊（arcade）连续开间；帕拉第奥窗以中央拱+两侧"
                   "方窗组成三段洞口，是主层身份标记。拱的起拱线"
                   "与柱式檐部对位，不是任意弧线。"),
        guidance=("拱为半圆（rise=跨度/2，预设 arch_rise_ratio 0.5），"
                  "起拱线对齐腰线或柱头",
                  "帕拉第奥窗只用于主层中央或主空间，不满立面复制",
                  "拱廊开间与柱距同模数，拱脚落在柱/墩上"),
        taboos=("扁拱/尖拱冒充古典半圆拱（那是别的文化逻辑）",
                "拱洞切穿檐部或与开间不对位"),
        variants=("连续拱廊+柱式叠加（罗马斗兽场式分层柱式）",
                  "现代转译：方洞+拱形内衬暗示，不做结构拱"),
        ai_use=("定洞口形态时判断拱是否与结构/等级匹配；引擎无拱"
                "几何时报 gap，不用方洞改名。"),
        sources=(_PALLADIO, _PALLADIAN),
        parti_fields=("arch_rise_ratio", "window_widths_m",
                      "window_height_m"),
        capability="gap",
        gap_note=("arch_rise_ratio 字段已有但无拱洞口几何；预设已把 "
                  "arched openings 列入 unsupported_traits 出声。"),
    ),
    StyleGene(
        id="rusticated_base",
        name_zh="粗面基座（rustication）",
        dimension="facade",
        principle=("基座层以粗面石（rustication）表达承重与粗重："
                   "石块大、缝深、表面粗，与上层光面形成质感等级。"
                   "粗面是结构叙事——越往下越像从大地长出。"),
        guidance=("粗面只用于基座层，缝格与开间对位、块高均匀",
                  "基座顶以腰线收口，与上层光面明确分界",
                  "转角粗面石交替出头（quoins）强化角部"),
        taboos=("粗面满铺全楼或贴到主层，等级叙事崩塌",
                "粗面贴图冒充石块分缝与进退"),
        variants=("佛罗伦萨宫殿式全立面粗面递减（粗→中→细）",
                  "现代转译：基座深色粗糙材料代石，质感等级保留"),
        ai_use=("定基座处理时判断建筑是否需要粗重叙事；引擎无分缝"
                "几何时报 gap。"),
        sources=(_PALLADIO, _PALLADIAN),
        parti_fields=("base_plinth_height_m", "relief_depth_m"),
        capability="gap",
        gap_note=("仅台基高与浮雕深度字段，无粗面分缝几何；预设已把 "
                  "rusticated base 列入 unsupported_traits 出声。"),
    ),
    StyleGene(
        id="stone_material",
        name_zh="石材与材料等级",
        dimension="material",
        principle=("古典材料按等级分工：石灰石/大理石光面用于主层与"
                   "柱式，粗石用于基座，灰泥是石的平民转译但须保留"
                   "分缝与线脚逻辑。色彩克制，材料本色即装饰。"),
        guidance=("墙面浅色石/灰泥、屋面灰板岩或陶瓦、点缀青铜/深木"
                  "（预设 limestone/slate_grey/bronze 量级）",
                  "材料转换发生在段与段之间（基座/主层/檐部），"
                  "不在同一面内拼贴"),
        taboos=("高饱和涂料墙面冒充古典石材",
                "未知材料静默换成默认材料"),
        variants=("灰泥仿石（stucco）是文艺复兴以来的正当转译，"
                  "须保留分缝",
                  "砖古典（乔治亚式）以砖+石线脚构成地域变体"),
        ai_use=("选材按段分工与等级判断；地域材料替换时说明保留"
                "的是哪一层逻辑。"),
        sources=(_VITRUVIUS, _PALLADIO),
        parti_fields=("materials", "material_roughness"),
        capability="expressed",
    ),
    StyleGene(
        id="ornament_hierarchy",
        name_zh="装饰的等级与位置",
        dimension="ornament",
        principle=("古典装饰服从位置等级：柱头、中楣、山花、门窗套"
                   "是装饰的合法位置，墙面本身留白。装饰密度随"
                   "柱式性格递增（多立克克制→科林斯华丽），不是"
                   "哪里空贴哪里。"),
        guidance=("装饰集中在构造节点（柱头/檐部/洞口套），墙面素面",
                  "密度与柱式匹配（预设 ornament_density 0.6 为"
                  "科林斯量级，多立克应显著更低）",
                  "浮雕深度克制（预设 relief 0.15m 量级），靠阴影"
                  "不靠堆料"),
        taboos=("装饰满墙贴花、与构造节点无关",
                "用生成资产冒充参数化构件（Parti 拒绝 GenAI "
                "装饰节点）"),
        variants=("新古典装饰更薄更平（浮雕化），洛可可则溢出框架——"
                  "后者已非古典逻辑",
                  "现代转译：只保留线脚阴影，取消具象纹样"),
        ai_use=("收尾阶段按柱式性格定装饰密度与位置；引擎只有锚点"
                "时报 gap。"),
        sources=(_VIGNOLA, _ORDER_ANATOMY),
        parti_fields=("ornament_density", "molding_complexity",
                      "ornament_nodes", "relief_depth_m"),
        capability="partial",
        gap_note="仅锚点与密度字段，无纹样几何后端。",
    ),
)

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
        parti_fields=("shading_type", "shading_depth_m"),
        capability="gap",
        gap_note=("只有遮阳深度字段，无凉廊/柱廊半户外空间几何；"
                  "预设 shading deep_reveal 0.35m 不是凉廊。"),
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
        ai_use=("判断每处拱的跨度与墙体是否成立；引擎无拱几何"
                "时报 gap，不用矩形洞口改名冒充。"),
        sources=(_MED_TUSCAN, _MED_CLIMATE),
        parti_fields=("arch_rise_ratio", "corner_treatment"),
        capability="gap",
        gap_note=("只有 arch_rise_ratio 声明字段，无拱券洞口几何"
                  "后端（与 classical 站 arched_openings 同一"
                  "引擎缺口）。"),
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


_HT_POMPIDOU = ("RSHP《Centre Pompidou》"
                "https://rshp.com/projects/culture-and-leisure/"
                "centre-pompidou/")
_HT_POMPIDOU_DEZEEN = ("Dezeen《Centre Pompidou: high-tech "
                       "architecture's inside-out landmark》2019 "
                       "https://www.dezeen.com/2019/11/05/"
                       "centre-pompidou-piano-rogers-high-tech-"
                       "architecture/")
_HT_LLOYDS = ("Dezeen《Lloyd's building is Richard Rogers' first "
              "high-tech office block》2019 "
              "https://www.dezeen.com/2019/11/19/lloyds-building-"
              "richard-rogers-high-tech-london/")
_HT_HSBC = ("Dezeen《Foster's Hong Kong HSBC building is a "
            "revolutionary high-tech skyscraper》2019 "
            "https://www.dezeen.com/2019/11/27/norman-foster-"
            "hsbc-building-hong-kong-bank/")
_HT_GHERKIN = ("ArchEyes《The Gherkin by Foster + Partners》"
               "https://archeyes.com/the-gherkin-swiss-re-"
               "headquarters-by-foster-partners-sustainable-"
               "elegance/")
_HT_EAMES = ("SAH Archipedia《Eames House》"
             "https://sah-archipedia.org/buildings/"
             "CA-01-037-0071")
_HT_RENOVATION = ("Architectural Record《Paris's Centre Pompidou "
                  "to Close in September 2025 for a Major "
                  "Revamp》https://www.architecturalrecord.com/"
                  "articles/16980-pariss-centre-pompidou-to-"
                  "close-in-september-2025-for-a-major-revamp")
_HT_IMPERMANENCE = ("Harvard Design Magazine《The Theory and "
                    "Practice of Impermanence》"
                    "https://www.harvarddesignmagazine.org/"
                    "articles/the-theory-and-practice-of-"
                    "impermanence/")

# "High-tech" is not one style either, and its name was popularised
# by journalists rather than chosen as a manifesto by every
# architect filed under it. Rogers/Piano's inside-out servicing,
# Foster's suspended/prefabricated precision and the later
# environmental diagrid diverge legitimately; a glass box with
# diagonal decoration is none of them. This set serves the
# high_tech preset; variants name the branches, and the maintenance
# and energy costs are stated, not romanticised.
HIGH_TECH_GENES = (
    StyleGene(
        id="inside_out_served_servant",
        name_zh="里外翻转·被服务与服务空间",
        dimension="spatial",
        principle=("高技派的空间原点是把通常藏起来的东西翻到"
                   "外面：蓬皮杜把结构、设备、楼梯电梯推到"
                   "立面外侧，换得内部大跨无柱、可任意重排"
                   "的楼板；劳埃德大厦把六座服务塔（楼梯、"
                   "电梯、厕所舱、设备竖井）甩到平面周边，"
                   "中央留给被服务的交易大厅。路易·康的"
                   "被服务/服务之分在这里被字面翻到建筑"
                   "外皮上。预设 composition free、"
                   "symmetry none 与此一致。"),
        guidance=("先分被服务空间与服务空间，再决定服务部分"
                  "外置、周边化还是集中成核，不默认塞中央核",
                  "服务外置的收益（内部净空、可更换）与代价"
                  "（外露风化、检修登高）成对报",
                  "小体量（住宅/咖啡馆）按比例缩小：设备墙/"
                  "服务带外置即可，不硬套六座服务塔"),
        taboos=("内部仍是中央核+吊顶藏管线，外墙贴几根管子"
                "冒充里外翻转",
                "服务外置但检修无通道，把维护难题留给业主"
                "不报"),
        variants=("罗杰斯支：服务塔/管线外露、颜色编码"
                  "（蓬皮杜、劳埃德）",
                  "福斯特支：结构与服务退到周边、内部精密"
                  "克制（汇丰银行）",
                  "现代转译：服务核可达化（检修面朝外）而不"
                  "全外露，逻辑保留、风化代价降级明示"),
        ai_use=("排平面先判服务空间的位置与寿命，再排被服务"
                "空间；引擎无服务塔语义时报 gap，不用立面"
                "装饰冒充。"),
        sources=(_HT_POMPIDOU, _HT_LLOYDS),
        parti_fields=("composition", "symmetry", "emphasis"),
        capability="partial",
        gap_note=("平面求解器不认识被服务/服务之分，无服务塔/"
                  "外置设备带类型；composition free 只是"
                  "构图标签。"),
    ),
    StyleGene(
        id="column_free_flexible_plate",
        name_zh="无柱灵活楼板",
        dimension="spatial",
        principle=("里外翻转买到的东西是时间：蓬皮杜约 48m "
                   "无柱跨、每层约 7500m² 可任意重构，建筑"
                   "被设想为可改写的框架而非定型的房间"
                   "集合；汇丰把楼板悬吊在桅杆桁架上，"
                   "内部同样无柱。灵活性是结构投资换来的，"
                   "不是把隔墙画少一点。"),
        guidance=("大跨与无柱范围随方案报跨度量级与结构"
                  "代价，不只说开放平面",
                  "隔墙按可拆重组设计，固定点只留服务与"
                  "结构",
                  "小项目把灵活性落在可变隔断与家具层，"
                  "不为无柱硬上大跨桁架"),
        taboos=("柱网照旧穿过主要空间，宣称灵活无柱",
                "为灵活性预留的层高与荷载余量被静默吃掉"
                "仍称可变"),
        variants=("文化/办公大跨支（蓬皮杜、汇丰）",
                  "住宅小跨支：框架+填充分离，隔墙可移"
                  "（伊姆斯住宅的目录部件逻辑）"),
        ai_use=("定结构网格时先问未来要改什么；改不了的"
                "地方明说，不把开放平面当灵活性证据。"),
        sources=(_HT_POMPIDOU_DEZEEN, _HT_HSBC),
        parti_fields=("composition", "structure_exposure"),
        capability="partial",
        gap_note=("结构层 v0 是规则柱网，无大跨/悬吊楼板与"
                  "跨度-代价评估；平面求解器不验无柱净空。"),
    ),
    StyleGene(
        id="public_ground_plane",
        name_zh="公共地面层",
        dimension="spatial",
        principle=("高技派地标常把地面还给城市：蓬皮杜只占"
                   "用地一半，另一半是斜坡公共广场；汇丰"
                   "把楼板架起，地面层整片开放、扶梯穿过"
                   "公共空间上到中庭。公共性来自剖面决定"
                   "（占多少地、地面通不通），不是入口做"
                   "大一点。"),
        guidance=("占地比例与地面通透性先定，广场/架空层"
                  "与街道动线接通",
                  "公共地面层的风环境与遮蔽随方案报，"
                  "架空层下灌风是代价不是风情",
                  "小项目转译为前院/骑楼式半公共带，"
                  "不硬做架空"),
        taboos=("裙房占满用地+大台阶，宣称公共开放",
                "架空层被围栏与安检切碎仍称城市客厅"),
        variants=("广场支（蓬皮杜：建筑退让一半用地）",
                  "架空支（汇丰：结构悬吊换地面通透）",
                  "现代转译：首层通透+可达屋顶，公共层"
                  "上移须明示"),
        ai_use=("定总图时先判地面归谁；引擎只有广场面片时"
                "把架空/通透的缺口报出来。"),
        sources=(_HT_POMPIDOU, _HT_HSBC),
        parti_fields=("composition", "emphasis"),
        capability="partial",
        gap_note=("masterplan 有 plaza 公共空间面片，无架空"
                  "地面层/首层通透剖面与风环境评估。"),
    ),
    StyleGene(
        id="serviced_roof_maintenance",
        name_zh="屋顶设备层与可达维护",
        dimension="roof",
        principle=("平屋顶在高技派不是造型收尾而是设备层："
                   "劳埃德的服务塔顶有蓝色维护吊车与设备"
                   "箱体，清洗与更换从设计之初就留了"
                   "位置。预设 flat 屋顶+立边金属屋面是"
                   "这个逻辑的简化版；设备往哪放、怎么"
                   "吊上去换，必须与屋顶一起判。"),
        guidance=("屋顶设备、检修通道、吊装点成套排，"
                  "不把设备藏进女儿墙后就不管",
                  "平屋顶排水坡度与防水层更换周期随方案"
                  "报",
                  "屋顶公共化（花园/露台）与设备层分区，"
                  "不互相冒充"),
        taboos=("效果图屋顶空无一物，实际设备无处放",
                "设备外露但无检修通道，换一台机器要拆"
                "立面"),
        variants=("设备外露支（劳埃德塔顶吊车+设备箱）",
                  "设备集成支：屋顶机房与结构桁架层合一"
                  "（汇丰悬吊层）",
                  "现代转译：光伏+设备共置，发电与维护"
                  "一起算"),
        ai_use=("定屋顶时把设备与维护当程序排；引擎无"
                "设备层时报 partial，不画空屋顶冒充。"),
        sources=(_HT_LLOYDS, _HT_RENOVATION),
        parti_fields=("roof", "materials"),
        capability="partial",
        gap_note=("massing 有平屋顶面片，无屋顶设备/吊装/"
                  "检修通道建模与排水评估。"),
    ),
    StyleGene(
        id="exposed_trusses_tie_rods",
        name_zh="外露桁架与拉杆",
        dimension="structure",
        principle=("结构即立面是高技派最可辨认的基因："
                   "蓬皮杜的格构柱+铸钢牛腿（gerberette，"
                   "单件约 10 吨）把 48m 桁架楼板挂在"
                   "外侧柱列上，汇丰的双层高悬吊桁架"
                   "（衣架桁架）直接写在立面上。杆件的"
                   "粗细与节点是受力图，不是图案。预设 "
                   "unsupported_traits 明示 exposed "
                   "trusses / tie rods 未支持。"),
        guidance=("桁架/拉杆先有受力路径再谈造型，杆件"
                  "量级与跨度成套报",
                  "节点（牛腿、销接、铸钢件）是构造主角，"
                  "转译时保留节点逻辑",
                  "预设 cantilever_strategy "
                  "diagonal_struts 在 hybrid 编译中被点名"
                  "未发射，方案里不得宣称已有斜撑"),
        taboos=("幕墙上贴斜线图案冒充桁架、杆件不受力",
                "拉杆只作装饰细杆，与真实荷载无关仍称"
                "张拉结构"),
        variants=("格构+牛腿支（蓬皮杜）",
                  "桅杆悬吊支（汇丰）",
                  "现代转译：外露钢桁架+防火涂层，防火"
                  "构造明示不假装裸钢"),
        ai_use=("定结构时先画受力路径；引擎无桁架后端时"
                "报 gap（预设已声明），不用斜线贴图"
                "冒充。"),
        sources=(_HT_POMPIDOU_DEZEEN, _HT_HSBC),
        parti_fields=("structure_exposure",
                      "cantilever_strategy"),
        capability="gap",
        gap_note=("预设 unsupported_traits: exposed trusses "
                  "/ tie rods；structure_exposure "
                  "expressed_grid 只是协调网格，"
                  "diagonal_struts 在 hybrid 回执中被点名"
                  "未发射，无桁架/拉杆/节点几何。"),
    ),
    StyleGene(
        id="diagrid_perimeter_shell",
        name_zh="斜交网格外壳",
        dimension="structure",
        principle=("后期高技派把结构收进表皮：伦敦 30 St "
                   "Mary Axe 的钢斜交网格（diagrid）绕"
                   "周圈同时承重抗风，内部只剩中央核，"
                   "螺旋光井把采光与自然通风带进深平面。"
                   "斜交网格的节点间距、杆件角度与平面"
                   "形状是同一个决定；节能数字为设计方"
                   "估算口径，不当实测结论引用。"),
        guidance=("diagrid 只在体量与高度值得时用，节点"
                  "模数与幕墙分格对位",
                  "光井/中庭与结构网格一起判，通风路径"
                  "画得出才宣称自然通风",
                  "小体量用斜撑框架转译，不硬套整圈"
                  "diagrid"),
        taboos=("方盒子外墙画菱形线冒充 diagrid 外壳",
                "引用设计方节能估算当建成实测"),
        variants=("塔楼 diagrid 支（30 St Mary Axe、"
                  "Hearst Tower）",
                  "低层斜撑支：单面斜撑框架+玻璃，"
                  "结构逻辑保留"),
        ai_use=("选结构体系时先判体量是否撑得起 diagrid；"
                "引擎无此后端时报 gap，不用菱形贴图。"),
        sources=(_HT_GHERKIN,),
        parti_fields=("structure_exposure",
                      "cantilever_strategy", "relief_depth_m"),
        capability="gap",
        gap_note=("无 diagrid 杆件/节点几何与螺旋光井建模；"
                  "relief_depth_m 0.45 不是斜交网格，"
                  "预设未曾声明此缺口，本轮新照出。"),
    ),
    StyleGene(
        id="services_as_facade",
        name_zh="设备即立面·颜色编码",
        dimension="facade",
        principle=("蓬皮杜把设备按功能涂色写在立面上："
                   "蓝=空调通风、绿=水、黄=电气、红=交通"
                   "（电梯与自动扶梯管）。颜色是图例不是"
                   "装饰，建筑自己解释自己。代价同样"
                   "真实：外置管线风吹日晒，2025 年起的"
                   "大修中部分线缆检修被移回室内，因为"
                   "悬在高空拆 50kg 级盖板并不好维护。"
                   "预设 unsupported_traits 明示 "
                   "services as facade composition "
                   "未支持。"),
        guidance=("管线外露先有真实系统与走向，颜色按"
                  "功能编码并附图例",
                  "外露设备的风化、保温、检修登高方式"
                  "随方案报",
                  "小项目只外露一类系统（如雨水/遮阳"
                  "构件），不凑齐四色"),
        taboos=("假管子贴墙+四色涂装，里面什么系统都"
                "没有",
                "宣称外置必然好维护，不报登高与风化"
                "代价"),
        variants=("全外露颜色编码支（蓬皮杜）",
                  "服务塔支：设备成塔外置、立面本体"
                  "克制（劳埃德）",
                  "现代转译：设备带可达化+局部外露，"
                  "图例逻辑保留"),
        ai_use=("做立面时先问哪些系统值得外露、为什么；"
                "引擎无设备立面时报 gap（预设已声明）。"),
        sources=(_HT_POMPIDOU_DEZEEN, _HT_RENOVATION),
        parti_fields=("materials", "ornament_density",
                      "relief_depth_m"),
        capability="gap",
        gap_note=("预设 unsupported_traits: services as "
                  "facade composition；无管线/风管/"
                  "颜色编码几何后端，painted_steel "
                  "只是材料名。"),
    ),
    StyleGene(
        id="large_glazed_openings",
        name_zh="大玻璃开洞",
        dimension="facade",
        principle=("透明是高技派的默认立面：预设窗墙比 "
                   "0.55、窗宽 1.5/1.8m、窗台 0.3m、"
                   "窗高 2.1m、墙体材料 glass_curtain，"
                   "室内活动与结构一起被看见。玻璃的"
                   "比例先于分格细节决定建筑性格，也"
                   "先于一切决定热工账单。"),
        guidance=("窗墙比取预设量级并与结构模数对位，"
                  "大玻璃给主要空间与景观面",
                  "窗台低至 0.3m 时防护与家具布置一起"
                  "判",
                  "玻璃面积与遮阳/朝向成对报（见环境"
                  "表皮基因），不单报通透感"),
        taboos=("四面 0.55 玻璃不分朝向，宣称节能通透",
                "深色镜面玻璃冒充透明，室内外关系"
                "反转不说明"),
        variants=("全玻璃幕墙支（办公/文化）",
                  "玻璃+实板混排支：服务面实、被服务"
                  "面透（蓬皮杜幕墙背衬）",
                  "住宅转译：大玻璃只给起居面，卧室"
                  "收小保私密"),
        ai_use=("排窗时先定朝向分化与模数，再定玻璃"
                "比例；预设字段已可直接表达开洞量级。"),
        sources=(_HT_POMPIDOU_DEZEEN, _HT_HSBC),
        parti_fields=("window_ratio_target", "window_widths_m",
                      "window_sill_m", "window_height_m",
                      "materials"),
        capability="expressed",
    ),
    StyleGene(
        id="environmental_skin",
        name_zh="环境表皮·遮阳与通风",
        dimension="facade",
        principle=("成熟期高技派把表皮当环境机器：双层"
                   "幕墙空腔遮阳、螺旋光井驱动自然通风、"
                   "汇丰的太阳镜面把日光反射进中庭。"
                   "反面证据同样明确：蓬皮杜建成于不"
                   "考虑气候变化的年代，2025 年起关闭"
                   "大修，目标之一是靠更换玻璃围护与"
                   "冷热系统把能耗降约 40%（Architectural "
                   "Record 口径）。预设已设朝向分化与水平"
                   "遮阳翼（增量 52 补 station 7 照出的"
                   "缺口），但无环境模拟验收。"),
        guidance=("大玻璃必须配遮阳/朝向分化/通风路径"
                  "至少一项，逐面判",
                  "双层表皮报空腔维护与防火分隔代价，"
                  "不只报节能",
                  "节能数字注明口径（设计估算/实测/"
                  "改造目标），不混用"),
        taboos=("0.55 玻璃+无遮阳宣称绿色高技",
                "把改造目标百分比当建成性能引用"),
        variants=("双层幕墙支（空腔遮阳+通风）",
                  "光井通风支（30 St Mary Axe 螺旋"
                  "光井）",
                  "低技转译：外遮阳构件+可开启扇，"
                  "环境逻辑保留、系统简化明示"),
        ai_use=("定表皮时逐面算太阳与风；预设朝向分化与"
                "水平翼是起始量级、非模拟结论，气候不"
                "同时主动调整，引擎无双层表皮时报 gap。"),
        sources=(_HT_GHERKIN, _HT_RENOVATION),
        parti_fields=("wwr_by_orientation", "shading_type",
                      "shading_depth_m",
                      "window_ratio_target"),
        capability="gap",
        gap_note=("无双层幕墙/光井通风/日照模拟后端；"
                  "预设已设 wwr_by_orientation（南 0.60/"
                  "东 0.55/西 0.40/北 0.65，均值 0.55）"
                  "与 horizontal_fins 遮阳（间距/深度 "
                  "0.45m 量级，增量 52 补 station 7 新"
                  "照出的缺口）；遮阳无几何后端、"
                  "apply_style 照报 capability_gap。"),
    ),
    StyleGene(
        id="industrial_kit_of_parts",
        name_zh="工业化部件系统",
        dimension="material",
        principle=("高技派的材料逻辑是工厂而非工地："
                   "伊姆斯住宅用工业目录里的标准钢梁、"
                   "玻璃板、拉索拼装，改方案时部件几乎"
                   "全部复用；汇丰的钢结构在英国预制、"
                   "服务模块来自日本、玻璃铝板来自美国，"
                   "整栋楼是运到香港装配的部件系统。"
                   "部件可更换、可升级是这套逻辑的"
                   "承诺，定制件昂贵是它的账单。"),
        guidance=("构件按模数与目录规格选，定制件逐件"
                  "报理由与造价",
                  "连接方式（栓接/挂接）可拆可换，"
                  "不全焊死",
                  "预设分格模数 1.5m 与窗宽对位（增量 "
                  "52），方案里核对目录规格与开间"),
        taboos=("每块板都异形定制，宣称工业化装配",
                "部件不可单独更换，坏一块拆一面墙"
                "仍称 kit of parts"),
        variants=("目录部件支（伊姆斯住宅：标准件拼装）",
                  "全球预制支（汇丰：跨国制造现场装配）",
                  "现代转译：装配式模块+本地供应链，"
                  "碳排与运输一起算"),
        ai_use=("定材料时先问哪些是目录件、哪些定制、"
                "坏了怎么换；引擎无部件清单时报 "
                "partial。"),
        sources=(_HT_EAMES, _HT_HSBC),
        parti_fields=("materials", "panel_joint_module_m",
                      "panel_joint_groove_m"),
        capability="partial",
        gap_note=("材料调色板只有 glass_curtain/"
                  "painted_steel 通用名；预设 panel_joint "
                  "模数 1.5m/缝 0.02m（增量 52，与窗宽"
                  "1.5/1.8m 对位）；无部件清单/连接节点/"
                  "更换路径建模，立面分格无几何后端。"),
    ),
    StyleGene(
        id="honest_materials_maintenance",
        name_zh="真实材料与维护代价",
        dimension="material",
        principle=("钢、玻璃、铝板不掩饰自己是高技派的"
                   "材料伦理，但诚实包含账单：福斯特"
                   "塞恩斯伯里中心建成约十年后整面铝板"
                   "因材料反应劣化而更换，蓬皮杜的"
                   "亚克力扶梯罩与围护系统在大修中"
                   "整体更新。轻、薄、精密的围护寿命"
                   "短于结构，维护与更换周期是设计"
                   "的一部分，不是交付后的意外。"),
        guidance=("每种外露材料报预期寿命、维护方式与"
                  "更换路径",
                  "涂装钢的防腐与重涂周期随方案报，"
                  "沿海/工业环境加码",
                  "玻璃破损更换的吊装与备件规格先留"
                  "口径"),
        taboos=("宣称免维护高技，围护寿命只字不提",
                "用仿钢铝塑板冒充结构钢，材料伦理"
                "与构造一起造假"),
        variants=("不锈钢支（劳埃德服务塔：防火要求"
                  "驱动选材）",
                  "涂装钢支（蓬皮杜：颜色编码+定期"
                  "重涂）",
                  "现代转译：耐候/可回收材料替换，"
                  "寿命口径明示"),
        ai_use=("定材料时把寿命与维护摆给用户一起选；"
                "引擎无寿命模型时报 partial，不承诺"
                "免维护。"),
        sources=(_HT_IMPERMANENCE, _HT_RENOVATION),
        parti_fields=("materials", "weathering_rain_streak",
                      "weathering_edge_wear"),
        capability="partial",
        gap_note=("材料名与风化字段已有，无材料寿命/"
                  "维护周期/更换成本模型；painted_steel "
                  "不区分涂装体系与防腐等级。"),
    ),
    StyleGene(
        id="movement_signage_ornament",
        name_zh="运动与标识即装饰",
        dimension="ornament",
        principle=("高技派的装饰是运动与信息：蓬皮杜红色"
                  "自动扶梯管斜穿主立面，人流本身成为"
                  "立面事件；原方案还有信息墙立面"
                  "（建成时被取消，须明示是未建成"
                  "意图）。预设 ornament_density 0.2、"
                  "relief 0.45m 是这个逻辑的参数影子；"
                  "unsupported_traits 明示 signage "
                  "mount points 未支持。"),
        guidance=("交通动线（楼梯/扶梯/连桥）外露时按"
                  "立面构图排，不事后贴",
                  "标识预留安装点与供电，位置与结构"
                  "模数对位",
                  "颜色只给功能与运动，不作无意义"
                  "彩色点缀"),
        taboos=("外墙挂假扶梯管/假标识框，里面没有"
                "交通与信息系统",
                "把未建成的信息墙当蓬皮杜建成事实"
                "引用"),
        variants=("运动外露支（蓬皮杜扶梯管、劳埃德"
                  "玻璃电梯）",
                  "信息立面支：媒体幕墙为现代后裔，"
                  "光污染与能耗代价明示"),
        ai_use=("收尾时问装饰是否来自运动/信息/结构"
                "本身；无来源的装饰删掉，引擎无标识"
                "后端时报 gap（预设已声明）。"),
        sources=(_HT_POMPIDOU, _HT_LLOYDS),
        parti_fields=("ornament_density", "relief_depth_m",
                      "materials"),
        capability="gap",
        gap_note=("预设 unsupported_traits: signage mount "
                  "points；无标识安装点/外露交通几何"
                  "后端，ornament_density 0.2 与 relief "
                  "0.45 在 hybrid 回执中被点名无几何。"),
    ),
)


GENE_SETS = {"chinese": CHINESE_GENES,
             "kyoto_machiya": KYOTO_MACHIYA_GENES,
             "classical": CLASSICAL_GENES,
             "ando_concrete": ANDO_CONCRETE_GENES,
             "mediterranean_villa": MEDITERRANEAN_VILLA_GENES,
             "nordic_timber": NORDIC_TIMBER_GENES,
             "high_tech": HIGH_TECH_GENES}

# StyleDNA preset id -> gene set name. Presets absent here have no
# gene set yet; callers must say so rather than borrow another
# style's genes.
STYLE_GENE_SETS = {"neo_chinese": "chinese",
                   "kyoto_machiya": "kyoto_machiya",
                   "classical": "classical",
                   "ando_concrete": "ando_concrete",
                   "mediterranean_villa": "mediterranean_villa",
                   "nordic_timber": "nordic_timber",
                   "high_tech": "high_tech"}


def genes_for_style(style_id: str):
    """Genes for a StyleDNA preset id, or None if that style has
    no gene set yet (never another style's genes as a stand-in)."""
    name = STYLE_GENE_SETS.get(style_id)
    return GENE_SETS[name] if name is not None else None


def gene_brief_for_style(style_id: str, max_chars: int = 6000):
    """(brief_text, gene_count, set_name) for a preset, or None
    when the style has no gene set. Omitted genes are named inside
    the brief by gene_brief itself."""
    genes = genes_for_style(style_id)
    if genes is None:
        return None
    return gene_brief(genes, max_chars=max_chars), len(genes), \
        STYLE_GENE_SETS[style_id]



def validate_genes(genes) -> list:
    """Structural honesty checks; returns error strings (empty=ok)."""
    errs = []
    dna_fields = {f.name for f in fields(StyleDNA)}
    seen = set()
    for g in genes:
        if g.id in seen:
            errs.append(f"duplicate gene id {g.id!r}")
        seen.add(g.id)
        if not g.id or not g.id.replace("_", "").isalnum():
            errs.append(f"gene id {g.id!r} must be a slug")
        if g.dimension not in DIMENSIONS:
            errs.append(f"{g.id}: dimension must be one of "
                        f"{DIMENSIONS}")
        if g.capability not in CAPABILITIES:
            errs.append(f"{g.id}: capability must be one of "
                        f"{CAPABILITIES}")
        if g.capability != "expressed" and not g.gap_note:
            errs.append(f"{g.id}: capability {g.capability!r} "
                        f"requires a gap_note")
        for name in ("name_zh", "principle", "ai_use"):
            if not getattr(g, name).strip():
                errs.append(f"{g.id}: {name} must not be empty")
        for name in ("guidance", "taboos", "variants", "sources"):
            if not getattr(g, name):
                errs.append(f"{g.id}: {name} must not be empty")
        for fname in g.parti_fields:
            if fname not in dna_fields:
                errs.append(f"{g.id}: parti_fields {fname!r} is not "
                            f"a StyleDNA field")
    return errs


def genes_for_dimension(genes, dimension: str) -> tuple:
    if dimension not in DIMENSIONS:
        raise ValueError(f"dimension must be one of {DIMENSIONS}, "
                         f"got {dimension!r}")
    return tuple(g for g in genes if g.dimension == dimension)


def gene_brief(genes, max_chars: int = 6000) -> str:
    """Render genes as the compact brief an LLM architect reads.

    Whole genes only: if the budget runs out, remaining genes are
    named in an explicit omission line — a brief that silently
    drops the taboos would be worse than a shorter honest one.
    """
    if max_chars <= 0:
        raise ValueError("max_chars must be positive")
    blocks = []
    omitted = []
    used = 0
    for g in genes:
        lines = [f"[{g.id}] {g.name_zh}（{g.dimension}）",
                 f"原理：{g.principle}"]
        lines += [f"做法：{item}" for item in g.guidance]
        lines += [f"禁忌：{item}" for item in g.taboos]
        lines += [f"变体：{item}" for item in g.variants]
        lines.append(f"调用：{g.ai_use}")
        if g.capability != "expressed":
            lines.append(f"引擎边界（{g.capability}）：{g.gap_note}"
                         f"依赖此基因时必须报 capability_gap。")
        block = "\n".join(lines)
        if used + len(block) + 1 > max_chars:
            if not blocks:
                raise ValueError(
                    f"max_chars={max_chars} cannot hold even the "
                    f"first gene {g.id!r} ({len(block)} chars); "
                    f"refusing to truncate it silently")
            omitted.append(g.id)
            continue
        blocks.append(block)
        used += len(block) + 1
    text = "\n\n".join(blocks)
    if omitted:
        note = f"\n\n（预算所限未收录基因：{', '.join(omitted)}）"
        if len(text) + len(note) > max_chars:
            # Even the omission note busts the budget: say so in
            # the shortest honest form instead of truncating ids.
            note = f"\n\n（未收录 {len(omitted)} 条基因，预算不足）"
        text += note
    return text


def preset_gene_report(dna: StyleDNA, genes) -> tuple:
    """Per gene: which mapped StyleDNA fields this preset actually
    sets (non-default), so preset coverage is read, not assumed."""
    defaults = StyleDNA(id="_default", name="_default")
    report = []
    for g in genes:
        set_fields = tuple(
            f for f in g.parti_fields
            if getattr(dna, f) != getattr(defaults, f))
        if not g.parti_fields:
            status = "no_fields"
        elif set_fields:
            status = "fields_set"
        else:
            status = "fields_default"
        report.append((g.id, status, set_fields))
    return tuple(report)
