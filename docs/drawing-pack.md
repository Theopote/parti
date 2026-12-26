# WP-12 SVG 图纸包 v0：总图 + 四立面（增量 83）

`parti/drawing_svg.py` 从三通道 `HybridCompiledScene`（非冻结
compiled 层）出 2D SVG 图纸包；`POST /v1/export/drawings` 两种
选择二选一：form 选择（`preset`/`recipe`/`style_id`，同
`/v1/form/compile`）出屋顶平面 + 四立面，`masterplan`（即
`/v1/masterplan` 请求体）出带红线的总图 + 其编译场景的四立面。
两种选择混给具名拒绝，不静默优先其一。

## 图纸内容

- **总图 `site_plan`**（仅 masterplan）：红线（来源
  `site_width_m`/`site_depth_m`，图上明说）、公共空间
  （plaza/courtyard/street/garden 分色，标注 id+kind+面积
  `w_m*d_m`）、城市轴线（标注 id+role）、建筑 footprint
  （标注 `BuildingSlot.name`、层数、`eave_height_m` 檐口标高；
  填充为该风格 WP-9 kit 墙体基色）、指北针、比例尺、图签
  （coverage/FAR 引 masterplan metrics 并注明来源，非图上量取）。
  总图坐标为米、x 东 / y 北（北在上）。
- **屋顶平面 `roof_plan`**（无 masterplan 时）：场景 shell 俯视
  投影。没有 masterplan 就没有红线可画，绝不用包围盒发明
  用地边界，替代关系具名降级。
- **四立面 `elevation_south/north/east/west`**：全部 shell 面
  正投影，按材质槽以 WP-9 kit 基色填充（起始值、图例明说；
  玻璃 0.55 不透明度是制图约定、非 kit alpha，图例明说），
  sweep 路径线、kit instance 定位标记、±0.00 地面基准与最高
  标高、总宽尺寸、比例尺、图签带场景降级计数。场景帧为
  UE cm、x 东 / y 南 / z 上；北立面镜像（东在左），因为那是
  站在建筑北侧向南看的样子，图签写明各立面轴向。

## 不冒充的部分（具名降级）

- **遮挡是画家算法**（按面质心深度远→近），不是精确隐藏线
  消除；相交面可能排序错误，每张立面图脚与回执都明说。
- **kit instance 只画定位标记**（红圈），不画包围盒矩形：
  锚点语义因 role 而异（窗的 location 是窗台而非中心），
  按 `target_bounds_cm` 画窗框会错位半个窗高。按 role 计数具名。
- **sweep 只画路径线**，profile 不挤出（与 OBJ 导出同一边界：
  朝向约定属 UE 消费端）。
- 未知 style 灰色填充具名、不发明颜色；未知公共空间 kind
  中性灰具名；建筑超出红线照画不裁剪并具名；`rotation_deg`
  非零时因槽位转轴约定未定义，照存储的轴对齐 footprint 画
  并具名；`eave_height_m=0`（未记录）标签省略檐口标高并具名。
- 侧对视线零投影面积的面逐图计数（`edge_on_face_count`）；
  畸形面（<3 不同顶点）计数具名。未知材质槽、索引越界、
  非有限坐标、非正尺寸、frame 不符、空场景——整单拒绝
  （`ValueError`）。场景自身编译降级随回执带回。

## 借鉴与拒绝

采纳建筑制图惯例（指北针/比例尺/图签/标高基准），评审者
无需说明书即可读；画家算法作为 v0 遮挡模型采纳并明说上限，
精确 BSP 隐藏线消除推迟、不假装。DXF v0 拒绝——SVG 是文本、
可在评审中 diff、浏览器即开；无图层/块语义的 DXF 只是穿
CAD 外衣的线条，与增量 82 拒绝 IFC 同理。

## 边界

无剖面、无平面房间标注（那是 `plan_svg.py` 的 typology 平面
职责）、无精确隐藏线消除、instance 无窗框几何、总图
footprint 是槽位矩形非编译 shell 轮廓（屋顶/挖空在立面图）、
UE 导出 UI 未做。masterplan 场景四立面每张约 0.7 MB SVG
（6160 面全投影），回执逐图报 `svg_bytes`。
