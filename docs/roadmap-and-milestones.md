# Parti 工程路线图与里程碑控制（M1 → M4）

本文档用于**控制 Parti 项目的长期演进方向与边界**。任何新功能合入前，必须对照本文档确认所属里程碑、验收标准与“禁止事项（Anti-Patterns）”。

---

## 里程碑总览

| 阶段 | 核心定位 | 当前状态 | 核心交付物 |
| :--- | :--- | :--- | :--- |
| **M1** | **架构底座 + 单体与建筑群全链路打通** | 🟡 **Python 侧已落地，UE 真机验收部分通过（2026-12-26 构建/加载通过；2026-12-27 二次复验 Nanite 烘焙成功、CompiledGeometry 维持冻结走 Hybrid，拔插件重开截图待补），M1 未完成** | 5 层正交架构、6 种体块原型、13 套全球风格 DNA、三通道混合编译器 v2、2D SVG 平面图、本机 HTTP 后端、UE 5.8 双模块插件源码（含 Box UV、风格材质、窗框/百叶/阳台/斗拱构件、地形采样、预览壳 Nanite 烘焙、BYOK LLM 设置面板）；证据等级逐项见下表，未验收项不算完成 |
| **M2** | **UE 视口原生协同交互与精细室内深化** | 🟡 **下一阶段** | `UPartiEdMode` 视口画用地多边形与推拉体块、点击房间/立面打 `@语义标签` 与局部锁定、真实楼梯间楼板开洞与扶手、自定义房间任务书编辑器、官方 2–3 套高精度示例 `UPartiTectonicKitDataAsset` |
| **M3** | **多模态 AI 建筑师与视觉评审闭环** | ⚪ **规划中** | 真实 BYOK LLM 复杂任务书与多轮修改评测基准（30+ 跨风格案例）、UE `SceneCapture2D` + Lumen 四机位自动截图 + Set-of-Mark 视觉第二意见评审、用户确认门与对比时间轴 |
| **M4** | **开放生态、城市级建筑群与外部 BIM/DCC 互通** | ⚪ **规划中** | Fab/Megascans 一键映射模板、社区 `TectonicKit` 规范、SketchUp / Rhino / IFC 双向语义往返、大规模街区 PCG 植被/街道家具协同层 |

---

## 各阶段硬性验收标准（Exit Criteria）

### M1 声称与证据对齐（2026-12-25 增量 44 建表，2026-12-26 verdict 回填）

证据等级：**已验证**＝仓内自动化测试覆盖或真机证据入仓；**源码存在**＝代码在仓内但无真机运行证据；
**部分**＝只覆盖声称的一部分；**缺口**＝声称的能力尚不存在。UE 侧四项已按
[UE 真机验收清单](ue-acceptance-checklist.md) 于 2026-12-26 由 Navi 真机验收，
verdict 原文见 `acceptance-evidence/2026-12-26/verdict.md`（验收基线提交
`57bc3db`，UE `5.8.4-58902052+++UE5+Release-5.8`；此后 `066127c`/`e522421`
两笔未再真机复验）。结论：构建通过、插件加载通过、Nanite 烘焙与卸载
**未执行（待 GUI 实操）**、CompiledGeometry 消费**未通过：缺口**。
M1 因此仍未完成，任何文档不得把 M1 写成「已完成」。verdict 记录的本机
Python 基线 640/641（1 项失败为 Windows CRLF 检出致金标准 sha256 不符）；
Linux 侧 e522421 全量 644 测试通过（增量 55 同步时复跑）。

| M1 声称 | 等级 | 证据 / 边界 |
|---|---|---|
| 5 层正交架构（L0 大脑→L4 编译） | 已验证（Python 侧） | `parti/architect_agent.py`、`masterplan.py`、`typology.py`、`style.py`、`hybrid_compiler.py` 均有随行测试；UE 侧只消费 L4 输出，未真机验证 |
| 6 种体块原型 | 已验证 | `parti/typology.py` `TYPOLOGIES` 六项，`tests/test_typology_honesty.py`、`test_hybrid_v2.py` 覆盖；原型数量由 `tests/test_roadmap_evidence.py` 钉住 |
| 13 套全球风格 DNA（12 套有风格传统 + plain） | 已验证（参数与编译） | `parti/style.py` `PRESETS` 与 `presets/*.json` 各 13 套，schema/preset 漂移有测试守卫；视觉完成度未经真机渲染验收，不声称 ArchViz 级观感 |
| 三通道混合编译器 v2 | 已验证（Python 发射）/ 部分（UE 消费） | Python 侧 `HybridCompiledScene v2` 有测试；UE 侧插件构建/加载已真机通过（verdict 第 1、2 项），但 Hybrid 场景生成的视口渲染效果未在 verdict 中单列，不声称已验 |
| 2D SVG 平面图 | 已验证 | `parti/plan_svg.py`，越界楼层/坏比例报错、图签报降级（增量 40，`tests/test_server_honesty.py`） |
| 本机 HTTP 后端 | 已验证 | `parti/server.py` 严格绑定 127.0.0.1:18765，边界诚实化有测试（增量 40/41）；UE 面板已真机打开（verdict 第 2 项），面板到后端的真实请求往返未在 verdict 中单列 |
| UE 5.8 双模块插件可编译 | 已验证（真机，基线 57bc3db） | 构建日志已入仓 `acceptance-evidence/2026-12-26/01-build.log`：`RunUAT BuildPlugin` 退出码 0、0 Warning，生成 Win64 `PartiCore`（377KB）与 `PartiEditor`（636KB）DLL；插件加载与 Studio 面板打开有截图与输出日志（verdict 第 2 项）。此后两笔提交未再真机复验 |
| Box UV、风格材质、窗框/百叶/阳台/斗拱 | 源码存在 | Python 侧构件发射有测试（`test_hybrid_v2.py`）；UE 侧材质槽绑定与渲染效果待真机，不声称已达展示级 |
| 地形采样 | 源码存在 | `PartiTerrainSampler.cpp` 在仓；真实 `ALandscape` 采样回传待真机（M2 标准 1 亦依赖此项） |
| Nanite 一键烘焙、卸载后完好 | 部分（未执行） | 烘焙范围已于 `57bc3db` 扩大：ISM 柱网/构件纳入原生烘焙、材质槽保留，灯光仍不进烘焙（verdict 第 3 项注）；但 GUI 实操（生成→烘焙→Nanite 开关核对→移走插件重开）未执行，待补 `03-nanite-bake.png`、`03-uninstall-reopen.png`，在此之前不声称烘焙/卸载已验证 |
| BYOK LLM 设置面板 | 已验证（边界 + 真机编译） | 面板、掩码输入与密钥转发已移入 PartiEditor（`FPartiLlmSettingsClient`，增量 53），`PartiCore` 源码零 `ApiKey`/`api_key` 引用，由 `tests/test_byok_boundary.py` 扫描钉住；2026-12-26 真机构建通过（含 PartiEditor DLL）且 verdict 记录 `test_byok_boundary` 4/4，Exit Criteria 第 5 项关闭。真实 provider 调用未在 verdict 范围内 |
| CompiledGeometry UE 消费 | 缺口（真机确认） | 金标准四例在 `examples/compiled/`，UE 侧尚无导入入口，2026-12-26 verdict 第 4 项记「未通过：缺口」且未用 Hybrid 替代。注：`docs/master-blueprint.md` 已把 `compiled.py` 一层冻结为历史参考、禁止新投入，与本项「补入口复验」存在张力，是否补入口待 Navi 定夺，不默认开工 |

### M1 验收标准（Exit Criteria，2026-12-25 补齐，此前缺失）
1. **Python 侧**：全量测试通过，6 原型 / 8 风格 / 三通道 / SVG / HTTP 后端声称与上表等级一致，降级逐项出声。
2. **UE 构建与加载**：✅ 2026-12-26 通过（verdict 第 1、2 项，证据入仓，UE 版本原文已记录）。
3. **烘焙与卸载**：⏳ 未执行（verdict 第 3 项待 GUI 实操）；范围已扩至 ISM 纳入、灯光不进，通过后按实际范围记，M1 在此之前记「部分完成」。
4. **CompiledGeometry**：❌ 缺口确认（verdict 第 4 项）；M1 不因此项假装全链路打通。补入口与总纲冻结政策的张力待 Navi 定夺。
5. **密钥边界**：✅ 关闭（增量 53 移出 `PartiCore` + 2026-12-26 真机编译通过）。

### 2026-12-27 真机深度验收与跨端收口冲刺回执（UE 5.8.4）

针对 `d087d1b`（增量 86）按 14 项真机清单完成审查与集中收口修复后，UE `5.8.4-58902052` 真机实测达成以下闭环（详见 `docs/next-sprint-handoff-2026-12-27.md`）：
- **三目标全绿构建**：`UnrealEditor`、`UnrealGame (Development)`、`UnrealGame (Shipping)` 全部 `ExitCode=0` 零警告（修复 `PartiTerrainSampler.cpp` Runtime 越界调用 `GetActorLabel()` → `GetActorNameOrLabel()` 并加入 CI 静态守卫）。
- **三维几何与渲染根治**：修复 UE 5.8 左手系 `FDynamicMesh3` 三角形绕序 `(V0, V2, V1)`、逐面独立顶点消除非流形丢三角破面、建筑级逐面硬法线、Channel B 批量扫掠切向轴 `MakeFromXZ` + `MaterialSlot` 写入 + 斜接 `EnableMitering(1.5)`、材质槽 2 半透明玻璃 `M_SimpleTranslucent`、+2cm 防地坪闪烁、4 层斗拱与阶梯吻兽造型。
- **跨端能力与交互闭环**：UE 面板（中英文实时切换）已打通 `FormRecipe`（3 预设 + 9 种屋顶）、WP-1 六栋街区细分总图（`layout="subdivision"`，Shell-Only 提速 **45.6×**：`3,347 ms → 73.3 ms`）、WP-10 四机位防遮挡跳转（过滤 `SM_SkySphere`/地板）、3D 视口锚点放置、15 步本地场景撤销历史栈、`HttpNoProxy` 本地回环代理直连、以及 LLM 原生 Anthropic `/v1/messages` + `POST /v1/settings/llm/test` 真实连通性诊断。
- **架构瘦身**：`parti/hybrid_compiler.py`（3,407 行）已拆分为 `parti/compiler/` 7 模块子包，全仓 75 个 Python 模块零循环依赖（`IMPORT_CYCLES=[]`），904+ 项测试全绿。
- **待补单一尾项**：Nanite 烘焙本身已真机跑通（生成 `/Game/PartiGenerated/SM_Parti_20261227_132101` + 原生 ISM），仅余“移出 `Plugins\Parti` 重开工程”的独立渲染截图留证；旧版 `CompiledGeometry v0` 维持冻结，全仓唯一几何交付通道为 `HybridCompiledScene v2`。

### M2 验收标准（视口交互与室内深化）
1. **视口直接编辑**：用户可在 UE 5.8 视口中直接绘制任意凸/凹多边形用地，Parti 实时将多边形传给 Python 端完成退界与原型求解（不再局限于矩形用地）。
2. **房间级锁定**：用户在视口选中单个房间并点击 `Lock Room`，后续自然语言修改或切换变体时，该房间的位置与面积 100% 不被覆盖，若冲突则明确报错。
3. **室内建筑精度**：两层以上建筑的楼梯间在上一层楼板有精确开洞与安全栏杆，无穿模；所有房间均可通过真实门洞连续步行到达。
4. **资产包演示**：至少提供 2 套高视觉完成度的 `UPartiTectonicKitDataAsset` 演示（如“新中式合院”与“地中海拱券别墅”），在 Lumen 室内外渲染下达到 ArchViz 展示级观感。

### M3 验收标准（多模态 AI 建筑师闭环）
1. **基准评测**：使用真实 LLM（OpenAI / Gemini / Anthropic 任意供应商）跑通 30 个涵盖中/欧/日/现代/建筑群的评测 prompt，合法 IR 生成率 ≥ 95%，所有无法满足的意图 100% 写入 `capability_gaps`。
2. **视觉评审闭环**：UE 自动布设 4 个防遮挡机位拍摄 Lumen 截图 → 发送多模态模型 → 返回分项建筑评审（采光/比例/风格一致性/体块关系，**严禁合并单一总分**）→ 用户勾选确认后再执行修改。
3. **成本与安全**：每次调用在回执中精确记录 token 用量；API Key 永远不写入项目 `Content/`、`.uproject` 或打包后的 Runtime 游戏包。

### M4 验收标准（生态与规模化）
1. **建筑群尺度**：在 200m × 200m 起伏山地或街区上生成 12–20 栋风格协调的建筑群，烘焙为 Nanite + ISM 后在 UE5 中保持 60 FPS 流畅漫游。
2. **外部互通**：支持导出带房间语义与材质槽的标准 OBJ/glTF/IFC 及 2D SVG 平面图，支持从外部导入场地红线与周边体块作为日照/退距上下文。

---

## 长期禁止事项（Anti-Patterns — 严禁踩坑）

1. **严禁双端写两套建筑规则**：UE C++ 永远不推导窗墙比、排窗逻辑、屋顶举折或房间布局。
2. **严禁引入不可控的“AI 抽卡死循环”**：不允许写 `while vision_score < 8.5: regenerate()` 这类黑盒自动循环；视觉评审永远是**只读第二意见 + 人工确认门**。
3. **严禁合并单一美学总分**：绝不用 `overall_score: 8.7` 掩盖“客厅没采光”或“卫生间进不去”等硬伤，所有指标必须分列展示。
4. **严禁把 API Key 放进 `PartiCore`（Runtime）**：密钥管理、LLM 设置界面与 HTTP 密钥转发边界严格限制在 `PartiEditor` 与本机 `127.0.0.1` 后端。
5. **严禁生成“卸载插件就坏掉”的私有场景**：预览期可依赖 `APartiBuildingActor`，但交付路径必须始终保证一键烘焙为纯 UE 原生 `StaticMesh + ISM + MaterialInstance`。
