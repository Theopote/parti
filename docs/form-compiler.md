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
缺失的扫掠与脊饰一并补齐。檐廊仍 WP-7 具名（斗拱增量 76 已落地），瓦垄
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
- 风格特征中窗套 sweep、外露柱、檐廊、立面分缝、灯光锚点
  本编译器尚未发射，逐项具名（遮阳格栅增量 75、斗拱增量 76
  已发射）。WP-7 立面文法 v0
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
