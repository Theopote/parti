# Parti 开发者指南（Python 核心 + UE 5.8 插件）

本指南面向参与 Parti 开发的建筑计算工程师与 Unreal Engine C++ 开发者，覆盖目录结构、核心开发工作流、扩展新原型/新风格/新资产的方法，以及不可违反的工程守卫规则。

---

## 1. 仓库结构速览

```text
parti/
├── parti/                      # Python 确定性架构核心（零外部依赖，纯标准库）
│   ├── architect_agent.py      # L0: 自然语言 Brief 规划、会话快照、元素锁定与回滚
│   ├── masterplan.py           # L1: 总图与建筑群求解、2.5D 地形与自动找平台基
│   ├── typology.py             # L2: 6 种建筑原型、带洞占地多边形、多翼楼求解
│   ├── ir.py / solver.py       # L2: 强类型 BuildingPlan IR 与房间平面求解器
│   ├── structure.py / site.py  # L2: 结构柱网协调与场地退界/朝向评估
│   ├── style.py / geometry.py  # L3: 6 维 Style DNA、13 套全球风格预设、拱券/举折公式
│   ├── hybrid_compiler.py      # L4: 三通道混合编译器 (HybridCompiledScene v2)
│   ├── server.py               # 本机 HTTP/JSON 后端 (127.0.0.1:18765)
│   ├── providers.py / llm.py   # BYOK 多供应商 LLM 适配 (OpenAI / Gemini / Anthropic)
│   └── schemas.py              # 跨端 JSON Schema 单一事实源导出
├── schemas/ & presets/         # 自动生成的跨端契约（禁止手改！由脚本生成并由测试守卫）
├── ue-plugin/Parti/            # UE 5.8 双模块 C++ 插件源码（真机验收待 2026-12-26，见 roadmap 证据表）
│   ├── Parti.uplugin
│   └── Source/
│       ├── PartiCore/          # Runtime: HybridTypes / Parser / 3通道薄编译器 / HTTP / Actor
│       └── PartiEditor/        # Editor: Slate 建筑师面板 / 预览壳 Nanite 烘焙
├── scripts/
│   ├── export_schemas.py       # 重新导出 schemas/*.json 与 presets/*.json
│   └── sync_ue_plugin.py       # 一键用 RunUAT 编译 UE 插件并同步到目标 UE 项目
├── tests/                      # 580+ 单元测试（含 Schema/Preset 漂移守卫；准确数以 discover 结果为准）
└── docs/                       # 架构文档与决策记录
```

---

## 2. 日常开发与测试命令

### 运行 Python CLI 与本地后端
```powershell
# 1. 启动本地 HTTP 后端供 UE 5.8 连接（默认端口 18765）
python -m parti --serve 18765

# 2. 终端快速测试单体原型 + 全球风格 + 三通道编译
python -m parti house --typology u_courtyard --style neo_chinese --hybrid

# 3. 终端快速测试多栋建筑群（总图）
python -m parti --masterplan courtyard_complex --style mediterranean_villa
```

### 运行测试与跨端 Schema 同步
```powershell
# 每次修改 dataclass 字段或 StyleDNA PRESETS 后，必须执行：
python scripts/export_schemas.py

# 运行 v2 架构与 Schema 漂移测试（约 20 秒）
python -m unittest tests/test_hybrid_v2.py tests/test_schemas.py -v

# 运行完整测试套件
python -m unittest discover -s tests
```

### 一键编译并部署 UE 5.8 插件到测试项目
```powershell
python scripts/sync_ue_plugin.py `
  --ue "C:\Program Files\Epic Games\UE_5.8" `
  --project "C:\Users\navib\OneDrive\文档\Unreal Projects\我的项目"
```
> 该脚本会自动调用 `RunUAT.bat BuildPlugin` 编译 Win64 Editor + Game 二进制，设置 `"Installed": true` 防止纯蓝图项目误触发 C++ 重编，并在目标 `.uproject` 中自动启用 `GeometryScripting` 与 `Parti`。

---

## 3. 如何扩展新内容（不破坏架构的标准姿势）

### 3.1 新增一种全球建筑风格（Style DNA）
1. 在 [parti/style.py](file:///d:/development/parti/parti/style.py) 的 `PRESETS` 字典中添加新的 `StyleDNA(...)`（例如 `islamic_courtyard` 或 `art_deco`），用已有的 6 维参数描述其屋顶、出檐、拱券、百叶、檐口轮廓线、柱网和装饰锚点。
2. 如果有当前编译器尚未实现的特色构造，务必写入 `unsupported_traits`（遵守“降级必须出声”原则）。
3. 在 [parti/architect_agent.py](file:///d:/development/parti/parti/architect_agent.py) 的 `_STYLE_KEYWORDS` 中补充中英文触发关键词。
4. 运行 `python scripts/export_schemas.py` 自动生成 `presets/<new_style>.json`。
5. **无需修改任何 UE C++ 代码**，重启后端即可在 UE 面板和自然语言 Brief 中生效！

### 3.2 新增一种建筑体块原型（Massing Typology）
1. 在 [parti/typology.py](file:///d:/development/parti/parti/typology.py) 的 `TYPOLOGIES` 元组中注册名称（如 `h_campus` 或 `courtyard_tower`）。
2. 在 `generate_typology_massing()` 中返回该原型的 `(volumes, courtyards, footprint_polygon, degradations)`。
3. 只要返回的每个翼楼都是合法 `MassingVolume`，下游的房间分区求解、三通道混合编译、UE 5.8 渲染与 Nanite 烘焙会**自动全部生效**。

### 3.3 在 UE 5.8 中绑定高精度资产包（Quixel Megascans / Fab）
1. 在 UE 内容浏览器右键 → `Miscellaneous -> Data Asset` → 选择 **`PartiTectonicKitDataAsset`**。
2. 在 **`Kit Meshes`** 映射表中，按语义 `kit_tag` 绑定你的高精度 Nanite `UStaticMesh`：
   * 窗户：`window_standard`、`window_arched`、`window_ribbon`
   * 门：`door_entrance`
   * 柱网：`column_circular`、`column_square`
   * 遮阳：`vertical_timber_louvers`、`horizontal_fins`
   * 装饰锚点：`abstracted_dougong`、`abstracted_chiwen`、`volute_capital`
3. 在 **`Slot Materials`** 映射表中，按槽位编号绑定 PBR 材质：`0=楼板/台基`、`1=主墙面`、`2=玻璃`、`3=屋面瓦`、`4=线脚/木构/金属收口`。
4. 将该 DataAsset 拖到场景中 `PartiArchitectActor` 的 **`Tectonic Kit`** 属性上，重新点击生成即可瞬间换装！

---

## 4. 本机 HTTP API 参考（`http://127.0.0.1:18765`）

| 路由 | 方法 | 用途 |
| :--- | :--- | :--- |
| `/health` | `GET` | 健康检查，返回支持的所有 `presets`、`typologies`、`layouts` |
| `/v1/presets` | `GET` | 获取全部 13 套全球风格 DNA 的完整 JSON 定义 |
| `/v1/compile` | `POST` | 单栋建筑确定性求解 + 三通道 `HybridCompiledScene v2` 编译 |
| `/v1/candidates` | `POST` | 同时生成 3 个不同体块原型的方案比选与分项指标 |
| `/v1/masterplan` | `POST` | 多栋建筑群（含地形高程与公共空间）求解 + 统一三通道编译 |
| `/v1/design` | `POST` | 自然语言 Brief（中英文）→ AI 建筑师规划 + 锁定保护 + 版本快照 + 三通道编译 |
| `/v1/session/lock` | `POST` | 锁定指定元素（如 `typology` 或 `style_id`），防止后续生成覆盖 |
| `/v1/session/rollback` | `POST` | 回滚会话至指定历史版本 `version` |
| `/v1/session/export` | `POST` | 导出会话状态文档（锁定/快照/设计日志，schema `parti-architect-session-state/v1`）；未知 session 具名 404 不新建 |
| `/v1/session/restore` | `POST` | 恢复导出的会话状态文档；同 id 活会话默认具名 409 不覆盖，`replace_existing=true` 才显式替换 |
| `/v1/command` | `POST` | 兼容信封协议（`docs/ws-protocol.md`）的状态机指令入口 |

---

## 5. 开发避坑与代码审查清单

* **禁止在 C++ 中写建筑规则**：如果发现自己在 `PartiCore` 里算窗墙比、排窗间距或屋顶举折高度，请立刻停下，把它写进 Python `parti/hybrid_compiler.py`。
* **禁止手改 `schemas/*.json` 和 `presets/*.json`**：永远改 Python 源码然后跑 `scripts/export_schemas.py`。
* **禁止静默吞掉异常或静默缩放**：遇到装不下、重叠、未知版本、缺失字段，一律记录到 `Degradation` 或返回明确的 `rejected` 错误。
* **Windows 路径与蓝图项目注意**：分发给纯蓝图 UE 项目时，务必使用 `scripts/sync_ue_plugin.py` 打好预编译包并开启 `"Installed": true`。
