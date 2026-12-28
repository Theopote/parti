# Style DNA v1 + Semantic Skeleton — 评估与规格

2026-12-24，Navi 逐份转发外部构思要求详细消化评估。本文覆盖第二份
（Style DNA JSON Schema + 一键风格转译管线）与第三份（Semantic
Skeleton 核心数据结构），对照 Parti 已落地状态（增量 5、107 测试、
Style DNA v0）逐字段判定 **采纳 / 改造采纳 / 暂缓 / 拒绝**，并记录
本轮落地（增量 6）。

总判断：这两份是五份里含金量最高的——它们把「风格即法则」从口号
落成了可校验的数据结构，且语义骨架/风格基因解耦正是 Parti
「程序一等公民、风格下游」的同一思想。采纳面大；拒绝面集中在三处
老问题：3D GenAI 节点、Agent 静默仲裁、参考图提取的不可验收性。

## 一、语义骨架（第三份）判定

| 模块/字段 | 判定 | 落地 |
|---|---|---|
| envelope_segments（朝向/相邻区/主次分级/锚点） | **采纳，一等公民** | `parti/skeleton.py` 从已求解平面派生：每段外墙带 edge/floor/start/end/height/adjacent_zone/use/facade_hierarchy/daylight_priority/anchors/content_hash。立面主次分级（primary=入口边非服务、service=仓储/卫生间/楼梯、其余 secondary）直接驱动装饰密度分配的依据 |
| semantic_anchors（type+u_position+min 尺寸，不规定具体门窗） | **采纳** | entrance/window_zone 锚点派生；几何层 keep-out 避让已验证（geometry.py）。锚点是「哪里该有什么」，具体门窗归 Style DNA 编译——这个分工是对的 |
| spatial_zones daylight_priority（high/diffused_only/none） | **采纳** | diffused_only 是真增量：会议/书房/吧台要漫射光，激活遮阳的布尔由此派生（style 遮阳 gap 已按此列适用段）。仓储实墙 = none。privacy_level 同步采纳 |
| levels（标高/层高/板厚） | **采纳** | 派生；板厚 0.2m 名义协调值，明示非结构设计 |
| structural grid + grid_ref 拓扑引用 | **改造采纳** | v0 网格 = 房间边界轴线 + 周边柱位，柱以 `x{i}y{j}` 引用轴线（拉伸联动的拓扑基础）。但柱网与求解器的关系要说清：现在是**派生协调网格**，不是求解约束；柱网先行反约束平面是结构层 v0 的事，不假装已有。load_bearing 是协调假设、文档明示，无结构计算声称 |
| cores footprint | **采纳** | 楼梯核已有，骨架层暴露 footprint+楼层 |
| site_semantics environmental_vectors（best_view/noise/access） | **改造采纳** | access_edge 来自程序；best_view/noise **未知即 None，不编造场地事实**——等 SiteContext 采样/手填。north_vector/ground_elevation 进契约 |
| slabs boundary/voids、cantilever_edges、roof_zones terrace | **暂缓（接口+出声）** | 现矩形 guillotine + 单盒 massing 做不了中庭洞口/悬挑/退台。`SkeletonRequests` 请求即 capability_gap 逐条出声；任意多边形 slab/zone 超 M1，等多盒体量 |
| double_height | **暂缓（出声）** | 同上，请求即 gap |
| dirty flag 哈希局部重编译 | **采纳** | 每段 content_hash，`diff_skeletons` 返回脏段集——后端只重编译脏段。已测试 |
| 单位/坐标契约（米、Z-Up 局部、UE 入口 ×100+Y 翻转） | **采纳** | 写进 skeleton.py 文档与 geometry.to_ue_cm，转换只在一处 |

巧思逐条：grid_ref 联动拉伸——拓扑引用已备，拉伸执行等结构层；
空间属性驱动开窗——已落地（daylight_priority + 遮阳适用段）；
立面主次分级装饰密度——分级已派生，密度分配等装饰后端；
语义锚点不规定门窗——采纳为分工原则。

## 二、Style DNA Schema（第二份）逐字段判定

六维度整体采纳为 v1 字段集（`parti/style.py`），全部强类型、范围
校验、**单位一律米**——源 schema 的 `*_cm` 字段（reveal 35cm、
百叶间距 18cm、凹槽 1.5cm）只在解析器边界按名换算，内部混用
m/cm 是必踩的坑，拒绝带进核心。嵌套六维度 JSON 与扁平 v1 两种
输入都接受，严格解析、错误全收集。

| 字段 | 判定 | 理由/落地 |
|---|---|---|
| symmetry_bias | 采纳 | 与 v0 symmetry 枚举并存：bias 是强度，枚举是形态；嵌套输入按阈值派生枚举 |
| tripartite_ratio | 采纳 | 三段和为 1 校验；安藤 (0,1,0)/唐风 (.15,.6,.25)/帕拉第奥 (.2,.65,.15) 进预设。无立面分带层，apply 时 gap 出声 |
| emphasis (-1..1) | 采纳 | 水平/竖向强调是真法则；生成端暂无腰线/壁柱层，记录+后续评估指标 |
| corner_treatment / base_plinth_height | 采纳（gap 出声） | 字段进 IR，几何后端未建 |
| structure_exposure / column_profile / cantilever_strategy | 采纳（gap 出声） | 协调层字段；柱形/悬挑几何等结构层。不做结构计算声称 |
| roof_grammar（type/pitch/eave/curve/ridge slot） | 采纳 | type 映射到引擎屋顶枚举（hip_and_gable_curved→hip 等），无对应形态的 type 解析期报错、要求写进 unsupported_traits，不静默降级成别的屋顶。curve_concavity 几何公式已在 geometry.py 验证（举折 ΔZ=-k·H·4t(1-t)），massing 面片仍平面，gap 出声 |
| wwr_by_orientation | **采纳并打通生成** | east_west 展开 east+west；openings 生成按朝向目标取玻璃面积（采光下限优先，风格要少玻璃不能饿死采光）；整栋偏差照常出声。唐风南 0.48 在住宅示例达不到（南墙多为走廊带）——偏差如实报，这正是评估盲区在说话 |
| opening_aspect / arch_rise | 采纳 | arch 几何采样已验证（geometry），openings 仍矩形，gap 出声 |
| rhythm_pattern | **改造采纳** | v1 先做评估（最宽立面窗宽序列 vs 模式，不符出声）+ 几何层排布算法验证（geometry.layout_wall_windows 按节奏排、避 keep-out）；openings 生成端按模式构图是下一截，不假装已会 |
| wall_reveal_depth | 采纳（gap） | 墙厚/退进未建模 |
| shading_system + apply_to_functions | **采纳** | apply_to 映射 RoomUse 枚举校验；适用段由骨架派生（指定功能 ∪ diffused_only），gap 点名段落。百叶几何等后端 |
| molding_complexity / cornice_profile_2d / panel_joint | 采纳（gap） | profile 是扫掠轮廓点集，闭合轮廓 x 可回头（源示例即如此），校验改为尺寸界。扫掠/miter 公式已验证 |
| bespoke_genai_nodes | **拒绝生成，保留锚点接口** | 与增量 5 拒绝 3D GenAI 一致：解析期点名拒绝 prompt 节点；改名 ornament_nodes（anchor/kind/scale，无 prompt 字段），kind 指未来参数化构件。斗拱/鸱吻做参数化语法，不做生成资产 |
| palette semantic+roughness | 采纳 | semantic 进 MaterialPalette，roughness 独立字段校验。base_plinth 材质无槽位，嵌套解析时跳过并在此注明（待 plinth 层） |
| weathering_rules | 暂缓后端，IR 预留 | 与增量 5 判定一致；顶点色通道契约已验证（geometry.weathering_vertex_color：R 雨渍/G 青苔衰减/B 磨损），默认克制、可关 |
| lighting wash/accent | 暂缓后端，IR 预留 | 字段校验（1800–6500K、accent 词表），gap 出声 |
| meta era/climate | 采纳为描述字段 | 明示无生成效应，不拿描述字段冒充法则 |

## 三、转译管线四步判定

1. 骨架解绑语义提取——**采纳**，即 skeleton 派生层；平面不动是
   既有保证，测试钉住。
2. 风格规则映射（按墙标签查 wwr/rhythm、不切穿柱、roof 生成）——
   **采纳并打通可验证一截**：`translate_style` 重生成 openings
   （朝向 WWR）+ massing（新屋顶），前后评估并列（不合成总分）。
   「不切穿柱」由 geometry keep-out 契约验证，openings 生成端
   接入柱位 keep-out 待结构层。
3. 冲突仲裁——**改造采纳，拒绝静默妥协**：挑檐撞邻楼/屋脊超限高
   产出 StyleConflict（冲突+提案），默认不应用；挑檐收窄经调用方
   确认才应用且记录 style_compromise_applied；**降层高永远不自动**
   ——层高是程序不是风格。源构思「Agent 自动收窄/降层高确保严谨」
   恰恰是最不严谨的一步：改了什么用户必须看得见、点得头。
4. 动态网格+遮罩烘焙——UE 后端事，见 ue-compiler-evaluation.md。

## 四、风格杂交与参考图提取

- **blending 采纳，语义写死**：数值法则线性插值（三段比归一化、
  WWR/roughness 逐键插值、profile 同点数插值）；离散法则（枚举/
  节奏/材质/窗模数）不可插值，t=0.5 处切换到近亲本且**逐项
  点名**。dimension_weights 分维度权重暂缓——先有诚实的一维 t，
  分维度是其上的加权扩展，接口不堵。
- **参考图提取基因：拒绝自动声称，保留入口**。视觉模型可*提议*
  一份 DNA JSON，但必须走同一严格解析器 + capability gap 回执，
  且出处（哪张图、哪个模型）由调用方声明。照片反推的比例/材质
  无真值、不可验收；把它当「提取」卖是抽卡换包装。当「起草助手」
  用可以，草稿与手写 DNA 同等对待、同样校验。

## 五、本轮落地（增量 6）

- `parti/skeleton.py`：语义骨架派生 v0 + 脏段 diff。
- `parti/style.py` v1：六维度字段、嵌套 schema 解析、预设按三风格
  对照表更新、translate_style 全回路、冲突提案、blend_styles。
- `parti/openings.py`：target_wwr_by_edge 朝向窗墙比进生成。
- `parti/geometry.py`：UE 编译器几何契约（见 ue-compiler-evaluation）。
- CLI `--style <preset>`：转译前后 WWR/冲突/缺口全打印。
- 测试新增 style_v1 + skeleton/geometry（见提交说明），旧断言零改动。

分期未做：rhythm 生成端构图、柱位 keep-out 接入 openings、结构层
（柱网反约束平面）、多盒体量（悬挑/退台/中庭）、装饰/遮阳/做旧/
灯光几何后端、dimension_weights 杂交。

## 六、声明式美学意图（增量 129）

外部美学文件采纳第六条：`max_materials`（0=未声明，否则
1–20 的 sanity 界）与 `preferred_entry_cue`（""=未声明，否则
增量 127 可测的八类入口线索之一）两个声明字段。缺省不发明：
13 套预设两字段全未填，分布回执具名缺口，逐套填值是风格
决定不是校准输出。声明只被检查、不被生成端强制——转译不
裁剪材料板、不生成入口线索，声明时以 capability_gap 出声；
检查在 `parti/aesthetic_checks.py`（`facade_material_count`
数 tectonic kit 绑定的不同语义材料、玻璃计入单列、fallback
具名排除；`entry_readability` 对声明线索缺席具名警告），
`style_declared_thresholds(dna)` 把声明转阈值、未声明具名。
杂交时两字段按离散法则取近亲本并逐项点名，不插值不静默丢。
