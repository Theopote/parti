# TectonicKit 材质契约 v0（WP-9，增量 78）

`parti/tectonic_kit.py` 把 StyleDNA 已声明的语义材质
（`MaterialPalette` wall/roof/floor/accent）绑定到编译材质槽
（`compile.MATERIAL_SLOTS`：0 slab、1 primary_wall、2 glass、
3 roof_surface、4 trim），并为每槽给出 UE 母材质实例要消费的
PBR 起始参数：sRGB 基础色、粗糙度、金属度、世界对齐
triplanar 平铺尺寸（米）、法线强度、做旧易感度
（与 `weathering.py` 顶点色契约对接）；玻璃槽显式绑定透明
材质（IOR 1.52），调色板里没有玻璃这一事实不被掩盖。

规则：

- 13 套预设的全部 43 个语义材质名都在注册表内，无一静默
  回退；未知语义名以 `capability_gap` 具名降级 + 中性回退
  参数绑定，不静默替换。
- StyleDNA `material_roughness` 覆盖注册表粗糙度，绑定
  `source` 明示 `style_roughness_override`。
- 参数越界（粗糙度/金属度不在 [0,1]、平铺尺寸 ≤0、颜色非
  #RRGGBB、不透明材质声称折射、透明材质无 IOR）逐名拒绝，
  不钳制。
- 调色板墙本身是玻璃（high_tech `glass_curtain`）时墙槽
  保持透明并具名，不悄悄改不透明。
- 未知 style_id 报错，不静默回退 plain。

纲领 WP-9 的三套示范 kit 已可由 `demo_kits()` 导出为 JSON
（新中式 `neo_chinese`、地中海 `mediterranean_villa`、现代
极简即 `plain` 基准，具名如此、无独立传统）。

## 诚实边界

- 参数是按材质类别选的**起始值**，不是实测 albedo/粗糙度，
  更不是渲染结果；UE `Content/` 材质资产尚不存在、
  `Parti.uplugin` 的 `CanContainContent` 仍为 false，未在
  Lumen 下看过。WP-9 验收（UE 5.8 零调参即有真实砖石/木材/
  混凝土质感 + 透明反光玻璃）仍待真机轮次。
- `external_asset_hint` 只有 Megascans/Fab 检索关键词；
  `external_asset_path` 在 v0 恒为 `None`——编造用户资产库里
  不存在的路径是假成功。一键映射教程待真机资产包轮次。
- 借鉴：世界对齐 triplanar（生成几何无逐栋 UV 作者步骤的
  标准 ArchViz 做法，采纳为映射契约；`uv.py` 参考派生保留
  给导出路径）、母材质实例参数模式（沿 `weathering.py`）。
  拒绝：盲写二进制 `.uasset` 冒充验收、把手调色表说成实测。
