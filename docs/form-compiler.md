# FormRecipe 组合形体编译器（WP-4）

`parti/hybrid_compiler.py::compile_form_recipe_hybrid(recipe, dna=None)`
把 `parti/form_grammar.py` 的 `FormRecipe` 操作树编译为三通道
`HybridCompiledScene`（与 typology/masterplan 同一 UE 契约）。
HTTP 入口：`POST /v1/form/compile`，请求体二选一：
`{"preset": "cantilever_view_villa" | "twin_tower_skybridge" |
"neo_chinese_courtyard_hall"}` 或 `{"recipe": <FormRecipe 对象>}`，
可选 `style_id` 覆盖（覆盖会具名进回执）。未知字段、未知
preset/style、preset 与 recipe 同给或都不给，一律拒绝不猜测。

## 坐标与旋转语义

- 节点 `x_m/y_m` 是未旋转时的最小角点；`rotation_deg` 绕足迹
  中心在平面内逆时针旋转（Parti 坐标 x 东、y 北）。
- 几何在节点局部坐标中按轴对齐生成，顶点发射时统一旋转；
  实例朝向因 UE 的 y 向南镜像，yaw 为基准朝向减 `rotation_deg`。

## 各 op 的落地

| op | 几何 |
|---|---|
| `base_mass` / `add_wing` | 逐层楼板 + 四面分解墙体（窗洞/门洞真实挖空、窗实例），支持任意旋转 |
| `setback` | 本体同上 + 父体屋面露台环铺装（父体平顶且足迹内含时） |
| `cantilever` | 本体同上，首层板具名为 soffit（吊顶）；足迹与父体平面无重叠时具名无支撑 |
| `carve_court` / `carve_atrium` | 真挖空：实体减轴对齐 void 做盒体分解，楼板不跨空，切割面成为带窗的内立面；院落铺装/中庭地面片另发 |
| `add_bridge` | 封闭连廊本体（楼板+墙窗+顶）；两端逐端检查是否触及实体，无支撑具名 |
| `plinth_base` | 台基盒 + 压顶线 sweep |

屋顶按节点 `roof_form` 全部真生成：`flat/gable/hip/hip_gable/
shed`（`hip_gable` 走歇山路径），WP-5 四种（增量 61）——
`pyramid` 攒尖（矩形环 loft 到单尖，举折凹度分段）、`dome`
穹顶+鼓座（24 段鼓座带窗实例与压顶 sweep、6 带分段半球，
鼓座内切于短边、板角留平顶）、`barrel_vault` 筒拱（真圆弧段，
pitch 为起拱切线角，端墙剖面条带）、`folded_plate` 折板
（锯齿剖面沿长轴挤出，谷在两檐、端墙剖面条带）。借鉴参数化
曲面 loft/旋转体的通用思想，改造为带建筑语义的类型化屋顶；
拒绝通用 NURBS 内核与平滑着色声称（刻面数写进 semantic id），
穹顶帆拱/抹角过渡未建、不假装。东亚屋顶升级（增量 62）：
举折凹度 ≥0.10（与歇山同一信号）时檐角翼角起翘——檐口分段、
角点抬升上限 0.45m、向檐中与向脊二次衰减，直檐风格几何
不变；正脊/垂脊/戗脊（歇山山花垂脊+戗脊、攒尖四垂脊）以
profile sweep 沿举折+起翘曲线落到檐角实点，Y 轴正脊此前
缺失的扫掠与脊饰一并补齐。檐廊增量 77 已落地（斗拱 76），瓦垄
逐瓦纹理不假装。

## 诚实边界（全部具名进 degradations）

- 实体间穿模只报告不做布尔并集，内部面保留在壳内；旋转体
  穿模量为 AABB 估算并注明。
- 涉及旋转体的 carve 不做减法：实体整发，void 铺装标记意图。
- carve 不与任何实体相交（如两翼之间的开敞院落）只发铺装并具名。
- 中庭未贯通屋顶时上方楼板封盖，无天窗，具名。
- 被 carve 的实体只做平顶盖片（女儿墙只在外边与院落护边，
  不沿分解缝），非平屋顶（含 WP-5 四种）具名降级。
- 悬空体块（底面无实体相触）具名后按原样发出。
- 风格特征中窗套 sweep、外露柱、立面分缝、灯光锚点
  本编译器尚未发射，逐项具名（遮阳格栅增量 75、斗拱增量 76、
  檐廊增量 77 已发射）。WP-7 立面文法 v0
  已接通本编译器（三段分区洞口比例、韵律不等宽开间、转角收口，
  见 `docs/facade-grammar.md`）；三段边界 string-course sweep
  已发射（增量 65，未 carve 闭合周圈、carve 后逐段且内院面
  裁剪临空范围），carve 分解段韵律重启仍具名。
- 室内分隔后置（总纲）：分解缝不发墙，不假装有房间。
- 未进 UE 真机验证：三标杆案例（双塔裙房空中连廊、旋转 15°
  悬挑别墅、中式院落厅）由 `tests/test_form_compiler.py` 钉住
  几何断言（中庭无板跨空、旋转角点精确、法线朝外），UE5
  零破面验收待真机。

借鉴与取舍：加减体块树借 CSG / CGA massing 的通用思想，改造为
带建筑语义的类型化 op；拒绝通用布尔内核（v0 用精确盒减法覆盖
轴对齐 carve，其余具名），拒绝把未建屋顶/未发射风格特征静默
替换为近似物。

## 增量 121：WP-6 推拉接进 UE（第一步）

此前 form compile 响应不回配方，UE 视口无从推拉眼前体块；
Python sculpt 契约（增量 63）也没有 UE 消费端。本增量：

- `sculpt_handle_manifest(recipe, locked)`：逐节点 bounds、
  locked/is_void 标记、九手柄 axis/unit/current_value，面手柄
  带 min_delta（塌缩下限，仅供视口显示、不是钳制，塌缩拖拽
  仍具名拒绝）。锁定节点列出不隐藏，拖它具名拒绝。
- `POST /v1/form/compile` 响应新增 `recipe`（实际编译的配方，
  preset 已解析、roof override 已应用）与 `sculpt_handles`；
  `POST /v1/form/sculpt` 响应新增新配方的 `sculpt_handles`
  （拒绝/空操作时为未动配方的清单）。
- UE：`FPartiBackendClient::RequestFormSculpt` +
  `FOnPartiSculptReceived`（transport 成功与 receipt status
  分开；rejected/noop 不解析不应用场景、回执原文进状态）；
  Actor 存 `LastFormRecipeJson`，`SculptFormNode()`（CallInEditor）
  以 SculptNodeId/Handle/Delta/Snap 发一拖，applied 才刷新场景
  与存档配方；无配方/旧后端无 recipe 字段均具名。

边界：C++ 未在此编译、未进 UE 真机；视口 EdMode 手柄拖拽
（WP-6 验收本体）仍未做，本增量是它要驱动的往返通道；
红线拐点拖拽不在契约内；LLM 真跑待 BYOK key。

## 增量 122：WP-6 EdMode 手柄锚点（第二步）

增量 121 的清单只有 bounds 与手柄名，视口画手柄仍须自己推导
锚点位置、拖拽正方向（west/south 正 delta 沿 -x/-y 向外）、
节点旋转与 UE y 镜像——四处都容易静默画反。本增量把几何
收回 Python 契约：

- `handle_anchor_m(node, handle)` / `handle_drag_direction`：
  配方空间（x 东/y 北/z 上）锚点与正 delta 单位方向；面锚点
  随节点旋转（绕 footprint 中心 CCW，编译器口径），move_*
  锚点为节点中心、方向恒配方轴，rotate 锚东面中心、方向为
  切线。测试钉住：apply +delta 后锚点恰沿方向移动 delta。
- manifest 每手柄新增 `drag_kind`（linear/angular）、
  `anchor_m`、`drag_direction` 及预转换的 `anchor_ue_cm` /
  `drag_direction_ue`（cm、y 南镜像，后端转换、C++ 只加
  Actor transform）；rotate 另带 `pivot_m`/`radius_m`。
- `drag_delta_from_points(node, handle, start, current)`：
  鼠标拖拽向量→delta 的投影（线性投影到拖拽方向、横向
  运动不漏入；rotate 为绕中心有符号 CCW 角度，过中心具名
  拒绝不读作零）。
- UE：compile/sculpt 委托新增 HandlesJson，Actor 存
  `LastSculptHandlesJson`（旧后端无 sculpt_handles 具名）；
  `FPartiSculptEdMode` 注册进编辑器模式，Render 画选中
  Actor 的锚点 + 50cm 正方向刻度（锁定红、void 品红、
  实体青，锁定不隐藏）。

边界：C++ 未在此编译、未进 UE 真机；EdMode 本步只渲染
锚点，鼠标拖拽输入（点选锚点→drag_delta→SculptFormNode
往返）是 WP-6 下一步，模式内已明说；锚点是否落在面上
待 Navi UE 5.8.4 真机看；LLM 真跑待 BYOK key。

## 增量 123：WP-6 EdMode 鼠标拖拽输入（第三步）

增量 122 只画锚点，拖拽本身（点选→投影→预览→提交）本增量
落地，语义收回 Python 契约可验证，UE 只做输入接线：

- `pick_sculpt_handle(recipe, point_m, max_distance_m, locked)`：
  显式拾取半径内最近锚点；半径外不拾取并具名最近锚点与距离，
  不静默抓远手柄；move_* 共中心锚点的并列按节点序+手柄序
  确定性破并具名 tied_with；锁定节点可拾取（回执带 locked）
  以便拒绝时点名锁定。
- `ray_drag_delta(node, handle, grab_m, ray_origin, ray_dir)`：
  鼠标射线投影到拖拽平面（线性：过抓点含拖拽轴、法线尽量
  朝相机，UE gizmo 口径，借鉴采纳；rotate：过抓点水平面）。
  射线与轴/平面平行（沿轴看、rotate 水平看）具名拒绝，
  不读作零。
- `SculptDrag` 会话：抓取时锁定即 refused_locked 具名；
  preview 只算本地算术不重编译（回执明说）、snap 具名、
  would_collapse 在松手前具名预告不钳制；commit 出单个
  SculptOp（零 delta 具名 noop 不发后端）、cancel 配方不动；
  已结束拖拽再 preview/commit/cancel 具名报错不复用旧状态。
- UE：`FPartiSculptEdMode` 新增 InputKey/MouseMove——左键按下
  按 60cm 显式半径拾取最近锚点（屏幕空间半径未做，明说），
  锁定按下在 Actor 状态点名拒绝；移动预览 delta 进状态栏
  （平行射线保留上次预览并具名）；松手经 SculptFormNode
  发一次后端往返（与详情面板同一入口，rejected/noop 回执
  具名、场景不动），Esc 取消；rotate 角取负（后端 y 镜像
  翻转绕向）；拖拽中锚点黄亮。

边界：C++ 未在此编译、未进 UE 真机；拖拽中不实时重编译
（松手一次往返，预览为本地算术）；Actor transform 按刚体/
均匀缩放换算 delta；拾取半径为世界 60cm 非屏幕像素；
锚点落面与拖拽手感待 Navi UE 5.8.4 真机；LLM 真跑待
BYOK key。

## 增量 132：WP-6 拖拽中 ghost 盒预览（第四步）

增量 123 的 preview 只给数字；拖面时建筑师要在松手前看见
体块动。本增量加本地 ghost 盒，不发后端、不重编译：

- `sculpt_ghost_preview(node, handle, delta)`（schema
  `parti-sculpt-ghost-v1`）：复用 `_drag` 精确语义（不重推导），
  给 ghost bounds、changed_fields、8 角点 UE cm 预镜像
  （rotate 绕 footprint 中心）；`SculptDrag.preview` 回执新增
  `ghost` 字段，配方不动。
- ghost 只是被拖节点盒：屋顶、立面语法、洞口、kit 实例
  不预览，回执明说——不冒充重编译场景；松手仍只发一次
  后端往返，重编译结果可能因其他节点/语法反应与 ghost 不同。
- would_collapse 不钳制、反转盒不画（`drawable=false`、
  ghost 角点扣下具名，原盒角点仍给以便视口标红）；零 delta
  具名 `unchanged_zero_delta`；坏 delta/handle 具名拒绝。
- UE：EdMode 抓取时存 manifest `bounds_m`/`is_void`，拖拽中
  本地画 ghost 线框（黄，void 品红，would_collapse 原盒红），
  盒语义镜像 Python 契约并在代码注明。

边界：C++ 未在此编译、未进 UE 真机，ghost 落面与拖拽手感
待 Navi UE 5.8.4 真机；ghost 非场景预览（见上）；LLM 真跑
待 BYOK key。

## 增量 138：WP-6 拾取半径屏幕空间化（第五步）

增量 123 具名的缺口：固定 60cm 世界半径缩放远了隔空抓、缩放
近了够不着。本增量改像素容差，语义收回 Python 契约：

- `screen_pick_radius_m(pixel_radius, viewport_height_px,
  vertical_fov_deg, depth_m)`（schema
  `parti-sculpt-pick-radius-v1`）：半径 = 像素 ×
  2·depth·tan(fov/2)/视口高，回执回显全部输入与公式；坏输入
  具名拒绝，不默认回退 60cm。正交视口无深度缩放视锥，明说
  改用 `pick_sculpt_handle` 的显式世界半径。
- `pick_sculpt_handle_by_ray(recipe, ray_origin, ray_dir,
  pixel_radius, viewport_height_px, vertical_fov_deg, locked)`：
  视口实际执行的点到射线拾取进契约；逐锚点按自身深度把垂距
  换算成像素再竞争（远近锚点比屏幕距离不比世界距离）；超容差
  不拾取并具名最近锚点与像素距离；相机后锚点排除并计数；
  并列按节点序+手柄序确定性破并具名；锁定可拾取带标。
- UE：`PickRadiusPx = 14` 逐锚点换算（ViewFOV + 视口高）；
  正交视口保留显式 60cm 世界半径并在未拾取状态具名；透视
  视口 FOV/高度不可用时具名拒绝拾取，不静默回退世界半径。

边界：C++ 未在此编译、未进 UE 真机，14px 手感与锚点落面待
Navi UE 5.8.4；正交半径仍为世界量（具名）；LLM 真跑待
BYOK key。

## 增量 141：WP-6 拖拽实时重编译节流契约（第六步）

拖拽此前松手才重编译一次、拖拽中只有 ghost 盒（增量 132）；
每次鼠标移动都重编译会淹没后端往返。本增量落可验证的判定
一半，UE 异步发送接线具名待排、不冒充已接：

- `LiveRecompileThrottle(min_interval_ms, min_delta_change=0)`
  （schema `parti-live-recompile-throttle-v1`）：调用方以自有
  单调时间戳 `offer(now_ms, delta, would_collapse)`，节流器
  不发明时钟、时间倒退具名拒绝。借 UI 事件 leading+trailing
  节流（批判评估：首动立即 due、间隔内抑制具名并给
  `next_due_at_ms`、小移动对上次 due delta 累积、
  would_collapse 永不 due；debounce 拒绝——手停才显示等于
  松手重编译多绕一步）。
- `finish()` 尾沿保证：最终位置无论间隔/最小变化都 due
  （`due_final`），节流永不吞最后 delta；已 due 则具名
  `not_needed_already_due`。
- 节流器自身不发送不重编译：due 只表示调用方可发一次
  `delta_since_last_due` 增量，重发绝对 delta 会双重应用，
  回执明说；`SculptDrag.commit` 的 op 仍为拖拽总量并具名
  已 due 部分；`cancel()` 给出已发实时增量者欠的逆增量。
- `SculptDrag(live_throttle=...)` 可选接入：preview/commit
  回执带节流回执，缺 `now_ms` 具名拒绝；不传节流器保持
  松手重编译原措辞。

边界：UE 侧异步发送、场景替换、撤销合并未做（待真机与
撤销语义定夺），C++ 未改未编译；间隔数值由调用方声明，
本契约不发明默认帧率；LLM 真跑待 BYOK key。

## 增量 145：WP-6 实时拖拽撤销合并契约（第七步）

增量 141 具名的余项「撤销合并未做」：拖拽中每次 live 重编译
增量若各占一个撤销步，Ctrl+Z 会逐个走中间状态。本增量落
Python 契约一半，UE 异步发送/场景替换仍具名待真机：

- `SculptSession.apply(ops, coalesce_key=<drag id>)`：同 key
  连续 applied 批次合并进首批打开的撤销步，回执具名
  `coalesced into the open undo step`；首批具名
  `opens a new undo step`。一次 Ctrl+Z 回到拖拽前，中间
  live 状态不是撤销步；redo 一步回到拖拽终态。
- 异 key、无 key apply、undo、redo 断链；undo 后重用同 key
  开新步（永不跨撤销边界合并）。rejected/noop 批次不断链
  （拖拽中 would-collapse 的 live 增量不劈开撤销步），回执
  具名。坏 key（空/非字符串）具名拒绝。
- `undo_depth`/`redo_depth` 供面板呈现；version 仍逐批单调
  递增，合并隐藏不了编辑次数。

边界：契约只管撤销步粒度，不发送不重编译；UE 侧异步发送、
场景替换与真机撤销手感待 Navi UE 5.8.4；LLM 真跑待
BYOK key。

## 增量 146：WP-6 异步发送/场景替换契约（第八步）

增量 141 具名的最后一项余项：节流决定何时可发、145 合并撤销
步，但重编译往返慢于手速时发生什么此前未定。本增量落 Python
契约一半，UE 调用方执行发送/替换仍具名待真机：

- `LiveSceneSwapGate(drag_id)`（schema
  `parti-live-scene-swap-v1`，drag_id 即撤销 coalesce_key）：
  单在途——在途时新 due 增量不并行发送（防旧场景后到覆盖新
  几何），排队为 pending 且增量**累积**不替换（借 UI
  search-as-you-type 的 latest-wins 并批判修正：绝对查询可
  替换，增量替换会静默丢拖拽中段）；在途完成时 pending 合并
  为一次发送，累积为零具名不发。
- `complete(seq, outcome)`：只有在途 seq 的 applied 响应可
  `swap_scene`（applied seq 严格递增）；重复/迟到响应具名
  `discarded_stale_response` 永不换场景；rejected/failed 具名
  保留当前场景、仍提升 pending 并明说被拒增量未应用、与手
  的总量分叉。坏 seq/outcome 具名拒绝且不消费在途。
- `cancel()` 不假装在途请求没发生：pending 丢弃具名、已换
  场景增量给出逆增量 `inverse_owed`、在途结果未知具名；其
  响应后到且已 applied 时丢弃响应但逆增量具名增长（丢响应
  不等于撤销后端已应用的增量）。零增量具名不发，取消后
  submit 具名拒绝。

边界：门自身不发送不替换，`send_now`/`swap_scene` 由 UE
调用方执行，接线与真机手感待 Navi UE 5.8.4；LLM 真跑待
BYOK key。

## 增量 147：WP-6 实时拖拽组合管线契约（第九步）

节流（141）与场景门（146）分开时各记一本账，且在关键处分叉：
节流在增量 due 时推进 `last_due_delta`，后端随后 rejected/failed
时门保留场景并具名分叉，但无人补回丢失量——下一 due 增量只是
`delta_since_last_due`，手的最终位置被静默永远达不到。cancel 时
两边各报一个 inverse（节流 due 口径是上界、门 applied 口径是
实换量），相加即双计同一拖拽。本增量组合两者，UE 接线仍具名
待真机：

- `LiveDragPipeline(drag_id, min_interval_ms, min_delta_change)`
  （schema `parti-live-drag-pipeline-v1`）：`offer` 过节流、due
  增量进门（coalesce_key=drag_id），抑制具名且不进门；
  `complete` 以门状态为权威记账，重复/迟到响应不双计丢失。
- 每回执带一本账且恒满足不变量：`hand = applied + in_flight +
  pending + uncommitted`，`uncommitted` 分列节流余量与
  `lost_delta`（due 但被拒/失败、尚未补回），不合并成一笔
  不明缺口。
- `finish` 尾沿增量照发，并把 `lost_delta` 作为具名
  `divergence_correction` 补发——合同是手的绝对最终位置，不是
  幸存增量之和；correction 本身再被拒则丢失具名重现、明说
  最终位置未达。would-collapse 的最终位置不补发（不存在的
  位置不修正）。借会计对账的绝对目标核对并采纳；无界重试
  拒绝（语义拒绝重试无用，failed 在 finish 具名补一次）。
- `finish` 在途/pending 未排空时状态为
  `finished_awaiting_responses`，不冒充拖拽完成；排空由
  `complete` 回执具名。`cancel` 只报门的一笔 `inverse_owed`，
  节流 inverse 具名为上界、明令不得相加；取消后在途响应
  后到 applied 仍具名增长 inverse。

增量 151 已接线 EdMode：MouseMove 把绝对预览 delta offer 进
`FLiveDragPipeline`（100 ms 节流），due 增量经
`APartiBuildingActor::SculptFormNodeLive` 只发送不换场景，响应
回 `Complete(seq, outcome)` 后仅当回执 `swap_scene` 才
`ApplyLiveSculptScene`（同 drag 撤销合并、一次撤销回拖拽前）；
松手 `Finish`（尾沿+具名 correction），Esc `Cancel` 后发单笔
applied 口径 `inverse_owed` 恢复拖拽前配方（无状态 recipe 传输
下被丢弃的取消响应不另欠 inverse，具名）；上一拖拽未排空时新
按下具名拒绝，面板 one-shot 在 live 在途时具名拒绝，live 增量
snap=0 具名。边界：整段 C++ 未进 UE 编译，真机手感（100 ms
间隔、ghost 与实换场景并存观感）待 Navi UE 5.8.4；LLM 真跑待
BYOK key。
