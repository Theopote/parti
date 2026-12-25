# Parti M2 & M3 详细实施规格书（Implementation Spec）

本文档为后续代码细节实现提供精确的模块级蓝图，确保在添加复杂交互、精细资产与多模态评审时，严格遵循 `docs/architecture-v2.md` 与 `docs/extension-contracts.md`。

---

## 1. M2：UE5 视口交互模式（`UPartiSiteDrawEdMode`）

### 目标
允许建筑师在 UE5 视口中直接绘制任意多边形用地（梯形、转角地块、斜向红线），并点击选中单个房间进行锁定或局部重算。

### 已搭建好的基础设施
* **Python 端**：[parti/plot_polygon.py](file:///d:/development/parti/parti/plot_polygon.py) + `POST /v1/site/polygon`（已完成 CCW 归一化、主街道朝向角提取、退界求解与最大内接可建矩形求解）。2026-12-25 诚实化：CW 输入按物理边重映射退界与街道边索引（此前贴错边）；凹地块改用偏移线 miter 交点（此前半平面裁剪静默切掉凹翼，L 形退界面积 64→224 m²），miter 校验失败回退保守裁剪并具名 `plot:concave_setback`；内接矩形网格改为整格在内判定（不越斜边）；自交/NaN/重复顶点/越界索引直接报错；`north_offset_deg` 尚未应用、非零时具名 `plot:north_offset`。回归测试 `tests/test_plot_polygon.py`（15 项）。
* **UE C++ 端**：[PartiSitePolygonTypes.h](file:///d:/development/parti/ue-plugin/Parti/Source/PartiCore/Public/Data/PartiSitePolygonTypes.h)（`FPartiPlotPolygon` 与 `FPartiBuildableEnvelope`）。

### 后续细节实现步骤
1. 在 `PartiEditor` 中新增 `UPartiSiteDrawEdMode : public UEdMode`（注册到 `FEditorModeRegistry`）。
2. 在视口左键点击时，通过 `LineTraceSingleByChannel(ECC_WorldStatic)` 拾取地面点，转换为 Parti 米制坐标 `(X/100, -Y/100)` 追加到 `FPartiPlotPolygon::VerticesM`，用 `FPrimitiveDrawInterface::DrawLine` 实时绘制红线与退界虚线。
3. 闭合多边形后，自动 POST 到 `http://127.0.0.1:18765/v1/site/polygon`，获取 `DominantAngleDeg`、`BuildableWidthM`、`BuildableDepthM`，自动旋转并定位 `APartiBuildingActor` 触发生成。
4. 房间点击锁定：给每个房间中心附加隐藏或线框语义代理，点击后向 `/v1/session/lock` 发送 `{"element_id": "room:<id>", "kind": "room", "pinned_value": "<x,y,w,d>"}`。

---

## 2. M2：高精度资产包制作规范（`UPartiTectonicKitDataAsset`）

### 目标
让 Parti 生成的建筑从“程序化框架”一步跃升为 **ArchViz 影视级成品**。

### 资产制作与对齐铁律
* **轴心（Pivot）**：所有构件（窗、门、柱、栏杆、百叶）的 Pivot 统一放在**底面中心 `(0, 0, 0)`**，`+X` 沿墙面宽度方向、`+Y` 沿墙厚法线方向、`+Z` 朝上。
* **默认尺寸**：建议窗框按 `150cm × 24cm × 150cm` 制作、门框按 `100cm × 24cm × 220cm` 制作、柱子按 `30cm × 30cm × 300cm` 制作；`PartiHybridCompiler` 会根据 `target_bounds_cm` 自动按包围盒比例精准缩放贴合洞口。
* **推荐首批资产包**：
  1. `DA_PartiKit_NeoChinese`（新中式：灰砖台基材质、白灰墙、筒瓦、炭化木格栅百叶、简化斗拱、吻兽）
  2. `DA_PartiKit_Mediterranean`（地中海：暖灰泥、陶土瓦、石材拱券窗套、铁艺栏杆）
  3. `DA_PartiKit_ModernMinimal`（现代极简：清水混凝土模板分缝、超窄黑钢落地窗框、无框玻璃栏杆）

---

## 3. M3：多模态视觉评审闭环（Visual Critique Loop）

### 已搭建好的基础设施
* **Python 端**：[parti/critique_pipeline.py](file:///d:/development/parti/parti/critique_pipeline.py) + `POST /v1/critique`（5 项分列建筑量表，严禁单一总分）+ `POST /v1/critique/apply`（强制要求 `confirmed: true` 人工确认门）。
* **UE C++ 端**：[PartiViewportCapturer.h](file:///d:/development/parti/ue-plugin/Parti/Source/PartiEditor/Public/Capture/PartiViewportCapturer.h)（截图输出至 `Saved/PartiCaptures/`）。

### 后续细节实现步骤
1. 在 `PartiEditor` 中扩展 `FPartiViewportCapturer`，基于 `APartiBuildingActor` 包围盒自动计算 4 个经典建筑摄影机位（南向人视、庭院仰视、西北鸟瞰、客厅室内），依次调用 `FScreenshotRequest` 或 `USceneCaptureComponent2D` 渲染 Lumen 视图。
2. 将 4 张截图路径 + 当前 `typology` / `style_id` / `degradations` POST 到 `/v1/critique`。
3. 当用户在 Settings 面板配置了支持视觉的 BYOK LLM（如 `gemini-2.5-flash` / `gpt-4o` / `claude-sonnet`）时，`critique_pipeline.py` 读取本地 PNG 转 Base64 发送多模态评审，返回 5 维分项结果与可勾选提案列表。
4. 在 `SPartiArchitectPanel` 中展示提案复选框，**只有用户点击“确认应用选中提案”** 才向 `/v1/critique/apply` 发送 `confirmed: true` 并更新视口建筑。
