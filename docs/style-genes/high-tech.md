# 风格文化基因 · 高技派（第七站）

2026-12-26 增量 51。继中式（第一站，增量 43）、京都町家
（第二站，增量 46）、古典（第三站，增量 47）、清水混凝土
（第四站，增量 48）、地中海/托斯卡纳（第五站，增量 49）、
北欧木屋（第六站，增量 50）之后按现有预设序做 high_tech，
为预设序最后一站（plain 无风格，不做基因）。本文是
`parti/style_genes.py` 中 `HIGH_TECH_GENES` 的人类可读
镜像，条目以代码为事实源，测试钉住两者不漂移。12 条基因：
expressed 1 / partial 7 / gap 4（增量 74 斜撑杆件落地后
外露桁架与拉杆 gap→partial；斜交网格外壳、设备即立面、
环境表皮、运动与标识无引擎后端，依赖时
必须报 capability_gap，不许用斜线图案、菱形贴图、假管子或
假标识框冒充）。high_tech 预设的 unsupported_traits 三项
（exposed trusses / tie rods、services as facade
composition、signage mount points）与三个 gap 基因一一
对应；其余两个 gap（diagrid 外壳、环境表皮）是本轮新照出
的引擎缺口，预设未曾声明，基因中明示。另照出三处预设
缺口已于增量 52 补值：wwr_by_orientation 南 0.60/东 0.55/
西 0.40/北 0.65（均值 0.55，西低避低阳、北高取漫射）、
shading_type horizontal_fins（间距/深度 0.45m 量级）、
panel_joint_module_m 1.5（与窗宽对位）；遮阳与分格无几何
后端，仍报 capability_gap，数值非环境模拟结论。

范围说明：「高技派」不是一种风格——罗杰斯/皮亚诺的里外
翻转与颜色编码、福斯特的悬吊结构与全球预制、后期环境
diagrid 合法分化；名称由记者推广、并非所有被归入的建筑师
共同的宣言。玻璃盒子贴斜线装饰三者都不是。本站变体字段
逐条点名分支，并把维护与能耗代价写进基因，不浪漫化。

## 来源与批判评估

- RSHP《Centre Pompidou》https://rshp.com/projects/culture-and-leisure/centre-pompidou/
  与 Dezeen《Centre Pompidou: high-tech architecture's
  inside-out landmark》2019 https://www.dezeen.com/2019/11/05/centre-pompidou-piano-rogers-high-tech-architecture/
  给里外翻转的可核查事实：结构设备外置换约 48m 无柱楼板、
  用地一半作公共广场、蓝/绿/黄/红颜色编码、铸钢牛腿单件
  约 10 吨、信息墙立面建成时被取消——采纳为空间与立面
  逻辑，未建成意图明示；RSHP 为设计方自述，灵活性收益
  按其口径引用。
- Dezeen《Lloyd's building is Richard Rogers' first
  high-tech office block》2019 https://www.dezeen.com/2019/11/19/lloyds-building-richard-rogers-high-tech-london/
  给六座服务塔、塔顶蓝色维护吊车、玻璃电梯与防火驱动的
  不锈钢选材——采纳为服务外置与维护逻辑。
- Dezeen《Foster's Hong Kong HSBC building is a
  revolutionary high-tech skyscraper》2019 https://www.dezeen.com/2019/11/27/norman-foster-hsbc-building-hong-kong-bank/
  给悬吊桁架、地面层开放、跨国预制装配（钢在英国、服务
  模块在日本、玻璃铝板在美国）——采纳为结构与部件逻辑；
  「世界最佳银行建筑」类宣传语不采信。
- ArchEyes《The Gherkin by Foster + Partners》
  https://archeyes.com/the-gherkin-swiss-re-headquarters-by-foster-partners-sustainable-elegance/
  给 diagrid 外壳与螺旋光井通风——改造采纳，其节能
  百分比为设计方估算口径，基因中明示不当实测。
- SAH Archipedia《Eames House》
  https://sah-archipedia.org/buildings/CA-01-037-0071
  给目录标准件拼装与改方案部件复用——采纳为工业化部件
  的住宅尺度源头。
- Architectural Record《Paris's Centre Pompidou to Close
  in September 2025 for a Major Revamp》
  https://www.architecturalrecord.com/articles/16980-pariss-centre-pompidou-to-close-in-september-2025-for-a-major-revamp
  与 Harvard Design Magazine《The Theory and Practice of
  Impermanence》https://www.harvarddesignmagazine.org/articles/the-theory-and-practice-of-impermanence/
  给反面证据：蓬皮杜 2025 年起关闭大修、换围护与冷热
  系统目标降耗约 40%（该刊口径；其他报道有不同百分比，
  本站只引此一口径并注明）、外置线缆检修要悬空拆盖板故
  部分移回室内、塞恩斯伯里中心铝板约十年整面更换——
  采纳为维护与能耗代价，拒绝「外置必然好维护」「免维护
  高技」叙事。批判保留：以上多为二手整理与设计方自述；
  拒绝斜线图案冒充桁架、菱形贴图冒充 diagrid、假管子
  四色涂装、无遮阳大玻璃宣称绿色。

## 基因条目


### inside_out_served_servant · 里外翻转·被服务与服务空间（spatial，partial）

原理：高技派的空间原点是把通常藏起来的东西翻到外面：蓬皮杜把结构、设备、楼梯电梯推到立面外侧，换得内部大跨无柱、可任意重排的楼板；劳埃德大厦把六座服务塔（楼梯、电梯、厕所舱、设备竖井）甩到平面周边，中央留给被服务的交易大厅。路易·康的被服务/服务之分在这里被字面翻到建筑外皮上。预设 composition free、symmetry none 与此一致。

- 做法：先分被服务空间与服务空间，再决定服务部分外置、周边化还是集中成核，不默认塞中央核
- 做法：服务外置的收益（内部净空、可更换）与代价（外露风化、检修登高）成对报
- 做法：小体量（住宅/咖啡馆）按比例缩小：设备墙/服务带外置即可，不硬套六座服务塔
- 禁忌：内部仍是中央核+吊顶藏管线，外墙贴几根管子冒充里外翻转
- 禁忌：服务外置但检修无通道，把维护难题留给业主不报
- 变体：罗杰斯支：服务塔/管线外露、颜色编码（蓬皮杜、劳埃德）
- 变体：福斯特支：结构与服务退到周边、内部精密克制（汇丰银行）
- 变体：现代转译：服务核可达化（检修面朝外）而不全外露，逻辑保留、风化代价降级明示

调用：排平面先判服务空间的位置与寿命，再排被服务空间；引擎无服务塔语义时报 gap，不用立面装饰冒充。

引擎边界（partial）：平面求解器不认识被服务/服务之分，无服务塔/外置设备带类型；composition free 只是构图标签。依赖此基因时必须报 capability_gap。

来源：RSHP《Centre Pompidou》https://rshp.com/projects/culture-and-leisure/centre-pompidou/；Dezeen《Lloyd's building is Richard Rogers' first high-tech office block》2019 https://www.dezeen.com/2019/11/19/lloyds-building-richard-rogers-high-tech-london/

映射字段：composition, symmetry, emphasis

### column_free_flexible_plate · 无柱灵活楼板（spatial，partial）

原理：里外翻转买到的东西是时间：蓬皮杜约 48m 无柱跨、每层约 7500m² 可任意重构，建筑被设想为可改写的框架而非定型的房间集合；汇丰把楼板悬吊在桅杆桁架上，内部同样无柱。灵活性是结构投资换来的，不是把隔墙画少一点。

- 做法：大跨与无柱范围随方案报跨度量级与结构代价，不只说开放平面
- 做法：隔墙按可拆重组设计，固定点只留服务与结构
- 做法：小项目把灵活性落在可变隔断与家具层，不为无柱硬上大跨桁架
- 禁忌：柱网照旧穿过主要空间，宣称灵活无柱
- 禁忌：为灵活性预留的层高与荷载余量被静默吃掉仍称可变
- 变体：文化/办公大跨支（蓬皮杜、汇丰）
- 变体：住宅小跨支：框架+填充分离，隔墙可移（伊姆斯住宅的目录部件逻辑）

调用：定结构网格时先问未来要改什么；改不了的地方明说，不把开放平面当灵活性证据。

引擎边界（partial）：结构层 v0 是规则柱网，无大跨/悬吊楼板与跨度-代价评估；平面求解器不验无柱净空。依赖此基因时必须报 capability_gap。

来源：Dezeen《Centre Pompidou: high-tech architecture's inside-out landmark》2019 https://www.dezeen.com/2019/11/05/centre-pompidou-piano-rogers-high-tech-architecture/；Dezeen《Foster's Hong Kong HSBC building is a revolutionary high-tech skyscraper》2019 https://www.dezeen.com/2019/11/27/norman-foster-hsbc-building-hong-kong-bank/

映射字段：composition, structure_exposure

### public_ground_plane · 公共地面层（spatial，partial）

原理：高技派地标常把地面还给城市：蓬皮杜只占用地一半，另一半是斜坡公共广场；汇丰把楼板架起，地面层整片开放、扶梯穿过公共空间上到中庭。公共性来自剖面决定（占多少地、地面通不通），不是入口做大一点。

- 做法：占地比例与地面通透性先定，广场/架空层与街道动线接通
- 做法：公共地面层的风环境与遮蔽随方案报，架空层下灌风是代价不是风情
- 做法：小项目转译为前院/骑楼式半公共带，不硬做架空
- 禁忌：裙房占满用地+大台阶，宣称公共开放
- 禁忌：架空层被围栏与安检切碎仍称城市客厅
- 变体：广场支（蓬皮杜：建筑退让一半用地）
- 变体：架空支（汇丰：结构悬吊换地面通透）
- 变体：现代转译：首层通透+可达屋顶，公共层上移须明示

调用：定总图时先判地面归谁；引擎只有广场面片时把架空/通透的缺口报出来。

引擎边界（partial）：masterplan 有 plaza 公共空间面片，无架空地面层/首层通透剖面与风环境评估。依赖此基因时必须报 capability_gap。

来源：RSHP《Centre Pompidou》https://rshp.com/projects/culture-and-leisure/centre-pompidou/；Dezeen《Foster's Hong Kong HSBC building is a revolutionary high-tech skyscraper》2019 https://www.dezeen.com/2019/11/27/norman-foster-hsbc-building-hong-kong-bank/

映射字段：composition, emphasis

### serviced_roof_maintenance · 屋顶设备层与可达维护（roof，partial）

原理：平屋顶在高技派不是造型收尾而是设备层：劳埃德的服务塔顶有蓝色维护吊车与设备箱体，清洗与更换从设计之初就留了位置。预设 flat 屋顶+立边金属屋面是这个逻辑的简化版；设备往哪放、怎么吊上去换，必须与屋顶一起判。

- 做法：屋顶设备、检修通道、吊装点成套排，不把设备藏进女儿墙后就不管
- 做法：平屋顶排水坡度与防水层更换周期随方案报
- 做法：屋顶公共化（花园/露台）与设备层分区，不互相冒充
- 禁忌：效果图屋顶空无一物，实际设备无处放
- 禁忌：设备外露但无检修通道，换一台机器要拆立面
- 变体：设备外露支（劳埃德塔顶吊车+设备箱）
- 变体：设备集成支：屋顶机房与结构桁架层合一（汇丰悬吊层）
- 变体：现代转译：光伏+设备共置，发电与维护一起算

调用：定屋顶时把设备与维护当程序排；引擎无设备层时报 partial，不画空屋顶冒充。

引擎边界（partial）：massing 有平屋顶面片，无屋顶设备/吊装/检修通道建模与排水评估。依赖此基因时必须报 capability_gap。

来源：Dezeen《Lloyd's building is Richard Rogers' first high-tech office block》2019 https://www.dezeen.com/2019/11/19/lloyds-building-richard-rogers-high-tech-london/；Architectural Record《Paris's Centre Pompidou to Close in September 2025 for a Major Revamp》https://www.architecturalrecord.com/articles/16980-pariss-centre-pompidou-to-close-in-september-2025-for-a-major-revamp

映射字段：roof, materials

### exposed_trusses_tie_rods · 外露桁架与拉杆（structure，partial）

原理：结构即立面是高技派最可辨认的基因：蓬皮杜的格构柱+铸钢牛腿（gerberette，单件约 10 吨）把 48m 桁架楼板挂在外侧柱列上，汇丰的双层高悬吊桁架（衣架桁架）直接写在立面上。杆件的粗细与节点是受力图，不是图案。预设 unsupported_traits 明示 exposed trusses / tie rods 未支持。

- 做法：桁架/拉杆先有受力路径再谈造型，杆件量级与跨度成套报
- 做法：节点（牛腿、销接、铸钢件）是构造主角，转译时保留节点逻辑
- 做法：预设 cantilever_strategy diagonal_struts 增量 74 起在 hybrid 两路径发射南北立面斜撑杆件（入口开间跳过具名），但杆件断面只是量级、非结构计算，不得宣称已承重或已有桁架/拉杆
- 禁忌：幕墙上贴斜线图案冒充桁架、杆件不受力
- 禁忌：拉杆只作装饰细杆，与真实荷载无关仍称张拉结构
- 变体：格构+牛腿支（蓬皮杜）
- 变体：桅杆悬吊支（汇丰）
- 变体：现代转译：外露钢桁架+防火涂层，防火构造明示不假装裸钢

调用：定结构时先画受力路径；引擎只有南北立面斜撑杆件、无桁架/拉杆/节点后端，报 partial（预设已声明桁架缺口），不用斜线贴图冒充。

引擎边界（partial）：预设 unsupported_traits: exposed trusses / tie rods；增量 74 起 diagonal_struts 在 hybrid 两路径发射南北立面交替斜撑（3.6m 结构开间、角度 25-65 度纪律、入口开间跳过具名），但东/西立面、桁架、拉杆、牛腿节点几何仍无，断面 0.18m 只是量级非结构计算、不作悬挑承重声称。依赖此基因时必须报 capability_gap。

来源：Dezeen《Centre Pompidou: high-tech architecture's inside-out landmark》2019 https://www.dezeen.com/2019/11/05/centre-pompidou-piano-rogers-high-tech-architecture/；Dezeen《Foster's Hong Kong HSBC building is a revolutionary high-tech skyscraper》2019 https://www.dezeen.com/2019/11/27/norman-foster-hsbc-building-hong-kong-bank/

映射字段：structure_exposure, cantilever_strategy

### diagrid_perimeter_shell · 斜交网格外壳（structure，gap）

原理：后期高技派把结构收进表皮：伦敦 30 St Mary Axe 的钢斜交网格（diagrid）绕周圈同时承重抗风，内部只剩中央核，螺旋光井把采光与自然通风带进深平面。斜交网格的节点间距、杆件角度与平面形状是同一个决定；节能数字为设计方估算口径，不当实测结论引用。

- 做法：diagrid 只在体量与高度值得时用，节点模数与幕墙分格对位
- 做法：光井/中庭与结构网格一起判，通风路径画得出才宣称自然通风
- 做法：小体量用斜撑框架转译，不硬套整圈diagrid
- 禁忌：方盒子外墙画菱形线冒充 diagrid 外壳
- 禁忌：引用设计方节能估算当建成实测
- 变体：塔楼 diagrid 支（30 St Mary Axe、Hearst Tower）
- 变体：低层斜撑支：单面斜撑框架+玻璃，结构逻辑保留

调用：选结构体系时先判体量是否撑得起 diagrid；引擎无此后端时报 gap，不用菱形贴图。

引擎边界（gap）：无 diagrid 周圈外壳/节点几何与螺旋光井建模；增量 74 的南北立面斜撑是低层斜撑框架转译，不是 diagrid 外壳；relief_depth_m 0.45 不是斜交网格，预设未曾声明此缺口，本轮新照出。依赖此基因时必须报 capability_gap。

来源：ArchEyes《The Gherkin by Foster + Partners》https://archeyes.com/the-gherkin-swiss-re-headquarters-by-foster-partners-sustainable-elegance/

映射字段：structure_exposure, cantilever_strategy, relief_depth_m

### services_as_facade · 设备即立面·颜色编码（facade，gap）

原理：蓬皮杜把设备按功能涂色写在立面上：蓝=空调通风、绿=水、黄=电气、红=交通（电梯与自动扶梯管）。颜色是图例不是装饰，建筑自己解释自己。代价同样真实：外置管线风吹日晒，2025 年起的大修中部分线缆检修被移回室内，因为悬在高空拆 50kg 级盖板并不好维护。预设 unsupported_traits 明示 services as facade composition 未支持。

- 做法：管线外露先有真实系统与走向，颜色按功能编码并附图例
- 做法：外露设备的风化、保温、检修登高方式随方案报
- 做法：小项目只外露一类系统（如雨水/遮阳构件），不凑齐四色
- 禁忌：假管子贴墙+四色涂装，里面什么系统都没有
- 禁忌：宣称外置必然好维护，不报登高与风化代价
- 变体：全外露颜色编码支（蓬皮杜）
- 变体：服务塔支：设备成塔外置、立面本体克制（劳埃德）
- 变体：现代转译：设备带可达化+局部外露，图例逻辑保留

调用：做立面时先问哪些系统值得外露、为什么；引擎无设备立面时报 gap（预设已声明）。

引擎边界（gap）：预设 unsupported_traits: services as facade composition；无管线/风管/颜色编码几何后端，painted_steel 只是材料名。依赖此基因时必须报 capability_gap。

来源：Dezeen《Centre Pompidou: high-tech architecture's inside-out landmark》2019 https://www.dezeen.com/2019/11/05/centre-pompidou-piano-rogers-high-tech-architecture/；Architectural Record《Paris's Centre Pompidou to Close in September 2025 for a Major Revamp》https://www.architecturalrecord.com/articles/16980-pariss-centre-pompidou-to-close-in-september-2025-for-a-major-revamp

映射字段：materials, ornament_density, relief_depth_m

### large_glazed_openings · 大玻璃开洞（facade，expressed）

原理：透明是高技派的默认立面：预设窗墙比 0.55、窗宽 1.5/1.8m、窗台 0.3m、窗高 2.1m、墙体材料 glass_curtain，室内活动与结构一起被看见。玻璃的比例先于分格细节决定建筑性格，也先于一切决定热工账单。

- 做法：窗墙比取预设量级并与结构模数对位，大玻璃给主要空间与景观面
- 做法：窗台低至 0.3m 时防护与家具布置一起判
- 做法：玻璃面积与遮阳/朝向成对报（见环境表皮基因），不单报通透感
- 禁忌：四面 0.55 玻璃不分朝向，宣称节能通透
- 禁忌：深色镜面玻璃冒充透明，室内外关系反转不说明
- 变体：全玻璃幕墙支（办公/文化）
- 变体：玻璃+实板混排支：服务面实、被服务面透（蓬皮杜幕墙背衬）
- 变体：住宅转译：大玻璃只给起居面，卧室收小保私密

调用：排窗时先定朝向分化与模数，再定玻璃比例；预设字段已可直接表达开洞量级。

来源：Dezeen《Centre Pompidou: high-tech architecture's inside-out landmark》2019 https://www.dezeen.com/2019/11/05/centre-pompidou-piano-rogers-high-tech-architecture/；Dezeen《Foster's Hong Kong HSBC building is a revolutionary high-tech skyscraper》2019 https://www.dezeen.com/2019/11/27/norman-foster-hsbc-building-hong-kong-bank/

映射字段：window_ratio_target, window_widths_m, window_sill_m, window_height_m, materials

### environmental_skin · 环境表皮·遮阳与通风（facade，gap）

原理：成熟期高技派把表皮当环境机器：双层幕墙空腔遮阳、螺旋光井驱动自然通风、汇丰的太阳镜面把日光反射进中庭。反面证据同样明确：蓬皮杜建成于不考虑气候变化的年代，2025 年起关闭大修，目标之一是靠更换玻璃围护与冷热系统把能耗降约 40%（Architectural Record 口径）。预设已设朝向分化与水平遮阳翼（增量 52 补 station 7 照出的缺口），但无环境模拟验收。

- 做法：大玻璃必须配遮阳/朝向分化/通风路径至少一项，逐面判
- 做法：双层表皮报空腔维护与防火分隔代价，不只报节能
- 做法：节能数字注明口径（设计估算/实测/改造目标），不混用
- 禁忌：0.55 玻璃+无遮阳宣称绿色高技
- 禁忌：把改造目标百分比当建成性能引用
- 变体：双层幕墙支（空腔遮阳+通风）
- 变体：光井通风支（30 St Mary Axe 螺旋光井）
- 变体：低技转译：外遮阳构件+可开启扇，环境逻辑保留、系统简化明示

调用：定表皮时逐面算太阳与风；预设朝向分化与水平翼是起始量级、非模拟结论，气候不同时主动调整，引擎无双层表皮时报 gap。

引擎边界（gap）：无双层幕墙/光井通风/日照模拟后端；预设已设 wwr_by_orientation（南 0.60/东 0.55/西 0.40/北 0.65，均值 0.55）与 horizontal_fins 遮阳（间距/深度 0.45m 量级，增量 52 补 station 7 新照出的缺口）；遮阳无几何后端、apply_style 照报 capability_gap。依赖此基因时必须报 capability_gap。

来源：ArchEyes《The Gherkin by Foster + Partners》https://archeyes.com/the-gherkin-swiss-re-headquarters-by-foster-partners-sustainable-elegance/；Architectural Record《Paris's Centre Pompidou to Close in September 2025 for a Major Revamp》https://www.architecturalrecord.com/articles/16980-pariss-centre-pompidou-to-close-in-september-2025-for-a-major-revamp

映射字段：wwr_by_orientation, shading_type, shading_depth_m, window_ratio_target

### industrial_kit_of_parts · 工业化部件系统（material，partial）

原理：高技派的材料逻辑是工厂而非工地：伊姆斯住宅用工业目录里的标准钢梁、玻璃板、拉索拼装，改方案时部件几乎全部复用；汇丰的钢结构在英国预制、服务模块来自日本、玻璃铝板来自美国，整栋楼是运到香港装配的部件系统。部件可更换、可升级是这套逻辑的承诺，定制件昂贵是它的账单。

- 做法：构件按模数与目录规格选，定制件逐件报理由与造价
- 做法：连接方式（栓接/挂接）可拆可换，不全焊死
- 做法：预设分格模数 1.5m 与窗宽对位（增量 52），方案里核对目录规格与开间
- 禁忌：每块板都异形定制，宣称工业化装配
- 禁忌：部件不可单独更换，坏一块拆一面墙仍称 kit of parts
- 变体：目录部件支（伊姆斯住宅：标准件拼装）
- 变体：全球预制支（汇丰：跨国制造现场装配）
- 变体：现代转译：装配式模块+本地供应链，碳排与运输一起算

调用：定材料时先问哪些是目录件、哪些定制、坏了怎么换；引擎无部件清单时报 partial。

引擎边界（partial）：材料调色板只有 glass_curtain/painted_steel 通用名；预设 panel_joint 模数 1.5m/缝 0.02m（增量 52，与窗宽1.5/1.8m 对位）；无部件清单/连接节点/更换路径建模，立面分格无几何后端。依赖此基因时必须报 capability_gap。

来源：SAH Archipedia《Eames House》https://sah-archipedia.org/buildings/CA-01-037-0071；Dezeen《Foster's Hong Kong HSBC building is a revolutionary high-tech skyscraper》2019 https://www.dezeen.com/2019/11/27/norman-foster-hsbc-building-hong-kong-bank/

映射字段：materials, panel_joint_module_m, panel_joint_groove_m

### honest_materials_maintenance · 真实材料与维护代价（material，partial）

原理：钢、玻璃、铝板不掩饰自己是高技派的材料伦理，但诚实包含账单：福斯特塞恩斯伯里中心建成约十年后整面铝板因材料反应劣化而更换，蓬皮杜的亚克力扶梯罩与围护系统在大修中整体更新。轻、薄、精密的围护寿命短于结构，维护与更换周期是设计的一部分，不是交付后的意外。

- 做法：每种外露材料报预期寿命、维护方式与更换路径
- 做法：涂装钢的防腐与重涂周期随方案报，沿海/工业环境加码
- 做法：玻璃破损更换的吊装与备件规格先留口径
- 禁忌：宣称免维护高技，围护寿命只字不提
- 禁忌：用仿钢铝塑板冒充结构钢，材料伦理与构造一起造假
- 变体：不锈钢支（劳埃德服务塔：防火要求驱动选材）
- 变体：涂装钢支（蓬皮杜：颜色编码+定期重涂）
- 变体：现代转译：耐候/可回收材料替换，寿命口径明示

调用：定材料时把寿命与维护摆给用户一起选；引擎无寿命模型时报 partial，不承诺免维护。

引擎边界（partial）：材料名与风化字段已有，无材料寿命/维护周期/更换成本模型；painted_steel 不区分涂装体系与防腐等级。依赖此基因时必须报 capability_gap。

来源：Harvard Design Magazine《The Theory and Practice of Impermanence》https://www.harvarddesignmagazine.org/articles/the-theory-and-practice-of-impermanence/；Architectural Record《Paris's Centre Pompidou to Close in September 2025 for a Major Revamp》https://www.architecturalrecord.com/articles/16980-pariss-centre-pompidou-to-close-in-september-2025-for-a-major-revamp

映射字段：materials, weathering_rain_streak, weathering_edge_wear

### movement_signage_ornament · 运动与标识即装饰（ornament，gap）

原理：高技派的装饰是运动与信息：蓬皮杜红色自动扶梯管斜穿主立面，人流本身成为立面事件；原方案还有信息墙立面（建成时被取消，须明示是未建成意图）。预设 ornament_density 0.2、relief 0.45m 是这个逻辑的参数影子；unsupported_traits 明示 signage mount points 未支持。

- 做法：交通动线（楼梯/扶梯/连桥）外露时按立面构图排，不事后贴
- 做法：标识预留安装点与供电，位置与结构模数对位
- 做法：颜色只给功能与运动，不作无意义彩色点缀
- 禁忌：外墙挂假扶梯管/假标识框，里面没有交通与信息系统
- 禁忌：把未建成的信息墙当蓬皮杜建成事实引用
- 变体：运动外露支（蓬皮杜扶梯管、劳埃德玻璃电梯）
- 变体：信息立面支：媒体幕墙为现代后裔，光污染与能耗代价明示

调用：收尾时问装饰是否来自运动/信息/结构本身；无来源的装饰删掉，引擎无标识后端时报 gap（预设已声明）。

引擎边界（gap）：预设 unsupported_traits: signage mount points；无标识安装点/外露交通几何后端，ornament_density 0.2 与 relief 0.45 在 hybrid 回执中被点名无几何。依赖此基因时必须报 capability_gap。

来源：RSHP《Centre Pompidou》https://rshp.com/projects/culture-and-leisure/centre-pompidou/；Dezeen《Lloyd's building is Richard Rogers' first high-tech office block》2019 https://www.dezeen.com/2019/11/19/lloyds-building-richard-rogers-high-tech-london/

映射字段：ornament_density, relief_depth_m, materials
