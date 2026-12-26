# Parti 终局架构总纲（Chief Architect Master Blueprint）

> **本文档是 Parti 项目的最高技术宪法，用于长期把控项目方向、架构边界与模块演进。**
> 所有开发者与 AI 协作者在新增模块、重构接口或提交 PR 前，必须先对照本文档确认方向一致。

---

## 1. 战略定调：回归真实建筑师的设计顺序

真实建筑设计遵循 **SD（方案规划与形体）→ DD（造型与建构深化）→ CD（室内与施工图）**，永远是从宏观到微观、从外在空间秩序到内在功能填充：

| 阶段 | 旧原型误区（已纠正） | **Parti 正式战略顺序（执行基准）** |
| :--- | :--- | :--- |
| **优先级 1** | 死磕矩形内部切格子、走廊宽 1.2m、楼梯踏步公式 | **总图与场地规划（Masterplan）**：地形高差、街巷/广场负空间、轴线与视线通廊、建筑群天际线协同 |
| **优先级 2** | 房间切完套一个方盒子壳子 | **形体推敲与造型塑形（Form Sculpting）**：合院/退台/悬挑/挖中庭/旋转翼楼/连廊/穹顶与坡屋顶组合（`FormRecipe` 操作树） |
| **优先级 3** | 风格只改窗墙比和颜色贴图 | **立面建构与全球风格（Tectonic & Global Style）**：Split-Grammar 立面分划、真拱洞/外廊/缘侧/歇山顶/举折/分缝/百叶 + UE5 Nanite/Lumen/Megascans 高精构件包 |
| **优先级 4（后期）** | 早期投入大量精力做室内平面细节 | **室内平面深化（Interior Fit-Out，后置至 Phase 4）**：在已经惊艳的建筑形体包络内部填充房间、门洞与竖向核体（复用现有 `solver.py`/`stair.py`） |

> **关键架构决定**：不删除现有的平面/房间/楼梯代码，而是将其**降级为可选后置层（Opt-In Interior Layer）**；从现在起，**80% 的研发精力聚焦在“总图规划 + 形体塑形 + 造型建构 + 全球风格 + UE5 视觉质感”**。

---

## 2. 终局目标（End-State Architecture）

Parti 的终局不是“一个生成房子的脚本”，而是一个**运行在 Unreal Engine 5 中的下一代 AI 建筑设计工作台**：

```mermaid
flowchart TD
    subgraph Brain["L0: AI 建筑师大脑 (Planning · Critique · Co-Design)"]
        B1["自然语言 / 参考图 / 场地条件解读"]
        B2["全球文化基因库 (parti/genes/*)"]
        B3["多模态视觉评审 (5维分项 + 人工确认门)"]
        B4["非破坏性协同会话 (元素锁定 · 版本快照 · 回滚)"]
    end

    subgraph Macro["L1: 总图与城市建筑群引擎 (Masterplan)"]
        M1["任意多边形用地 & 街区细分 (plot_polygon.py)"]
        M2["UE5 真实地形高程 & 周边建筑遮挡感知"]
        M3["轴线 · 广场 · 视线通廊 · 天际线协调"]
    end

    subgraph Form["L2: 形体塑形与造型引擎 (Form Sculpting)"]
        F1["可回放形体操作树 FormRecipe (form_grammar.py)<br/>BaseMass · AddWing · Setback · Cantilever · CarveVoid · Rotate · Bridge"]
        F2["全球屋顶系统<br/>平顶女儿墙 · 双坡 · 四坡 · 歇山 · 庑殿 · 单坡 · 攒尖 · 穹顶"]
        F3["UE5 视口实时推拉与样条红线交互"]
    end

    subgraph Tectonic["L3: 立面建构与全球风格语法 (Tectonic Grammar)"]
        T1["6维 Style DNA + 12+ 全球建筑传统"]
        T2["Split-Grammar 立面分划引擎<br/>基座 · 墙身开间韵律 · 外廊/缘侧/凉廊 · 拱券/百叶/分缝 · 檐口"]
    end

    subgraph Compiler["L4: 三通道混合编译器 (HybridCompiledScene v2/v3)"]
        C1["Channel A: 连续壳体 (Shells → DynamicMesh → Nanite StaticMesh)"]
        C2["Channel B: 参数化扫掠细部 (Sweeps → AppendSweepPolygon)"]
        C3["Channel C: 语义建构构件 (Instances → ISM / Megascans / Fab Kits)"]
        C4["2D 同步图纸 (SVG 平面/立面/总图)"]
    end

    subgraph Optional["L5 (Phase 4 后置): 室内深化 & BIM 互通"]
        I1["包络内房间/核心筒适配 (solver.py / stair.py)"]
        I2["SketchUp / Rhino / IFC / glTF 往返"]
    end

    Brain --> Macro --> Form --> Tectonic --> Compiler
    Form -. "Phase 4 可选深化" .-> Optional
    Compiler --> UE["Unreal Engine 5.8+ 插件<br/>PartiCore (纯薄执行器) + PartiEditor (Studio UI + 原生 Nanite/ISM 烘焙)"]
```

---

## 3. 强依赖分层与防腐架构铁律（严禁突破）

项目变大后最怕“循环依赖、双端漂移、静默兜底”。以下 **6 条红线** 任何 PR 都不允许违反：

1. **单向依赖 DAG（严禁下层反向 import 上层）**：
   `ir / genes / style` → `plot_polygon / masterplan` → `form_grammar / typology` → `hybrid_compiler` → `architect_agent / critique_pipeline` → `server` → `UE PartiCore/PartiEditor`。
2. **单向薄编译器铁律（Python 唯一事实源）**：
   UE `PartiCore` 只做 `JSON 解析 → DynamicMesh / Sweep / ISM / 材质 / 碰撞 / 烘焙`，**绝不在 C++ 中写建筑规则**（排窗、窗墙比、屋顶举折、退界算法全部在 Python 端）。
3. **Runtime / Editor 严格隔离（由 CI 守卫）**：
   * `PartiCore`（Runtime）：零 Editor 头文件、零 API Key 或 LLM 转发代码（由 `tests/test_byok_boundary.py` 与 `tests/test_ci_contracts.py` 强制钉死）。
   * `PartiEditor`（Editor）：独占 Slate 面板、BYOK 设置转发、视口截图、Nanite+ISM 烘焙与 `FScopedTransaction` 撤销。
4. **遗留模块冻结政策（止损减负）**：
   * `parti/compiled.py`（v0 平盒子编译器）及其配套离线参考模块（`consumer.py` / `uv.py` / `tangents.py` / `collision.py` / `lightmap.py` / `smoothing.py` / `golden.py`）**正式冻结为历史参考层**——保持现有测试通过，但**不再投入任何新功能开发**。所有三维新能力一律进入 `parti/hybrid_compiler.py`（`HybridCompiledScene v2+`）。
5. **降级必须出声 + 拒绝单一总分**：
   任何未满足的约束、不支持的风格基因、退界坍缩、未知字段，必须以具名 `Degradation` 或 HTTP 4xx 返回；评审与方案比选必须分项列示，永不合并成单一 `overall_score`。
6. **原生零依赖交付**：
   烘焙产物必须是纯 UE 原生 `StaticMesh (Nanite) + InstancedStaticMeshComponent + MaterialInstance`，卸载 Parti 插件后关卡 100% 完好无损。

---

## 4. 给开发者的 PR 代码审查清单

每次提交功能 PR 前，开发者必须自检以下 6 项：
- [ ] 是否把建筑逻辑写在了 Python 端（而非 C++ 端）？
- [ ] 修改了任何 `dataclass` 字段或 `StyleDNA` 预设后，是否跑了 `python scripts/export_schemas.py`？
- [ ] 是否保持 Python 核心零第三方依赖（纯标准库）？
- [ ] 新增的形体/风格/总图能力是否带确定性单测，且对非法输入返回具名错误而非静默回退？
- [ ] 涉及 UE C++ 改动时，是否通过 `python scripts/sync_ue_plugin.py` 完成真机 Win64 Editor + Game 编译？
- [ ] GitHub CI 全部 Job（Ubuntu + Windows, Python 3.11–3.13, Drift Guard, UE Contract Check）是否全绿？
