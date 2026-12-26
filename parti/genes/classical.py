"""Culture genes for classical."""
from __future__ import annotations

from .types import StyleGene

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
        ai_use=("定洞口形态时判断拱是否与结构/等级匹配；hybrid "
                "编译器已发真拱洞口，帕拉第奥窗/拱廊仍报 gap。"),
        sources=(_PALLADIO, _PALLADIAN),
        parti_fields=("opening_shape", "arch_rise_ratio",
                      "window_widths_m",
                      "window_height_m"),
        capability="partial",
        gap_note=("增量67：opening_shape=round_arch+arch_rise_ratio "
                  "驱动 hybrid 两路径真拱洞口（阶梯 spandrel 分解，"
                  "饰线同轮廓）；帕拉第奥窗三段洞口、连续拱廊与"
                  "拱门仍未建，solver 平面路径洞口仍矩形。"),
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

