# UE5 Geometry Script 建构编译器 — 评估（第四份构思）

2026-12-24，Navi 转发第四份：UE5 C++ Geometry Script 建构编译器
实现拆解。本机无法编译 UE，本文只做评估与契约落地：**不写假装
编译过的 C++**；API 名称未经装机核实的，一律标注「需装机核实」，
不采信为已验证事实。性能声称（<1ms 重建、毫秒级、压缩 40% 等）
**未实测，不采信**，spike 时实测再说。

## 两铁律：采纳

1. **2D 多边形裁剪不用 3D 布尔**——采纳，且是本轮最重要的一条。
   墙面开窗是带洞多边形拉伸问题，3D 布尔在 UE 里慢且失败模式
   不可控；2D 契约可在 Python 侧先验证（已做，见下）。这也修正
   了 ue-plugin-plan 原 S1「Geometry Script 布尔洞口」路线：
   S1 改为带洞多边形拉伸验证，布尔只作对照组测失败率。
2. **后台线程建网格、仅最后回 GameThread 提交**——采纳为线程
   模型纪律，spike 验证 UE::Tasks + DynamicMesh 跨线程所有权
   规则（哪些对象可跨线程构造、提交 API 是否主线程限定，
   需装机核实）。

## 管线五步判定

| 步 | 判定 | 说明 |
|---|---|---|
| 反序列化坐标换算（米右手→cm 左手 Y 取反） | 采纳 | 转换只在一处：geometry.to_ue_cm 已钉契约+测试。UE 端镜像实现，禁止散落换算 |
| 脏标记哈希 diff | 采纳 | skeleton 段哈希 + diff_skeletons 已落地；UE 端按脏段重编译 |
| 异步构建线程池 | 采纳（spike 验证） | UE::Tasks 名称/语义需装机核实 |
| ISM/HISM 分流重复细部 | 改造采纳 | 重复细部（百叶、栏杆、窗框）ISM 实例化方向对；但既有调研称 HISM 与 Lumen 有缺口（5.8），默认 ISM，HISM 待 S3 实测对照，不预设 |
| 主线程提交+异步碰撞 | 采纳（spike 验证） | 「零拷贝提交」是声称不是事实，spike 测提交耗时与碰撞异步更新的可见延迟 |

组件粒度（每层楼板/每段外墙/屋顶）采纳：与 skeleton 段一一对应，
脏段重编译的粒度即组件粒度。

## 四大模块判定

1. **楼板中庭带洞拉伸**：算法采纳（外环+内洞三角化拉伸），
   中庭本身暂缓（骨架层已出声）。FGeneralPolygon2d /
   ConstrainedDelaunay / FPlanarPolygonMeshGenerator / FExtrudeMesh
   等 API 名**需装机核实**（GeometryCore/GeometryScript 的真实
   类名与模块归属以 UE 5.8 头文件为准，不凭构思文档写代码）。
2. **外墙开窗三层拉伸**（外叶 reveal/窗框+玻璃 MaterialID/百叶
   ISM）：采纳为后端结构。墙面 2D 排布（wwr+rhythm+避锚点柱位）
   已在 Python 验证为契约（geometry.layout_wall_windows）；
   拱窗弧采样已验证。reveal/百叶几何等 Style DNA 对应字段的
   后端排期。
3. **檐口扫掠 + Miter 补偿**：采纳。AppendSweepPolygon 名称需
   装机核实；miter 因子 1/sin(θ/2) 已在 Python 验证。
4. **屋顶 Straight Skeleton + 举折变形**：方向采纳，排期靠后。
   直骨架求脊线是真算法投入，M1 先用现有平面屋顶几何
   （massing 平/双坡/四坡）；举折公式 ΔZ=-k·H·4t(1-t) 已验证，
   细分变形等屋顶网格后端。女儿墙平屋顶先行。

## 材质/UV/做旧

- MaterialID/PolyGroups 分材质、世界尺度 Planar UV（100cm=1UV）：
  采纳为后端契约，spike 验证。
- 顶点色 R 雨渍/G 青苔/B 磨损驱动 Substrate：**接口预留**
  （geometry.weathering_vertex_color 契约已验证），与 weathering
  暂缓判定一致——ArchViz 默认新建筑，做旧可关、默认克制。
  Substrate 成本与 Lumen 交互需装机核实。

## 编辑态/定稿/推演期

DynamicMesh 编辑态 → Bake Nanite StaticMesh 定稿：采纳（既有
路线）。推演期关复杂碰撞异步更新：采纳，spike 测可见影响。
生成物必须落原生 Actor/Component、卸载插件不破关卡（既有纪律
不变）。

## Python 侧已验证的几何契约（parti/geometry.py）

- to_ue_cm 坐标换算；polygon_with_holes_area / validate_holes
  （洞逃逸/重叠检出）；
- layout_wall_windows：节奏排窗、piers、keep-out 避让（锚点/柱位）、
  WWR 达成报告、放不下出声；
- WallWindow.hole_polygon + arch_points 拱窗采样；
- miter_factor；roof_curve_deflection 举折公式；
- weathering_vertex_color 通道契约。

C++ 后端是这些契约的实现，不是第二套设计；契约变更先改 Python
+ 测试，再改 C++。

## Spike 清单更新（合并进 ue-plugin-plan.md）

S1 改带洞拉伸、新增 S1b 线程模型、S2 加 MaterialID/Planar UV/
顶点色、S3 加 ISM/HISM 对照。详见 ue-plugin-plan.md。
