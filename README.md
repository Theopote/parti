# Parti — AI Architecture Plugin for Unreal Engine 5

> *Parti*：建筑学中指“形式之前的空间组织母题（Organizing Idea）”。
> Parti 不是市面上常见的“参数排列组合 PCG 插件”，而是一款面向 **Unreal Engine 5（Lumen + Nanite）** 的 AI 建筑设计插件：让 AI 像建筑师一样理解场地、规划体块原型与功能平面、运用全球建构风格语法，目标是输出可走入、可编辑、可烘焙为原生 Nanite 资产的单体建筑与建筑群（烘焙已扩至 ISM 构件纳入原生资产、灯光不进；2026-12-27 UE 5.8.4 真机二次复验 Nanite 烘焙成功，拔插件重开截图待补，见路线图证据表）。

> **当前状态（2026-12-31，增量 197）**：纲领 WP-1 → WP-12 已走完（总图细分/天际线/邻建感知/形体配方/屋顶/推拉契约/立面语法/13 套风格/材质绑定/四机位/室内深化/外部互通），Python 侧 1505 测试分片全过。UE 5.8.4 真机二次复验（2026-12-27）多项通过：三目标构建、邻建采光、四机位、六栋细分总图、sculpt、15 步撤销、Nanite 烘焙成功；CompiledGeometry 维持冻结走 Hybrid（诉求关闭）。AI 建筑师推理层：候选多方案推敲链同屏呈现、风格基因检索与冲突处置回执、自报绑场景差分均已落地；BYOK 真实 LLM 首跑已完成一次（DeepSeek，8 例意图 16/18、单体 7/7 无静默回退、总图 1 例当时按设计未咨询 LLM（具名 capability_gap，非回退；增量 135–137 起总图分支咨询 LLM 出 composition、逐栋走单体翻译出定制室内程序（逐栋失败具名回退模板）、求解器校验执行，真跑待 key）——首跑只证管道与纪律，不构成「像建筑师」的结论，扩例集 intent-set-v2-extended 已备并于 2026-12-29 晚真跑一次（16 例覆盖全部 12 基因风格/6 typology/2 总图、最坏 160 次、显式 opt-in；结果 1 例跑通、15 例读响应中途连接中断 IncompleteRead、随后 15 例重试同因全灭，增量 166 起该失败具名归 connection/incomplete_read 且三处传输层不再裸抛——扩例证据仍只有 1 例，不构成扩例结论，待网络稳定后由 Navi 定夺重跑），第二 provider 对照留档口径已备（增量 143：同集/同例/同封顶机检、维度并排不合成不宣布胜者、blocked 臂不记零分；真跑待第二家 key））。确定性美学检查（立面 run/深度平面/材料占比/首层比/压顶基座/入口线索/UV 模数/材料计数）只出具名警告、不作硬门槛、不合成总分；视觉评审花钱前先过确定性门控。诚实边界：WP-6 视口拖拽与 ghost 预览、推敲链面板、WP-9 材质绑定等 C++ 尚未编译进真机（增量 148–150 起实时拖拽节流、场景门与组合管线的 C++ 镜像已在宿主机编译并与 Python 契约差分测试一致，增量 151 已把管线接进 EdMode：MouseMove offer、due send_now、swap_scene 才换场景、松手 finish、Esc cancel 发 inverse 恢复、撤销按 drag 合并；但整段 C++ 未进 UE 编译、真机手感待验收，验收步骤已补入 docs/ue-acceptance-checklist.md 第 5 项；增量 153 起编译器优先加载插件母材质 M_Parti_ArchPBR/M_Parti_ArchGlass、缺失具名回退引擎材质，制作与验收步骤补入清单第 6 项；增量 154 起示范 kit 外部资产映射计划与用户自备 Megascans/Fab 路径机检已备、路径不编造、未映射逐名，映射真机验收步骤补入清单第 7 项；增量 156 起声明映射被消费进场景载荷、UE 编译器逐槽加载声明材质且失败具名回退 kit 起始参数，未映射逐槽具名；增量 157 起三条编译路径与 /v1/compile、/v1/masterplan、/v1/form/compile 三个端点接受 external_asset_mapping 声明、畸形映射在请求边界具名拒绝，不传时载荷不变；增量 158 起 UE 面板有多行映射文本框、发送前逐行具名校验、畸形整单拒绝不部分发送；增量 159 起 design-from-brief（/v1/design 与候选选定）同样接受映射并随快照/rollback 携带，并修复 158 总图请求映射附带错位到相机计划函数、总图静默丢映射的 bug，测试改为逐函数钉位置；增量 160 起 /v1/critique/apply 同样接受映射、候选 comparison 回执具名映射状态（未选定 declared_not_applied_awaiting_selection 不冒充已应用、选定后 declared_applied_on_selection_declared_only 且决策记录同步、缺席与空映射分列）；增量 161 起 /v1/form/sculpt 同样接受映射并随拖拽重编译携带（此前拖拽换场景会静默把外部材质回退到 kit 起始参数、端点还拒绝该字段），UE 客户端与 Actor 两条 sculpt 路径（单次/live）同法预校验附带，拖拽后映射保持的真机验收步已补入清单第 7 项第 6 步（增量 162）；增量 163 起 CLI 有 --external-asset-mapping 文件入口（面板同格式、畸形整单具名拒绝、无场景模式具名拒绝不静默忽略）；增量 164 起 OBJ/MTL 导出具名声明的外部资产路径（此前按 style 重建 kit、声明在文件边界静默消失），/v1/export/obj 接受映射透传；增量 165 起 UE 有 critique/apply 客户端（此前审查提案在呈现端被静默丢弃、确认门在编辑器里够不着）：提案逐条呈现不自动应用、面板确认按钮一次确认一条、未确认/未知 action/畸形 args 具名不发送、映射同法附带；增量 167 起端点字段注册表为单一事实源（28 条路由顶层字段、是否编译场景、external_asset_mapping 接受/不适用具名理由逐条登记，dispatch 新增路由未登记或 handler 自带字段表即测试红，封口 158–161 逐个入口静默丢映射的枚举不完备；审计另发现 /v1/export/drawings 嵌套 masterplan 体声明映射被静默忽略，现具名进图纸包 degradations，顶层字段仍具名拒绝）；增量 168 起 critique/apply 真机验收步补入清单第 8 项（未跑 critique 先点确认具名拒绝、bar/plain 两条提案逐条确认一次一条、停后端失败不推进序号可重试同一条、第二条从已应用基底出发不打回第一条、填映射时外部槽保持；明说后端为确定性审计、截屏未被视觉模型检查，通过只证呈现与确认链）；增量 169 起单体 style_id/typology 改由 LLM 在同一调用中决策并回执理由（此前在 LLM 调用前由关键词表/默认值解析，intent 风格/类型命中测的是关键词表而非模型选择）：目录与关键词先验供给模型，先验与决策不一致具名进 decision.style_typology_decision、锁定与显式偏好为硬约束不被覆盖，模型缺字段/给未知 id 具名保留先验不记功，换风格时先验风格基因未供给具名且自报不记功；假 provider 契约已验；2026-12-30 扩展集真跑复验两例转中、intent 38/39，但 5 例回退规则且留档未保存回退原因文本，增量 170 起畸形 parti_decision 只具名保留先验、不再拖垮整份 LLM program，eval honesty 逐例保存 fallback_reasons 原文，真跑再验待 key；增量 171 起 eval intent 逐 check 标注 credit_basis、汇总按归因分列，只有 llm_decision_applied 命中算模型选了风格/类型，先验/默认/被阻断/缺席畸形/回退/rule/总图先验命中分列不记 LLM 功，增量 171 前留档无归因不追改、169 前命中测的是关键词表/默认值）；增量 172 起嵌套对象字段同样入注册表为单一事实源（neighbors[]/site_context/recipe.nodes[]/captures[]/command payload 等逐条登记、解析点自带字段表或注册未执法即测试红，开放映射如 external_asset_mapping/geojson/degradations[] 具名说明为何不可枚举；审计发现 critique/apply 的 args 此前是三 action 并集表、不适用字段被静默忽略，现按 action 分列具名拒绝）；增量 173 起外部资产映射的「已应用」字段加 declared_only 后缀（applied_paths_declared_only、候选选定状态 declared_applied_on_selection_declared_only，回执 schema 升 v2，机检裸 applied 命名即红），名字本身不再能被读成已验证；增量 174 起 capability_gap 按码去重报条数+种类数（Mlin 2026-12-29 建议：此前 decision 只剩 detail 文本、GapKind 码被丢，总图真跑例原始计数 60 把同一缺口按栋重复计数；现每条 gap 经单一入口保留 {code, detail, scope} 结构化记录，汇总按 (code, detail) 去重且 scope 不入键，原始条数保留与旧留档可比、旧留档无码不追改，eval honesty 逐例与汇总分列原始/去重/逐码计数，跨例重复仍逐例计不隐藏多份 brief 撞同一堵墙）；增量 175 起连接截断率进账（12-29 晚扩例 15/16 例 IncompleteRead 此前无任何留档字段承载该比率，失败只埋在 connection 大类计数或 fallback_reasons 文本里，链路健康度无从跨跑比较；现留档带 connection_truncation：被截断例数与逐例证据——case error 归 incomplete_read 或 fallback_reasons 行带截断标记，该行同时含回退措辞、失败分类先命中 discipline 故截断标记单独扫——实际尝试 LLM 例数为分母、not-consulted-by-design 排除并单列，比率逐例非逐调用（一例至多五轮、总图轮至多九次调用，逐调用截断未记录）是链路问题下限，无尝试例比率 null 不是零，blocked 留档同形，第二 provider 对照并排带出且 175 前旧臂缺字段为 null 不读作零截断，旧留档不追算）；增量 176 起 LLM 选风格时目录逐风格带紧凑文化基因索引（基因名/维度/引擎能力，含 gap 警示；此前推翻关键词先验换风格时新风格基因在调用中以任何形式都未出现、只有先验风格全文），回执 style_typology_decision.gene_index 具名 index-only 不冒充全文，换风格后全文未供给与自报不记功不变、调用失败回退不消费索引具名，假 provider 契约已验、真跑待 key；增量 177 起总图 composition 的风格目录同法带紧凑基因索引（此前逐栋选 style_id 只有裸 id 列表、只有已解析风格基因全文，索引基因明说不算已供给、自报不记功，回执 decision.masterplan_style_catalogue 具名 index-only、回退固定 composition 不消费具名）；增量 178 起 typology 选择同法带目录知识（此前单体 parti_decision 与总图 composition 两处选 typology 都只有裸 id 列表、模型只能凭名字猜空间组织；现 typology_catalogue 单一事实源逐类型给空间构思/体量构成/开放空间/引擎限制——含 podium_tower 与 stepped_terrace 需 ≥2 层、o_courtyard 入口翼仅 1 层、院落过小具名等求解器实际行为，目录条目与求解器行为互钉防漂移；比例仍为求解器固定分数、目录只助选择不扩能力，回执 style_typology_decision.typology_catalogue 与 decision.masterplan_typology_catalogue 具名、回退不消费具名）；增量 179 起 bespoke 逐栋 parti_decision 处置上浮（此前逐栋选择/畸形错误只埋在 masterplan_building_programs 的 program_rows 里、与 composition 决定不一致时呈现端看不见；现逐栋 disposition 具名 agrees/disagrees/malformed/not_returned 与 differing_fields，不一致与畸形逐栋进 assumptions 带双方值与理由、同意与按指令省略只在回执计数、模板回退行不计入，composition 决定始终保留不被 bespoke 覆盖））；增量 180 起 bespoke 逐栋 gene_deepening_reports 同法处置上浮（此前只计数、声称原文与有效性被丢弃，报 gap 基因或该栋调用未供给的基因会静默消失；现逐栋按该栋实际供给的 partial 集与实际输出 program 分类 supplied_partial_uncredited/invalid_not_partial/invalid_not_supplied，原文与证据核对状态入 program_rows 的 gene_report_disposition，无效逐栋进 assumptions，重复/畸形具名不崩且 program 保留，汇总计数入回执；仍不记功、composition 通道仍为记功通道，不升级基因能力）；增量 181 起本地后端加请求守卫（外部审查建议、Navi 2026-12-30 采纳插队）：非回环 Host、外部 Origin、POST 非 application/json 均在分发前具名拒绝（403/415，此前只绑 127.0.0.1、网页可跨站 POST 改 LLM 设置），改 provider/base_url 而不给新 key 时旧 key 具名清除、不再随 /test 发往新端点，模型单改保留 key；UE 客户端本就发 application/json 且无 Origin 不受影响，增量 182 起后端有每次启动随机 token 鉴权（UE 面板启动后端时生成、经环境变量传子进程不入命令行/日志/回执，客户端每请求带 X-Parti-Token 且仅限回环地址，后端常数时间比较、缺失/不符 401 具名不回显；手动 CLI 启动未设 PARTI_BACKEND_TOKEN 时未鉴权具名进启动行与 /health 的 backend_auth=not_configured_named，不冒充已鉴权；C++ 未进 UE 编译、token 链路待真机验收）；增量 183 起面板下拉选项从后端读（外部审查建议：此前程序/体块/风格/总图布局/形体预设/屋顶六组列表在 C++ 写死、与后端注册表双写易漂移；现 /health 的 panel_options 由校验所用的同一注册表单一事实源供给，面板只保留具名离线默认单值、检查连接后替换并按值保留选择，被后端移除的选择具名重置、后端未提供某组列表具名保留默认，C++ 未进 UE 编译、待真机验收）；增量 184 起本地后端并发加锁（架构队列 P1-1：ThreadingHTTPServer 下会话表创建竞态可让两个线程各建一个同 id 会话、后者静默覆盖前者的锁定与历史，现会话表查找/创建持锁、每个 ArchitectSession 公开方法持本实例 RLock 串行——design_candidates/rollback 内部调 design 故用可重入锁，不同会话互不阻塞、/health 不受设计阻塞；Backend /v1/command 注册与处理同法串行；改 LLM 设置带新 key 时先清旧 key 再切 provider/base_url，并发设计不会把旧 key 配到新端点，短暂无 key 窗口具名回退）；增量 185 起 design() 拆流水线第一步（架构队列 P1-2：会话记忆携带——候选选择/提案上下文/回滚说明——逐字抽为 _carry_session_context 阶段函数，行为与措辞不变、接缝由测试钉住，增量 186 起第二步抽 disposition 回执段（场地策略 attach+增量 99/98/100 三回执，223 行逐字抽为 _build_disposition_receipts、LLM 跟踪本地量具名传入、无计算泄漏回 design()，实例锁装饰器仍在 design() 上由测试钉住），增量 187 起第三步抽收尾段（基因自审 critique/部分基因表达与自报回执/推敲链/版本与快照存储/设计日志，537 行逐字抽为 _finalize_design 并返回 DesignResult、实例锁仍在 design() 上由测试钉住），增量 188 起第四步抽单体规划求解编译分支（LLM 翻译或具名规则回退/typology 求解/混合编译逐字抽为 _plan_single_building、LLM 跟踪量具名 dict 返回、实例锁仍在 design() 上），增量 189 起第五步抽总图规划求解编译分支（LLM composition+逐栋 bespoke 程序或具名固定 composition、solve_masterplan 与混合编译逐字抽为 _plan_masterplan、跟踪量具名 dict 返回），design() 本体只剩流水线编排约 120 行）；增量 190 起面板状态同步去字符串化（架构队列 P1-3：此前 Tick 靠 LastStatusMessage 的 Compiled/Error: 前缀猜异步设计完成、改一句状态文案就可能让面板永远停在「正在规划」，且单体/总图与 FormRecipe 两条派发从不回镜像完成状态；现 Actor 带 EPartiAsyncDesignState 结构化枚举与代次计数——每条异步生成请求开启一代次、只有该代次的响应能写终局判定、同步换场景（直接 apply/live 拖拽 swap/撤销/清除）以 bump 代次具名取代，面板按枚举+代次等待，被取代或 Actor 消失具名停等不挂死，三条派发统一回镜像；C++ 未进 UE 编译、待真机验收）；增量 191 起跨模块私有导入收敛第一批（架构队列 P2-1：compiler 子包外 11 处跨模块 _private 导入——tools/plot_polygon/llm 的 dna_to_dict、validate_tool_call、is_simple_polygon、point_in_poly_inclusive、segment_crosses_open_rect、unknown_fields、parse_gaps、parse_gene_reports、string_field、urllib_transport 等——提升为公开名、旧下划线名保留别名，剩余 94 处全在 compiler 子包内与其 hybrid_compiler 门面、由 test_module_boundary 机检钉住基线，新增子包外私有导入即红；增量 192 起第二批收 compiler.types 的 10 个共享助手（ShellBuilder/pt_ue/build_metrics/validate_dna/rotate_xy/window_kit_tag/EPS/SLOT/validate_volume/DOOR_ROLES，45 处导入）提升为公开名、旧下划线名保留别名，剩余 49 处在 facades/roofs/site_works/typology_compiler 与门面、基线机检同步下调；增量 193 起第三批收 compiler.facades 的 11 个助手（emit_* 立面发射器/lattice_state/flush_lattice_state/trait_degradation/unconsumed_traits/LATTICE_KIND，31 处导入）提升为公开名、旧下划线名保留别名，剩余 18 处在 roofs/site_works/typology_compiler 与门面、基线机检同步下调；增量 194 起第四批收余 18 处（roofs 的 WP5_ROOFS/compile_curved_or_pitched_roof/compile_wp5_roof、site_works 的 emit_site_works、typology_compiler 的 compile_building_into）提升为公开名、旧下划线名保留别名，跨模块私有导入基线归零、机检钉住新增即红，P2-1 至此走完）；增量 195 起路由表合成第一步（架构队列 P2-2：13 条纯 body 处理 POST 路由收进声明式 POST_BODY_ROUTES 表、与字段注册表机检对齐且不得与 if/elif 双重分发，会话/设置/critique 等需实例状态的路由具名留待第二步，增量 196 起第二步落地：12 条需实例状态的 POST 路由收进 POST_CONTEXT_ROUTES、5 条 GET 路由收进 GET_ROUTES，实例状态经显式 _RouteContext 传入，三表并集与字段注册表机检对齐且 dispatch 内不再有 route 字面分支，P2-2 至此走完）；增量 197 起会话表生命周期统一（架构队列 P2-3 第一步：新增 SessionManager 承接 Backend tool session 与 HTTP architect session 两张表的表锁/原子创建/重复具名拒绝，并加会话数量上限 256 具名拒绝新会话而不静默淘汰活会话——此前两表数量均无上限、编造 session_id 可无限累积；两种会话状态未合并、显式注册与隐式创建语义差异保留）；拔插件重开截图与 WP-9 `.uasset` PBR 待真机验收；M1 仍未完成。逐项声称与证据等级见 [路线图与里程碑控制](docs/roadmap-and-milestones.md)，未验收项不算完成。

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

# 运行自动化测试套件（全量，1505 测试；分片跑亦可）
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
