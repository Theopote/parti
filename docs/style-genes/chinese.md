# 风格文化基因 · 中式（第一站）

2026-12-25，Navi 定：不同风格建筑有其文化基因，要研究归类成
AI 建筑师可调用、可解释、可变通的设计知识，不是写死模板；
第一站中式，借鉴 FormaCraft 正在推进的中式做法。

本文是 `parti/style_genes.py` 中 `CHINESE_GENES` 的人类可读
镜像，条目以代码为事实源，测试钉住两者不漂移。每条基因含：
文化来源/空间逻辑（原理）、比例细部惯例（做法）、禁忌、变体
边界、AI 调用方式、来源、映射到的 StyleDNA 字段，以及引擎
当前能表达多少（expressed / partial / gap）。gap 不是缺陷
清单的修辞：AI 设计依赖 gap 基因时必须报 capability_gap，
不许用贴图或改名预设冒充。

## 借鉴 FormaCraft 什么、差异在哪

来源：Theopote/FormaCraft_Mod @ d0b90f0 的
`docs/architecture/CHINESE_ARCHITECTURE_DEVELOPMENT_PLAN.md`、
`CHINESE_HALL_ACCEPTANCE.md`、`CHINESE_COURTYARD_ACCEPTANCE.md`
（屋型形式关系另引故宫博物院《紫禁城宫殿屋顶式样》）。

采纳（逻辑层）：

- **三层模型**：风格（时代/地域/表达）/ 单体类型（殿堂、正房、
  厢房、门楼、廊、亭、塔）/ 群落布局（轴线、连接、朝向）分开，
  不把「寺庙」映射成一座大殿即宣称完成。Parti 的基因维度
  （spatial/roof/structure/facade/material/ornament）与之对应：
  spatial 基因管群落与朝向，其余管单体。
- **屋型逐一区分**：硬山止于山墙、悬山端部外挑、歇山端坡+上部
  山墙、庑殿四坡无山墙；形式携带等级信息。
- **院落组织**：正房/厢房/门楼朝院内开门、轴线通畅、院心露天、
  回廊空间不足明确拒绝而不穿房。
- **不静默纪律**：未知变体点名拒绝不降级；材料未知点名拒绝
  不回退；反馈报实际状态不报请求状态（斗拱关则彩画实际为关）。
  这与 Parti 的 capability_gap / 降级出声是同一条纪律。
- **近似不冒充史实**：方块化曲率不是历史举折算法、紧凑承托
  不是历史铺作层数——Parti 同样标注每条基因的引擎边界。

差异（不照搬）：

- **单位与词汇**：FormaCraft 是 Minecraft 方块格（出檐 0–3 格、
  屋脊升高 3–18 格），Parti 是米制 UE 几何。基因里只保留
  比例/量级关系（如出檐与墙高比、三段比），不移植格数。
- **主体不同**：FormaCraft 的生成器把规则写进代码；Parti 的
  设计主体是 AI 建筑师，基因是供其判断的知识，确定性层只守
  可验收底线。同一基因在不同项目（官式/民居/现代转译）应被
  AI 以不同强度调用，禁忌与变体就是为此而写。
- **验收不同**：FormaCraft 验最终方块与游戏内通行；Parti 验
  平面/评估/几何契约，UE 真机验收另见
  `docs/ue-acceptance-checklist.md`。

## 基因条目


### 轴线与院落组织（`axis_courtyard` · spatial · partial）

- **原理**：礼制与家族秩序外化为空间：中轴对称、主房居北朝南、厢房分列两侧、门楼在轴线入口，院落是围合出的露天房间而非建筑之间的剩余空地。FormaCraft 三层模型把这层归为群落布局，与单体类型、风格分开。
- **做法**：一进院落四体围合：正房/左右厢房/门楼，各房朝院内开门，屋脊平行入口立面
- **做法**：轴线路径门楼→院心→正房保持通畅净空，院心留露天
- **做法**：主次靠位置与屋型分级，不靠放大装饰
- **禁忌**：把院落当停车场式剩余空间、建筑各自朝外开门
- **禁忌**：轴线被子体或回廊切断仍宣称院落成立
- **禁忌**：以一座大殿冒充寺庙/院落群落
- **变体**：多进院（纵深递进、等级递增）
- **变体**：园林式自由布局（轴线让位于游线与借景，与礼制院落是两种逻辑，不可混用同一套规则）
- **变体**：江南民居小天井（围合更紧、采光通风优先）
- **AI 调用**：做群落/院落类方案时先定轴线与主次，再放单体；单体方案只借对称与朝向，不硬套院落。是否礼制轴线还是园林游线由 AI 按用途判断并说明。
- **Parti 字段**：`symmetry`, `symmetry_bias`
- **引擎边界**：masterplan 有 courtyard_complex 布局与轴线，但正房/厢房/门楼的礼制分级与朝院开门未建模；单体平面无院落围合。
- **来源**：FormaCraft docs/architecture/CHINESE_ARCHITECTURE_DEVELOPMENT_PLAN.md；FormaCraft docs/architecture/CHINESE_COURTYARD_ACCEPTANCE.md

### 南向采光与朝向（`south_orientation` · spatial · expressed）

- **原理**：坐北朝南是气候与礼制共同的结论：南面迎光纳阳、北面少开洞御寒，东西面控制西晒。朝向先于立面构图决定开窗多少。
- **做法**：南向窗墙比显著高于北向（neo_chinese 预设南 0.48 / 北 0.22 / 东西 0.30，是量级示意非定式）
- **做法**：主要房间占南向面宽，服务空间让到北侧
- **禁忌**：四面等窗墙比、把主房间放到北向再靠加大玻璃补救
- **变体**：南方湿热地区加大出檐与通风洞口，北向亦可开窗
- **变体**：临街/景观面可与南向冲突，须显式取舍不静默
- **AI 调用**：定平面时先排朝向与房间面宽，再谈立面；与场地街道/景观冲突时把取舍摆给用户。
- **Parti 字段**：`wwr_by_orientation`, `window_ratio_target`
- **来源**：FormaCraft docs/architecture/CHINESE_COURTYARD_ACCEPTANCE.md；Parti docs/site-context.md

### 屋顶形制与等级（`roof_hierarchy` · roof · partial）

- **原理**：屋顶是中式建筑的等级语言：庑殿>歇山>悬山>硬山（官式序位），形式本身携带身份信息，不是四种可互换的造型。FormaCraft 四型逐一实现并区分：硬山止于山墙、悬山端部外挑、歇山端坡+上部山墙、庑殿四坡无山墙。
- **做法**：选型先问建筑身份与用途，再问好看：民居/厢房硬山、重要单体歇山、最高等级庑殿
- **做法**：院落内主房屋型高于厢房，形成可读的主次
- **做法**：屋脊平行入口立面，脊向即建筑的朝向声明
- **禁忌**：给普通民居/附属房上庑殿顶冒充等级
- **禁忌**：未知屋型静默降级成别的屋顶（FormaCraft 与 Parti 共同纪律：点名拒绝或报 capability_gap）
- **变体**：重檐（副檐环带）用于更高等级或楼阁
- **变体**：攒尖用于亭阁塔的收分顶点
- **变体**：江南民居硬山+马头墙是地域变体，不是官式降级
- **AI 调用**：AI 按用途与主次选屋型并说明等级理由；引擎不支持的形制必须报 gap，不许用 hip 冒充歇山。
- **Parti 字段**：`roof`, `roof_pitch_deg`, `ridge_ornament`
- **引擎边界**：StyleDNA 屋顶枚举只有 flat/gable/hip：hip 近似庑殿、gable 近似硬山/悬山，歇山与攒尖无枚举、重檐无几何层。
- **来源**：FormaCraft docs/architecture/CHINESE_ARCHITECTURE_DEVELOPMENT_PLAN.md；故宫博物院《紫禁城宫殿屋顶式样》dpm.org.cn/building/talk/223583

### 举折曲面、出檐与翘角（`roof_curve_eave` · roof · partial）

- **原理**：屋面下缓上陡的凹曲（举折）与深出檐、角部起翘共同构成中式屋顶的轻盈感：出檐护墙遮阳，曲面把排水与轮廓合一。FormaCraft 以归一化坡程幂函数近似曲率并明示不是历史举折算法。
- **做法**：出檐深度与墙高成比例（neo_chinese 1.8m 为现代转译量级），檐下形成连续阴影带
- **做法**：曲率克制：下缓上陡可读即可，翘角只在歇山/庑殿四角渐变抬升，不做孤立装饰块
- **禁忌**：直坡大平板冒充中式屋面
- **禁忌**：翘角脱离屋面结构单独贴角饰
- **禁忌**：出檐深到压暗室内却不报采光代价
- **变体**：北方官式曲面平缓庄重，南方民居翘角更飞扬
- **变体**：现代转译可只保留出檐阴影、放弃曲面，须明示取舍
- **AI 调用**：定屋面时同时报出檐的采光/遮阳代价；曲率与翘角强度由 AI 按地域气质选，不套固定值。
- **Parti 字段**：`eave_depth_m`, `roof_curve_concavity`
- **引擎边界**：举折公式已在 geometry 验证、massing 面片仍平面；翘角无参数。neo_chinese 已把举折列入 unsupported_traits 出声。
- **来源**：FormaCraft docs/architecture/CHINESE_ARCHITECTURE_DEVELOPMENT_PLAN.md；FormaCraft docs/architecture/CHINESE_HALL_ACCEPTANCE.md

### 开间柱网（`bay_grid` · structure · partial）

- **原理**：木构逻辑：柱网先行，墙是填充。面阔以开间计数（奇数开间、明间居中最大），柱位决定门窗位置——窗只占柱间、不切柱。FormaCraft 契约：总尺寸与开间冲突必须报告，不无提示改用户尺寸。
- **做法**：开间数取奇数，入口占明间；柱距均匀量化、每开间留净空
- **做法**：立面节奏 A-B-A-B-A 与开间对位，不另 invent 节奏
- **禁忌**：窗洞切穿柱位
- **禁忌**：偶数开间导致入口偏心却不声明
- **禁忌**：尺寸与开间冲突时静默改尺寸
- **变体**：减柱造/移柱造（内部抽柱换大空间，辽金做法）
- **变体**：现代转译保留柱网节奏、墙体可为玻璃
- **AI 调用**：排平面与立面时先定开间数与柱距，再放门窗；冲突时报出并给选项。
- **Parti 字段**：`rhythm_pattern`, `panel_joint_module_m`, `structure_exposure`
- **引擎边界**：结构层 v0 有规则柱网与洞口-柱线冲突点名，但柱网尚不反约束平面求解，开间计数未进程序层。
- **来源**：FormaCraft docs/architecture/CHINESE_ARCHITECTURE_DEVELOPMENT_PLAN.md

### 斗拱铺作与檐下承托（`dougong_bracket` · structure · partial）

- **原理**：斗拱是结构与装饰的合一：层层出跳把屋檐荷载收回柱头，同时形成檐下最密的阴影层次。时代越早铺作越大越真承重，晚期趋装饰。FormaCraft 做紧凑柱顶承托并明示不对应历史铺作层数。
- **做法**：承托只出现在柱头与檐口之间，止于屋面以下、不穿出屋面
- **做法**：现代转译可用抽象分层托架（abstracted_dougong）表达出跳逻辑，不必复刻构件
- **禁忌**：把斗拱当贴花贴在墙面任意位置
- **禁忌**：宣称参数化托架等于历史铺作制度
- **变体**：唐宋大铺作（结构主角）/ 明清小斗拱（装饰化）
- **变体**：江南民居多不用斗拱，以牛腿/撑拱代之
- **AI 调用**：决定檐下层次时调用；AI 选抽象程度并说明，引擎只有锚点接口时报 gap。
- **Parti 字段**：`cantilever_strategy`, `ornament_nodes`, `column_shape`
- **引擎边界**：增量 76 起 stepped_brackets 有抽象分层托架几何（南北柱头线斗+两跳华栱/横栱杆件、出跳受檐深约束）；东西/转角铺作、昂/耍头、彩画未建，非历史铺作制度、不作承重声称。
- **来源**：FormaCraft docs/architecture/CHINESE_ARCHITECTURE_DEVELOPMENT_PLAN.md；FormaCraft docs/architecture/CHINESE_HALL_ACCEPTANCE.md

### 台基与三段式（`plinth_tripartite` · facade · partial）

- **原理**：建筑坐落在台基上而非直接落地：台基抬升身份、防潮、组织台阶；立面自下而上台基/屋身/屋顶三段，屋顶段占比大是中式轮廓的识别特征。
- **做法**：台基高与建筑等级成比例（neo_chinese 0.9m 现代量级；官式更高）
- **做法**：三段比屋顶段不小于约四分之一（预设 0.15/0.60/0.25）
- **做法**：台阶对齐明间入口，不移动建筑中心锚点
- **禁忌**：无台基直接落地又宣称官式
- **禁忌**：屋顶段压成薄盖子、三段比例失衡
- **变体**：民居台基低矮近于散水
- **变体**：坛庙台基多层叠涩为礼制核心
- **AI 调用**：定体量时先分三段再细化；台基高度是身份判断，由 AI 按用途定。
- **Parti 字段**：`base_plinth_height_m`, `tripartite_ratio`, `composition`
- **引擎边界**：字段进 IR 且校验，但无立面分带/台基几何层，apply 时 gap 出声。
- **来源**：FormaCraft docs/architecture/CHINESE_ARCHITECTURE_DEVELOPMENT_PLAN.md；FormaCraft docs/architecture/CHINESE_HALL_ACCEPTANCE.md

### 立面开间细部与格扇（`facade_bay_detail` · facade · partial）

- **原理**：立面按开间重复组织：每开间窗台/窗楣/檐枋成组，格扇门窗以棂格划分光影，入口开间保持通道净空。FormaCraft V1 立面层次：挑出窗台窗楣+连续檐枋，入口开间只设窗楣不设阻挡窗台。
- **做法**：细部跟随开间重复，入口开间豁免阻挡构件
- **做法**：棂格/格栅密度与采光需求平衡，南面可密、北面从简
- **禁忌**：细部跨开间乱贴、入口被窗台/栏杆堵住
- **禁忌**：格扇纹样当墙纸满铺无开间逻辑
- **变体**：北方格扇厚重保暖，江南长窗通透
- **变体**：现代转译以竖向木格栅（vertical_timber_louvers）代棂格
- **AI 调用**：做立面时按开间排细部并保入口净空；格栅密度由 AI 按朝向与隐私判断。
- **Parti 字段**：`shading_type`, `shading_spacing_m`, `molding_complexity`, `cornice_profile_2d`
- **引擎边界**：增量75 竖向格栅杆件已发（间距/孔隙率具名），但格扇纹样（冰裂/步步锦等）与可开启扇未建。
- **来源**：FormaCraft docs/architecture/CHINESE_ARCHITECTURE_DEVELOPMENT_PLAN.md

### 回廊与灰空间（`corridor_gallery` · spatial · partial）

- **原理**：廊是中式建筑的过渡器官：檐下回廊连接各房、遮阳避雨、形成室内外之间的灰空间，院心保持露天。FormaCraft 实体回廊：柱列避让连接口与轴线，连接段廊顶低于房屋檐口，空间不足明确拒绝而不穿房。
- **做法**：廊宽以柱间净宽计（通行净高优先），环路连续、转角闭合
- **做法**：廊顶低于主房檐口，主次可读
- **禁忌**：回廊穿房或堵死轴线路径
- **禁忌**：空间不足时硬塞回廊压缩院心至消失
- **变体**：园林曲廊（随地形转折、框景）
- **变体**：现代转译为深挑檐下的半室外带
- **AI 调用**：院落/群落方案决定连接方式时调用；放不下就明说放弃或改布局，不硬塞。
- **Parti 字段**：`gallery_depth_m`
- **引擎边界**：增量77 声明 gallery_depth_m 已发地面南/东/西檐廊（甲板+梁+柱杆件、入口避让），但环院连接各房的回廊布局、北向环绕与上层廊未建。
- **来源**：FormaCraft docs/architecture/CHINESE_ARCHITECTURE_DEVELOPMENT_PLAN.md；FormaCraft docs/architecture/CHINESE_COURTYARD_ACCEPTANCE.md

### 材料与色彩惯例（`material_palette` · material · expressed）

- **原理**：材料按部位分工：灰瓦屋面、白墙或灰砖墙、木柱梁、石台基；色彩克制，彩画只在檐下构件点缀。材料错误不静默回退（FormaCraft：未知材料点名拒绝，不变成空气墙）。
- **做法**：屋面深灰/青灰、墙面白或灰、木作深色，构成明度三级
- **做法**：彩色只出现在檐下/脊饰等小面积构件
- **禁忌**：大面积高饱和墙面冒充中式
- **禁忌**：未知材料静默换成默认材料
- **变体**：官式黄/绿琉璃瓦为等级专属，民居禁用
- **变体**：徽派粉墙黛瓦、江南青砖是地域配色
- **AI 调用**：选材时按部位分工与等级约束；地域配色由 AI 按项目地点判断。
- **Parti 字段**：`materials`, `material_roughness`
- **来源**：FormaCraft docs/architecture/CHINESE_ARCHITECTURE_DEVELOPMENT_PLAN.md；FormaCraft docs/architecture/CHINESE_HALL_ACCEPTANCE.md

### 脊饰与鸱吻（`ridge_ornament` · ornament · partial）

- **原理**：屋脊两端与垂脊的兽件既是瓦作收头也是等级与辟邪的符号；现代转译保留抽象轮廓即可，位置逻辑（脊端/檐角）比造型细节更重要。
- **做法**：饰件只落在脊端、垂脊、檐角等构造节点
- **做法**：尺度与屋面成比例（预设 abstracted_chiwen 0.8m）
- **禁忌**：饰件贴到墙面/屋面中部
- **禁忌**：用生成资产冒充参数化构件（Parti 拒绝 GenAI 装饰节点）
- **变体**：官式吻兽完整序列 / 民居简化脊头
- **变体**：现代建筑可只以脊线收头暗示
- **AI 调用**：收尾屋顶时决定是否加脊饰及抽象程度。
- **Parti 字段**：`ridge_ornament`, `ornament_nodes`, `ornament_density`
- **引擎边界**：仅锚点接口（roof_ridge_end），无脊饰几何后端。
- **来源**：FormaCraft docs/architecture/CHINESE_ARCHITECTURE_DEVELOPMENT_PLAN.md

### 彩画与藻井（`painting_caisson` · ornament · gap）

- **原理**：彩画绘于梁枋斗拱、藻井收于室内顶心，都是结构构件的表面秩序而非独立装饰层。FormaCraft 最新增量新增额枋彩画、藻井天花、飞椽构件支持，且彩画依附斗拱端帽、关斗拱则彩画实际为关——反馈报实际状态不报请求状态。
- **做法**：彩画跟随梁枋/额枋走向，藻井对位明间顶心
- **做法**：室内顶面秩序与平面明间对位
- **禁忌**：彩画脱离构件满墙涂绘
- **禁忌**：请求了彩画就宣称已生成（实际状态为准）
- **变体**：官式和玺/旋子/苏式彩画等级分明
- **变体**：现代转译以木色分段代替彩绘
- **AI 调用**：室内与檐下细化阶段调用；引擎无后端时明确报 gap，不用贴图冒充。
- **Parti 字段**：`lighting_accent_targets`
- **引擎边界**：无彩画/藻井几何与材质层；仅檐下灯光锚点沾边。
- **来源**：FormaCraft docs/architecture/CHINESE_HALL_ACCEPTANCE.md；FormaCraft HEAD d0b90f0 提交说明

## 与 neo_chinese 预设的关系

`presets/neo_chinese.json` 是这套基因的一次现代转译取值
（唐风意象、出檐 1.8m、南向 WWR 0.48、抽象斗拱/鸱吻锚点），
不是基因本身：换项目时 AI 应回到基因重新判断取值，而不是
复制预设。`preset_gene_report` 可逐基因读出预设实际设置了
哪些字段；回廊（corridor_gallery）已由 gallery_depth_m 声明（增量77）、彩画藻井
（painting_caisson）为 gap，预设的 unsupported_traits 已把
举折与格扇出声，与基因边界一致。

## 后续

- 其余风格逐站深挖（队列：风格文化基因研究），每站同格式：
  来源/空间逻辑/比例细部/禁忌变体/AI 调用方式/引擎边界。
- gene_brief 接入 architect_agent / LLM 提示词的时机：等真机
  验收结论回来对齐 roadmap 后再接，避免提示词先行于能力。
