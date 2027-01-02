# Parti — AI Architecture Plugin for Unreal Engine 5

> *Parti*：建筑学中指“形式之前的空间组织母题（Organizing Idea）”。
> Parti 不是市面上常见的“参数排列组合 PCG 插件”，而是一款面向 **Unreal Engine 5（Lumen + Nanite）** 的 AI 建筑设计插件：让 AI 像建筑师一样理解场地、规划体块原型与功能平面、运用全球建构风格语法，目标是输出可走入、可编辑、可烘焙为原生 Nanite 资产的单体建筑与建筑群（烘焙含 ISM、灯光不进；拔插件重开截图待补）。

> **当前状态（2027-01-02，增量 262）**：纲领 WP-1 → WP-12 已走完，Python 侧 1801 测试分片全过。UE 5.8.4 真机二次复验多项通过（含 Nanite 烘焙成功）；CompiledGeometry 维持冻结走 Hybrid（诉求关闭）。BYOK 真实 LLM 首跑已完成一次（DeepSeek，单体 7/7 无静默回退、总图 1 例当时按设计未咨询 LLM；扩展集两例转中、5 例回退修复后 DeepSeek 同集重跑已于 2026-12-31 定论关闭：16/16 consulted、silent_fallback 0、原 5 例 fallback_reasons 逐例为空、intent 38/39，单次真跑边界）——真跑只证管道与纪律，不构成「像建筑师」的结论，第二 provider 已同集真跑零回退。确定性美学检查只出具名警告、不合成总分。诚实边界：WP-6 拖拽、面板状态枚举、WP-9 材质绑定等 C++ 尚未编译进真机（宿主机差分契约已验），拔插件重开截图待补、验收清单第 5–10 项待逐项 verdict，M1 仍未完成；session_id 合并待定夺；增量 224 起 LLM 契约带房间 floor、模型决定楼层分配（此前恒在首层；省略=首层、非法值与跨层邻接具名拒绝）；增量 225 起契约带 stair_core、模型决定核心锚边（anchor 必填、空对象不冒充已选）；增量 226 起基因自报证据补第八面 stair_core（省略核心引述具名不符）；增量 227/228/230/232 起 composition 可声明密度/层级/室内/廊道与退界检查（省略未声明）、229 bespoke refit 具名、231 回执并列声明与实际（233 预写判据；234 输出上限显式 8192、截断具名 output_truncated、回退原因原文进 assumptions；235 探针打分接线；236 探针集接 BYOK 运行器封顶 120；237 工具截断具名；238 critique 表面严格化；239 工具 schema 与校验边界对齐；240–246 入口畸形具名拒绝；247 修探针槽位楼梯核心崩溃具名适配；248 许可证 Apache-2.0；249 九通道探针真跑补齐（66/120+子集 20/36，density/declared-vs-actual 已验）；250 Host 白名单确认；251 状态只读视图；252 逐栋 footprint 声明；253/254 footprint 探针判据预写并真跑 10/18（两例各 3/4 超锚区钳制具名；255 courtyard 锚区再分配、256 street/hillside 同法、257 三布局复跑判据预写封顶 27、258 接 BYOK 运行选择、259 三布局真跑抓到占地误读场地、修复复跑山地钳制率 0、合院 2/4 钳制、街区 layout 两跑选合院未达成、260 合院纵深预算告知、261 街区 layout 先验供给 composition 校验、262 三布局同判据复跑合院/街区达成山地行深超预算钳制 4/5 并补山地/街区预算告知））；BYOK 封顶 115/230/138/27 次，eval 留档记账非质量。逐增量编年见 [CHANGELOG.md](CHANGELOG.md)，逐项声称与证据等级见 [路线图与里程碑控制](docs/roadmap-and-milestones.md)，未验收项不算完成。

---

## 核心架构（v2）

```mermaid
flowchart LR
    U[建筑师: 自然语言 Brief / 视口操作] --> L0[L0: AI 建筑师大脑<br/>BYOK LLM / 确定性规划<br/>元素锁定 · 快照回滚]
    L0 --> L1[L1: 总图与建筑群<br/>2.5D UE地形采样 · 轴线 · 广场]
    L1 --> L2[L2: 6 大建筑原型与平面求解<br/>bar/l_wing/u_courtyard/o_courtyard<br/>podium_tower/stepped_terrace]
    L2 --> L3[L3: 全球建构风格 DNA<br/>13套预设 · 举折/拱券/百叶/柱网]
    L3 --> L4[L4: 三通道混合编译 v2<br/>Shells + Sweeps + ISM Kits + 2D SVG]
    L4 --> UE[UE 5.8 双模块插件<br/>PartiCore 薄编译器 + PartiEditor Studio<br/>一键烘焙原生 Nanite StaticMesh]
```

### 不可妥协的设计铁律
* **单向薄编译器**：Python 是唯一建筑逻辑事实源，UE C++（`PartiCore`）只负责高效执行网格/扫掠/ISM/材质，绝不双写规则。
* **降级必须出声（No Silent Degradation）**：面积不足、邻接未满足、坡地落差过大、风格特征未支持，全部作为具名 `Degradation` 写入回执。
* **非破坏性协同设计（Element Locking）**：用户锁定的风格、体块或房间在后续 AI 迭代中强制保留，绝不悄悄覆盖。
* **原生资产交付（目标，未全达成）**：烘焙为纯 UE 原生 `Nanite StaticMesh + ISM`、卸载插件后关卡完好——ISM 已纳入原生烘焙（`57bc3db`）、灯光仍不进烘焙；2026-12-27 真机二次复验 Nanite 烘焙成功，拔插件重开截图待补，不声称卸载已验证。
* **密钥隔离（已真机编译验证）**：UE 编辑器面板内 BYOK 配置 OpenAI 兼容 / Gemini / Anthropic API Key（掩码输入、不写入项目）；转发由 `PartiEditor` 的 `FPartiLlmSettingsClient` 直达本机后端，`PartiCore`（Runtime）源码零密钥引用（`tests/test_byok_boundary.py` 钉住）；2026-12-26 UE 5.8 真机构建通过（见路线图证据表）。

---

## 核心文档导航

* **[终局架构总纲（Chief Architect Master Blueprint）](docs/master-blueprint.md)**：最高技术宪法——战略定调（总图规划 → 形体塑形 → 造型与全球风格 → 室内后置）、强依赖分层 DAG、遗留层冻结政策与 PR 审查清单。
* **[可执行开发路线图（WP-1 → WP-12）](docs/execution-roadmap.md)**：面向开发者的 4 阶段 12 个工作包施工清单（精确到目标、涉及文件、验收标准与禁止事项）。
* **[v2 总体架构设计](docs/architecture-v2.md)**：5 层正交架构、坐标系与绕序铁律、三通道 `HybridCompiledScene v2` 契约、全球风格建构模型。
* **[开发者指南](docs/developer-guide.md)**：仓库结构、日常开发与测试命令、扩展新风格/新原型、绑定 Quixel Megascans / Fab 资产包、HTTP API 参考。
* **[路线图与里程碑控制](docs/roadmap-and-milestones.md)**：M1 → M4 阶段目标、硬性验收标准与禁止事项（Anti-Patterns）。
* **[核心扩展契约](docs/extension-contracts.md)**：6 大可插拔扩展点（Typology / StyleDNA / HybridScene / TectonicKit / BYOK LLM / Scene Sensing）的正式接口规范。
* **[架构决策记录](docs/decisions.md)**：从早期原型到 v2 架构的每一条架构取舍记录（UE 编译声称的证据状态见路线图）。
* **[风格文化基因](docs/style-genes/chinese.md)**：中式（第一站）、[京都町家](docs/style-genes/kyoto-machiya.md)（第二站）、[古典](docs/style-genes/classical.md)（第三站）、[清水混凝土](docs/style-genes/ando-concrete.md)（第四站）、[地中海/托斯卡纳](docs/style-genes/mediterranean-villa.md)（第五站）、[北欧木屋](docs/style-genes/nordic-timber.md)（第六站）、[高技派](docs/style-genes/high-tech.md)（第七站，预设序最后一站）各 12 条基因（原理/做法/禁忌/变体/AI 调用/引擎边界），gene_brief 已接入 LLM 规划提示词并在 decision 中留痕；无基因集的风格明说不借用。
* **[UE 真机验收清单](docs/ue-acceptance-checklist.md)**：构建日志、插件加载、Nanite 烘焙与卸载、CompiledGeometry 四例对账的真机验收步骤、通过判据与证据留存（2026-12-26 验收用，12-27 二次复验 verdict 已回填路线图）。
* **[LLM 总图规划](docs/masterplan-llm.md)**：总图分支咨询 LLM 出 layout+composition 意图、确定性求解器校验执行，失败具名回退固定 composition；每栋室内程序逐栋走单体 LLM 翻译定制、逐栋失败具名回退示例模板。
* **[BYOK LLM 真跑手册](docs/byok-llm-runbook.md)**：就绪检查、调用/费用封顶、失败分类与留档格式；key 只经环境变量、绝不入仓，无 key 整单 blocked 不拿假 provider 冒充。
* **[推敲过程可见](docs/deliberation-trace.md)** 与 **[60 秒演示脚本](docs/demo-script.md)**：parti 草图→候选与落选→场地体量→立面基因→降级假设五阶段同屏，评估分列不合成总分。
* **[确定性美学检查](docs/aesthetic-checks.md)** 与 **[视觉评审](docs/visual-review.md)**：阈值 opt-in 具名警告不作硬门槛、L1–L4 只作标签、确定性先行 VLM 门控、分维度评级锚点不出合并分。
* **[形体编译与推拉](docs/form-compiler.md)**：FormRecipe 组合形体、WP-6 sculpt 手柄/拖拽/ghost 预览契约（C++ 未编译未进真机）。
* **[评测 harness](docs/eval-harness.md)**：固定意图集五维度分列（意图/约束/基因/迭代/候选/场地），rule 与 llm 永不混标。

---

## 快速上手（Python + UE 5.8）

### 1. 运行 Python 端与本地后端
```powershell
# 启动本机 HTTP 后端（严格绑定 127.0.0.1:18765，零外部依赖）
python -m parti --serve 18765

# 终端快速体验单体原型 + 全球风格 + 三通道编译
python -m parti house --typology u_courtyard --style neo_chinese --hybrid

# 终端快速体验多栋建筑群（总图）
python -m parti --masterplan courtyard_complex --style mediterranean_villa

# 运行自动化测试套件（全量，1801 测试；分片跑亦可）
python -m unittest discover -s tests
```

### 2. 编译并安装到 Unreal Engine 5.8 项目
```powershell
python scripts/sync_ue_plugin.py `
  --ue "C:\Program Files\Epic Games\UE_5.8" `
  --project "C:\Users\navib\OneDrive\文档\Unreal Projects\我的项目"
```
打开 UE 5.8 编辑器后，点击 **`窗口 (Window) -> Parti Architect Studio`** 即可开始设计：
* 在 **Settings (LLM BYOK)** 区域填写你的 API Key、Base URL 与模型（或直接使用内置离线确定性规划器）；
* 输入自然语言 Brief（如 `24x20米南向新中式两层合院别墅`），实时生成建筑、切换 13 套全球风格预设（12 套有风格传统 + plain 基准）、查看 2D 建筑平面图 SVG、生成建筑群，并把生成结果烘焙为原生 Nanite 资产（构建/加载与 Nanite 烘焙已真机通过，拔插件重开截图待补，见 verdict）。

## 许可证

本仓库（代码与文档，含 `docs/style-genes/` 风格文化基因文档）以 [Apache License 2.0](LICENSE) 发布。Parti 名称与商标保留，不随许可证授予（Apache-2.0 第 6 条）；使用本仓库代码的衍生项目请勿以 Parti 名称发布。将来 Fab 商店包如发布，另行适用 Fab Standard License，不改变本仓库的 Apache-2.0 授权。
