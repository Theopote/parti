# 风格文化基因 · 东南亚热带高脚屋（第十站，WP-8 第三套新传统）

2026-12-26 增量 71。WP-8 扩充全球建筑传统的第三套：
`southeast_asian_tropical` 预设 + 12 条基因。本文是
`parti/genes/southeast_asian_tropical.py` 的人类可读镜像，条目以代码为
事实源，测试钉住两者不漂移。12 条基因：expressed 2 /
partial 7 / gap 3（expressed+partial 占 75%，达 WP-8 验收
线）；gap 三条（多层叠檐、kerawang 通风格栅、山墙饰件）
与预设 unsupported_traits 三项对应，依赖时必须报
capability_gap，不许用退台、木百叶或屋脊饰件冒充。复用
既有参数：深挑檐 1.8m（体积路径发外廊/檐托）、陡四坡顶
42°、木百叶、抬高量 1.8m；实心台基不冒充开放架空柱底，
具名 partial。

范围说明：「东南亚热带」横跨马来/泰/印尼等传统，共享的是
气候剖面（抬高生活层、深檐、门廊阈限、透气墙体）不是单
一外观，变体字段逐条点名分支。度假村式异域贴皮（密封空调
盒加茅草造型顶）与本套逻辑相反，不作风格基因贴皮；同一
气候逻辑可迁移到湿热地区的学校、诊所、社区厅。

## 来源与批判评估

- Wikipedia《Stilt house》https://en.wikipedia.org/wiki/Stilt_house
  与《Architecture of Indonesia》
  https://en.wikipedia.org/wiki/Architecture_of_Indonesia
  给架空/柱网/材料分工的跨地域框架——采纳为气候剖面逻辑，
  地区差异逐条写进 variants，不合成单一「热带模板」。
- Wikipedia《Rumah gadang》https://en.wikipedia.org/wiki/Rumah_gadang
  与《Thai architecture》https://en.wikipedia.org/wiki/Thai_architecture
  给陡坡顶例外分支（米南加保高耸山墙）与多层檐/饰件的
  等级语法——采纳，并据此把叠檐与饰件定为 gap：无等级
  理由时叠檐只是符号。
- Wikipedia《Tropical modernism》
  https://en.wikipedia.org/wiki/Tropical_modernism
  给现代转译（遮阳/通风剖面进入现代建筑）——改造采纳：
  其度假/殖民语境的异域叙事不取，只取气候剖面方法；
  通风与遮阳维度并列，不被度假村叙事吞掉。
- 批判保留：以上为二手整理（非一手测绘）；拒绝茅草造型
  贴皮、假百叶、格栅图案贴图、量化降温承诺、宗教/王室
  纹样贴纸。

## 基因条目


### stilt_raised_living · 架空抬高·生活层离地（spatial，partial）

原理：高脚屋把生活层抬离地面：避洪水与地面潮气、防虫兽、让风从屋下穿过带走热湿，架空层本身是储物/劳作/纳凉的半室外空间。抬高高度由水位、地形与使用决定，不是造型姿态。

做法：抬高量与洪水位/坡地/用途一起定，1.5–2.5m量级常见，不照搬数字；架空层保持通透，围合它等于取消架空的理由；楼梯是过渡仪式的一部分，位置与门廊一起定。

禁忌：实心台基冒充架空、屋下不通风仍宣称高脚逻辑；架空层封成车库/储藏间后仍卖热带通风叙事；无洪水无潮气场地无理由抬高只为异域感。

变体：马来高脚屋（tiang seri 主柱+架空层）；泰式高脚屋（架空层作日常活动）；现代转译：柱网架空+开放底层，须明示结构替换。

调用：湿热/洪泛场地先定抬高理由与高度再排平面；引擎台基为实心体块时明示开放柱底未表达。

缺口：预设以 base_plinth_height_m 1.8m 表达抬高量，但编译器台基是实心盒体、非开放柱底，屋下通风与架空层使用未建，不冒充真架空。

来源：Wikipedia《Stilt house》https://en.wikipedia.org/wiki/Stilt_house；Wikipedia《Architecture of Indonesia》https://en.wikipedia.org/wiki/Architecture_of_Indonesia。

### veranda_threshold · 门廊阈限·半室外的生活（spatial，partial）

原理：serambi/阳台式门廊是热带住宅的真正起居空间：深檐下、通风、避雨，接待、劳作、纳凉都在这层阈限里发生，室内反而是睡眠与储藏。门廊深度决定它能不能站人、摆椅、过日子。

做法：门廊净深 1.8m 量级起步，浅于站人深度只是檐廊装饰；门廊朝向避西晒、迎主导风，与入口楼梯同侧组织；门廊与室内之间用可开敞的隔扇而非实墙。

禁忌：0.6m 假阳台冒充门廊生活空间；门廊封玻璃成阳光房、通风逻辑消失；门廊朝西无遮阳、下午无法使用。

变体：马来 serambi（前廊接待）；泰式ระเบียง/露台（家庭活动平台）；现代转译：深檐下外廊，须报深度与朝向。

调用：排平面先给门廊留真实深度与朝向再分室内；引擎外廊由 gallery_depth_m 声明两路径同发（增量77）。

缺口：增量77 预设声明 gallery_depth_m=1.8 两路径同发地面外廊；门廊的家具/活动语义、平面连通与北向环绕未建。

来源：Wikipedia《Stilt house》https://en.wikipedia.org/wiki/Stilt_house；Wikipedia《Thai architecture》https://en.wikipedia.org/wiki/Thai_architecture。

### cross_ventilation_plan · 穿堂风·平面即风道（spatial，partial）

原理：湿热气候舒适靠空气流动带走体表湿热：平面进深浅、开口对位、隔断可开敞，让主导风穿过主要房间。开口大小与位置是通风设计，不是窗墙比数字游戏；无风模拟时不承诺降温量。

做法：主要房间双侧开口对位，进深与开口一起定；低窗进风、高处排风，热空气有出路；西向开口最小并遮阳，东/南向迎风开敞。

禁忌：深进深平面加小窗宣称自然通风；开口不对位、隔墙堵死风道；量化承诺降温几度却无模拟或实测依据。

变体：马来屋长向迎风、山墙通风；印尼 pendopo 开敞柱厅（四面无墙）；现代转译：浅进深+对位开口，须报未模拟。

调用：定平面进深与开口先画风的路径；引擎无气流模拟时明示通风未经验证，不报降温数字。

缺口：预设分朝向窗墙比（西小东/南大）与低窗台大开口表达意图，但无气流/热工模拟，穿堂风效果未经验证。

来源：Wikipedia《Tropical modernism》https://en.wikipedia.org/wiki/Tropical_modernism；Wikipedia《Architecture of Indonesia》https://en.wikipedia.org/wiki/Architecture_of_Indonesia。

### deep_eave_rain_shade · 深挑檐·遮阳挡雨的屋顶边缘（roof，expressed）

原理：热带暴雨与高角度日照下，深挑檐（1.5m 量级以上）同时遮墙、护窗、让雨天仍可开窗通风，檐下阴影带是立面的主要表情。挑檐深度与墙高、窗位、雨向一起算，不是越深越好——过深压暗室内、抗风上拔。

做法：挑檐深度与墙面开口位置对位，窗在檐影内；檐口滴水线离墙足够远，雨水不回溅墙面；挑檐支撑（斜撑/悬挑梁）与深度一起设计。

禁忌：浅檐加深色墙面冒充热带遮阳；深檐无支撑逻辑、檐口下垂无排水；挑檐只做正立面、侧墙暴雨直打。

变体：马来屋四面深檐；泰式多层檐（檐口分层收分）；现代转译：大挑檐金属屋面，须报抗风上拔。

调用：定屋顶先定挑檐深度与窗位关系；引擎发射檐几何时核对檐影是否真罩住开口。

来源：Wikipedia《Stilt house》https://en.wikipedia.org/wiki/Stilt_house；Wikipedia《Tropical modernism》https://en.wikipedia.org/wiki/Tropical_modernism。

### steep_hip_roof_drainage · 陡四坡顶·暴雨快速排水（roof，expressed）

原理：季风暴雨要求陡坡（35–45°量级）快速排水，四坡顶四面护墙、抗风优于大山墙；坡面材料（茅草/瓦/金属）与坡度匹配，茅草陡坡才不漏。屋顶体量常大于墙体，比例由此而来。

做法：坡度与屋面材料一起定，茅草配最陡；四坡收口与檐口排水成系统，不只做造型；屋顶下通风层（阁楼/吊顶空腔）与坡度一起想。

禁忌：缓坡茅草造型顶、雨季漏水；陡坡顶配无排水檐口、雨水冲墙；屋顶比例照搬温带住宅、墙面无檐保护。

变体：马来屋四坡/歇山式 limas；米南加保 rumah gadang 高耸山墙（例外分支）；现代转译：陡坡金属顶，须报雨噪声与隔热。

调用：多雨气候默认陡坡并核对材料；干旱场地先质疑陡坡的造价与热工代价。

来源：Wikipedia《Rumah gadang》https://en.wikipedia.org/wiki/Rumah_gadang；Wikipedia《Architecture of Indonesia》https://en.wikipedia.org/wiki/Architecture_of_Indonesia。

### tiered_roof_layers · 多层叠檐·屋顶的分层（roof，gap）

原理：泰式/巴厘式多层屋顶把大屋面分成叠置的层，层间空隙排热通风、减小单层檐口的雨水量，等级也由层数表达（寺庙/王室多层、民居单层）。分层是通风与等级系统，不是叠蛋糕造型。

做法：层数与建筑等级对应，民居不僭用多层；层间空隙真实通风，不做实心假分层；每层檐口独立排水，不层层滴到下层墙面。

禁忌：民居叠三层檐只为异域造型；假分层实心堆叠、无通风空隙；多层檐配密封空调盒、逻辑自相矛盾。

变体：泰式寺庙多层屋顶（等级表达）；巴厘 meru 塔多层（宗教建筑，勿挪民居）；现代转译：双层屋面通风层，须明示构造。

调用：需要叠檐先定等级理由与层间通风；引擎无多层屋顶几何时报 capability_gap，不用退台冒充。

缺口：unsupported trait 'multi-tier stacked roof layers'：无多层叠檐几何与层间通风模型。

来源：Wikipedia《Thai architecture》https://en.wikipedia.org/wiki/Thai_architecture；Wikipedia《Architecture of Indonesia》https://en.wikipedia.org/wiki/Architecture_of_Indonesia。

### timber_post_frame · 木柱框架·柱网先行（structure，partial）

原理：传统东南亚住宅是柱网框架：主柱（tiang seri）先立、梁枋榫接、墙体是填充围护可拆可换，平面因此可开敞、可扩建。柱距决定开间与屋面跨度，墙不开洞承重。

做法：先定柱网模数再排墙与开口，墙在柱间填充；柱脚防潮防蚁（石础/抬高）与框架一起设计；扩建沿柱网延伸，不破坏主框架。

禁忌：承重墙平面贴木柱装饰冒充框架；柱距随意、屋面跨度与柱网无关；木柱直接埋土无防潮构造。

变体：马来屋 tiang seri 主柱体系；泰式榫卯可拆框架（整屋可迁移）；现代转译：钢/混凝土框架+轻填充，须明示替换。

调用：排平面先落柱网再分房间；引擎柱只在体积路径发射时如实标注，非结构计算。

缺口：预设 expressed_frame+方柱已设，体积路径发射柱实例，form 路径具名未发射；榫卯节点与柱网求解未建，非结构计算。

来源：Wikipedia《Stilt house》https://en.wikipedia.org/wiki/Stilt_house；Wikipedia《Thai architecture》https://en.wikipedia.org/wiki/Thai_architecture。

### kerawang_ventilation_lattice · 通风格栅·kerawang 镂空板（facade，gap）

原理：kerawang 是马来建筑的镂空通风板：装在墙上部/山墙/门楣，关窗时仍通风、透光不透视，图案（植物/几何）有地域与等级语法。它是通风构件先于装饰，孔隙率决定风量。

做法：格栅位置在高处排热、低处进风，成系统布置；孔隙率与隐私/防雨一起定，不只选图案；图案题材与地域对应，不乱拼异域纹样。

禁忌：实墙贴格栅图案冒充通风板；格栅封死在玻璃后、无空气路径；图案拼贴多国纹样只为热带感。

变体：马来 kerawang 木镂空板；印尼 jalousie 百叶窗（可调角度分支）；现代转译：穿孔板，须报孔隙率与风量未验。

调用：需要通风格栅先定位置与孔隙率；引擎无镂空格栅几何时报 capability_gap，不用百叶实例或贴图冒充 kerawang。

缺口：unsupported trait 'kerawang ventilation lattice'：通风格栅具名 gap，无镂空板几何与孔隙率模型，木百叶不冒充。

来源：Wikipedia《Architecture of Indonesia》https://en.wikipedia.org/wiki/Architecture_of_Indonesia；Wikipedia《Stilt house》https://en.wikipedia.org/wiki/Stilt_house。

### louvered_operable_openings · 百叶可开敞洞口·调风调光（facade，partial）

原理：热带洞口要能全开迎风、半开挡雨、关上防盗仍通风：木百叶/可调格栅/整面推拉扇是调节装置，不是固定玻璃。洞口尺寸因此偏大、窗台偏低，人与风的关系直接。

做法：主要洞口可开敞面积与固定玻璃分开报；百叶角度可调或有挡雨位置，不做固定假百叶；防虫网/防盗格与通风面积一起算，不事后堵死。

禁忌：固定大玻璃加假百叶贴图冒充可调洞口；百叶全封死、室内靠空调仍宣称被动通风；洞口大但无防雨防虫构造。

变体：马来木百叶窗+雕花气窗；泰式整面推拉木扇；现代转译：可调外遮阳百叶，须报可动构造。

调用：定洞口先分可开敞/固定/通风三类面积；引擎百叶为单实例时明示间距与可调性未建。

缺口：预设 vertical_timber_louvers 在体积路径每窗发一实例，间距参数未用具名、form 路径具名未发射；可调角度/推拉扇/防虫网未建。

来源：Wikipedia《Tropical modernism》https://en.wikipedia.org/wiki/Tropical_modernism；Wikipedia《Thai architecture》https://en.wikipedia.org/wiki/Thai_architecture。

### timber_bamboo_weathering · 木竹材料·湿热中的维护（material，partial）

原理：木、竹、茅草在湿热气候里是可再生但需维护的材料系统：防蚁防腐、通风干燥、定期更换茅草与竹编墙，风化与苔痕是时间层。材料逻辑包含维护周期，不是免维护的仿木贴皮。

做法：木材离地通风、端头防潮，构造先于选色；茅草/竹编报更换周期与防火间距；不同部位材料分工（柱硬木、墙竹编、顶茅草）。

禁忌：仿茅草塑料顶冒充 atap 且不报防火问题；木纹贴皮贴在混凝土盒上宣称木构；全屋同一种仿木材料无部位分工。

变体：马来硬木柱+木板墙+atap 茅草顶；印尼竹构（现代竹建筑分支）；现代转译：防腐木/金属顶，须报维护差异。

调用：配材料先定部位分工与维护周期再选色；引擎材料只是槽位名时明示无质感与耐久验证。

缺口：预设材料槽位已设（木板墙/atap 顶/硬木），但无材质后端与防蚁防火模型，质感与耐久未经真机渲染验收。

来源：Wikipedia《Architecture of Indonesia》https://en.wikipedia.org/wiki/Architecture_of_Indonesia；Wikipedia《Stilt house》https://en.wikipedia.org/wiki/Stilt_house。

### carved_gable_finials · 山墙饰件·chofa 与 tunjuk langit（ornament，gap）

原理：泰式 chofa（山墙尖饰）、马来 tunjuk langit（屋脊端饰）标记屋顶的端点与等级，形态源于神话与地域传统，不是通用异域尖角。饰件位置在屋脊/山墙端点，数量与等级对应。

做法：饰件只在屋脊/山墙端点，成对成系统；形态与地域传统对应，泰/马来不混用；民居饰件克制，寺庙等级不挪用。

禁忌：每个檐角插尖饰只为热带感；chofa 与 tunjuk langit 混搭拼贴；饰件贴在平屋顶盒子上无屋顶逻辑。

变体：泰式 chofa（寺庙/王室等级）；马来 tunjuk langit（民居屋脊端饰）；现代转译：屋脊端点构件精细化，题材从简。

调用：需要山墙饰件先定地域与等级；引擎无饰件几何时报 capability_gap，不用屋脊饰件开关冒充。

缺口：unsupported trait 'carved gable finials'：无 chofa/tunjuk langit 几何，ridge_ornament 不冒充。

来源：Wikipedia《Thai architecture》https://en.wikipedia.org/wiki/Thai_architecture；Wikipedia《Architecture of Indonesia》https://en.wikipedia.org/wiki/Architecture_of_Indonesia。

### carved_panel_density · 雕花板·位置与密度（ornament，partial）

原理：雕花集中在气窗、门楣、楼梯栏板、山墙板等通风与过渡节点，密度随等级与观看距离变化；雕花与通风常是同一构件（镂空即雕花）。满墙雕刻不是传统逻辑。

做法：雕花集中在气窗/门楣/栏板等节点；镂空雕花先算通风与隐私，再定图案；密度与等级对应，辅助面素面。

禁忌：满墙浮雕贴图冒充木雕；雕花封死通风口、只剩图案；宗教/王室纹样作无意义风格贴纸。

变体：马来气窗雕花（通风+装饰合一）；泰式山墙木雕板；现代转译：节点构件精细化，图案从简。

调用：定装饰先定节点与等级再定密度；引擎无雕刻后端时报 gap 边界，不用贴图冒充。

缺口：预设装饰密度与线脚复杂度已设，但无木雕生成后端，气窗/门楣雕花未建。

来源：Wikipedia《Architecture of Indonesia》https://en.wikipedia.org/wiki/Architecture_of_Indonesia；Wikipedia《Thai architecture》https://en.wikipedia.org/wiki/Thai_architecture。
