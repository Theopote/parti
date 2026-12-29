# WP-12 导出一半 v0：语义分组 OBJ + MTL（增量 82）

`parti/scene_export.py` 把三通道 `HybridCompiledScene`（form /
masterplan 场景，非冻结的 compiled 层）写成 Rhino / SketchUp /
Blender 可打开的 Wavefront OBJ + 配套 MTL；`POST /v1/export/obj`
与 `/v1/form/compile` 共用 preset/recipe/style_id 选择、走同一
编译路径。

## 分组与材质

- 一个 `g` =（building, shell face kind, style, material slot），
  组名 `building__kind__style__slot_name`；`usemtl style__slot_name`，
  不同风格的同槽材质不重名合并。名字经 OBJ 安全化，冲突加后缀
  并具名降级，不静默合并。
- MTL 由 WP-9 tectonic kit 生成：`Kd` 语义基色、`Pr`/`Pm` PBR
  扩展粗糙度/金属度、玻璃 `Ni`。参数是 kit 的起始值、非实测，
  MTL 内明说。玻璃透明度 kit 未给，不发明 `d`/`Tr`，具名降级。
- 未知 style：`usemtl` 保留、MTL 无参数并具名，不发明颜色。
- shell 面扇形三角化 + 平面法线 + 逐面溯源注释（kind +
  semantic_id）。坐标转换在文件头明说：`obj = (x, z, -y) / 100`
  （UE cm 东/南/上 → 米 东/上/北，真旋转保绕序）。

## 不冒充几何的部分（具名降级）

- **sweep**（檐口/腰线/屋脊等）只导出 `l` 路径线：profile 朝向
  约定属于 UE `AppendSweepPolygon` 消费端、Python 侧未定义，
  在此挤出等于发明朝向。按 kind 具名。
- **kit instance**（窗/门/柱/百叶/饰件/灯）是带目标包围盒的
  放置、不是网格；导出包围盒会渲染成实心块冒充窗，改为按
  role 计数具名。
- 退化/畸形面逐名跳过；未知材质槽、顶点索引越界、非有限
  坐标、frame 不符、空场景——整单拒绝（`ValueError`），不产出
  看似完整的半成品。场景自身的编译降级计数进文件头并随回执
  带回，不在文件边界丢弃。

## 借鉴与拒绝

采纳 OBJ `g`/`usemtl` 分组与 MTL PBR 扩展（Blender 写法），
因目标工具都读；glTF 推迟（二进制缓冲+节点图值得独立契约，
且队列下一步是 SVG 图纸包）；IFC v0 拒绝——无实体语义的 IFC
只是穿 BIM 外衣的网格。

## 边界

无 UV（shell 面尚无 UV 契约）、无切线、sweep 未挤出、instance
无几何、UE 导出 UI 未做。

## 增量 164：导出具名声明的外部资产（2026-12-29）

此前导出按 style id 重建 tectonic kit，场景载荷里声明的
WP-9 `external_asset_path` 在文件边界静默消失，MTL 只剩 kit
起始参数；`/v1/export/obj` 还直接拒绝映射字段。现导出读场景
`tectonic_kits` 逐槽路径：材料记录带 `external_asset_path`、
MTL 注释具名声明路径并明说参数为 kit 起始值、逐材料一条
`capability_gap` 说明 UE 资产本身不随 OBJ 导出；端点接受
`external_asset_mapping` 并透传编译，畸形具名拒绝，缺席时
导出不变。边界：声明未验证（资产存在/授权/Lumen 待真机），
MTL 参数不是外部资产的参数。SVG 图纸包已于增量 83 落地
（`docs/drawing-pack.md`）。导出
文件可被 WP-12 导入器以声明 unit/frame 读回（测试钉住）。
