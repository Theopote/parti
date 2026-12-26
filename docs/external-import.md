# WP-12 外部互通导入契约 v0（增量 81，2026-12-27）

`parti/external_import.py` + `POST /v1/import/external`。纲领 WP-12
目标含导入（OBJ/glTF/GeoJSON 红线与周边体块）与导出（带材质槽/
语义分组 3D + SVG 图纸包）；v0 只做 Python 侧**导入**一半，
导出一半（语义分组 OBJ/glTF、SVG 总图/立面）是下一增量候选，
不在本契约内假装。

## GeoJSON（红线 + 邻建 footprint）

- 输入 FeatureCollection / Feature / 裸 Polygon·MultiPolygon。
  Feature 用 `properties.role`（`plot` | `neighbor`）、
  `properties.name`、邻建 `height_m` 或 `levels` /
  `building:levels`。未知 role、非多边形几何、无几何 feature
  逐名跳过，不猜。
- **坐标是度不是米**（RFC 7946）：调用方必须给
  `origin_lon_lat`，等距圆柱局部投影到米（x 东 / y 北），回执
  明说近似；范围 >2km 具名降级、>10km 拒绝（米制坐标误入会
  投影成大陆尺度，错误信息点名此可能）。无原点直接拒绝，
  不猜质心冒充测绘真值。
- 高度不发明：邻建无 `height_m` 且无 levels、或只有 levels
  但调用方没给 `floor_height_m`，逐名跳过；levels×层高推导
  的高度具名标注为推导值。
- 多个 plot 拒绝（哪条是红线是调用方决定）；内环（洞/庭院）
  不减、具名；未闭合环按闭合处理并具名；高度坐标（第三
  ordinate）丢弃具名；自交红线拒绝。
- 输出：红线多边形平移到包围盒西南角为原点（平移量写进
  回执），邻建同平移，落 WP-3 `NeighborBuilding` AABB；
  非轴对齐 footprint 保留真形于 `neighbor_footprints_m`，
  AABB 化具名（bounds 非立面事实）。

## OBJ（SketchUp/Rhino 周边体块）

- OBJ 不带单位与轴系：调用方必须声明 `unit`
  （m/cm/mm/in/ft）与 `source_frame`
  （y_up_z_south / y_up_z_north / z_up_y_north / z_up_y_south），
  未声明拒绝——不按坐标量级猜单位（小场地正是量级启发式
  失效处）。英制接受声明（SketchUp 默认导出常为英制，拒绝
  只会把换算推入无记录的手工步骤）。
- 按 `o`/`g` 分组逐组出 AABB 邻建（无组面归 `ungrouped`
  并具名）；负索引、v/vt/vn 面格式支持；退化面/多边形面/
  vt·vn/线点语句逐项计数具名；`usemtl` 材质名只报告不按
  名称相似映射材质槽；扁平组（平面非体块）跳过具名不垫
  假体积；无面拒绝（点云不是体块）。
- OBJ 只导邻建不导红线：网格投影成红线是猜测，红线走
  GeoJSON 或场地边界工具。

## 明确未支持（具名 capability gap，不半解析）

glTF / IFC / SketchUp 原生格式：`format` 传这些值得到具名
拒绝与替代路径（SketchUp/Rhino 导 OBJ、GIS 导 GeoJSON）。

## 借鉴批判评估

- OSM/GeoJSON `building:levels` + 显式高度标注：采纳，但
  levels 只在调用方声明层高时换算。
- GIS 局部切平面投影（场地尺度）：采纳并写明范围上限。
- 按量级猜单位：拒绝。按材质名相似映射槽位：拒绝，
  映射是显式决定留待导出/映射增量。

## 边界

投影非测绘 CRS；邻建仍是 AABB（WP-3 口径）；未进 UE 真机
（UE 侧文件选择/拖放导入 UI 未做）；导出一半未做。
