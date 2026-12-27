# Parti 下一阶段开发交接书与总架构师建议（2026-12-27）

> **致接下来的开发者 / AI 协作者**：
> 过去 86 个增量已经在 Python 端建立了非常扎实的建筑设计内核与诚实回执纪律。2026-12-27 我们完成了 **UE 5.8.4 真机深度验收与跨端收口冲刺**，把所有编译阻断、几何反面/非流形破面、本地代理 502、以及面板跨端断层全部修通。
> **本文档明确了：哪些底座严禁破坏，以及下一阶段最值得投入的 5 个高杠杆方向。**

---

## 一、已完成并经 UE 5.8.4 真机验证的基线（请勿重复造轮子或破坏）

1. **UE 5.8.4 双模块三目标全绿编译**：
   - `PartiCore`（Runtime）与 `PartiEditor`（Editor）在 `UnrealEditor`、`UnrealGame Development`、`UnrealGame Shipping` 下全部 `ExitCode=0`。
   - **硬规则**：`PartiCore` 严禁包含任何 Editor 头文件或裸 `->GetActorLabel(` / `->SetActorLabel(`（必须用 `GetActorNameOrLabel()`），且严禁出现任何 `ApiKey`/`api_key`（由 `tests/test_ci_contracts.py` 与 `tests/test_byok_boundary.py` 钉死）。
2. **UE 5.8 几何编译器关键不变量（`PartiHybridCompiler.cpp`）**：
   - **左手系绕序**：Python `_ShellBuilder` 发射翻转 Y 后的面环，UE `FDynamicMesh3` 外法线为 `(V2-V0) × (V1-V0)`，因此必须保持 `Mesh.AppendTriangle(FaceVerts[0], FaceVerts[i+1], FaceVerts[i])`。
   - **防非流形丢三角**：`FDynamicMesh3` 严格禁止一条边挂 3 个三角形；必须为每个 `FPartiShellFace` 分配独立顶点（切勿跨面共享焊接顶点，否则楼板与二层墙交界处会静默丢失一半三角形）。
   - **逐面硬法线**：保持 `FMeshNormals::InitializeOverlayToPerTriangleNormals(...)`，避免白墙/屋顶出现跨棱斜向阴影带。
   - **Channel B 批量扫掠**：在单个 `EditMesh` 事务内用 `FGeneralizedCylinderGenerator`（`FRotationMatrix::MakeFromXZ(Dir, UpHint)`、自动归一化顺时针截面、`EnableMitering(1.5)`、精确写入 `Sweep.MaterialSlot`）。
   - **防地坪闪烁**：`APartiBuildingActor::ShellMeshComponent` 相对 Z 偏移 `+2.0 cm`。
3. **跨端网络与 LLM 基础设施**：
   - `FPartiBackendClient::CreateLocalAwareRequest()` 自动把 `127.0.0.1,localhost,::1` 写入 UE `GConfig` 的 `[HTTP] HttpNoProxy` 并调用 `UpdateConfigs()`，彻底解决国内代理（Clash/v2ray）拦截本地后端报 `HTTP 502` 的问题。
   - `parti/llm.py` 已支持 OpenAI 兼容 + 原生 Anthropic `/v1/messages` + `test_llm_connection()` 实时探活与中英文诊断（`POST /v1/settings/llm/test`）。
   - `SPartiArchitectPanel` 已具备中英文实时切换、5 区卡片分组、API Key 自动识别 + 接口地址下拉选择、视口锚点放置、红线样条求解、9 种屋顶、6 栋街区细分、四机位防遮挡跳转与 15 步本地撤销栈。
4. **Python 架构瘦身与性能基线**：
   - `parti/hybrid_compiler.py` 已拆分为 `parti/compiler/`（7 个模块化子文件），全仓 75 模块零循环依赖（`IMPORT_CYCLES=[]`）。
   - 总图默认 `interior_fitout=False`（Shell-Only 快速体块模式，具名披露延后），6 栋细分总图纯计算耗时 **`73 ms`**（较旧路径提速 45.6×）。

---

## 二、总架构师给下一阶段开发者的 5 条核心推进建议（按投入产出比排序）

> **核心原则：接下来不要再在 Python 端堆砌“UE 看不到、用户点不到”的纯 JSON 概念模块！**
> 每一笔增量都应该直接提升 **UE 5.8 视口里的建筑颜值、空间交互流畅度、或 AI 真正像建筑师一样构思形体的能力**。

### 建议 1（P0 · 视觉质变）：WP-9 电影级 `.uasset` 母材质包 + `tectonic_kit.py` 实装
* **现状痛点**：目前 UE 端仍基于引擎内置纯色 `BasicShapeMaterial` 与 `M_SimpleTranslucent`，虽然分色和半透明已成立，但在近景下缺乏砖石/木纹/清水混凝土/青瓦的微表面质感与建筑边缘风化。
* **落地路径**：
  1. 将 `Parti.uplugin` 的 `"CanContainContent"` 改为 `true`，在 `ue-plugin/Parti/Content/Materials/` 中只放 **2 个精简母材质**（体积可控、零外部贴图版权风险）：
     - `M_Parti_ArchPBR`：支持 World-Aligned Triplanar 程序化微纹理（砖缝/木纹/混凝土模板缝/瓦垄高度图）、`BaseColor`、`Roughness`、`Metallic`、`TileSizeM`、`WeatheringAmount` 参数；
     - `M_Parti_ArchGlass`：真实菲涅尔反射 + 半透明折射玻璃（IOR 1.52）+ 轻微建筑天光反射。
  2. 在 `HybridCompiledScene` 增加可选字段 `slot_materials_pbr`（直接复用 `parti/tectonic_kit.py` 已写好的 43 种语义 PBR 参数！），UE 端 `PartiHybridCompiler.cpp` 读参数直驱 `M_Parti_ArchPBR` / `M_Parti_ArchGlass` 动态实例。
* **预期效果**：一键生成的新中式青瓦白墙木构、地中海灰泥红瓦、安藤清水混凝土、高技玻璃幕墙直接达到 **UE5 Lumen 展示级观感**。

### 建议 2（P0 · 交互质变）：WP-6 UE 5.8 `UEdMode` 3D 视口直接推拉手柄
* **现状痛点**：Python 端 `POST /v1/form/sculpt` 已经做到 **37 ms 重编译 + 逆操作回执**，但用户目前还不能在 UE 3D 视口里像 SketchUp / Rhino 那样直接拖建筑体块。
* **落地路径**：
  1. 在 `PartiEditor` 新增轻量 `UPartiSculptEdMode`（或 `APartiBuildingActor` 的自定义 `FComponentVisualizer` / 拖拽手柄组件）：为每个 `FormNode` 的顶面（调层高/层数）、立面（推拉进深/悬挑）、旋转环（调 `rotation_deg`）渲染可拖拽 Gizmo；
  2. 拖拽松手（或按 100ms 节流）直接把 `{recipe, ops, locked_node_ids, snap_m: 0.5}` 发往 `POST /v1/form/sculpt`，用返回的 `scene` 实时刷新 `ShellMeshComponent`，并把 `inverse_ops` 压入撤销栈。
* **预期效果**：真正实现“AI 出草图体块 → 建筑师 3D 视口亲手推拉微调 → 风格/门窗/屋顶自动联动重算”。

### 建议 3（P1 · AI 大脑质变）：让真实 LLM 直接输出 `FormRecipe`（打破矩形合院限制）
* **现状痛点**：目前 `parti/llm.py` 只把自然语言翻译成旧的矩形 `Program`（房间表），导致即使用户输入*“海边悬挑清水混凝土美术馆，二层旋转 20 度面向大海，带折板屋顶和下沉庭院”*，LLM 也只能退回到 6 种固定矩形原型，浪费了 WP-4/WP-5 强大的 `FormRecipe` 与 9 种屋顶引擎！
* **落地路径**：
  1. 在 `parti/llm.py` 增加 `translate_form_brief(description, style_context)`（沿用同样严格的 JSON Schema 校验 + 强制 `capability_gaps` 诚实披露，零静默回退）；
  2. 在 `ArchitectSession.design()` 中按意图自动分流：造型/地标/形体推敲类需求走 `FormRecipe` → `/v1/form/compile`，明确要求房间清单/平面布局类需求走 `TypologyPlan` → `/v1/compile`；
  3. 同步完善 `docs/` 中的 **30 例多风格真实 LLM 评测集**（中式/古典/地中海/安藤/高技/伊斯兰/哥特/热带/建筑群），用已接通的 DeepSeek / Gemini / Claude API 实测通过率。

### 建议 4（P1 · 场地协同闭环）：`PartiSiteBoundaryActor` 直连 WP-1 六栋街区细分
* **现状痛点**：目前画完 `PartiSiteBoundary` 红线后只求解单栋包络，而 `POST /v1/masterplan` 已经支持 `layout="subdivision"` + 任意 `plot_polygon`！
* **落地路径**：
  - 在 UE 面板第 1 区增加一个切换或右键动作：**「按红线生成 6 栋街区总图」**，直接把 `Boundary->BuildPlotPolygonJson()` 作为 `plot_polygon` 发给 `POST /v1/masterplan`（`layout="subdivision"`），让用户在 UE 地形上随便拖出一个不规则梯形/转角红线，100ms 内就在该红线内自动划出主街、中心广场和 6 栋贴合地形起伏的建筑群！

### 建议 5（P2 · 工程健康与工作室级 UI）：继续治理千行大文件 + 面板可视化升级
* **代码健康**：按照本次拆分 `parti/hybrid_compiler.py → parti/compiler/` 的同一模式，下一阶段把剩余 3 个超千行模块拆干净（保持原文件做兼容重导出门面，零破坏测试）：
  - `parti/server.py`（1,480 行）→ `parti/api/`（`routes_design.py`、`routes_form.py`、`routes_masterplan.py`、`routes_export.py`）
  - `parti/style.py`（1,437 行）→ `parti/styles/`（`schema.py`、`presets_east.py`、`presets_west.py`、`presets_modern.py`）
  - `parti/architect_agent.py`（1,245 行）→ `parti/agent/`（`llm_config.py`、`planner.py`、`session.py`）
* **UI 体验打磨**：
  - 在面板状态栏增加异步加载状态提示（特别是调用真实 LLM 耗时 3–10 秒时禁用重复连点）；
  - 下拉框里的英文枚举（如 `neo_chinese`、`hip_gable`、`u_courtyard`）在中文模式下支持显示双语标签（如 `新中式 (neo_chinese)`、`歇山顶 (hip_gable)`、`U型合院 (u_courtyard)`），对不熟悉英文术语的建筑师极其友好！

---

## 三、协作纪律提醒（每次提交前必跑）

```powershell
# 1. 如果改动了 dataclass 或 StyleDNA preset，必须先同步生成物
$env:PYTHONUTF8="1"
python scripts/export_schemas.py

# 2. 跑通全量测试（含 BYOK 边界、Runtime 守卫、Schema 漂移守卫）
python -m unittest discover -s tests -p "test_*.py"

# 3. 如有 UE C++ 改动，必须在真机跑通 Editor + Game + Shipping 三目标
python scripts/sync_ue_plugin.py --ue "C:\Program Files\Epic Games\UE_5.8" --project "C:\Users\navib\OneDrive\文档\Unreal Projects\我的项目"
```
