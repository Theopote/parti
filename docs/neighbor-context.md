# WP-3 邻建感知 v0（增量 59）

UE 关卡里用地旁已有的建筑体块，先被 Parti 看见、量出方位与高度，
再谈退距与采光——不假装做过日照模拟。

## 链路

1. UE `FPartiTerrainSampler::ScanNeighborBuildingsJson`（与地形采样
   同一 opt-in `bSampleWorldTerrain`）：扫描用地周边 30m 内
   `StaticMeshActor` 的轴对齐包围盒，转成 plot 坐标
   （+x 东、+y 北、原点用地西南角、米）JSON 数组随
   `POST /v1/masterplan` 的 `neighbors` 字段发送。
   扫到为空发 `[]`（已扫、无邻建）；扫描跑不了则整字段省略
   （未扫、不声称），两者不混同。
2. Python `parti.site.assess_neighbor_context`：逐栋算真方位/
   罗盘方位、与用地的矩形间距、高度、几何遮挡角
   `atan(顶高/间距)`，回执进响应 `neighbor_context`，提示同时
   并入顶层 `degradations`（scene 本体不变）。

## 提示口径（启发式，非法规、非模拟）

- **采光**：真方位在南向扇区（112.5°–247.5°，含 `north_offset_deg`
  修正）且遮挡角 ≥ 35°（可调 `daylight_angle_warn_deg`）→
  `neighbor_daylight_obstruction_risk`，文案明示几何提示、
  非日照模拟。北向高邻建不触发。
- **退距**：只有调用方给出 `neighbor_min_gap_m` 才查，
  Parti 无退距法规数据、不发明默认值 → `neighbor_gap_below_minimum`。
- **重叠**：包围盒压进用地 → `neighbor_overlaps_plot`，
  该栋其余提示扣下，先分清是场内道具还是真侵占。
- **超半径**：间距 > `neighbor_radius_m`（默认 30）的逐名列入
  `excluded_beyond_radius`，不静默丢弃。

## 借鉴与拒绝

- 采纳：城市设计场地分析的 context mass + 遮挡角几何（只作几何）。
- 拒绝：把遮挡角包装成日照时数/采光达标结论（无日期、时刻、
  纬度与阴影投射）；拒绝默认退距比值冒充法规。

## 诚实边界

- 包围盒是 AABB：旋转建筑报的是包围盒而非立面，间距/高度是界。
- UE 扫描只认 `StaticMeshActor`，Landscape 天然排除；场内道具
  除生成 Actor 本人外不过滤，重叠靠 Python 具名。
- C++ 未在本环境编译验证（无 UE 工具链），契约由
  `tests/test_neighbor_context.py` 的源码形状测试钉住；
  真机验收：在关卡用地南侧放一栋高体块，生成后回执应出现
  该栋方位/高度与采光提示。
- 邻建目前只出回执、不改变总图布局（不自动退让/转向）；
  让 AI 建筑师读回执做设计决策是后续增量。
