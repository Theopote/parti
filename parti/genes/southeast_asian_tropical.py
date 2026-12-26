"""Culture genes for southeast_asian_tropical (WP-8, increment 71)."""
from __future__ import annotations

from .types import StyleGene

_SEA_STILT = ("Wikipedia《Stilt house》"
              "https://en.wikipedia.org/wiki/Stilt_house")
_SEA_RUMAH = ("Wikipedia《Rumah gadang》"
              "https://en.wikipedia.org/wiki/Rumah_gadang")
_SEA_INDO = ("Wikipedia《Architecture of Indonesia》"
             "https://en.wikipedia.org/wiki/Architecture_of_Indonesia")
_SEA_THAI = ("Wikipedia《Thai architecture》"
             "https://en.wikipedia.org/wiki/Thai_architecture")
_SEA_TROP = ("Wikipedia《Tropical modernism》"
             "https://en.wikipedia.org/wiki/Tropical_modernism")

# "Southeast Asian tropical" spans Malay, Thai, Indonesian and
# wider vernaculars that share a climate section -- raised living
# floor, deep eave, veranda threshold, permeable walls -- not a
# single look. This set serves the southeast_asian_tropical
# preset (stilt-raised floor, deep hip eave, louvered openings).
# Resort exoticism (thatch-look roofs on sealed air-conditioned
# boxes) is the opposite of the logic recorded here; the genes
# state the climate/spatial reasoning that also transfers to
# schools, clinics and community halls in hot-humid regions.

SOUTHEAST_ASIAN_TROPICAL_GENES = (
    StyleGene(
        id="stilt_raised_living",
        name_zh="架空抬高·生活层离地",
        dimension="spatial",
        principle=("高脚屋把生活层抬离地面：避洪水与地面潮气、"
                   "防虫兽、让风从屋下穿过带走热湿，架空层本身"
                   "是储物/劳作/纳凉的半室外空间。抬高高度由"
                   "水位、地形与使用决定，不是造型姿态。"),
        guidance=("抬高量与洪水位/坡地/用途一起定，1.5–2.5m"
                  "量级常见，不照搬数字",
                  "架空层保持通透，围合它等于取消架空的理由",
                  "楼梯是过渡仪式的一部分，位置与门廊一起定"),
        taboos=("实心台基冒充架空、屋下不通风仍宣称高脚逻辑",
                "架空层封成车库/储藏间后仍卖热带通风叙事",
                "无洪水无潮气场地无理由抬高只为异域感"),
        variants=("马来高脚屋（tiang seri 主柱+架空层）",
                  "泰式高脚屋（架空层作日常活动）",
                  "现代转译：柱网架空+开放底层，须明示结构替换"),
        ai_use=("湿热/洪泛场地先定抬高理由与高度再排平面；"
                "引擎台基为实心体块时明示开放柱底未表达。"),
        sources=(_SEA_STILT, _SEA_INDO),
        parti_fields=("base_plinth_height_m", "structure_exposure",
                      "column_shape"),
        capability="partial",
        gap_note=("预设以 base_plinth_height_m 1.8m 表达抬高量，"
                  "但编译器台基是实心盒体、非开放柱底，屋下"
                  "通风与架空层使用未建，不冒充真架空。"),
    ),
    StyleGene(
        id="veranda_threshold",
        name_zh="门廊阈限·半室外的生活",
        dimension="spatial",
        principle=("serambi/阳台式门廊是热带住宅的真正起居空间："
                   "深檐下、通风、避雨，接待、劳作、纳凉都在"
                   "这层阈限里发生，室内反而是睡眠与储藏。"
                   "门廊深度决定它能不能站人、摆椅、过日子。"),
        guidance=("门廊净深 1.8m 量级起步，浅于站人深度只是檐廊装饰",
                  "门廊朝向避西晒、迎主导风，与入口楼梯同侧组织",
                  "门廊与室内之间用可开敞的隔扇而非实墙"),
        taboos=("0.6m 假阳台冒充门廊生活空间",
                "门廊封玻璃成阳光房、通风逻辑消失",
                "门廊朝西无遮阳、下午无法使用"),
        variants=("马来 serambi（前廊接待）",
                  "泰式ระเบียง/露台（家庭活动平台）",
                  "现代转译：深檐下外廊，须报深度与朝向"),
        ai_use=("排平面先给门廊留真实深度与朝向再分室内；"
                "引擎外廊只在体积路径发射时如实标注。"),
        sources=(_SEA_STILT, _SEA_THAI),
        parti_fields=("eave_depth_m", "gallery_depth_m"),
        capability="partial",
        gap_note=("增量77 预设声明 gallery_depth_m=1.8 两路径"
                  "同发地面外廊；门廊的家具/活动语义、平面"
                  "连通与北向环绕未建。"),
    ),
    StyleGene(
        id="cross_ventilation_plan",
        name_zh="穿堂风·平面即风道",
        dimension="spatial",
        principle=("湿热气候舒适靠空气流动带走体表湿热：平面"
                   "进深浅、开口对位、隔断可开敞，让主导风穿过"
                   "主要房间。开口大小与位置是通风设计，不是"
                   "窗墙比数字游戏；无风模拟时不承诺降温量。"),
        guidance=("主要房间双侧开口对位，进深与开口一起定",
                  "低窗进风、高处排风，热空气有出路",
                  "西向开口最小并遮阳，东/南向迎风开敞"),
        taboos=("深进深平面加小窗宣称自然通风",
                "开口不对位、隔墙堵死风道",
                "量化承诺降温几度却无模拟或实测依据"),
        variants=("马来屋长向迎风、山墙通风",
                  "印尼 pendopo 开敞柱厅（四面无墙）",
                  "现代转译：浅进深+对位开口，须报未模拟"),
        ai_use=("定平面进深与开口先画风的路径；引擎无气流"
                "模拟时明示通风未经验证，不报降温数字。"),
        sources=(_SEA_TROP, _SEA_INDO),
        parti_fields=("wwr_by_orientation", "window_widths_m",
                      "window_height_m", "window_sill_m",
                      "climate_affinity"),
        capability="partial",
        gap_note=("预设分朝向窗墙比（西小东/南大）与低窗台大"
                  "开口表达意图，但无气流/热工模拟，穿堂风"
                  "效果未经验证。"),
    ),
    StyleGene(
        id="deep_eave_rain_shade",
        name_zh="深挑檐·遮阳挡雨的屋顶边缘",
        dimension="roof",
        principle=("热带暴雨与高角度日照下，深挑檐（1.5m 量级"
                   "以上）同时遮墙、护窗、让雨天仍可开窗通风，"
                   "檐下阴影带是立面的主要表情。挑檐深度与"
                   "墙高、窗位、雨向一起算，不是越深越好——"
                   "过深压暗室内、抗风上拔。"),
        guidance=("挑檐深度与墙面开口位置对位，窗在檐影内",
                  "檐口滴水线离墙足够远，雨水不回溅墙面",
                  "挑檐支撑（斜撑/悬挑梁）与深度一起设计"),
        taboos=("浅檐加深色墙面冒充热带遮阳",
                "深檐无支撑逻辑、檐口下垂无排水",
                "挑檐只做正立面、侧墙暴雨直打"),
        variants=("马来屋四面深檐",
                  "泰式多层檐（檐口分层收分）",
                  "现代转译：大挑檐金属屋面，须报抗风上拔"),
        ai_use=("定屋顶先定挑檐深度与窗位关系；引擎发射檐"
                "几何时核对檐影是否真罩住开口。"),
        sources=(_SEA_STILT, _SEA_TROP),
        parti_fields=("roof", "eave_depth_m", "roof_pitch_deg"),
        capability="expressed",
        gap_note="",
    ),
    StyleGene(
        id="steep_hip_roof_drainage",
        name_zh="陡四坡顶·暴雨快速排水",
        dimension="roof",
        principle=("季风暴雨要求陡坡（35–45°量级）快速排水，"
                   "四坡顶四面护墙、抗风优于大山墙；坡面材料"
                   "（茅草/瓦/金属）与坡度匹配，茅草陡坡才"
                   "不漏。屋顶体量常大于墙体，比例由此而来。"),
        guidance=("坡度与屋面材料一起定，茅草配最陡",
                  "四坡收口与檐口排水成系统，不只做造型",
                  "屋顶下通风层（阁楼/吊顶空腔）与坡度一起想"),
        taboos=("缓坡茅草造型顶、雨季漏水",
                "陡坡顶配无排水檐口、雨水冲墙",
                "屋顶比例照搬温带住宅、墙面无檐保护"),
        variants=("马来屋四坡/歇山式 limas",
                  "米南加保 rumah gadang 高耸山墙（例外分支）",
                  "现代转译：陡坡金属顶，须报雨噪声与隔热"),
        ai_use=("多雨气候默认陡坡并核对材料；干旱场地先质疑"
                "陡坡的造价与热工代价。"),
        sources=(_SEA_RUMAH, _SEA_INDO),
        parti_fields=("roof", "roof_pitch_deg", "materials"),
        capability="expressed",
        gap_note="",
    ),
    StyleGene(
        id="tiered_roof_layers",
        name_zh="多层叠檐·屋顶的分层",
        dimension="roof",
        principle=("泰式/巴厘式多层屋顶把大屋面分成叠置的层，"
                   "层间空隙排热通风、减小单层檐口的雨水量，"
                   "等级也由层数表达（寺庙/王室多层、民居单层）。"
                   "分层是通风与等级系统，不是叠蛋糕造型。"),
        guidance=("层数与建筑等级对应，民居不僭用多层",
                  "层间空隙真实通风，不做实心假分层",
                  "每层檐口独立排水，不层层滴到下层墙面"),
        taboos=("民居叠三层檐只为异域造型",
                "假分层实心堆叠、无通风空隙",
                "多层檐配密封空调盒、逻辑自相矛盾"),
        variants=("泰式寺庙多层屋顶（等级表达）",
                  "巴厘 meru 塔多层（宗教建筑，勿挪民居）",
                  "现代转译：双层屋面通风层，须明示构造"),
        ai_use=("需要叠檐先定等级理由与层间通风；引擎无多层"
                "屋顶几何时报 capability_gap，不用退台冒充。"),
        sources=(_SEA_THAI, _SEA_INDO),
        parti_fields=(),
        capability="gap",
        gap_note=("unsupported trait 'multi-tier stacked roof "
                  "layers'：无多层叠檐几何与层间通风模型。"),
    ),
    StyleGene(
        id="timber_post_frame",
        name_zh="木柱框架·柱网先行",
        dimension="structure",
        principle=("传统东南亚住宅是柱网框架：主柱（tiang seri）"
                   "先立、梁枋榫接、墙体是填充围护可拆可换，"
                   "平面因此可开敞、可扩建。柱距决定开间与"
                   "屋面跨度，墙不开洞承重。"),
        guidance=("先定柱网模数再排墙与开口，墙在柱间填充",
                  "柱脚防潮防蚁（石础/抬高）与框架一起设计",
                  "扩建沿柱网延伸，不破坏主框架"),
        taboos=("承重墙平面贴木柱装饰冒充框架",
                "柱距随意、屋面跨度与柱网无关",
                "木柱直接埋土无防潮构造"),
        variants=("马来屋 tiang seri 主柱体系",
                  "泰式榫卯可拆框架（整屋可迁移）",
                  "现代转译：钢/混凝土框架+轻填充，须明示替换"),
        ai_use=("排平面先落柱网再分房间；引擎柱只在体积路径"
                "发射时如实标注，非结构计算。"),
        sources=(_SEA_STILT, _SEA_THAI),
        parti_fields=("structure_exposure", "column_shape",
                      "column_radius_ratio"),
        capability="partial",
        gap_note=("预设 expressed_frame+方柱已设，体积路径发射"
                  "柱实例，form 路径具名未发射；榫卯节点与"
                  "柱网求解未建，非结构计算。"),
    ),
    StyleGene(
        id="kerawang_ventilation_lattice",
        name_zh="通风格栅·kerawang 镂空板",
        dimension="facade",
        principle=("kerawang 是马来建筑的镂空通风板：装在墙"
                   "上部/山墙/门楣，关窗时仍通风、透光不透视，"
                   "图案（植物/几何）有地域与等级语法。它是"
                   "通风构件先于装饰，孔隙率决定风量。"),
        guidance=("格栅位置在高处排热、低处进风，成系统布置",
                  "孔隙率与隐私/防雨一起定，不只选图案",
                  "图案题材与地域对应，不乱拼异域纹样"),
        taboos=("实墙贴格栅图案冒充通风板",
                "格栅封死在玻璃后、无空气路径",
                "图案拼贴多国纹样只为热带感"),
        variants=("马来 kerawang 木镂空板",
                  "印尼 jalousie 百叶窗（可调角度分支）",
                  "现代转译：穿孔板，须报孔隙率与风量未验"),
        ai_use=("需要通风格栅先定位置与孔隙率；引擎无镂空格"
                "栅几何时报 capability_gap，不用百叶实例或"
                "贴图冒充 kerawang。"),
        sources=(_SEA_INDO, _SEA_STILT),
        parti_fields=(),
        capability="gap",
        gap_note=("unsupported trait 'kerawang ventilation "
                  "lattice'：通风格栅具名 gap，无镂空板几何"
                  "与孔隙率模型，木百叶不冒充。"),
    ),
    StyleGene(
        id="louvered_operable_openings",
        name_zh="百叶可开敞洞口·调风调光",
        dimension="facade",
        principle=("热带洞口要能全开迎风、半开挡雨、关上防盗"
                   "仍通风：木百叶/可调格栅/整面推拉扇是调节"
                   "装置，不是固定玻璃。洞口尺寸因此偏大、"
                   "窗台偏低，人与风的关系直接。"),
        guidance=("主要洞口可开敞面积与固定玻璃分开报",
                  "百叶角度可调或有挡雨位置，不做固定假百叶",
                  "防虫网/防盗格与通风面积一起算，不事后堵死"),
        taboos=("固定大玻璃加假百叶贴图冒充可调洞口",
                "百叶全封死、室内靠空调仍宣称被动通风",
                "洞口大但无防雨防虫构造"),
        variants=("马来木百叶窗+雕花气窗",
                  "泰式整面推拉木扇",
                  "现代转译：可调外遮阳百叶，须报可动构造"),
        ai_use=("定洞口先分可开敞/固定/通风三类面积；引擎"
                "百叶为单实例时明示间距与可调性未建。"),
        sources=(_SEA_TROP, _SEA_THAI),
        parti_fields=("shading_type", "shading_spacing_m",
                      "shading_depth_m", "window_sill_m",
                      "window_height_m"),
        capability="partial",
        gap_note=("预设 vertical_timber_louvers 在体积路径每窗"
                  "发一实例，间距参数未用具名、form 路径具名"
                  "未发射；可调角度/推拉扇/防虫网未建。"),
    ),
    StyleGene(
        id="timber_bamboo_weathering",
        name_zh="木竹材料·湿热中的维护",
        dimension="material",
        principle=("木、竹、茅草在湿热气候里是可再生但需维护的"
                   "材料系统：防蚁防腐、通风干燥、定期更换"
                   "茅草与竹编墙，风化与苔痕是时间层。材料"
                   "逻辑包含维护周期，不是免维护的仿木贴皮。"),
        guidance=("木材离地通风、端头防潮，构造先于选色",
                  "茅草/竹编报更换周期与防火间距",
                  "不同部位材料分工（柱硬木、墙竹编、顶茅草）"),
        taboos=("仿茅草塑料顶冒充 atap 且不报防火问题",
                "木纹贴皮贴在混凝土盒上宣称木构",
                "全屋同一种仿木材料无部位分工"),
        variants=("马来硬木柱+木板墙+atap 茅草顶",
                  "印尼竹构（现代竹建筑分支）",
                  "现代转译：防腐木/金属顶，须报维护差异"),
        ai_use=("配材料先定部位分工与维护周期再选色；引擎"
                "材料只是槽位名时明示无质感与耐久验证。"),
        sources=(_SEA_INDO, _SEA_STILT),
        parti_fields=("materials", "weathering_rain_streak",
                      "weathering_moss_height_m",
                      "weathering_edge_wear"),
        capability="partial",
        gap_note=("预设材料槽位已设（木板墙/atap 顶/硬木），但"
                  "无材质后端与防蚁防火模型，质感与耐久未经"
                  "真机渲染验收。"),
    ),
    StyleGene(
        id="carved_gable_finials",
        name_zh="山墙饰件·chofa 与 tunjuk langit",
        dimension="ornament",
        principle=("泰式 chofa（山墙尖饰）、马来 tunjuk langit"
                   "（屋脊端饰）标记屋顶的端点与等级，形态源于"
                   "神话与地域传统，不是通用异域尖角。饰件"
                   "位置在屋脊/山墙端点，数量与等级对应。"),
        guidance=("饰件只在屋脊/山墙端点，成对成系统",
                  "形态与地域传统对应，泰/马来不混用",
                  "民居饰件克制，寺庙等级不挪用"),
        taboos=("每个檐角插尖饰只为热带感",
                "chofa 与 tunjuk langit 混搭拼贴",
                "饰件贴在平屋顶盒子上无屋顶逻辑"),
        variants=("泰式 chofa（寺庙/王室等级）",
                  "马来 tunjuk langit（民居屋脊端饰）",
                  "现代转译：屋脊端点构件精细化，题材从简"),
        ai_use=("需要山墙饰件先定地域与等级；引擎无饰件几何"
                "时报 capability_gap，不用屋脊饰件开关冒充。"),
        sources=(_SEA_THAI, _SEA_INDO),
        parti_fields=(),
        capability="gap",
        gap_note=("unsupported trait 'carved gable finials'："
                  "无 chofa/tunjuk langit 几何，ridge_ornament "
                  "不冒充。"),
    ),
    StyleGene(
        id="carved_panel_density",
        name_zh="雕花板·位置与密度",
        dimension="ornament",
        principle=("雕花集中在气窗、门楣、楼梯栏板、山墙板等"
                   "通风与过渡节点，密度随等级与观看距离变化；"
                   "雕花与通风常是同一构件（镂空即雕花）。"
                   "满墙雕刻不是传统逻辑。"),
        guidance=("雕花集中在气窗/门楣/栏板等节点",
                  "镂空雕花先算通风与隐私，再定图案",
                  "密度与等级对应，辅助面素面"),
        taboos=("满墙浮雕贴图冒充木雕",
                "雕花封死通风口、只剩图案",
                "宗教/王室纹样作无意义风格贴纸"),
        variants=("马来气窗雕花（通风+装饰合一）",
                  "泰式山墙木雕板",
                  "现代转译：节点构件精细化，图案从简"),
        ai_use=("定装饰先定节点与等级再定密度；引擎无雕刻"
                "后端时报 gap 边界，不用贴图冒充。"),
        sources=(_SEA_INDO, _SEA_THAI),
        parti_fields=("ornament_density", "molding_complexity",
                      "cornice_profile_2d"),
        capability="partial",
        gap_note=("预设装饰密度与线脚复杂度已设，但无木雕生成"
                  "后端，气窗/门楣雕花未建。"),
    ),
)
