# 风格文化基因 · 装饰艺术塔楼（第十一站，WP-8 第四套新传统）

2026-12-26 增量 72。WP-8 扩充全球建筑传统的第四套：
`art_deco_tower` 预设 + 12 条基因。本文是
`parti/genes/art_deco_tower.py` 的人类可读镜像，条目以代码为
事实源，测试钉住两者不漂移。12 条基因：expressed 2 /
partial 7 / gap 3（expressed+partial 占 75%，达 WP-8 验收
线）；gap 三条（阶梯塔冠轮廓、放射纹锯齿纹饰带、金属格栅
与浮雕雕塑）与预设 unsupported_traits 三项对应，依赖时必须报
capability_gap，不许用檐口线脚、装饰密度或贴图冒充。复用
既有参数：三段式 composition/tripartite_ratio、竖向
emphasis 0.9、开间韵律 A-B-A-B-A、窄高窗深洞口、阶梯檐口
轮廓、暖色洗墙；逐层收分退台未由预设驱动（StyleDNA 无退台
参数），具名 partial，形体层退台须另行声明。

范围说明：「装饰艺术塔楼」指 1920–30 年代摩天楼传统，其形体
一半由 1916 年纽约区划退台信封塑造：三段式、竖向壁柱、窄高
窗、阶梯塔冠、纹样集中于门厅与塔冠。流线型是其水平机器
分支，作变体具名不混搭。通用盒子贴放射纹的主题乐园版与本套
逻辑相反，不作风格基因贴皮。

## 来源与批判评估

- Wikipedia《1916 Zoning Resolution》
  https://en.wikipedia.org/wiki/1916_Zoning_Resolution 与
  《Empire State Building》
  https://en.wikipedia.org/wiki/Empire_State_Building
  给退台信封的法规/采光来源——采纳为形体逻辑：退台先是
  区划与采光产物，不当阶梯装饰；预设不驱动逐层收分具名。
- Wikipedia《Art Deco》https://en.wikipedia.org/wiki/Art_Deco
  与《Chrysler Building》
  https://en.wikipedia.org/wiki/Chrysler_Building
  给三段式、塔冠、门厅工艺与夜景——采纳，并据此把塔冠
  轮廓与格栅浮雕定为 gap：无几何时纹样只是符号。
- Wikipedia《Streamline Moderne》
  https://en.wikipedia.org/wiki/Streamline_Moderne 与
  《Miami Beach Architectural District》
  https://en.wikipedia.org/wiki/Miami_Beach_Architectural_District
  给水平流线型与低层气候分支——改造采纳：作变体分支
  具名，只取水平组织/圆角/遮阳眉的方法，不与竖向塔楼
  混搭贴符号，迈阿密霓虹叙事不取。
- 批判保留：以上为二手整理（非一手测绘）；拒绝贴皮放射纹、
  假退台、假格栅、浮雕贴图、复古主题乐园化与量化声称
  （无模拟不报采光/能耗数字）。

## 基因条目


### zoning_setback_envelope · 退台信封·区划法塑造的形体（spatial，partial）

原理：1916 年纽约区划法为街道采光通风设退台信封：临街墙高受限、其上逐层收分退台，塔楼轮廓先是法规与采光的产物，其次才是造型。退台深度与街道宽度、朝向一起定，不是阶梯装饰。

做法：先定街道退距与退台起始高度再排塔身平面；每次收分对应真实楼层/露台，不做假退台贴面；退台露台的用途与排水和收分一起设计。

禁忌：立面画阶梯线条冒充退台、平面从未收分；无街道无采光理由的任意阶梯造型；退台只做正立面、侧面仍是直墙压街。

变体：纽约式区划退台（克莱斯勒/帝国大厦）；迈阿密海滩低层版（退台弱、三段式与檐口为主）；现代转译：日照信封求解，须报法规依据。

调用：高层临街先画退台信封再定塔身；引擎预设不驱动逐层收分时明示，形体层退台须另行声明。

缺口：预设三段式只分基座/塔身/塔冠比例，逐层收分退台未由预设驱动（StyleDNA 无退台参数）；形体层可用 podium_tower/stepped_terrace 或多盒退台表达，须另行声明，不以腰线冒充退台。

来源：Wikipedia《1916 Zoning Resolution》https://en.wikipedia.org/wiki/1916_Zoning_Resolution；Wikipedia《Empire State Building》https://en.wikipedia.org/wiki/Empire_State_Building。

### tripartite_tower_order · 三段式·基座塔身塔冠（spatial，expressed）

原理：塔楼借古典柱式三段：基座贴街道尺度（零售/门厅层高与开窗更大）、塔身是重复标准层、塔冠收分并集中装饰与灯光。三段比例随高度变化，塔身越长、基座与塔冠越要克制。

做法：基座高度与街道尺度对应，不照搬比例数字；塔身开间重复成系统，变化只在基座与塔冠；塔冠收分与退台/设备层一起定，不悬空造型。

禁忌：全楼同一开窗同一线脚、无基座无塔冠；基座占半楼高、塔身被压成装饰带；塔冠只贴一圈纹样、形体不收分。

变体：纽约摩天楼三段（基座裙房+塔身+阶梯塔冠）；迈阿密低层三段（基座/标准层/檐口带）；现代转译：裙房塔楼原型，须报比例依据。

调用：定塔楼先分三段比例再排开间；引擎三段比例已消费时核对分区边界真落在楼层上。

来源：Wikipedia《Art Deco》https://en.wikipedia.org/wiki/Art_Deco；Wikipedia《Chrysler Building》https://en.wikipedia.org/wiki/Chrysler_Building。

### lobby_ritual_sequence · 门厅仪式·街道到电梯的序列（spatial，partial）

原理：装饰艺术塔楼的室内重心是门厅：街道—雨棚—高门洞—大理石/金属门厅—电梯厅的压缩与释放序列，材质与灯光在此最浓，标准层反而克制。门厅是公共仪式空间，不是放大版走廊。

做法：入口轴线与电梯厅对位，序列有压缩有释放；贵重材料集中门厅与电梯厅，标准层从简；门洞高度与基座层高对应，不做小门大楼。

禁忌：入口只是塔身开间里的一扇普通门；门厅贴满纹样却无空间序列与层高变化；复古主题乐园式门厅与办公平面无关。

变体：纽约塔楼大理石门厅+金属电梯门；迈阿密酒店门厅（室内外过渡、庭院衔接）；现代转译：共享大堂，须报序列与材料分工。

调用：排首层先定入口—门厅—电梯序列再分功能；引擎只声明入口强调时明示室内序列未建。

缺口：预设以入口灯光强调与阶梯门洞锚点声明门厅仪式，但室内门厅/电梯厅序列未建（室内后置），不冒充已生成门厅空间。

来源：Wikipedia《Chrysler Building》https://en.wikipedia.org/wiki/Chrysler_Building；Wikipedia《Art Deco》https://en.wikipedia.org/wiki/Art_Deco。

### stepped_crown_silhouette · 阶梯塔冠·天际线轮廓（roof，gap）

原理：塔冠是天际线签名：逐层收分的阶梯轮廓、尖塔或放射状收尾把设备层与退台收成可识别的剪影，夜里靠灯光再确认一次。轮廓先于纹样，远观读的是收分节奏不是细节。

做法：收分级数与塔身高度对应，级差读得出来；塔冠形体与退台/设备层同构，不另贴帽子；尖塔/收尾只在轴线与结构允许处出现。

禁忌：平屋顶贴阶梯山花薄片冒充塔冠收分；塔冠轮廓与塔身开间毫无关系；每栋都加尖塔、天际线变成主题乐园。

变体：克莱斯勒式弧形阶梯尖塔；帝国大厦式退台塔冠+系泊桅杆；迈阿密式檐口带+小塔楼收尾（低层分支）。

调用：定塔冠先画剪影收分再谈纹样；引擎无塔冠轮廓几何时报 capability_gap，不用檐口线脚冒充。

缺口：unsupported trait 'stepped crown and spire silhouette'：无阶梯塔冠/尖塔轮廓几何，平屋顶+檐口不冒充塔冠收分。

来源：Wikipedia《Chrysler Building》https://en.wikipedia.org/wiki/Chrysler_Building；Wikipedia《Empire State Building》https://en.wikipedia.org/wiki/Empire_State_Building。

### steel_frame_masonry_skin · 钢框架与石材表皮·装饰与结构（structure，partial）

原理：塔楼是钢框架承重、石材/砖表皮围护：竖向壁柱对应柱列、窗间墙对应梁与防火分隔，装饰集中在柱头/檐口/门洞等节点。表皮不承重但须诚实表达框架节奏，假柱贴皮与真壁柱是两回事。

做法：壁柱间距与结构柱网/开间模数对位；石材分格与楼层/开间对应，接缝成系统；装饰密度随高度与节点变化，塔身克制。

禁忌：承重墙平面贴竖线条冒充框架壁柱；石材贴皮分格与开间楼层无关；满墙浮雕、框架节奏被纹样淹没。

变体：纽约石灰岩/砖表皮+钢框架；迈阿密灰泥表皮+混凝土框架（低层分支）；现代转译：幕墙竖梃对应柱列，须明示替换。

调用：排立面先落柱网模数再分壁柱与窗；引擎柱为声明参数时明示非结构计算。

缺口：预设以 concealed 框架+方柱+实心转角壁柱声明表皮逻辑，但无钢框架求解与壁柱几何发射保证，非结构计算。

来源：Wikipedia《Empire State Building》https://en.wikipedia.org/wiki/Empire_State_Building；Wikipedia《Art Deco》https://en.wikipedia.org/wiki/Art_Deco。

### vertical_pier_rhythm · 竖向壁柱·开间韵律与竖向性（facade，expressed）

原理：竖向性是塔楼立面的组织原则：壁柱连续上升、窗在柱间成竖带、水平线脚只在分段处出现，眼睛被引向塔冠。开间韵律（宽窄交替）与转角实墙收口让重复不单调。

做法：壁柱连续跨层，水平划分只在三段边界；开间宽窄成韵律图案重复，不逐间随意；转角以实墙/壁柱收口，不做转角玻璃。

禁忌：每层一条腰线把竖向切成水平条纹；竖线条贴皮与开间/柱网无关；转角落地玻璃与壁柱逻辑自相矛盾。

变体：纽约式密壁柱竖带窗；迈阿密式壁柱+水平檐口带（竖横并置）；现代转译：竖梃幕墙，须报模数与柱列关系。

调用：定立面先定壁柱模数与韵律再开窗；引擎韵律开间已消费时核对转角收口。

来源：Wikipedia《Art Deco》https://en.wikipedia.org/wiki/Art_Deco；Wikipedia《Empire State Building》https://en.wikipedia.org/wiki/Empire_State_Building。

### narrow_tall_windows · 窄高窗·深洞口与金属窗扇（facade，partial）

原理：标准层窗是柱间窄高洞口：宽受开间限制、高争取采光，洞口退深形成阴影、金属窗扇细分格。窗墙比克制（石材表皮为主），大玻璃幕墙是另一套逻辑。

做法：窗宽与开间模数匹配，窗高与层高对应；洞口退深与表皮厚度一致，阴影真实；窗扇分格细而竖向，不做整块大玻璃。

禁忌：整面玻璃幕墙贴竖线条冒充窄高窗；窗洞浅贴、退深只靠深色描边；窗墙比照搬现代办公楼、表皮消失。

变体：纽约式钢窗扇窄高窗；迈阿密式遮阳眉+窄窗（气候分支）；现代转译：高性能窄窗，须报采光与能耗依据。

调用：定窗先核开间与退深再定窗墙比；引擎无金属窗扇分格几何时明示只声明洞口。

缺口：预设窄窗宽/高窗/深洞口已设，但金属窗扇细分格与遮阳眉几何未建，只声明洞口尺寸。

来源：Wikipedia《Empire State Building》https://en.wikipedia.org/wiki/Empire_State_Building；Wikipedia《Miami Beach Architectural District》https://en.wikipedia.org/wiki/Miami_Beach_Architectural_District。

### streamline_variant · 流线型变体·机器时代的水平分支（facade，partial）

原理：1930 年代流线型是装饰艺术的水平分支：圆角转角、水平速度线、舷窗式洞口，灵感来自交通工具的空气动力学。它与竖向塔楼是两条分支，混搭须有理由，不能既竖又横地贴符号。

做法：选流线型先定水平组织与圆角转角，再谈纹样；速度线与檐口/窗带同构，不另贴线条；低层交通/商业建筑优先，高层塔楼慎用。

禁忌：竖向塔楼贴水平速度线只为复古感；圆角只做贴面、平面仍是直角盒子；舷窗洞口与室内功能无关。

变体：迈阿密流线型酒店（圆角+水平带）；交通建筑流线型（车站/加油站分支）；现代转译：圆角体量，须报构造与造价代价。

调用：任务书提流线型先确认分支再改参数；本预设为竖向分支时明示流线型未表达。

缺口：本预设是竖向塔楼分支（emphasis 0.9/实心转角壁柱），流线型水平线条与圆角转角未由本预设表达；选用须改参数并明示分支，不混搭贴皮。

来源：Wikipedia《Streamline Moderne》https://en.wikipedia.org/wiki/Streamline_Moderne；Wikipedia《Miami Beach Architectural District》https://en.wikipedia.org/wiki/Miami_Beach_Architectural_District。

### stone_metal_palette · 石材与金属·材料系统（material，partial）

原理：材料分工明确：石灰岩/砖作塔身表皮、大理石与古铜/镍金属作门厅与门窗、陶土/金属作塔冠收尾。材料诚实指分格与构造真实，仿石贴皮与金属色涂料冒充是两回事。

做法：材料按部位分工：表皮/门厅/塔冠各有系统；石材分格模数与开间楼层对位；金属用在门/格栅/灯具等触摸节点。

禁忌：全楼一种仿石涂料无部位分工；金属色贴膜冒充古铜格栅；贵重材料满铺塔身、门厅反而简陋。

变体：纽约石灰岩+砖+不锈钢塔冠；迈阿密灰泥+彩色陶土饰件（气候分支）；现代转译：干挂石材，须报分格与维护。

调用：配材料先定部位分工与分格模数再选色；引擎材料只是槽位名时明示无质感验证。

缺口：预设材料槽位与石材分格模数已设，但无材质后端，质感与耐久未经真机渲染验收。

来源：Wikipedia《Chrysler Building》https://en.wikipedia.org/wiki/Chrysler_Building；Wikipedia《Miami Beach Architectural District》https://en.wikipedia.org/wiki/Miami_Beach_Architectural_District。

### night_lighting_crown · 夜景灯光·塔冠与门厅的暖光（material，partial）

原理：装饰艺术塔楼为夜景设计：塔冠洗墙、门厅透光、竖向光带强化轮廓，暖色光与石材/金属呼应。灯光是构图的一部分，不是建成后加的彩灯；克制与分级先于亮度。

做法：塔冠与入口为灯光等级最高处，塔身克制；色温与材料呼应，暖光配石材金属；光带沿壁柱/收分走，不另画图案。

禁忌：全楼均匀洗墙、塔冠与塔身同亮；彩色追逐灯把塔楼变广告牌；灯光图案与形体无关、只为夜景照片。

变体：纽约塔冠泛光（克莱斯勒式）；迈阿密霓虹招牌分支（商业街语境）；现代转译：低眩光洗墙，须报光污染约束。

调用：定灯光先分等级再定色温；引擎无灯光后端时明示色温只是声明，未经夜景验收。

缺口：预设暖色洗墙色温与入口/立面强调已声明，但无灯光后端与夜景渲染验收。

来源：Wikipedia《Chrysler Building》https://en.wikipedia.org/wiki/Chrysler_Building；Wikipedia《Art Deco》https://en.wikipedia.org/wiki/Art_Deco。

### sunburst_chevron_bands · 放射纹与锯齿纹饰带·几何纹样系统（ornament，gap）

原理：几何纹样（放射纹、锯齿纹、阶梯纹）是系统不是贴纸：集中在门洞、檐口、塔冠与窗间墙节点，尺度随观看距离分级，题材与建筑功能/时代意象（速度、机器、阳光）对应。

做法：纹样集中节点，塔身大面素面；纹样尺度分级：远观轮廓、近观细节；题材与功能对应，不乱拼异域符号。

禁忌：满墙放射纹贴图冒充装饰系统；纹样贴在玻璃幕墙上与构造无关；复古主题乐园式纹样拼贴。

变体：纽约石雕/陶土饰带；迈阿密灰泥浮雕带+彩色饰件；现代转译：节点构件几何化，图案从简。

调用：定纹样先定节点与等级再定密度；引擎无纹样几何时报 capability_gap，不用贴图冒充。

缺口：unsupported trait 'sunburst and chevron ornament bands'：无放射纹/锯齿纹饰带几何，装饰密度参数不冒充纹样。

来源：Wikipedia《Art Deco》https://en.wikipedia.org/wiki/Art_Deco；Wikipedia《Miami Beach Architectural District》https://en.wikipedia.org/wiki/Miami_Beach_Architectural_District。

### metal_grille_relief_sculpture · 金属格栅与浮雕·门厅的工艺节点（ornament，gap）

原理：门厅的金属格栅、电梯门、浮雕壁画与鹰翼/太阳放射雕塑是工艺与象征的集中点：格栅兼通风与分隔，浮雕讲企业/城市叙事，位置在入口与塔冠节点。它们是订制工艺，不是批量贴件。

做法：格栅与通风/分隔功能合一，不做假格栅；浮雕题材与建筑叙事对应，位置在节点；雕塑只在入口/塔冠，数量克制。

禁忌：假格栅贴在实墙上无空气路径；浮雕壁画贴图冒充石雕工艺；鹰翼雕塑作通用复古贴纸到处贴。

变体：纽约古铜格栅+大理石浮雕门厅；迈阿密灰泥浮雕+金属招牌分支；现代转译：订制金属构件，须报工艺与造价。

调用：需要格栅浮雕先定节点与功能；引擎无格栅/雕塑几何时报 capability_gap，不用贴图冒充。

缺口：unsupported trait 'metal grille lobby and relief sculpture'：无金属格栅门厅/浮雕壁画/鹰翼太阳放射雕塑几何。

来源：Wikipedia《Chrysler Building》https://en.wikipedia.org/wiki/Chrysler_Building；Wikipedia《Art Deco》https://en.wikipedia.org/wiki/Art_Deco。
