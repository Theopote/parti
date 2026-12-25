"""Style culture genes — design knowledge the AI architect calls on.

Increment 43 (2026-12-25, Navi): a style is not only a parameter
preset (``parti/style.py`` StyleDNA). Behind the parameters sits a
culture: where the forms come from, what spatial logic they serve,
which proportions and details are conventional, what is taboo, and
where the variants legitimately diverge. This module records that
layer as typed, sourced entries the AI architect can consult while
designing — guidance for judgement, not a template that decides.

First station: Chinese (中式), distilled from FormaCraft's Chinese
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

GENE_SETS = {"chinese": CHINESE_GENES}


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
