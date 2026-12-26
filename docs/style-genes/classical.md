# 风格文化基因 · 古典（第三站）

2026-12-25 增量 47。继中式（第一站，增量 43）、京都町家
（第二站，增量 46）之后按现有预设序做 classical。本文是
`parti/style_genes.py` 中 `CLASSICAL_GENES` 的人类可读镜像，
条目以代码为事实源，测试钉住两者不漂移。12 条基因：
expressed 1 / partial 7 / gap 4（增量 67 拱券洞口 gap→partial；
房间谐和比、柱式、山花门廊、粗面基座无引擎后端，依赖时必须
报 capability_gap，不许用圆柱或贴图冒充）。classical 预设的
unsupported_traits 两项（column orders / rusticated base）与
gap 基因对应。

## 来源与批判评估

- Vitruvius《De architectura》（c.30-15 BC）、Vignola
  《Regola delli cinque ordini》（1562）、Palladio
  《I quattro libri dell'architettura》（1570）是柱式与比例
  的一手论著——采纳其比例系统与位置等级，但须明示：论著是
  规范体系而非实测考古。希腊多立克柱高约 5.5D（帕特农）与
  Vignola 罗马多立克 8D 是两种口径，基因中并列标注、不混引；
  Vitruvius 的人体起源说（多立克=男子、爱奥尼=女子）是古代
  解释，不是构造史证据，不作为设计依据引用。
- The Textbook of Architecture《The Anatomy of an Order》
  https://textbookofarchitecture.com/chapter/anatomy-of-an-order
  与《Palladian》https://textbookofarchitecture.com/style/palladian
  提供柱式解剖与帕拉第奥规则的二手整理（檐部=柱高 1/4、
  窗宽=房间面宽 1/5–1/4、上一层低 1/6 等）——改造采纳：
  数字写成量级/区间供 AI 建筑师判断，不写死成求解器模板；
  这与方向校正一致：基因是设计推理的知识，规则层只守
  可验收底线。
- 拒绝：把古典简化为「贴柱子+三角山花」的立面贴皮（轴线、
  比例族、三段等级才是基因）；拒绝无口径的「精确比例」
  声称；拒绝把巴洛克弧形山花、洛可可溢出装饰混进古典逻辑。

## 基因条目



### axial_symmetry · 轴线对称与主次（spatial，partial）

原理：古典建筑的秩序先是空间的：一条主轴组织平面与立面，房间沿轴成对、入口居中、主空间在轴线尽端或中心。Vitruvius 的 symmetria 原意是各部分可通约于同一模数，镜像对称是其空间后果，不是贴在立面上的图案。

- 做法：主轴先定：入口→前厅→主空间成序列，两侧房间成对排布
- 做法：对称强度按用途分级（预设 symmetry_bias 0.9 为纪念性量级；住宅可降）
- 做法：不对称只出现在次要体量，并以体量退让说明主次
- 禁忌：立面镜像、平面却无轴线序列（假对称）
- 禁忌：入口偏心又无体量理由，轴线名存实亡
- 变体：希腊神庙式四面柱廊（轴线双向）
- 变体：帕拉第奥别墅四面等值（Villa Rotonda，场地四向开放时）
- 变体：现代转译：保留轴线序列，放松镜像到体量平衡

调用：定平面时先定轴与序列再排房间；场地或功能迫使偏轴时把取舍说出来，不硬凑镜像。

引擎边界（partial）：求解器无轴线序列约束，symmetry 只是风格声明；房间成对与入口居中靠 AI 规划与评估出声。

来源：Vitruvius《De architectura》c.30-15 BC（Book III-V 柱式与比例）；Palladio《I quattro libri dell'architettura》1570；The Textbook of Architecture《Palladian》https://textbookofarchitecture.com/style/palladian

映射字段：symmetry, symmetry_bias, emphasis


### harmonic_room_ratios · 房间比例的谐和比（spatial，gap）

原理：帕拉第奥把房间尺寸系于简单比：正方形、1:√2、3:4、2:3、3:5、1:2 共七种平面形，层高取长宽的算术/几何/调和平均。比例是房间之间互相回答的系统，不是单个房间好看即可。

- 做法：主要房间长宽比优先取 1:1、3:4、2:3、1:2 量级
- 做法：相邻房间比例成族（同分母递进），层高与平面比呼应
- 做法：窗宽约房间面宽的 1/5–1/4、高约宽的 2⅙（帕拉第奥量级，供判断非定式）
- 禁忌：房间尺寸任意小数、比例只出现在文案里
- 禁忌：为凑比例静默改用户给定的面积/尺寸
- 变体：文艺复兴宫殿的连续等比房间串（enfilade）
- 变体：现代转译：只约束主空间比例，服务空间自由

调用：定房间面积时先想比例族再落平方米；与程序面积冲突时报出偏差与取舍，不无声拉伸。

引擎边界（gap）：程序层以平方米计面积，求解器无比例族约束与偏差报告。

来源：Palladio《I quattro libri dell'architettura》1570；The Textbook of Architecture《Palladian》https://textbookofarchitecture.com/style/palladian

映射字段：（无）


### tripartite_piano_nobile · 三段式与主层（piano nobile）（facade，partial）

原理：立面自下而上分基座层/主层/檐部层：底层服务、粗重，主层（piano nobile）抬升并最精致，顶层收分。三段是功能等级的外化，不是三条横线。

- 做法：三段比预设 0.20/0.65/0.15 为量级示意，主层占主导
- 做法：主层窗最高、装饰最富；上层窗逐层收小（帕拉第奥：上一层低 1/6 量级）
- 做法：入口台阶把人送上主层，基座层不开主入口大门
- 禁忌：三层等高同窗、只画分段线冒充三段式
- 禁忌：主入口落在基座层、主层反成次要
- 变体：巨柱式（giant order）一柱贯通两层统一立面
- 变体：新古典把三段压平为基座+柱廊+山花

调用：定体量与层高时先分三段与主层位置；单层建筑说明三段如何压缩，不硬套。

引擎边界（partial）：字段进 IR 且校验，但无立面分带几何层，apply 时 gap 出声；分层层高未建模。

来源：Palladio《I quattro libri dell'architettura》1570；The Textbook of Architecture《Palladian》https://textbookofarchitecture.com/style/palladian

映射字段：composition, tripartite_ratio, base_plinth_height_m


### column_orders · 柱式（五种 order）（structure，gap）

原理：柱式是整套比例系统：柱（柱础/柱身/柱头）+檐部（额枋/中楣/檐口）全由柱径模数 D 推出。托斯卡纳7D、多立克 8D、爱奥尼 9D、科林斯/混合 10D（Vignola 体系）；柱式性格（粗壮→纤细华丽）须与建筑身份匹配。

- 做法：先选柱式性格再定尺寸：公共/纪念选多立克或科林斯，住宅从简（托斯卡纳/爱奥尼）
- 做法：柱身收分（顶径约底径 5/6）+卷杀（entasis）微膨，不做直筒
- 做法：柱头形式与柱式绑定：多立克 echinus、爱奥尼涡卷、科林斯莨苕叶，不混搭
- 禁忌：把柱子当贴面装饰贴在墙上任意位置、柱头柱身错配
- 禁忌：宣称锚点 volute_capital 等于已生成柱式
- 变体：希腊多立克无柱础、柱高仅约 5.5D（帕特农）——与 Vignola 罗马体系是两种口径，不可混引
- 变体：壁柱（pilaster）是柱式的墙面转译，比例从柱式

调用：决定是否用柱式、用哪种时调用并说明性格理由；引擎只有锚点时报 gap，不用圆柱冒充柱式。

引擎边界（gap）：仅 ornament_nodes 的 volute_capital 锚点，无柱式几何后端；预设已把 column orders 列入 unsupported_traits 出声。

来源：Vitruvius《De architectura》c.30-15 BC（Book III-V 柱式与比例）；Vignola《Regola delli cinque ordini》1562（五柱式模数体系）；The Textbook of Architecture《The Anatomy of an Order》https://textbookofarchitecture.com/chapter/anatomy-of-an-order

映射字段：ornament_nodes, column_shape, column_entasis, column_radius_ratio


### intercolumniation_bay · 柱距与开间节奏（structure，partial）

原理：柱距（intercolumniation）以柱径计：Vitruvius 分密柱式 1.5D、2D、优柱式 2.25D、3D、疏柱式更宽。开间节奏决定立面呼吸，也与中楣三陇板对位绑定——节奏是结构与装饰共同的约束。

- 做法：开间数取奇数、入口占中央开间（预设 A-B-A-B-A）
- 做法：柱距与柱式性格匹配：粗壮柱式配密距，纤细配疏距
- 做法：窗洞居开间中央，不切柱、不贴柱
- 禁忌：窗洞切穿柱位或与开间节奏各行其是
- 禁忌：偶数开间入口偏心却不声明
- 变体：中央开间加宽强调入口（罗马凯旋门式）
- 变体：现代转译：结构柱网节奏保留，柱式细部放弃

调用：排立面时先定开间数与柱距再放窗；与平面柱网冲突时报出并给选项。

引擎边界（partial）：结构层 v0 有规则柱网与洞口-柱线冲突点名，但柱距不以柱径模数表达，开间未反约束平面。

来源：Vitruvius《De architectura》c.30-15 BC（Book III-V 柱式与比例）；The Textbook of Architecture《The Anatomy of an Order》https://textbookofarchitecture.com/chapter/anatomy-of-an-order

映射字段：rhythm_pattern, panel_joint_module_m


### entablature_cornice · 檐部与线脚层级（facade，partial）

原理：檐部是木构屋顶的石构转译：额枋是梁、中楣是梁头（三陇板）、檐口是出檐滴水。线脚自下而上逐级出挑，阴影层次即构造逻辑；Vignola 定檐部高为柱高 1/4、柱座 1/3。

- 做法：线脚出挑逐级递增，檐口出挑最深并形成滴水阴影带
- 做法：门窗套线脚宽约洞口宽 1/6（帕拉第奥量级），主层更富、上下层递减
- 做法：腰线（string course）对齐楼层与窗台，不任意划线
- 禁忌：线脚当贴纸贴在任意高度、与楼层/洞口不对位
- 禁忌：檐口不出挑、无阴影带仍宣称古典檐部
- 变体：多立克中楣三陇板/陇间板交替，爱奥尼齿饰檐口
- 变体：现代转译：只保留檐口出挑与腰线，细部抽象化

调用：做立面收口时定线脚层级与出挑；复杂度由 AI 按建筑等级选，不套满。

引擎边界（partial）：cornice 剖面字段已有，无线脚几何生成层。

来源：Vignola《Regola delli cinque ordini》1562（五柱式模数体系）；The Textbook of Architecture《The Anatomy of an Order》https://textbookofarchitecture.com/chapter/anatomy-of-an-order；The Textbook of Architecture《Palladian》https://textbookofarchitecture.com/style/palladian

映射字段：cornice_profile_2d, molding_complexity, relief_depth_m


### pediment_portico · 山花门廊（temple front）（roof，gap）

原理：神庙式门廊是古典建筑的身份声明：柱廊+三角山花标示入口与主轴，台阶抬升仪式感。帕拉第奥把神庙立面移植到住宅，别墅由此获得公共建筑的尊严——移植的前提是入口确为主轴。

- 做法：门廊居中对轴、宽度与中央开间组对位，不偏置
- 做法：山花坡度与主屋面呼应，山花内留白或只放一处徽饰
- 做法：台阶宽度与门廊同宽，仪式序列完整
- 禁忌：山花贴在偏心入口或车库门上冒充门廊
- 禁忌：山花与屋面坡度各行其是、比例失调
- 变体：弧形/断裂山花是巴洛克变体，与古典克制是两种逻辑
- 变体：现代转译：深挑檐+柱列暗示门廊，不做三角山花

调用：定入口形态时判断建筑身份是否配得上门廊；不配时明说降级为雨棚/凹入口。

引擎边界（gap）：无山花/门廊几何层，roof 枚举只有 flat/gable/hip。

来源：Palladio《I quattro libri dell'architettura》1570；The Textbook of Architecture《Palladian》https://textbookofarchitecture.com/style/palladian

映射字段：roof, eave_depth_m


### low_pitch_roof · 缓坡屋面与檐口收头（roof，partial）

原理：古典屋面退居幕后：缓坡（预设 30°量级）藏在檐口之后，立面以檐口线收头而非屋顶造型。屋顶是排水构造，不是造型主角——与中式屋顶的等级语言恰成对照。

- 做法：屋面坡度克制、檐口出挑（预设 0.6m 量级）收头
- 做法：四坡（hip）用于独立体量，双坡山墙只对次要面
- 做法：烟囱/设备避开主立面轴线，不破坏檐口线
- 禁忌：陡坡大屋顶压过立面三段、檐口线被打断
- 禁忌：屋面材料高饱和抢主层风头
- 变体：地中海缓坡陶瓦（mediterranean 预设 20°）是地域亲缘
- 变体：新古典平屋顶+女儿墙，檐口线保留

调用：定屋面时先保檐口线完整；气候需陡坡时说明与古典克制的取舍。

引擎边界（partial）：massing 有坡屋面面片，无出檐几何层。

来源：Vitruvius《De architectura》c.30-15 BC（Book III-V 柱式与比例）；Palladio《I quattro libri dell'architettura》1570

映射字段：roof, roof_pitch_deg, eave_depth_m


### arched_openings · 拱券洞口与帕拉第奥窗（facade，partial）

原理：拱是罗马的结构发明进入立面语言：半圆拱洞口、拱廊（arcade）连续开间；帕拉第奥窗以中央拱+两侧方窗组成三段洞口，是主层身份标记。拱的起拱线与柱式檐部对位，不是任意弧线。

- 做法：拱为半圆（rise=跨度/2，预设 arch_rise_ratio 0.5），起拱线对齐腰线或柱头
- 做法：帕拉第奥窗只用于主层中央或主空间，不满立面复制
- 做法：拱廊开间与柱距同模数，拱脚落在柱/墩上
- 禁忌：扁拱/尖拱冒充古典半圆拱（那是别的文化逻辑）
- 禁忌：拱洞切穿檐部或与开间不对位
- 变体：连续拱廊+柱式叠加（罗马斗兽场式分层柱式）
- 变体：现代转译：方洞+拱形内衬暗示，不做结构拱

调用：定洞口形态时判断拱是否与结构/等级匹配；hybrid 编译器已发真拱洞口，帕拉第奥窗/拱廊仍报 gap。

引擎边界（partial）：增量67：opening_shape=round_arch+arch_rise_ratio 驱动 hybrid 两路径真拱洞口（阶梯 spandrel 分解，饰线同轮廓）；帕拉第奥窗三段洞口、连续拱廊与拱门仍未建，solver 平面路径洞口仍矩形。

来源：Palladio《I quattro libri dell'architettura》1570；The Textbook of Architecture《Palladian》https://textbookofarchitecture.com/style/palladian

映射字段：opening_shape, arch_rise_ratio, window_widths_m, window_height_m


### rusticated_base · 粗面基座（rustication）（facade，gap）

原理：基座层以粗面石（rustication）表达承重与粗重：石块大、缝深、表面粗，与上层光面形成质感等级。粗面是结构叙事——越往下越像从大地长出。

- 做法：粗面只用于基座层，缝格与开间对位、块高均匀
- 做法：基座顶以腰线收口，与上层光面明确分界
- 做法：转角粗面石交替出头（quoins）强化角部
- 禁忌：粗面满铺全楼或贴到主层，等级叙事崩塌
- 禁忌：粗面贴图冒充石块分缝与进退
- 变体：佛罗伦萨宫殿式全立面粗面递减（粗→中→细）
- 变体：现代转译：基座深色粗糙材料代石，质感等级保留

调用：定基座处理时判断建筑是否需要粗重叙事；引擎无分缝几何时报 gap。

引擎边界（gap）：仅台基高与浮雕深度字段，无粗面分缝几何；预设已把 rusticated base 列入 unsupported_traits 出声。

来源：Palladio《I quattro libri dell'architettura》1570；The Textbook of Architecture《Palladian》https://textbookofarchitecture.com/style/palladian

映射字段：base_plinth_height_m, relief_depth_m


### stone_material · 石材与材料等级（material，expressed）

原理：古典材料按等级分工：石灰石/大理石光面用于主层与柱式，粗石用于基座，灰泥是石的平民转译但须保留分缝与线脚逻辑。色彩克制，材料本色即装饰。

- 做法：墙面浅色石/灰泥、屋面灰板岩或陶瓦、点缀青铜/深木（预设 limestone/slate_grey/bronze 量级）
- 做法：材料转换发生在段与段之间（基座/主层/檐部），不在同一面内拼贴
- 禁忌：高饱和涂料墙面冒充古典石材
- 禁忌：未知材料静默换成默认材料
- 变体：灰泥仿石（stucco）是文艺复兴以来的正当转译，须保留分缝
- 变体：砖古典（乔治亚式）以砖+石线脚构成地域变体

调用：选材按段分工与等级判断；地域材料替换时说明保留的是哪一层逻辑。

来源：Vitruvius《De architectura》c.30-15 BC（Book III-V 柱式与比例）；Palladio《I quattro libri dell'architettura》1570

映射字段：materials, material_roughness


### ornament_hierarchy · 装饰的等级与位置（ornament，partial）

原理：古典装饰服从位置等级：柱头、中楣、山花、门窗套是装饰的合法位置，墙面本身留白。装饰密度随柱式性格递增（多立克克制→科林斯华丽），不是哪里空贴哪里。

- 做法：装饰集中在构造节点（柱头/檐部/洞口套），墙面素面
- 做法：密度与柱式匹配（预设 ornament_density 0.6 为科林斯量级，多立克应显著更低）
- 做法：浮雕深度克制（预设 relief 0.15m 量级），靠阴影不靠堆料
- 禁忌：装饰满墙贴花、与构造节点无关
- 禁忌：用生成资产冒充参数化构件（Parti 拒绝 GenAI 装饰节点）
- 变体：新古典装饰更薄更平（浮雕化），洛可可则溢出框架——后者已非古典逻辑
- 变体：现代转译：只保留线脚阴影，取消具象纹样

调用：收尾阶段按柱式性格定装饰密度与位置；引擎只有锚点时报 gap。

引擎边界（partial）：仅锚点与密度字段，无纹样几何后端。

来源：Vignola《Regola delli cinque ordini》1562（五柱式模数体系）；The Textbook of Architecture《The Anatomy of an Order》https://textbookofarchitecture.com/chapter/anatomy-of-an-order

映射字段：ornament_density, molding_complexity, ornament_nodes, relief_depth_m
