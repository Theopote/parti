# Parti v2 总体架构设计文档

> **Parti** 源自建筑学术语，意为“建筑在形式之前的空间组织母题（Organizing Idea）”。
> Parti 的核心目标不是做“参数排列组合 PCG”，而是在 **Unreal Engine 5** 中打造一款**像建筑师一样思考、规划、建构并交付可走入建筑与建筑群的 AI 建筑设计插件**。

---

## 1. 核心设计原则（不可妥协的铁律）

1. **单一事实源与单向薄编译器（No Dual-Engine Drift）**
   * 所有建筑逻辑、空间求解、风格语法、几何分解均由 **Python 核心层** 确定性完成，输出机器可读的 `HybridCompiledScene v2` JSON 文档。
   * **UE C++ (`PartiCore`) 永远只是薄执行器**（只做网格拼装、轮廓扫掠、ISM 实例化、材质与碰撞绑定），绝不在 C++ 里复刻第二套建筑规划或排窗规则。
2. **降级必须出声（No Silent Degradation）**
   * 面积不足、邻接未满足、采光不足、坡地落差过大、退距不足、风格特征未支持——任何一项短板都必须作为具名 `Degradation` 写入回执，绝不静默丢弃、静默缩放或强行“凑合通过”。
3. **非破坏性协同设计（Element Locking）**
   * 建筑师手动锁定的元素（`typology`、`style_id`、房间、立面锚点）在后续 AI 迭代中**必须被保留**；若新指令与锁定项冲突，系统保留锁定并输出具名 `lock_notices`，永不悄悄覆盖用户意图。当前实现边界（增量 35 核实）：规则规划器只真正兑现 `typology`/`style_id` 两种锁定；房间/立面锚点等其余锁定尚不能兑现，会在 `lock_notices` 中逐项点名为 capability gap，不假装已保留。brief 未述明而由规划器默认/钳制/替换的值（风格、原型、程序、场地尺寸、层数、未知偏好）逐项写入 `decision.assumptions`；显式传入的非正场地尺寸/层数直接报错（HTTP 422），不静默换默认场地。
4. **原生资产交付（Zero Plugin Lock-in）**
   * 预览期使用 `UDynamicMeshComponent` + `UInstancedStaticMeshComponent` 实现毫秒级实时推演与风格切换；交付期支持一键烘焙为 UE 原生 **Nanite `UStaticMesh` + 原生 Actor**，卸载插件后关卡依然完全正常。
5. **零外部核心依赖 + 严格本地安全边界**
   * Python 核心与本机 HTTP 后端完全基于标准库（零第三方依赖），默认严格绑定 `127.0.0.1`；BYOK 供应商密钥按目标端点严格隔离，永远不打包进 UE Runtime 模块。

---

## 2. 五层正交架构总览

```mermaid
flowchart TD
    L0["L0: AI 建筑师大脑 (parti/architect_agent.py + providers.py)<br/>自然语言任务书解析 · Parti 决策 · 元素锁定 · 版本快照与回滚 · 多模态评审"]
    L1["L1: 总图与建筑群 IR (parti/masterplan.py + site.py)<br/>2.5D 地形高程与自动台基 · 轴线与公共负空间 · 建筑群落位 · 退距/容积率核对"]
    L2["L2: 体块原型与多翼楼求解层 (parti/typology.py + solver.py + structure.py)<br/>6 大原型(bar/l_wing/u_courtyard/o_courtyard/podium_tower/stepped_terrace)<br/>带洞 2D 占地多边形 · 公私分区求解 · 结构模数对齐 · 多方案比选"]
    L3["L3: 全球建构风格语法层 (parti/style.py + skeleton.py + geometry.py)<br/>6 维 Style DNA · 13 套全球风格预设 · 举折曲率/拱券/檐口轮廓/柱网/百叶/装饰锚点"]
    L4["L4: 三通道混合几何编译层 (parti/hybrid_compiler.py)<br/>通道A: Shells 连续壳体 | 通道B: Sweeps 参数化扫掠 | 通道C: Instances 建构构件实例"]
    SRV["本地 HTTP/JSON 通信层 (parti/server.py, 127.0.0.1:18765)"]
    UE["UE 5.8 插件 (ue-plugin/Parti)<br/>PartiCore: 3通道薄编译器 + UPartiTectonicKitDataAsset<br/>PartiEditor: Parti Architect Studio Slate 面板 + Nanite 一键烘焙"]

    L0 --> L1 --> L2 --> L3 --> L4 --> SRV --> UE
    UE -. "用户 brief / 锁定 / 风格切换 / 事务撤销" .-> SRV
```

---

## 3. 坐标系、单位与绕序铁律

为了彻底杜绝跨端镜像翻转与法线朝内问题，全项目只允许**一处坐标换算点**（`parti/geometry.py:to_ue_cm`）：

* **Parti 内部语义层**：右手坐标系，单位 **米（m）**，`+X` 东、`+Y` 北、`+Z` 上，原点在场地西南角。
* **UE 输出文档（`HybridCompiledScene v2`）**：左手坐标系（`frame = "ue_cm:x_east,y_south,z_up"`），单位 **厘米（cm）**，换算公式 `(x_m * 100, -y_m * 100, z_m * 100)`。
* **绕序修正**：由于 `Y` 轴翻转属于镜像反射，编译器在发射每个多边形面时反转顶点环顺序，确保 UE 侧法线始终朝外。UE 端消费时**不做任何二次单位换算**。

---

## 4. 三通道混合交付契约（`HybridCompiledScene v2`）

传统 PCG 插件把建筑拼成一堆平盒子，在 UE5 Lumen/Nanite 下像灰盒白模。Parti v2 将三维输出解耦为三个正交渲染通道：

| 通道 | 数据结构 | 表达内容 | UE5 渲染与交付策略 |
| :--- | :--- | :--- | :--- |
| **通道 A: `shells`** | `ShellMesh` (`vertices_cm`, `faces` + 5 材质槽) | 连续结构壳体：台基、带真实厚度与深窗洞的外墙、内隔墙、楼板、真实出檐与举折曲面坡屋顶、平屋顶女儿墙、庭院与广场铺装 | `FDynamicMesh3` 直接组装 + 世界尺度 1m Box UV 投影 → 一键烘焙为 **Nanite `UStaticMesh`** |
| **通道 B: `sweeps`** | `ProfileSweep` (`path_cm`, `profile_2d_cm`, `closed_path`) | 建筑细部线脚：檐口线脚（Cornice）、台基压顶、三段式腰线、拱券窗套、屋脊 | `UGeometryScriptLibrary_MeshPrimitiveFunctions::AppendSweepPolygon` 直接扫掠生成丝滑光影阴影线 |
| **通道 C: `instances`** | `KitInstance` (`kit_tag`, `semantic_role`, `location_cm`, `rotation_deg`, `target_bounds_cm`) | 语义建构构件：门窗组件、外露圆/方柱、遮阳百叶、斗拱/吻兽/柱头装饰锚点、洗墙灯锚点 | 按 `kit_tag` 分组生成 `UInstancedStaticMeshComponent`；通过 `UPartiTectonicKitDataAsset` 无缝替换 **Megascans / Fab / 工作室高精度资产** |

### 5 个标准材质槽（单一事实源 `parti/compile.py:MATERIAL_SLOTS`）
* `0`: `slab`（楼板 / 台基 / 庭院铺装）
* `1`: `primary_wall`（外墙 / 内隔墙 / 女儿墙）
* `2`: `glass`（门窗玻璃）
* `3`: `roof_surface`（坡屋顶瓦面 / 平屋顶面层）
* `4`: `trim`（檐口线脚 / 窗套 / 柱网 / 门扇 / 百叶 / 装饰构件）

---

## 5. 全球建筑风格的通用建构模型

Parti 拒绝在代码里写死 `if style == "chinese"`，而是将全世界建筑风格抽象为 **4 个正交层**：
1. **空间原型倾向**：如东亚偏 `u_courtyard` / `o_courtyard`，地中海偏错落院落与退台，现代公建偏 `podium_tower` / `bar`。
2. **建构体系（StyleDNA 维度 1–2）**：台基高度、外露柱网与柱截面形状、檐口深度、屋顶坡度与举折曲率（`roof_curve_concavity`）、女儿墙与悬挑策略。
3. **立面与开窗语法（StyleDNA 维度 3–4）**：分朝向窗墙比（`wwr_by_orientation`）、拱券矢高比（`arch_rise_ratio`）、窗洞退深（`wall_reveal_depth_m`）、遮阳百叶系统（`shading_type`）、2D 檐口轮廓线（`cornice_profile_2d`）与装饰锚点（`ornament_nodes`）。
4. **资产与材质绑定（UE DataAsset）**：用户在 UE 中将 `kit_tag` 与 5 个材质槽映射到真实 PBR 材质与 Nanite 构件资产。

目前已内置 **13 套跨地域验证预设**（12 套有风格传统 + `plain` 基准）：`neo_chinese`（新中式/唐风）、`kyoto_machiya`（京都町屋）、`mediterranean_villa`（地中海/托斯卡纳拱券别墅）、`classical`（欧式古典三段式）、`ando_concrete`（安藤清水混凝土）、`nordic_timber`（北欧山地木构）、`high_tech`（高科技外露结构）、`islamic_courtyard`（伊斯兰庭院，WP-8 增量69）、`gothic_stone`（哥特石构，WP-8 增量70）、`southeast_asian_tropical`（东南亚热带高脚屋，WP-8 增量71）、`art_deco_tower`（装饰艺术退台塔楼，WP-8 增量72）、`brutalist_monolith`（粗野主义巨构，WP-8 增量73）、`plain`（基准默认）。

---

## 6. 长期演进路线图（M1 → M4）

* **M1（Python 侧已落地，UE 构建/加载已于 2026-12-26 真机通过，烘焙未执行、CompiledGeometry 缺口）**：多原型单体 + 三通道混合编译 + 13 套全球风格预设 + 本机 HTTP 后端 + UE 5.8 双模块插件（含 Box UV、自然语言面板、ISM 纳入的 Nanite 烘焙源码）。逐项证据等级见 [roadmap](roadmap-and-milestones.md) 的 M1 对齐表，未全过不称已完成。
* **M2（建筑群与视口交互深化）**：
  * UE `EdMode` 视口直接绘制用地多边形、采样真实 UE `ALandscape` 地形高程回传 `TerrainGrid`。
  * 视口点击房间/立面打 `@语义标签` 并一键锁定（对接 `/v1/session/lock`）。
  * 室内精细构件（真实楼梯扶手、门扇开启、室内踢脚线与家具功能区锚点）。
* **M3（真实多模态 AI 建筑师闭环）**：
  * 接入 BYOK LLM（Gemini / Claude / OpenAI）做复杂任务书分解与多候选方案讲解。
  * 启用 UE `SceneCapture2D` + Lumen 截图回传多模态模型做只读第二意见视觉评审（`critique_views_ready`）。
* **M4（生态与外部工作流）**：
  * 官方/社区 `UPartiTectonicKitDataAsset` 资产包标准（中式古建包、欧式古典包、现代幕墙包）。
  * SketchUp / Rhino / IFC 双向体块与语义导入导出。
