# Parti 工程路线图与里程碑控制（M1 → M4）

本文档用于**控制 Parti 项目的长期演进方向与边界**。任何新功能合入前，必须对照本文档确认所属里程碑、验收标准与“禁止事项（Anti-Patterns）”。

---

## 里程碑总览

| 阶段 | 核心定位 | 当前状态 | 核心交付物 |
| :--- | :--- | :--- | :--- |
| **M1** | **架构底座 + 单体与建筑群全链路打通** | 🟡 **Python 侧已落地，UE 侧待真机验收（2026-12-26）** | 5 层正交架构、6 种体块原型、8 套全球风格 DNA、三通道混合编译器 v2、2D SVG 平面图、本机 HTTP 后端、UE 5.8 双模块插件源码（含 Box UV、风格材质、窗框/百叶/阳台/斗拱构件、地形采样、预览壳 Nanite 烘焙、BYOK LLM 设置面板）；证据等级逐项见下表，未验收项不算完成 |
| **M2** | **UE 视口原生协同交互与精细室内深化** | 🟡 **下一阶段** | `UPartiEdMode` 视口画用地多边形与推拉体块、点击房间/立面打 `@语义标签` 与局部锁定、真实楼梯间楼板开洞与扶手、自定义房间任务书编辑器、官方 2–3 套高精度示例 `UPartiTectonicKitDataAsset` |
| **M3** | **多模态 AI 建筑师与视觉评审闭环** | ⚪ **规划中** | 真实 BYOK LLM 复杂任务书与多轮修改评测基准（30+ 跨风格案例）、UE `SceneCapture2D` + Lumen 四机位自动截图 + Set-of-Mark 视觉第二意见评审、用户确认门与对比时间轴 |
| **M4** | **开放生态、城市级建筑群与外部 BIM/DCC 互通** | ⚪ **规划中** | Fab/Megascans 一键映射模板、社区 `TectonicKit` 规范、SketchUp / Rhino / IFC 双向语义往返、大规模街区 PCG 植被/街道家具协同层 |

---

## 各阶段硬性验收标准（Exit Criteria）

### M1 声称与证据对齐（2026-12-25 增量 44，真机验收前）

证据等级：**已验证**＝仓内自动化测试覆盖；**源码存在**＝代码在仓内但无真机运行证据；
**部分**＝只覆盖声称的一部分；**缺口**＝声称的能力尚不存在。UE 侧四项按
[UE 真机验收清单](ue-acceptance-checklist.md) 于 2026-12-26 由 Navi 真机验收，
结论回填本表后 M1 才能改判完成；在此之前任何文档不得把 M1 写成「已完成」。

| M1 声称 | 等级 | 证据 / 边界 |
|---|---|---|
| 5 层正交架构（L0 大脑→L4 编译） | 已验证（Python 侧） | `parti/architect_agent.py`、`masterplan.py`、`typology.py`、`style.py`、`hybrid_compiler.py` 均有随行测试；UE 侧只消费 L4 输出，未真机验证 |
| 6 种体块原型 | 已验证 | `parti/typology.py` `TYPOLOGIES` 六项，`tests/test_typology_honesty.py`、`test_hybrid_v2.py` 覆盖；原型数量由 `tests/test_roadmap_evidence.py` 钉住 |
| 8 套全球风格 DNA | 已验证（参数与编译） | `parti/style.py` `PRESETS` 与 `presets/*.json` 各 8 套，schema/preset 漂移有测试守卫；视觉完成度未经真机渲染验收，不声称 ArchViz 级观感 |
| 三通道混合编译器 v2 | 已验证（Python 发射）/ 源码存在（UE 消费） | Python 侧 `HybridCompiledScene v2` 有测试；UE 侧 `PartiHybridCompiler.cpp` 消费三通道的真机效果待验收清单第 2 项 |
| 2D SVG 平面图 | 已验证 | `parti/plan_svg.py`，越界楼层/坏比例报错、图签报降级（增量 40，`tests/test_server_honesty.py`） |
| 本机 HTTP 后端 | 已验证 | `parti/server.py` 严格绑定 127.0.0.1:18765，边界诚实化有测试（增量 40/41）；UE 面板连通性待真机 |
| UE 5.8 双模块插件可编译 | 源码存在，编译声称无仓内证据 | `ue-plugin/Parti/` 双模块源码在仓；`docs/decisions.md` 记录 2026-12-25 本机 `RunUAT.bat BuildPlugin` ExitCode=0，但构建日志未入仓，按验收清单第 1 项留日志复验后才算已验证 |
| Box UV、风格材质、窗框/百叶/阳台/斗拱 | 源码存在 | Python 侧构件发射有测试（`test_hybrid_v2.py`）；UE 侧材质槽绑定与渲染效果待真机，不声称已达展示级 |
| 地形采样 | 源码存在 | `PartiTerrainSampler.cpp` 在仓；真实 `ALandscape` 采样回传待真机（M2 标准 1 亦依赖此项） |
| Nanite 一键烘焙、卸载后完好 | 部分 | 当前只烘预览壳（`Bake Preview Shell to Native Nanite StaticMesh`），扫掠/ISM/灯光/玻璃不在烘焙范围；整栋烘焙与卸载验证待验收清单第 3 项，通过也只证明预览壳链 |
| BYOK LLM 设置面板 | 源码存在（边界已对齐，待真机编译） | 面板、掩码输入与密钥转发已移入 PartiEditor（`FPartiLlmSettingsClient`，增量 53），`PartiCore` 源码零 `ApiKey`/`api_key` 引用，由 `tests/test_byok_boundary.py` 扫描钉住，与禁止事项 4 字面一致；但 UE 侧未真机编译验证，隔离声称以源码放置为据、真机验收后才算已验证 |
| CompiledGeometry UE 消费 | 缺口 | 金标准四例在 `examples/compiled/`，UE 侧尚无导入入口（验收清单第 4 项）；不得用 Hybrid 生成成功替代 |

### M1 验收标准（Exit Criteria，2026-12-25 补齐，此前缺失）
1. **Python 侧**：全量测试通过，6 原型 / 8 风格 / 三通道 / SVG / HTTP 后端声称与上表等级一致，降级逐项出声。
2. **UE 构建与加载**：验收清单第 1、2 项通过，构建日志与加载截图/日志留存，UE 版本与插件版本原文记录。
3. **烘焙与卸载**：验收清单第 3 项结论明确标注范围（仅预览壳或整栋）；仅预览壳通过时 M1 记「部分完成」，整栋烘焙另立项。
4. **CompiledGeometry**：验收清单第 4 项有结论；无导入入口即记缺口，M1 不因此项假装全链路打通，入口补齐后复验。
5. **密钥边界**：BYOK 转发已移出 `PartiCore`（增量 53，源码扫描测试钉住）；真机编译通过后此项关闭，编译失败则如实回退本表。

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
