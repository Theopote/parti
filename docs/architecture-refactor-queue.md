# Parti 架构重构与工程债队列（2026-12-30 外部审计采纳版）

> **来源**：2026-12-30 外部代码审计，经逐项实测核对当前代码库后采纳排期。  
> **原则**：增量重构，不推倒重来；每项改动必须保持现有全部测试与 UE 5.8.4 三目标构建全绿。

---

## 一、已落地项（审计指出的 P0 项已在增量 181–183 + 真机修复中闭环）

| 审计项 | 当前状态 | 落地位置 |
|---|---|---|
| 改 `provider` / `base_url` 时清除旧 API Key | ✅ 已落地（增量 181） | `parti/architect_agent.py:configure_llm_settings` |
| 拒绝外部 `Origin` / 异常 `Host`、POST 强制 `application/json` | ✅ 已落地（增量 181 + Windows TCP 排空修复） | `parti/server.py:do_POST` |
| UE 启动后端生成随机 Token，每请求带 `X-Parti-Token` | ✅ 已落地（增量 182 + UE 5.8 编译修复） | `SPartiArchitectPanel.cpp:OnStartBackendClicked` / `PartiBackendClient.cpp` |
| UE 面板下拉选项改为从 `/health panel_options` 读取 | ✅ 已落地（增量 183） | `parti/server.py:panel_options` / `SPartiArchitectPanel.cpp:ApplyPanelOptions` |

---

## 二、已采纳并排入执行队列的架构债（按优先级排序）

### P1-1：`ThreadingHTTPServer` 并发会话加锁（风险高、改动极小）
- **现状核实**：`parti/server.py` 使用 `ThreadingHTTPServer`，但共享会话字典与 `ArchitectSession` 实例没有任何 `threading.Lock`（`SERVER_LOCK = False`）。在 WP-6 100ms 实时拖拽或并发请求下存在竞态风险。
- **目标**：为全局会话表及每个 `ArchitectSession` 实例引入 `threading.RLock()`（每个会话独立锁，不阻塞健康检查和不同会话），并补充多线程并发请求单元测试。

### P1-2：拆分巨石类 `ArchitectSession`（2,264 行）与 `design()`（1,921 行）
- **现状核实**：`parti/architect_agent.py` 全文件 3,388 行，其中 `ArchitectSession` 2,264 行、`design()` 单函数高达 1,921 行。
- **目标**：按清晰流水线拆分为独立、可单测的阶段函数/子模块（保持 `ArchitectSession.design()` 对外签名与返回值完全兼容）：
  1. `parse_brief`（任务书与场地参数解析）
  2. `decide_parti`（规则/LLM 规划决策）
  3. `apply_locks`（会话锁定约束应用与具名冲突）
  4. `solve_layout`（单体/总图求解）
  5. `compile_scene`（三通道几何与材质编译）
  6. `build_receipt`（推敲链、降级汇总与版本快照回执）
- **进展（增量 185）**：第一步已落地——会话记忆携带（候选选择
  携带/提案上下文携带/回滚重导说明）逐字抽为
  `ArchitectSession._carry_session_context` 阶段函数，`design()`
  只调用它，接缝与阶段行为由 `tests/test_design_pipeline_stages.py`
  钉住；其余阶段（parse_brief/decide_parti/apply_locks/
  solve_layout/compile_scene/build_receipt）待逐个抽取。
- **进展（增量 186）**：第二步已落地——disposition 回执段
  （场地策略 attach + 增量 99/98/100 三回执，223 行）逐字
  抽为 `ArchitectSession._build_disposition_receipts`，
  LLM 跟踪本地量具名传入、无计算泄漏回 `design()`，实例锁
  装饰器仍在 `design()` 上由接缝测试钉住；其余阶段待逐个
  抽取，`design()` 本体仍约 1600 行。
- **进展（增量 187）**：第三步已落地——收尾段（基因自审
  critique + 部分基因表达/自报回执 + 推敲链 + 版本/快照存储
  与设计日志，537 行）逐字抽为
  `ArchitectSession._finalize_design` 并返回 `DesignResult`，
  LLM 跟踪本地量具名传入，实例锁装饰器仍在 `design()` 上由
  接缝测试钉住；其余阶段（总图/单体规划求解编译段）待逐个
  抽取，`design()` 本体仍约 1080 行。
- **进展（增量 188）**：第四步已落地——单体规划求解编译分支
  （LLM 翻译或具名规则回退 + typology 求解 + 混合编译）逐字
  抽为 `ArchitectSession._plan_single_building`，LLM 跟踪量
  具名 dict 返回，实例锁装饰器仍在 `design()` 上由接缝测试
  钉住；总图分支待抽，`design()` 本体仍约 780 行。
- **进展（增量 189）**：第五步已落地——总图规划求解编译分支
  （LLM composition + 逐栋 bespoke 程序或具名固定
  composition + `solve_masterplan` + 混合编译）逐字抽为
  `ArchitectSession._plan_masterplan`，LLM 跟踪量具名 dict
  返回，实例锁装饰器仍在 `design()` 上由接缝测试钉住；
  `design()` 本体只剩流水线编排约 120 行，P1-2 的 design()
  拆分至此走完（`ArchitectSession` 类本身仍大，后续按需再拆）。

### P1-3：面板状态同步去字符串化（消灭 `StartsWith("Compiled")`）
- **现状核实**：`SPartiArchitectPanel::Tick()` 仍通过轮询 `Actor->LastStatusMessage.StartsWith(TEXT("Compiled")) || StartsWith(TEXT("Error:"))` 判断异步设计完成。
- **目标**：在 `APartiBuildingActor` 上新增结构化状态枚举（`EPartiAsyncDesignState`：`Idle / InFlight / Succeeded / Failed`）或 `FOnPartiDesignFinished` 委托，面板直接订阅回调更新状态、版本号与降级列表，彻底移除 `Tick()` 字符串猜测。
- **进展（增量 190）**：已落地——`EPartiAsyncDesignState` + 代次计数 `AsyncDesignGeneration` 在 Actor 上，三条异步生成路径（单体/总图 compile、FormRecipe compile、design-from-brief）各开启一代次、只有该代次响应能写终局判定（陈旧响应不翻新请求状态），同步换场景（直接 apply、live 拖拽 swap、撤销、清除）bump 代次具名取代；面板 `Tick()` 按枚举+代次等待，被取代或 Actor 消失具名停等，`StartsWith("Compiled"/"Error:")` 猜测删除，且单体/总图与 FormRecipe 派发此前从不回镜像完成状态、现与 design 统一回镜像。C++ 未进 UE 编译，待真机验收。

### P2-1：收口模块公开边界，清理跨模块 `_private` 导入
- **现状核实**：跨模块直接导入下划线私有函数数量较多（`hybrid_compiler.py` 拆分后仍跨模块引用子包内部私有函数）。
- **目标**：为各核心子模块定义明确的公开接口与 `__all__`，将跨模块复用的工具函数去下划线提升为公开内部 API，并增加 CI 静态检查防止新增跨模块 `_` 导入。
- **进展（增量 191）**：第一批已落地——compiler 子包外 11 处跨模块 `_private` 导入（`tools`/`plot_polygon`/`llm` 共 10 个助手）提升为公开名、旧名保留别名；剩余 94 处全在 compiler 子包内与 `hybrid_compiler` 门面，`tests/test_module_boundary.py` 机检钉住形状与基线计数，子包外新增私有导入即红。后续批次收 compiler 内部。
- **进展（增量 192）**：第二批已落地——`compiler.types` 的 10 个共享助手（`ShellBuilder`/`pt_ue`/`build_metrics`/`validate_dna`/`rotate_xy`/`window_kit_tag`/`EPS`/`SLOT`/`validate_volume`/`DOOR_ROLES`，45 处导入）提升为公开名、旧名保留别名；剩余 49 处在 facades/roofs/site_works/typology_compiler 与门面，基线机检同步下调。
- **进展（增量 193）**：第三批已落地——`compiler.facades` 的 11 个助手（`emit_*` 立面发射器/`lattice_state`/`flush_lattice_state`/`trait_degradation`/`unconsumed_traits`/`LATTICE_KIND`，31 处导入）提升为公开名、旧名保留别名；剩余 18 处在 roofs（12）/site_works（3）/typology_compiler（3）与门面，基线机检同步下调。
- **进展（增量 194）**：第四批已落地——最后 5 个助手（roofs 的 `WP5_ROOFS`/`compile_curved_or_pitched_roof`/`compile_wp5_roof`、site_works 的 `emit_site_works`、typology_compiler 的 `compile_building_into`，18 处导入）提升为公开名、旧名保留别名；跨模块 `_private` 导入基线归零，`tests/test_module_boundary.py` 机检钉住新增即红，P2-1 至此走完。

### P2-2：合并 `parti/server.py` 路由分发与字段注册表
- **现状核实**：`server.py` 目前维护长串 `if/elif` 分发链 + 独立的 `ENDPOINT_SCHEMAS` 字典，两处容易漂移。
- **目标**：合并为纯标准库声明式路由表（`(method, path) -> RouteSpec(allowed_fields, compiles_scene, mapping_policy, handler)`），消除重复定义。
- **进展（增量 195）**：第一步已落地——13 条纯 body 处理 POST 路由收进 `POST_BODY_ROUTES` 声明式表，`do_POST` 先查表；机检钉住表内路由与字段注册表一致、不得与 if/elif 双重分发。余项：需实例状态的路由（command/会话/LLM 设置/critique/plot polygon）与 GET 路由仍在 if/elif，待第二步收进同一 RouteSpec 形态。
- **进展（增量 196）**：第二步已落地——12 条需实例状态的 POST 路由收进 `POST_CONTEXT_ROUTES`、5 条 GET 路由收进 `GET_ROUTES`，实例状态经显式 `_RouteContext`（backend/get_session/auth_token）传入，处理器逐字抽取、返回 `(code, payload)`（GET 带 content_type、bytes 原样发送）；三表并集与 `ENDPOINT_FIELD_REGISTRY` 机检对齐，`_do_get`/`do_POST` 内不再有 route 字面分支，P2-2 至此走完。下一项按序 P2-3（Backend/ArchitectSession 会话统一）或 P3-1（pyproject ci.yml 随手）。

### P2-3：统一 `Backend` 与 `ArchitectSession` 会话管理
- **现状核实**：`Backend` 与 `ArchitectSession` 各自维护一套会话状态。
- **目标**：收敛为单一会话真相源，由统一 `SessionManager` 管理生命周期、快照上限与并发锁。
- **进展（增量 197）**：第一步已落地——新增 `parti/session_manager.py` 的 `SessionManager` 统一承接两张会话表的生命周期机制（表锁、get-or-create 原子创建、重复注册具名拒绝且措辞不变、会话数量上限 `MAX_SESSIONS=256` 具名拒绝新会话而不静默淘汰活会话；此前两表数量均无上限、客户端编造 session_id 可无限累积带快照的会话）。`Backend.sessions` 改为 manager backing dict 的活视图、HTTP 层 `architect_sessions` 参数 dict 被 manager 采纳为 backing store，增量 184 的竞态保证不变。边界具名：两种会话状态未合并（tool session 显式注册 vs architect session 隐式创建的语义差异保留，同一 session_id 是否应合并为一个会话是产品定夺、未擅自做）；每会话快照上限仍在各自会话内（`HISTORY_LIMIT`/`MAX_SNAPSHOTS`）。下一项按序 P3-1（pyproject ci.yml 随手 + README 增量历史迁 CHANGELOG）。
- **进展（增量 218）**：状态容器已抽取——`ArchitectSession` 全部可变状态收进 `ArchitectSessionState` dataclass（`session.state`），九个状态属性 property 委托、行为不变，实例 RLock 留在会话上守方法执行；两种会话状态仍未合并，同一 session_id 是否合并待定夺。

### P3-1：文档与工程配置清理（10 分钟可完成）
- **现状核实**：
  - `pyproject.toml` 仍引用不存在的 `tests.yml`（实际工作流文件为 `.github/workflows/ci.yml`）；
  - `README.md` 的「当前状态」堆积了大量增量日志。
- **目标**：修正 `pyproject.toml` 引用为 `ci.yml`；将 `README.md` 增量历史迁入 `CHANGELOG.md`，让 `README.md` 回归精炼的项目简介与上手指南。
- **进展（增量 198）**：已落地——`pyproject.toml` 引用修正为 `.github/workflows/ci.yml` 且机检钉住其命名的工作流文件真实存在；README「当前状态」段的逐增量编年（约 9.4k 字）原文逐字迁入新建 `CHANGELOG.md`、不追改口径，README 只保留当前状态摘要（机检限长）与诚实边界并链接 CHANGELOG，状态声称钉（真机 verdict/边界/测试计数）不变、仅增量号随本增量翻转。边界：CHANGELOG 只承接至增量 197 的编年原文，后续增量是否逐条追加由每轮汇报口径决定、未建自动生成；P3-1 至此走完，架构队列 P1–P3 全部落地，余项为产品定夺（同一 session_id 会话合并）与真跑/真机欠账。

---

## 三、经评估不采纳/保留现状的 1 项说明

- **关于「拖拽节流逻辑在 Python 和 C++ 各有一份」**：
  - 实时拖拽的 100ms 节流与防乱序场景门控**必须在 UE C++ 本地执行**（否则发出 HTTP 请求后才节流已无防抖意义）；Python 侧对应实现是**跨语言差分测试的黄金契约参照**，而非业务建筑规则双写。
  - **决策**：保留该差分契约设计，不合并删除，仅在架构文档中注明「实时交互防抖归 C++、Python 仅作契约镜像验证」。
