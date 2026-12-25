# Parti 核心扩展契约（Extension Contracts）

本文档定义 Parti 架构中 **6 大可插拔扩展点** 的正式接口契约。后续无论谁（你本人、协作者或 AI）往项目里增加新风格、新原型、新资产包、新模型供应商或新 UE 交互工具，只要遵守以下契约，就不会破坏主干架构。

---

## 契约 1：建筑体块原型（Massing Typology）
* **所在模块**：[parti/typology.py](file:///d:/development/parti/parti/typology.py)
* **输入**：`site: Site`、`typology: str`、`structure_module_m: float`
* **必须输出**：`(volumes: list[MassingVolume], courtyards: list[CourtyardVoid], footprint: FootprintPolygon, degradations: list[Degradation])`
* **不变量**：
  1. 确定性：相同 `(site, typology, structure_module_m)` 必须输出逐字节一致的结果。
  2. 所有 `MassingVolume` 必须落在 `site` 边界内；若用地过小无法形成合理庭院，必须发射 `Degradation(kind="capability_gap", ...)`，禁止静默返回空列表。
  3. 负空间（庭院、露台、内天井）必须显式表达为 `CourtyardVoid`，以便编译器生成铺装/水景、SVG 渲染庭院填充。

---

## 契约 2：全球建筑风格（Style DNA）
* **所在模块**：[parti/style.py](file:///d:/development/parti/parti/style.py) (`PRESETS`) + [parti/architect_agent.py](file:///d:/development/parti/parti/architect_agent.py) (`_STYLE_KEYWORDS`)
* **核心铁律**：风格是**六维度参数化建构律**，绝不是 `if style == "xxx"` 的硬编码分支，也不是散乱贴图堆砌。
* **新增风格步骤**：
  1. 在 `PRESETS` 新增 `StyleDNA`，填全有效范围内的建构参数（屋顶形式/坡度/出檐/举折、分朝向 WWR、拱券矢高比、百叶类型、檐口 2D 轮廓线、外露柱网、装饰锚点、5 槽语义材质名）。
  2. 尚未实现的特征写入 `unsupported_traits`。
  3. 运行 `python scripts/export_schemas.py`，确保 `presets/<id>.json` 与 `test_schemas.py` 漂移守卫 100% 通过。

---

## 契约 3：三通道混合几何交付（`HybridCompiledScene v2`）
* **所在模块**：[parti/hybrid_compiler.py](file:///d:/development/parti/parti/hybrid_compiler.py) ↔ [PartiHybridTypes.h](file:///d:/development/parti/ue-plugin/Parti/Source/PartiCore/Public/Data/PartiHybridTypes.h)
* **版本号守卫**：当前 `schema_version = "2"`，`frame = "ue_cm:x_east,y_south,z_up"`。任何破坏性字段变更必须递增 `HYBRID_SCHEMA_VERSION` 并在 C++ `FPartiHybridParser` 中显式拒绝未知版本。
* **三通道职责边界**：
  * **Channel A (`shells`)**：连续建筑壳体（墙/板/屋顶/台基/楼梯/铺装/水景），顶点已由 `to_ue_cm` 转换且绕序已反转。
  * **Channel B (`sweeps`)**：3D 路径折线 + 2D 截面轮廓（檐口/腰线/台基压顶/拱券窗套/屋脊），由 UE `AppendSweepPolygon` 执行。
  * **Channel C (`instances`)**：语义建构构件（`semantic_role` + `kit_tag` + `location_cm` + `rotation_deg` + `target_bounds_cm`）。UE 端优先查找 `UPartiTectonicKitDataAsset` 中的自定义 `UStaticMesh`（走 ISM）；未绑定时走程序化建筑构件兜底（绝不用实心方块堵死窗户或门洞）。

---

## 契约 4：UE 资产包绑定（`UPartiTectonicKitDataAsset`）
* **所在模块**：[PartiHybridTypes.h](file:///d:/development/parti/ue-plugin/Parti/Source/PartiCore/Public/Data/PartiHybridTypes.h)
* **标准 `kit_tag` 命名表**（资产美术制作或映射 Fab/Megascans 时以此为准）：
  * 窗户：`window_standard`、`window_arched`、`window_ribbon`
  * 门：`door_entrance`、`door_interior`
  * 柱网：`column_circular`、`column_square`
  * 遮阳与细部：`vertical_timber_louvers`、`horizontal_fins`、`railing_glass_trim`、`stepped_eave_bracket`
  * 装饰锚点：`abstracted_dougong`、`abstracted_chiwen`、`volute_capital`、`ridge_finial`
* **标准 5 材质槽**：`0=slab`、`1=primary_wall`、`2=glass`、`3=roof_surface`、`4=trim`。

---

## 契约 5：BYOK LLM 供应商与密钥安全边界
* **所在模块**：[parti/providers.py](file:///d:/development/parti/parti/providers.py) + [parti/server.py](file:///d:/development/parti/parti/server.py) (`/v1/settings/llm`) + `PartiEditor` UI
* **安全铁律**：
  1. **密钥只进本机内存与 Header**：UI 面板中 API Key 输入框必须开启 `IsPassword(true)` 掩码显示，通过本机 `127.0.0.1` 提交给后端后仅驻留进程内存（不写日志、不写 `.uproject`、不回显明文；`/health` 只返回脱敏掩码如 `sk-...a1b2`）。
  2. **按供应商绑定端点**：命名供应商（Gemini / Anthropic）不得被任意重定向至未知第三方域名；自定义兼容端点仅通过 `openai_compatible` 显式配置。
  3. **永不进 Runtime**：`PartiCore` 不持有、不持久化任何 LLM API Key。

---

## 契约 6：UE5 场景感知与交互编辑（Scene Sensing & EdMode）
* **当前落地**：[PartiTerrainSampler.cpp](file:///d:/development/parti/ue-plugin/Parti/Source/PartiCore/Private/Data/PartiTerrainSampler.cpp)（`5×5` 地形高程射线采样 → `TerrainGrid` JSON）。
* **后续扩展规范（M2 `UPartiEdMode`）**：
  * 所有 UE 视口交互（画红线、推拉体块、点击锁定房间）必须序列化为强类型 JSON 发送给 Python 后端（`/v1/design`、`/v1/session/lock`、`/v1/masterplan`），由 Python 重算后回传 `HybridCompiledScene v2`。
  * 编辑器所有修改必须包裹在 `FScopedTransaction` 中，保证原生 `Ctrl+Z` 撤销无孤儿资产残留。
