# Parti 可执行开发路线图（Work Packages: WP-1 → WP-12）

> 本文档是给执行开发者的**直接施工清单**。严格按照 `docs/master-blueprint.md` 的战略顺序编排：**先总图规划 → 再形体塑形与造型 → 再全球风格与 UE5 质感 → 最后室内容纳与生态互通**。
> 每个工作包（WP）均写明 **目标、涉及文件、验收标准、禁止事项**，可直接拆分为 GitHub Issues 逐项推进。

---

## Phase 1：总图规划与场地回应（Masterplan First）
> **阶段目标**：让 Parti 在 UE5 真实地形与任意多边形地块上，能规划出有轴线、广场、街巷、退距与天际线层次的建筑群。

### WP-1：任意多边形地块细分与街区道路生成
* **目标**：将 [parti/plot_polygon.py](file:///d:/development/parti/parti/plot_polygon.py) 从“单个多边形求最大内接矩形”升级为“大地块自动切分为道路网 + 公共广场 + 多个可建子地块（Parcels）”。
* **涉及文件**：`parti/plot_polygon.py`、`parti/masterplan.py`、`tests/test_plot_subdivision.py`。
* **验收标准**：输入一个 120m × 80m 不规则多边形，可确定性生成 1 条主街 + 1 个中心广场 + 4–8 个带退界与临街朝向的子地块，且所有子地块不重叠、总面积守恒。
* **禁止事项**：不要在此阶段引入室内房间切分逻辑。
* **状态（2026-12-26 增量 55）**：v0 已落地 `parti/plot_polygon.py::solve_plot_subdivision`——街向坐标系内固定拓扑 guillotine 分区（主街带 + 中央广场 + 6 子地块），每块带退界可建包络、临街/临广场面宽与朝向；分区为地块多边形的精确半平面裁剪，互不重叠、面积守恒由构造保证且残差实测报告。验收形状（120×80 不规则多边形）由 `tests/test_plot_subdivision.py` 钉住。边界：拓扑固定（宽地块子地块过宽只具名降级、不自动再分）、街/广场中心固定在地块中心（凹地块吃掉街/广场只具名、不自动移位）、地块级退界不预先应用（具名）、未进 UE。**增量 57 补衔接**：`parti/masterplan.py::masterplan_from_subdivision` 把子地块接成 BuildingSlot（每块一栋、临广场 principal/临街 secondary、槽位贴临街边且不超退界可建包络内接矩形、超尺寸/未建/不可放逐块具名、公共空间多边形以包围盒表示时高估具名、skyline_gradient 可选封顶），结果可进 hybrid 编译器（`tests/test_subdivision_slots.py` 11 测试）；边界：槽位仍轴对齐不旋转（hybrid 未应用 slot rotation，旋转地块的包络利用率损失具名）、公共空间仍是矩形表示。

### WP-2：建筑群天际线、视线通廊与退距协调
* **目标**：在 [parti/masterplan.py](file:///d:/development/parti/parti/masterplan.py) 中引入群体规则——主建筑高、配楼低（礼制/天际线梯度）、保护主轴线/观景视线通廊不被遮挡、山地坡度超过阈值自动做跌落退台。
* **涉及文件**：`parti/masterplan.py`、`parti/hybrid_compiler.py`（增加场地挡土墙、台阶与连廊铺装）。
* **验收标准**：`courtyard_complex` 与 `hillside_cluster` 在 6m 高差山地生成 4–8 栋建筑时，零悬空、零穿模、主轴线净空完整，且所有建筑檐口高度形成明确主次节奏。
* **状态（2026-12-26 增量 56）**：v0 已落地 `parti/masterplan.py`——槽位带 role（principal/secondary/tertiary，按布局位置）与绝对檐口高 `eave_height_m`；`skyline_gradient` opt-in 时求解前按角色封顶次楼层数（封顶逐栋具名、计划一致），檐口主次按绝对高程判定（地形倒挂具名）；`check_view_corridors` 几何净空检查（侵入深度具名，礼制轴不误报、可豁免终点）；`check_setback_coordination` 高度相关退距（系数 opt-in、无默认法规比值，不与普通间距重复报告）。6m 高差 hillside 6 栋验收形状由 `tests/test_skyline_corridor.py` 钉住。边界：梯度默认关（封顶是设计决策）、山地跌落退台/挡土墙/台阶几何当时未做（增量 58 已补，见下）、零穿模仅由既有间距/溢出检查覆盖、未进 UE。

* **状态续（2026-12-26 增量 58）**：WP-2 余项场地件 v0 已落地 `parti/hybrid_compiler.py::_emit_site_works`——地形找平 plinth 超 0.45m 的槽位自动生成跌落退台台地（顶面=完成面标高、外扩 1.5m 被用地/邻栋/公共空间裁剪时具名）、四周挡土墙（台阶处留口）、入口台阶（踏步高 ≤0.18m，南向受阻改沿南侧台地边西向落步，两路皆阻具名 withholding）、相邻高差栋间连廊铺装+台阶（最近面对邻栋、间距 ≤14m，升高差在间距内排不下台阶时具名 unstepped）。平地总图不生成场地件、场景不变（风格高台基不误触发）。借鉴为山地建筑台地/挡土/室外台阶通用做法（几何层采纳）；拒绝按假定坡向只做单侧挡土——`MasterplanResult` 不带地形网格与坡向，四周收边与台阶方位逐栋具名。边界：公共空间仍单标高平铺（地形变化已具名、未分级）、连廊只连最近面对邻栋不构成路网、未进 UE 真机。验收形状（6m 高差 hillside 6 栋：6 台地、4 连廊）由 `tests/test_site_works.py` 10 测试钉住。

### WP-3：UE5 真实地形 + 周边已有建筑体块感知
* **目标**：扩展 [PartiTerrainSampler.cpp](file:///d:/development/parti/ue-plugin/Parti/Source/PartiCore/Private/Data/PartiTerrainSampler.cpp)，除采样地表高程外，自动扫描用地周边 30m 内的现有 `StaticMeshActor` 包围盒作为“邻建上下文”传给 Python，用于日照遮挡与退距提示。
* **涉及文件**：`PartiTerrainSampler.h/.cpp`、`parti/site.py`、`parti/server.py`。
* **验收标准**：在 UE 关卡用地旁放置一栋邻建体块，Parti 自动识别其方位与高度并在回执中给出退距/采光提示。
* **状态（2026-12-26 增量 59）**：v0 已落地——`PartiTerrainSampler::ScanNeighborBuildingsJson` 扫 30m 内 `StaticMeshActor` 包围盒（plot 坐标，扫空发 `[]`、未扫省略字段不混同）随 masterplan 请求 `neighbors` 发送；`parti/site.py::assess_neighbor_context` 逐栋回执方位/间距/高度/遮挡角，南向扇区遮挡角 ≥35° 具名采光风险（明示几何启发式、非日照模拟），退距只查调用方给的 `neighbor_min_gap_m`（无默认法规值），重叠/超半径逐名。边界：AABB 非立面、C++ 未编译验证待真机放体块验收、邻建只出回执不自动改布局。详见 `docs/neighbor-context.md`。

---

## Phase 2：形体推敲与造型塑形（Form Sculpting Engine）
> **阶段目标**：彻底告别“方盒子拼积木”，让 AI 和建筑师能像用 Rhino / SketchUp 一样推敲极具雕塑感与建筑学的三维形体。

### WP-4：落地 `FormRecipe` 组合形体编译器（核心！）
* **目标**：基于已建好的 [parti/form_grammar.py](file:///d:/development/parti/parti/form_grammar.py)（`FormNode` / `FormOp` / `FormRecipe`），在 `parti/hybrid_compiler.py` 中新增 `compile_form_recipe_hybrid(recipe, dna)`，完整支持：
  * `base_mass`（多边形/矩形主体）
  * `add_wing`（支持任意 `rotation_deg` 非正交旋转翼楼！）
  * `setback`（逐层退台形成露台）
  * `cantilever`（悬挑体块与底部吊顶）
  * `carve_court` / `carve_atrium`（真挖空内庭院与挑空中庭）
  * `add_bridge`（高层空中连廊 / 院落游廊）
* **涉及文件**：`parti/form_grammar.py`、`parti/hybrid_compiler.py`、`parti/server.py`（新增 `POST /v1/form/compile`）。
* **验收标准**：同一套 `FormRecipe` 操作树可稳定编译出“带空中连廊的双塔裙房”、“旋转 15° 观海悬挑别墅”、“退台叠院文化中心” 3 个非方盒标杆案例，在 UE5 中零破面、法线全部朝外。
* **状态（2026-12-26 增量 60）**：v0 已落地 `parti/hybrid_compiler.py::compile_form_recipe_hybrid` + `POST /v1/form/compile`（preset/recipe 二选一，严格字段校验）——八种 op 全发几何：base/wing 逐层分解墙窗且支持任意 `rotation_deg`（绕足迹中心，顶点发射时旋转）、setback 露台环、cantilever soffit 具名、carve 真挖空（盒体减法分解，楼板不跨空、切割面成带窗内立面）、bridge 逐端支撑检查、plinth 台基+压顶线；节点屋顶 flat/gable/hip/hip_gable/shed 真生成（WP-5 四种增量 61 已补）。边界：旋转体 carve 不减法具名、实体穿模只报不并集、悬空/无支撑连廊端具名、窗套/百叶/外露柱等风格特征待 WP-7 具名、室内分隔后置分解缝不发墙、未进 UE 真机（零破面验收待真机）。三标杆案例由 `tests/test_form_compiler.py` 15 测试钉住。详见 `docs/form-compiler.md`。

### WP-5：全球屋顶造型系统全覆盖
* **目标**：在 `hybrid_compiler.py` 屋顶模块补齐全部世界主要建筑屋顶形态：
  * 已有：`flat`（平顶女儿墙）、`gable`（双坡/悬山）、`hip`（四坡/庑殿）、`hip_gable`（歇山）、`shed`（单坡）
  * 新增：`pyramid`（攒尖亭顶）、`dome`（伊斯兰/古典穹顶 + 鼓座）、`barrel_vault`（筒拱顶）、`folded_plate`（现代折板顶）
  * 升级东亚屋顶：**真实翼角起翘（Corner Eave Upturn）** 与正脊/垂脊/戗脊扫掠。
* **涉及文件**：`parti/hybrid_compiler.py`、`parti/geometry.py`、`tests/test_roof_grammar.py`。
* **验收标准**：8 种屋顶均通过单测与 UE5 真机渲染验证，无自交面、UV 无拉伸。
* **状态（2026-12-26 增量 61）**：四种新增屋顶 v0 已落地 `hybrid_compiler._compile_wp5_roof` 并接通 form 节点 `roof_form`（去掉平顶盖降级）——pyramid 攒尖环 loft（举折分段）、dome 鼓座（24 段+窗实例+压顶 sweep）+6 带分段半球、barrel_vault 真圆弧段（pitch=起拱切线角）+端墙、folded_plate 锯齿折板+端墙；`tests/test_roof_grammar.py` 钉尖高/冠高/刻面数/法线朝外/旋转/被 carve 具名。边界：穹顶帆拱过渡未建、刻面非平滑、StyleDNA ROOF_PREFS 未扩（仅 form 节点可达）、UE5 真机渲染与 UV 验证待真机。
  * **状态（2026-12-26 增量 62）**：WP-5 余项东亚屋顶升级落地——翼角起翘（举折凹度 ≥0.10 触发、角点抬升 ≤0.45m 向檐中/向脊衰减、直檐风格不变，gable/hip/hip_gable/pyramid 全覆盖）+ 正脊/垂脊/戗脊扫掠（歇山垂脊+戗脊、攒尖四垂脊、Y 轴正脊与脊饰补齐此前不对称缺口）；`tests/test_roof_grammar.py` 19 测试钉角点抬升/檐中不动/直檐不变/扫掠落角实点/法线朝上。边界：斗拱/檐廊 WP-7、瓦垄不假装、UE 真机待验。WP-5 至此收口，下一 WP-6。

### WP-6：UE5 视口形体推拉交互（Live Massing Sculpting）
* **目标**：在 `PartiEditor` 中围绕 [PartiSiteBoundaryActor.h](file:///d:/development/parti/ue-plugin/Parti/Source/PartiCore/Public/Actors/PartiSiteBoundaryActor.h) 扩展体块控制手柄（拖拉单栋体块高度、退台深度、悬挑方向），实时驱动 `FormRecipe` 重编译，且每一步操作都支持 `Ctrl+Z` 撤销。
* **涉及文件**：`PartiEditor/Private/EdMode/`、`SPartiArchitectPanel.cpp`。
* **验收标准**：用户在 UE 视口拖拽体块高度或红线拐点后，1 秒内完成局部重编译，原有已锁定元素不被覆盖。
  * **状态（2026-12-26 增量 63）**：Python 侧契约 v0 落地——`parti/sculpt.py` 面手柄推拉（top/east/west/north/south 对面固定、move_*/rotate，退台深度/悬挑方向即 setback/cantilever 节点面拖，旋转节点面为本地坐标系并具名）+ 原子批次（锁定节点/未知节点/尺寸塌缩 <0.3m 整批具名拒绝、配方不动、不静默钳制；超限高/悬挑比照常应用并由评估降级具名）+ snap 具名 + 逆操作回执（Ctrl+Z 无需服务端会话）+ `SculptSession` undo/redo 栈语义（版本单调、redo 清除具名、空栈具名 noop）+ `POST /v1/form/sculpt` 无状态往返（新配方+逆操作+重编译场景+实测毫秒，超 1s 预算具名）。借鉴 SketchUp Push/Pull 面语义（采纳）/UE gizmo 事务（改造为逆操作）/静默钳制（拒绝）。边界：UE EdMode 手柄与视口拖拽未做、未编译验证，验收标准真机部分未达成；红线拐点拖拽（地块多边形）不在本契约内。
  * **状态（2026-12-28 增量 121）**：UE 接入第一步——form compile/sculpt 响应回带实际配方 + `sculpt_handles` 手柄清单（逐节点 bounds/locked/is_void/九手柄 axis·unit·current_value·min_delta，锁定列出不隐藏、min_delta 非钳制）；UE `RequestFormSculpt` 往返 + Actor `LastFormRecipeJson`/`SculptFormNode()`，rejected/noop 不应用场景、回执具名，无配方具名不可用。边界：C++ 未编译未进真机，EdMode 视口手柄拖拽（验收本体）仍未做。
  * **状态（2026-12-28 增量 122）**：EdMode 第二步——手柄几何收回 Python 契约（anchor/drag_direction 配方空间、west/south 正向向外、面锚点随节点旋转、manifest 带预转换 anchor_ue_cm/drag_direction_ue，drag_delta_from_points 投影/旋转角过中心具名拒绝）；UE 委托回带 HandlesJson、Actor 存 LastSculptHandlesJson（旧后端具名），FPartiSculptEdMode 注册并 Render 画锚点+正方向刻度（锁定红不隐藏/void 品红/实体青）。边界：C++ 未编译未进真机，EdMode 只渲染锚点、鼠标拖拽输入为下一步，锚点落面待真机看。
  * **状态（2026-12-28 增量 123）**：EdMode 第三步鼠标拖拽输入——Python 契约 pick_sculpt_handle（显式半径、半径外具名不抓远手柄、并列确定性破并具名、锁定可拾取带标）+ ray_drag_delta（拖拽平面投影、平行射线具名拒绝不读零）+ SculptDrag 会话（锁定抓取即具名拒绝、预览不重编译明说、would_collapse 松手前具名不钳制、commit 单 op/零 delta 具名 noop、已结束拖拽复用具名报错）；UE InputKey/MouseMove 左键拾取（60cm 世界半径明说非屏幕像素）、锁定按下状态点名、松手 SculptFormNode 一次往返、Esc 取消、rotate 角取负（y 镜像翻绕向）。边界：C++ 未编译未进真机，拖拽中不实时重编译，锚点落面/拖拽手感待真机。

---

## Phase 3：全球建构风格与 UE5 惊艳视觉质感（Global Styles & ArchViz Look）
> **阶段目标**：把目前“能看出风格轮廓”提升到“打开 UE5 视口就让人惊艳的 ArchViz 级画面”。

### WP-7：Split-Grammar 立面分划引擎
* **目标**：将 `hybrid_compiler.py` 中现有的均匀开间排窗升级为数据驱动的 **立面 Split-Grammar**（参考 CGA 语法但受建筑采光与结构柱网约束）：
  * 垂直分划：基座层（Plinth/Arcades）→ 标准层（Shaft，支持 `A-B-A-B-A` 不等宽开间韵律与转角实墙收口）→ 顶冠层（Crown/Attic/Cornice）。
  * 真实洞口几何：真弧拱门窗洞、尖券哥特洞口、转角无柱落地窗（`wrapped_glass`）、内凹深阳台（Loggia）。
* **涉及文件**：`parti/facade_grammar.py`（新建）、`parti/hybrid_compiler.py`、`parti/style.py`。
* **验收标准**：切换风格时，不靠 `if style == X`，仅靠 `StyleDNA` 参数就能在立面构图上清晰呈现“欧式古典三段式”、“安藤清水混凝土不对称开缝”、“新中式外廊格栅”、“高技派外露斜撑与遮阳翼”。
  * **状态（2026-12-26 增量 65）**：v0 已落地 `parti/facade_grammar.py` 并接通 form 编译器——三段比例按整楼层分摊（声明分区不被舍入吞掉、<3 层具名降级）、`A-B-A-B-A` 整图案重复的不等宽开间与成比例洞口、转角实墙收口/落地玻璃延伸、分区边界 string-course sweep（断面随 `molding_complexity` 缩放，未 carve 闭合周圈、carve 后逐段且内院面裁剪临空范围），全参数驱动；masterplan 路径当时仍均匀开间+腰线固定第 1 层并具名（增量 66 已接通同 grammar：逐体积韵律开间+分区洞口比例+边界腰线，叠置体积按体积而非整栋分摊并具名，<3 层体积具名）。边界：斗拱/檐廊/格栅/斜撑未建具名，carve 分解段韵律重启，未进 UE 真机。增量 67 真拱/尖券洞口落地（opening_shape+arch_rise_ratio、阶梯 spandrel 分解两路径、门洞矩形具名、基因 arched_openings gap→partial）；增量 68 内凹 loggia 两路径落地；增量 74 斜撑 v0 落地（diagonal_struts 南北立面交替杆件两路径、3.6m 开间与 25–65° 角度纪律、入口开间跳过/南阳台外廊抑制/carve 不发均具名，基因 exposed_trusses_tie_rods gap→partial，桁架/拉杆/节点/东·西立面仍未建）。增量 75 格栅 v0 落地（三类遮阳两路径真实杆件+间距纪律+孔隙率具名，取代 token louver；凸窗/密度梯度/可开启扇仍未建）。增量 76 斗拱 v0 落地（stepped_brackets 南北柱头线分层出跳杆件两路径、投影受檐深约束封顶具名、浅檐具名拒绝、深檐不再推断斗拱，取代 token instance；东西/转角铺作与昂/耍头未建）。增量 77 檐廊 v0 落地（gallery_depth_m 声明驱动地面南/东/西三面甲板+梁+柱杆件两路径、站人深度/净高纪律、深檐不再推断檐廊，取代 token 柱；北向环绕/上层廊/环院回廊布局未建，基因 corridor_gallery gap→partial）。WP-7 收口，下一 WP-9 材质/TectonicKit。详见 `docs/facade-grammar.md`。

### WP-8：扩充至 12 套全球建筑传统 + 基因库数据同步
* **目标**：在 `parti/genes/` 与 `parti/style.py` 现有 7 套基础上，新增 5 套差异巨大的世界建筑传统：
  1. `islamic_courtyard`（伊斯兰内庭院 + 穹顶 + 伊万门 + 镂空花格 Mashrabiya）
  2. `gothic_stone`（哥特尖券 + 飞扶壁 + 陡坡顶）
  3. `southeast_asian_tropical`（东南亚热带架空层 + 深挑檐 + 通风木格栅）
  4. `art_deco_tower`（装饰艺术逐层收分退台 + 竖向壁柱线条）
  5. `brutalist_monolith`（粗野主义巨构悬挑 + 深凹窗洞 + 粗犷混凝土）
* **涉及文件**：`parti/genes/*.py`、`parti/style.py`、`docs/style-genes/*.md`，每次改动跑 `scripts/export_schemas.py`。
* **验收标准**：新增风格 `expressed + partial` 占比 ≥ 75%，所有 `gap` 诚实具名。
* **状态（2026-12-26 增量 73）**：第 1 套 `islamic_courtyard` 已落地（增量 69，预设+12 基因 expressed 1/partial 8/gap 3=75%，穹顶/pishtaq/girih/muqarnas 具名 gap）；第 2 套 `gothic_stone` 已落地（增量 70，预设+12 基因 expressed 2/partial 7/gap 3=75%，复用尖券/开间韵律/陡坡顶既有几何，飞扶壁/肋拱顶/尖塔小尖塔具名 gap，窗棂只声明密度无石条分格几何）；第 3 套 `southeast_asian_tropical` 已落地（增量 71，预设+12 基因 expressed 2/partial 7/gap 3=75%，复用深挑檐 1.8m/陡四坡顶/木百叶/抬高量既有参数，实心台基不冒充开放架空柱底，kerawang 通风格栅/多层叠檐/山墙饰件具名 gap）；第 4 套 `art_deco_tower` 已落地（增量 72，预设+12 基因 expressed 2/partial 7/gap 3=75%，复用三段式/竖向 emphasis/开间韵律/窄高窗深洞口既有参数，逐层收分退台未由预设驱动具名 partial，放射纹饰带/阶梯塔冠/金属格栅浮雕具名 gap）；第 5 套 `brutalist_monolith` 已落地（增量 73，预设+12 基因 expressed 2/partial 7/gap 3=75%，复用网格构图/水平 emphasis/重复开间/深凹窗洞低窗墙比既有参数，与 ando 清水混凝土严格区分、关键词「粗野/brutalist」自 ando 移入，外置服务核空中街道/模板木纹拉杆孔/巨构悬挑转移结构具名 gap）。WP-8 收口：12 套有风格传统 + `plain` 基准 = 13 套预设，5 套新传统全部落地。

### WP-9：UE5 影视级材质与官方 `TectonicKit` 资产包
* **目标**：打破默认 `BasicShapeMaterial` 的塑料感：
  * 为 UE 插件提供 1 套轻量高质量内置 `Content/` 材质母球（支持 World-Aligned Triplanar PBR 贴图、Roughness/Normal、顶点色雨水/青苔/边角做旧 `weathering.py` 契约、真实折射玻璃材质）。
  * 制作 3 套示范 `UPartiTectonicKitDataAsset`（新中式、地中海、现代极简），并编写一键映射 Quixel Megascans / Fab 资产的教程。
* **涉及文件**：`ue-plugin/Parti/Content/`（届时将 `Parti.uplugin` 的 `CanContainContent` 改为 `true`）、`PartiHybridCompiler.cpp`。
* **验收标准**：在 UE 5.8 Lumen 默认天光下，零手动调参生成的建筑即具备真实的砖石/木材/混凝土质感、透明反光玻璃与柔和室内外光影。
* **状态（2026-12-26 增量 78）**：Python 侧契约 v0 已落地 `parti/tectonic_kit.py`——13 预设全部 43 个语义材质名绑定到编译材质槽（0–4）并给出 PBR 起始参数（基础色/粗糙度/金属度/triplanar 平铺米制/法线/做旧易感度），StyleDNA 粗糙度覆盖明示来源，玻璃槽显式透明 IOR 1.52，未知语义/玻璃墙具名降级、参数越界逐名拒绝不钳制；纲领三套示范 kit（新中式/地中海/现代极简=plain）可导出 JSON。边界：参数为材质类别起始值非实测，UE `Content/` 资产与 `CanContainContent` 未动、Megascans/Fab 只有检索关键词无路径，Lumen 验收仍待真机。详见 `docs/tectonic-kit.md`。

---

## Phase 4：多模态 AI 协同、室内深化与生态互通
> **阶段目标**：完成从“建筑造型生成器”到“全流程 AI 建筑师工作台”的终局闭环。

### WP-10：多模态视觉评审闭环（4 机位自动布机 + 确认门）
* **目标**：将 [PartiViewportCapturer.cpp](file:///d:/development/parti/ue-plugin/Parti/Source/PartiEditor/Private/Capture/PartiViewportCapturer.cpp) 升级为 4 机位自动防遮挡摄影（南向人视、庭院仰视、西北鸟瞰、沿街视角），把 Base64 截图传给 `/v1/critique` 调用真实 BYOK 视觉模型，在 UE 面板以勾选卡片展示提案，用户确认后执行 `/v1/critique/apply`。
* **状态（2026-12-26 增量 79）**：Python 侧布机契约 v0 已落地 `parti/camera_plan.py`——形体/总图体块（平面求解前）四机位确定性布机（南向人视 1.65m/庭院仰视/西北鸟瞰 32.5°/沿街眼高），无庭院时回退前场低角度具名不冒充；防遮挡为射线段 vs 邻建/自身体块 AABB，被挡按 ±15/30/45° 旋转试位且移动具名、全挡保留标准位并 `camera_occluded` 点名，`neighbors` 缺席=未扫描不宣称通畅；截图清单校验（缺/重/未知/空引用具名）与提案引用已拍机位校验，确认门仍走 `/v1/critique/apply`；`POST /v1/cameras/plan` 已接。边界：AABB 判定非渲染（植被/玻璃/地形未建模），UE 四机位实拍/Base64 传图/真实 BYOK 视觉模型/面板勾选卡未做，待真机/密钥。详见 `docs/camera-plan.md`。

### WP-11：包络内室内平面深化（Opt-In Interior Fit-Out）
* **目标**：将现有 `solver.py`、`interior_doors.py`、`stair.py` 接入 `FormRecipe` 的每个体块包络内，作为可选的“深化室内平面”开关——用户先定好总图、形体与立面造型，满意后再一键生成可走入的精细室内隔墙、楼梯间楼板开洞与家具功能锚点。

* **状态（2026-12-26 增量 80）**：Python 侧 opt-in 契约 v0 已落地 `parti/interior_fitout.py`——默认关（空回执明说 opt-in、不跑求解器），开启须逐节点显式给 Program（不按面积发明程序、不复制进每个翼楼，未分配体块具名）；净包络=节点−2×外墙厚、层高=高/层数，净宽<3m/层高不在 2.4–5.0m/program 超层/旋转体块/桥·基座具名跳过不钳制，目标面积超容量具名不缩放，carve 相交具名不减洞；输出房间（世界坐标）/隔墙中心线（含门 id）/室内门/狗腿楼梯/楼板开洞/家具锚点 footprint（放不下具名省略）；`POST /v1/form/interior-fitout` 已接。边界：隔墙无实体几何、家具只有锚点、旋转包络未拟合、未进 UE 真机。详见 `docs/interior-fitout.md`。

### WP-12：外部建筑软件互通（SketchUp / Rhino / IFC / glTF）
* **目标**：支持导入外部红线与周边体块（OBJ / glTF / GeoJSON），支持导出带材质槽与语义分组的 3D 模型及 2D SVG 总图/平面/立面图纸包。
* **状态（2026-12-27 增量 81）**：Python 侧导入契约 v0 已落地 `parti/external_import.py` + `POST /v1/import/external`——GeoJSON 红线/邻建 footprint（坐标是度、调用方必须给投影原点、等距圆柱局部投影具名近似、>2km 降级 >10km 拒绝、高度不发明 levels 须调用方声明层高才换算、多 plot 拒绝、内环不减具名、平移到红线包围盒西南角原点且平移量入回执、邻建落 WP-3 AABB 且真 footprint 保留）与 OBJ 周边体块（单位/轴系必须声明不猜、按 o/g 分组 AABB、材质名只报告不映射、退化/扁平/无面逐名）双路；glTF/IFC/SketchUp 原生具名 capability gap 不半解析。边界：投影非测绘 CRS、UE 导入 UI 未做。详见 `docs/external-import.md`。
* **状态（2026-12-27 增量 82）**：导出一半 v0 已落地 `parti/scene_export.py` + `POST /v1/export/obj`——三通道场景（非冻结 compiled 层）语义分组 OBJ（g=building__kind__style__slot、usemtl=style__slot）+ WP-9 kit 生成 MTL（Kd/Pr/Pm/Ni 起始值明说、玻璃透明度未给不发明 alpha、未知 style 无参数具名），坐标转换文件头明说、逐面溯源注释；sweep 只出路径线（profile 朝向属 UE 消费端、Python 未定义不发明挤出）、kit instance 按 role 计数具名不冒充包围盒几何，退化面逐名跳过、结构损坏整单拒绝，场景编译降级随回执带回；导出可被 WP-12 导入器声明 unit/frame 读回。边界：无 UV/切线、UE 导出 UI 未做。详见 `docs/scene-export.md`。
* **状态（2026-12-27 增量 83）**：SVG 图纸包 v0 已落地 `parti/drawing_svg.py` + `POST /v1/export/drawings`——form 选择出屋顶平面+四立面、masterplan 选择出带红线总图（公共空间/轴线/建筑 footprint 标注名/层数/檐口标高，标签来源图上明说）+四立面；立面全 shell 面正投影按材质槽 WP-9 kit 基色填充（玻璃不透明度为制图约定明说）、北立面镜像、±0.00 与最高标高、比例尺/图签；遮挡为画家算法非精确隐藏线消除（图脚+回执明说）、kit instance 只画定位标记不画包围盒（锚点语义因 role 而异）、sweep 只画路径线、未知 style/kind 灰色具名、超红线照画具名、无 masterplan 不用包围盒发明红线。边界：无剖面/精确隐藏线/instance 窗框、总图 footprint 为槽位矩形、UE 导出 UI 未做。详见 `docs/drawing-pack.md`。

### AI 建筑师推理层深化（WP 队列之后，Navi 2026-12-27 定夺）
* **状态（2026-12-27 增量 84）**：候选 a 基因自评闭环已落地——每次 `ArchitectSession.design()` 编译后跑 critique 基因自评，`gene_audit`（expressed/partial/gap 分列不合成总分）与确认门提案进决策记录（快照+design_log），上一版审计蒸馏为下一轮 `proposal_context`（partial 为可行动焦点、gap 无提案、换风格旧审计不套用明说、masterplan 只审 Main Hall 类型明说），点名 gap 基因的提案被守卫扣下具名。边界：确定性能力表自评不看渲染图、partial 未逐条映射几何证据；增量 92 已把 proposal_context 与候选比较裁剪注入 LLM 提示词（partial∩意图子集为焦点、gap 全量、expressed 只报计数、候选指标扣下）并留 `iteration_context_prompt` 回执，模型采纳待 BYOK key 基准实测。详见 `docs/gene-audit-loop.md`。
* **状态（2026-12-27 增量 85）**：候选 b 多候选 parti 推理已落地——`ArchitectSession.design_candidates()` + `POST /v1/design/candidates`，同一意图 2–3 个真不同策略（brief_faithful/spatial_alternative/compact_contrast，轴含 typology/masterplan layout/solver 策略/风格基因集），方案层评估分列不合成总分、不自动选定；锁定硬约束、偏离 brief 声明值标注探索项；选定后走 design() 编译，选定理由（未给明说不编）与逐候选落选理由进 `decision.candidate_comparison` 决策记录。边界：确定性策略组合非 LLM 自由推理、方案层评估不含渲染与编译降级全集。详见 `docs/design-candidates.md`。
* **状态（2026-12-27 增量 86）**：候选 c 场地分析→设计策略推理已落地——`parti/site_strategy.py::derive_site_strategies` + `POST /v1/site/strategy`，SiteContext/邻建回执转借景/避让/退台/开口朝向/临街界面策略条目，每条带 basis 依据与 not_claimed，状态 proposed/conflict/blocked 分列不排名不自动应用；借景须调用方声明 view_compass（被挡 conflict 并给扫描通畅的相邻扇区、未扫描 blocked、不从空扫描发明景观），偏好朝向未声明不假设南向好，退界/覆盖率/最小间隙只引用调用方声明值不发明法规，地形退台复用 0.45m/2.5m 既有启发式并明说；design 决策记录与候选比较带同一回执、回滚携带输入。边界：确定性推导非 LLM 自由推理、未自动改布局、邻建 AABB 非日照模拟；增量 91 已把策略简报（proposed/conflict/blocked 分列+basis+not_claimed）注入 LLM 提示词并留 `site_strategy_prompt` 回执，模型采纳与否待 BYOK key 用基准实测。详见 `docs/site-strategy.md`。
* **状态（2026-12-27 增量 87–96）**：87 真机验收同步修复（双语烘焙按钮文案对齐、烘焙范围按 verdict 更新为预览壳+原生 ISM 组）；88 候选 d 评测基准 harness（固定意图集 8 例、五维度分列不合并、rule 基线明标非 LLM、无 key 整单 blocked）；89 候选 e 风格基因按意图检索（词面二元组+字段权重、通用词过滤、覆盖不变量、未入选具名、冲突提案恒 unresolved）；90 评测加 gene_selection 维度（确定性重算、planner 记录单列不冒充已咨询，发现 kyoto 通用简报零 intent_match）；91 site_strategy 简报注入 LLM 提示词并留回执；92 迭代上下文（基因审计 partial∩意图子集+候选落选理由）注入 LLM 提示词并留回执；93 用途词扩展（声明词表 咖啡馆→商业/营业/店铺 等、program_match 单列带溯源、canonical 过通用过滤、已直命中不双计、禁忌张力只用直命中词，kyoto 例找回 2 席 program_match、coverage_fallback 6→0、直命中零继续具名）；94 评测加 iteration_context 维度（同 session 同 prompt 第二轮、历史为第一轮真实审计不注入 fixture、按实际风格子集重算裁剪核不变量 56/56、partial 焦点 33+具名扣下 29=62、planner 记录单列 rule 恒 0）；95 评测加 candidate_selection 维度并修复其照出的缺口（选定此前只停在选定当轮、深化轮丢失选定/落选理由；现 session 携带具名来源、新选定取代、回滚清除/恢复，探针选定不给理由不编、非建筑师偏好，首跑 8/8 携带不变量 96/96、llm 模式每例至多四次 BYOK 调用具名）；96 评测加 site_strategy 维度（每例探针 session 以 harness 具名声明的探针场地事实跑一轮——非用户场地、不发明景观/朝向，高边未声明使 blocked 出现——确定性重算简报核三类分节/basis+not_claimed/blocked 不自动解决/入口边来源，首跑不变量 56/56、proposed 32/conflict 16/blocked 8、planner 记录 0，llm 模式每例至多五次 BYOK 调用具名）。边界：词面非语义、词表外用途不扩展、LLM 采纳待 BYOK key 用基准实测。详见 `docs/gene-retrieval.md`、`docs/eval-harness.md`。
