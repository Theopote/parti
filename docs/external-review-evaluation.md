# 外部评审评估（增量 13，2026-12-25）

评审作者声明未读正文、仅凭目录清单与文件大小推断。先说总评：
**推断准确度出乎意料地高**——文件体量确实暴露了结构；但有几处
「缺失」其实已做（只是不在他预期的文件名下），也有两处推断错误。
逐项核实如下，处置分四类：本轮落地 / 登记队列 / 拒绝 / 推断错误。

## 一、核心分水岭：双端逻辑漂移——方向采纳，表述修正

评审最有价值的一条。核实：Python 端规则确实厚（style/openings/
solver/providers 均 >30KB），UE 草案里 PartiFacadeBuilder.h /
PartiRoofBuilder.h 的接口确实预设了 C++ 端再推导一遍排窗/屋顶
规则——这正是增量 7/10 已点名的漂移风险（安藤 WWR 双份硬编码
已漂移是实证）。**采纳单向链，写入 decisions**，但修正一处
概念混同：现有 BuildingPlan IR 是**语义层**（program/plan/
massing/facade/material），不是评审所说的「带绝对几何的中间
表示」。正确分工是三层：

```
意图 → Program + Style DNA（Agent/Solver 操作层）
     → BuildingPlan IR + Semantic Skeleton（语义层，Python 单一事实源）
     → Python 确定性编译 → CompiledGeometry 文档（绝对几何/材质槽/
        PolyGroup/顶点色规则/回执，待建）
     → UE PartiCore 薄编译器（只做 IR→DynamicMesh/ISM/材质/碰撞/回执）
```

推论：(1) C++ 草案中 Facade/Roof Builder 的**规则推导**定位降级
为「Python 契约的执行面」，S0 后按薄编译器重写接口，不再双写
规则；(2) 滑块实时预览走参数通道重编译（Python 或局部参数），
不为预览在 C++ 复刻规则；(3) CompiledGeometry 文档是真缺口，
登记队列（S0 准备并行项，因为它决定 PartiIRTypes.h 的形状）；
(4) solver 是否移植 C++ 的悬案（ue-plugin-plan S5）由此基本
定案：不移植，本地后端进程 + 薄编译器，S5 改为验证进程拉起与
往返延迟。

## 二、逐项判定表

| 评审项 | 核实 | 处置 |
|---|---|---|
| pyproject.toml / 入口点 | 真缺 | **落地**：零依赖声明 + `parti` 入口。锁文件拒绝——零依赖无可锁，引入 uv 工具链无收益 |
| pytest/ruff/mypy 配置 | 真缺 | 登记不做：套件是 stdlib unittest；没人跑的 linter 配置是装饰，CI 跑真套件优先 |
| schemas/ 跨端共享 Schema | 真缺 | **落地**：`parti/schemas.py` 从 dataclass 单一源导出 7 份带 `schema_version` 的 JSON Schema，漂移测试钉住 |
| presets/ 外部化 | 部分：预设硬编码 style.py 属实 | **落地（生成式）**：`presets/*.json` 由脚本从 PRESETS 导出、往返测试钉住；手写 JSON 双份维护正是要防的漂移。UE 热加载登记 S0 后 |
| .env.example | 真缺 | **落地**：只列变量名 |
| CI | 真缺 | **落地**：GitHub Actions 跑 unittest（含漂移守卫）；明示不编译 UE 草案 |
| .gitignore 仅 19 字节 | 属实 | **落地**：Python + .env + UE 产物 |
| scripts/ 同步插件到测试工程 | 真缺 | 部分落地：export 脚本已建；同步/软链接脚本依赖 Navi 机器路径，登记 S0 准备 |
| parti/ 六子包拆分 | 平铺属实，4 文件 >30KB 属实 | 登记队列不执行：18 文件平铺尚可导航，大拆分触碰全部 import 与测试、零功能收益；触发条件写明——模块数 >25 或 server 层落地时按其分工拆，`__init__` 再导出保兼容 |
| server/session+protocol | 部分已做：backend.py 已有会话隔离/有界快照/rollback/RFC6902 白名单 patch/未知点名拒绝（评审按 7.8KB 低估） | `protocol_version` **落地**（信封+后端拒绝未知版本）；心跳/断线恢复/任务取消登记（传输层不存在时先写是表演） |
| compile/preview 离线预览 | 部分已做：ASCII 平面（solver.render_ascii）+ ASCII 立面（openings.render_elevation）已覆盖终端肉眼检查 | SVG/OBJ 登记：价值承认，排在候选对比/图纸导出需求出现时，不为预览而预览 |
| planning/validation 独立校验 | 部分已做：solver.evaluate/score、openings 评估、massing 限值、compliance 工具已是结构化降级清单 | 登记：真缺的是统一 `violations[]` 聚合出口而非新校验逻辑，与 SiteContext/结构层一起做，避免第三套口径 |
| ai/trace 成本日志 | 部分已做：providers 回执含 usage/按价目表 cost、设计日志含 reason、评审费用预估 | jsonl 落盘登记：真实 provider 未连（冒烟需 key），先有真实数据再定日志格式 |
| UE 模块入口/.cpp/各 Builder/EdMode/UI/Nanite/Content | 全部真缺，评审清单基本准确 | 登记不新增：**S0 前停新增 C++ 草案**的既定纪律不变（增量 12）。薄编译器决策下 PartiIRTypes/ProtocolTypes 升为 S0 后第一批；SceneSensing 与 SiteContext 队列合并；Content 缺口已知（CanContainContent=false 明示） |
| tests conftest/fixtures | 真缺，重复手拼属实 | 登记：便宜但非 P0，与子包拆分同批 |
| test_*_v1 归并 | **推断错误**：v0 文件测基础不变量（放置/不重叠/确定性、schema 严格性），v1 测约束求解/六维度，是分工不是覆盖 | 拒绝归并：合并只会抹掉回归语义 |
| Mock WS 端到端状态机 | 部分：backend 测试已有分段覆盖 | **落地**：信封全程一轮 init→directive→critique→rollback 测试 |
| 跨端字段/枚举一致性断言 | 部分已做：test_ue_skeleton 钉命名/绕序/段方向/模块表 | 字段级断言登记 S0 后：草案头文件未编译、字段名是推测，现在断言等于把推测钉成契约 |
| docs/ws-protocol.md | 真缺 | **落地**：冻结现有信封/动作/会话/取消语义 |
| docs/scene-sensing.md | 真缺 | 登记与 SiteContext 同批：先有 SiteContext IR 再写感知序列化，避免返工 |
| P0→P1→P2 顺序 | 与现有队列大体一致 | 采纳 P0 本轮；P1 真机闭环即 S0（需 Navi 机器+版本定夺，不变）；P2 登记 |

## 三、评审没看到的（正文里已有，目录看不出）

降级出声/回执纪律、冲突提案不静默仲裁、总分拒绝、密钥按供应商
绑定、代数丢弃计数、机位偏离回执——这些是 Parti 的验收地基，
评审的工程清单应建在其上而非替代。反过来评审提醒对了三件我们
欠的：跨端契约要机器可读（schemas）、协议要版本号、工程文件
（pyproject/CI/gitignore）不该等到打包时才补。
