# WP-10 四机位布机契约 v0（增量 79，2026-12-26）

`parti/camera_plan.py` 为形体/总图阶段（SD/DD）规划纲领的四机位，
补 `review.plan_cameras` 只能从已求解平面骨架布机的缺口——造型
评审发生在平面深化之前，那时没有骨架可依。

## 四机位

| 机位 | 位置 | 焦距 | 评审什么 |
|---|---|---|---|
| `south_eye` 南向人视 | 南侧眼高 1.65m、15° 偏移两点透视 | 35mm | 入口存在感、南立面 |
| `courtyard_up` 庭院仰视 | 庭院虚空内南缘眼高、看向 0.8H | 24mm | 围合感、天空开口 |
| `northwest_aerial` 西北鸟瞰 | 西北对角、32.5° 俯角 | 50mm | 体块、天际线、屋顶 |
| `street` 沿街视角 | 声明街道边沿街眼高、看向入口/中心 | 35mm | 临街界面韵律 |

无庭院声明时 `courtyard_up` 回退南向前场低角度，并以
`capability_gap` 降级 + 机位 adjustment 双重具名，不冒充庭院证据。

## 防遮挡（具名，不静默）

- 遮挡判定是射线段 vs AABB：邻建盒（WP-3 扫描）+ 地面机位的
  自身体块；看向点所在体块是主体不算遮挡，前排翼楼仍算。
- 被挡时按 ±15/30/45° 确定性绕看向点旋转试位，首个通畅位采用，
  移动写入机位 `adjustments` 并点名原遮挡者——机位被挪而评审者
  不知，等于证据被静默更换。
- 全部试位仍被挡：保留标准位，`occluded_by` 点名 +
  `camera_occluded` 降级，不宣称通畅。
- `neighbors` 缺席 = 未扫描（只查自身体块并具名不宣称邻建通畅），
  显式 `[]` = 已扫无邻建，沿用 WP-3 口径不混同。

## 截图清单与提案证据

- `validate_capture_manifest(plan, captures)`：缺机位、重复、
  未知机位、空 `image_ref`、非正尺寸逐项具名；三张图不能冒充
  四机位评审。
- `check_proposal_evidence(captures, proposals)`：每条评审提案必须
  引用本轮已拍机位；引用未拍机位的提案具名，不进确认门。
  确认门本身仍是 `critique_pipeline` 的 `/v1/critique/apply`
  （`confirmed=true`），本模块不执行任何提案、不合并总分。

## 接口

`POST /v1/cameras/plan`：`volumes`（必填）+ 可选 `neighbors` /
`street_edge` / `courtyard` / `entrance_xy`，未知字段拒绝。

## 诚实边界

- AABB 射线判定不是渲染：植被、玻璃、地形遮挡未建模。
- UE `PartiViewportCapturer` 四机位实拍、Base64 传图、真实 BYOK
  视觉模型调用、UE 面板勾选卡均未做，待真机/密钥轮次。
- 借鉴：建筑摄影标准机位组 + 既有 Set-of-Mark/确认门纪律（采纳）；
  合并美学总分、自动迭代、包围盒判定冒充实拍通畅（拒绝）。
