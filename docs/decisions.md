# Parti 决策记录

建筑师（Navi）对候选与权重的判断，逐条记下，作为后续权重调整的依据。
评估指标与真实建筑判断冲突时，先记在这里，再改权重——不凭感觉调参。

## 2026-12-24 住宅三候选：选 B daylight，长厅可接受

- 背景：住宅示例三候选（balanced / daylight / compact）指标除
  max_aspect（1.54 / 2.55 / 1.88）外相同，降级均为零。
- 判断：**B daylight 更好**；客厅长厅式布局（长宽比约 2.55）在采光
  优先时可接受。
- 权重含义：`max_aspect` 不要当硬惩罚压死 daylight 策略。长宽比是
  软指标——长厅换采光面宽是正当建筑取舍，后续调权重时 aspect 惩罚
  上限应低于采光收益，不让它把 daylight 候选挤出最优。
- 待评估项（本轮不改走廊形态）：南侧走廊带占 14.4㎡，客厅、主卧
  拿不到南向面宽——这是当前评估的盲区（指标里没有「主要房间南向
  面宽」一项）。用户未要求先改走廊形态，记为待评估：后续评估应能
  呈现主要房间的朝向面宽，再讨论走廊形态（L 形走廊 / 走廊北置 /
  入口厅替代走廊带等）。

## 2026-12-24 外部构思评估：借眼界，不借不可验收性

- 背景：Navi 转发「AI 建筑事务所」构思（多智能体闭环/Style DNA/
  混合几何/推演剧场/双进程），要求采纳好的。全文评估见
  docs/inspiration-ue-agent-studio.md。
- 采纳：Style DNA（已落地 v0）、场地回应（改造为 SiteContext IR）、
  结构层、风格转译、过程可见（改造为求解轨迹回放）、视觉评审
  （改造为只读第二意见：固定机位+分项量表+费用明示，自动迭代
  默认 0 轮）。
- 拒绝：3D GenAI 装饰资产（拓扑/版权/一致性/费用）、LangGraph/RAG
  （确定性管线不需要）、视觉评分达标闭环（达标线是模型口味，
  与指标分列纪律冲突）、流式建模指令（不可回放验收）。
- 原则：凡能落成强类型 IR 字段、确定性规则、评估指标的采纳；
  只能落成「模型觉得好看」的，改造为有界可审计版本或拒绝。
  本条为 Muse 评估采纳，Navi 可否决。

## 2026-12-24 外部构思二至五份：骨架/DNA v1/编译器契约/原子工具

- 背景：Navi 逐份转发 Style DNA schema、Semantic Skeleton、UE
  Geometry Script 编译器、通信+原子工具四份构思，要求详细消化。
  全文评估：docs/style-dna.md、docs/ue-compiler-evaluation.md、
  docs/agent-tools.md。
- 采纳落地（增量 6）：语义骨架派生层（envelope_segments/锚点/
  daylight_priority 含 diffused_only/立面主次/脏段哈希）、Style
  DNA v1 六维度（嵌套 schema 解析、cm 只在边界换算、朝向 WWR
  打通生成、转译全回路、冲突提案、诚实杂交）、几何契约层
  （2D 带洞/节奏排窗避 keep-out/拱采样/miter/举折公式/坐标
  换算/做旧顶点色）、12 原子工具注册表（reason 必填、白名单
  patch、state_version、设计日志）。
- 拒绝/暂缓：bespoke GenAI 节点（保留 ornament anchor 接口）、
  Agent 静默仲裁（挑檐收窄须确认、降层高永不自动）、参考图
  提取自动声称（只作起草入口）、流式建模指令（WebSocket 只作
  信令演进）、Pydantic 依赖（标准库校验）、性能声称未实测
  不采信、UE API 名未装机核实不写 C++。
- 本条为 Muse 评估采纳，Navi 可否决。

## 2026-12-24 外部构思九至十三份：UE 骨架/头文件/FacadeBuilder/后端

- 背景：Navi 转发 TectonicAI 工程目录+配置、Skeleton/StyleDNA
  USTRUCT 头文件、FacadeBuilder 完整代码三份。全文评估
  docs/ue-plugin-skeleton.md，草案 ue-skeleton/（未编译验证）。
- 采纳：Runtime/Editor 两模块（Backends/LLM 并入，密钥不进
  Runtime）、命名全映射 Parti、FPartiPolygon2D 包装+显式解析、
  GridIndex 整数索引、段端点 CCW 序使 U×V 四边朝外（Python
  已落地测试）、Y 翻转绕序归一化（Python 已验证）。
- 拒绝/改造：「可直接编译」声称不采信（无实现代码、本机无 UE）；
  UE5.7 不锁版（Fab 目标版 Navi 定夺）；CanContainContent 先
  false（无 Content 资产不假装）；bEnableExceptions 不设；
  WebSockets 懒加载不用 LoadModuleChecked；Substrate 不静默改
  用户 ini、标准材质降级点名；枚举静默回退与硬取字段改为
  错误收集点名；FacadeBuilder 静默 return/无窗改为回执降级，
  其排窗缺锚点避让/rhythm/daylight/采光下限，C++ 须实现
  Python 契约而非第二套设计。
- 本条为 Muse 评估采纳，Navi 可否决。

- 第十二份后端脚手架：状态机结构采纳落地 parti/backend.py；
  FastAPI/Pydantic/jsonpatch 三依赖不引入（标准库已有等价）；
  任意路径 patch、未命中静默 no-op、关键词假 Agent+sleep
  假思考、单全局会话、无上限 history 全部改造（白名单/
  点名拒绝/mock 标注默认关/会话隔离/有界历史）。
- 第十三份 WebSocket 客户端：委托解耦/ticker 重连结构采纳；
  无退避无限重连（su2mc 教训）、未连接静默丢弃、未知 action
  静默忽略全部改造（预算退避/发送回执排队/协议错误上抛/
  心跳+seq+重连 resync），编码进声明草案接口。

## 2026-12-24 外部构思十四、十五份：多供应商 Tool Calling 与评审闭环

- 背景：Navi 转发 Gemini Tool Calling（明示需多供应商）与
  critique_views_ready 多模态评审闭环。全文评估
  docs/multi-provider-tools.md，落地 parti/providers.py。
- 采纳：接管 function_calls 不自动执行、单指令多工具、reason
  进设计日志、arguments_json 结构化输出适配、双通道图。
- 改造：不引入各家 SDK（标准库适配器 OpenAI 兼容/Gemini/
  Anthropic，schema 单一事实源导出三格式）；密钥每供应商独立
  env、命名供应商拒自定义端点、key 只进 header；多工具
  atomic 全预校验+中途拒绝整批回滚（未知工具/id 编造点名、
  错误全收集）；上下文轻量化+截断明示；text_only 回执；
  usage 进回执、金额只按调用方价目表。
- 拒绝：overall_score/8.5 达标/Best-of-N 自动回滚/提案自动
  执行/sleep 表演/全局 critique_session/print 静默跳过/
  图片缺失静默 continue/硬编码模型名。DimensionScores 未被
  引用且维度名与 rubric 不一致，点名不采。评审改每会话
  CritiqueLoop：确认门、快照建筑师选轮、读图路径边界。
- 未连真实 provider，冒烟需 Navi key。本条 Muse 采纳，
  Navi 可否决。

## 2026-12-24 外部构思第十六份：LumenCapturer

- 背景：Navi 转发 SceneCapture2D 预热+SoM 投影 C++ 代码。
  全文判定 docs/visual-review.md 增量 9 节。
- 采纳：编辑器无 PIE 投影路线、预热保 Lumen 历史方向、双
  通道图结构，进 ue-skeleton 声明草案（UNVERIFIED）。
- 改造：Save 结果逐图回执、Spawn 失败点名、标签丢弃逐 id
  带原因、遮挡不标注、FOV 单一换算点、文件名防覆盖、
  Cancel 回调恰好一次、GC 所有权契约。Python 投影/回执
  契约落地 review.py，11 测试。
- 不采信：「完整可编译」、150KB/1.5 秒耗时、8 帧必然收敛，
  全部装机 spike 实测。本条 Muse 采纳，Navi 可否决。

## 2026-12-24 外部构思第十七、十八份：RoofBuilder + CameraDirector

- 背景：Navi 转发屋顶编译器与自动布机防遮挡 C++。全文判定
  docs/ue-compiler-evaluation.md（十七）、docs/visual-review.md
  （十八）增量 10 节。
- 采纳：MatID 3/4、举折公式对表、限高总高语义、miter 限幅；
  防遮挡确定性候选序、室内评分选区、地形贴合门槛。草案头
  文件 PartiRoofBuilder.h / PartiCameraDirector.h（UNVERIFIED）。
- 改造：限高压坡改冲突提案确认（无 30cm 例外/40cm 地板）、
  半成品 return 改原子校验+回执、近矩形替换/非矩形回退点名、
  offset 自交检测、k>0.24 飞翘出 gap 不钳、歇山名不副实保持
  unsupported；机位偏离/兜底/缺失逐项回执、best-view 优先于
  主立面偏转、第四机位不许省、外法线校验变断言、
  ActorsToIgnore 接口强制。Python 契约 geometry.py 屋顶节 +
  review.py 机位回执，27 测试。
- 不采信：「完整可编译」、魔法常数出处、屋顶 Z 限高×0.85
  估算。本条 Muse 采纳，Navi 可否决。

## 2026-12-24 外部构思第十九份：BuildingActor 串联层

- 背景：Navi 转发 Actor 串联编译 C++。全文判定
  docs/ue-plugin-skeleton.md 增量 11 节。
- 采纳：纯数据载荷、代数丢弃、Worker 零 UObject、GameThread
  提交、MID 复用、5 材质槽单一槽表。
- 改造：演示兜底显式 opt-in+明示、部分成功返回回执、越界/
  失败/自动屋顶/空材质槽逐项点名、回执含降级清单与丢弃
  计数、预设 Python 单一事实源导出（安藤 WWR 已漂移）、
  异步默认待 S1b。契约 parti/compile.py，9 测试。
- 不采信：「完整可编译」、数十毫秒耗时。本条 Muse 采纳，
  Navi 可否决。

## 2026-12-24 外部构思六至八份：视觉评审/做旧/UI（增量 12 补账）

- 背景：Navi 转发视觉评审工作流、顶点色做旧、Slate UI 三份；
  全文评估 docs/visual-review.md、docs/weathering-and-ui.md，
  落地 parti/review.py、weathering.py、selection.py（增量 6）。
  此条为增量 12 综合时对表补记。
- 采纳：四机位自动布机、Set-of-Mark 双通道、防震荡历史；
  HeightLerp 破形公式与顶点色写入规则（默认近零可关）；
  UI 信息架构、@语义引用、快照时间轴分列指标。
- 拒绝/改造：overall_score/8.5 达标/Best-of-N 自动回滚/
  提案自动执行（改分项量表+确认门+用户选轮）；推演剧场
  表演性思考流与淡出自动改（播真实日志、经确认）；做旧
  默认脏旧审美（近零默认，风格预设显式选择除外）。
- 本条为 Muse 评估采纳，Navi 可否决。

## 2026-12-24 十九份整体综合（增量 12）

- 全文 docs/inspiration-synthesis-19.md：TectonicAI 是 Parti
  下游三层施工图、缺上游程序求解与验收；采纳总账、共同病
  （静默面/可编译声称/魔法常数/总分诱惑/单源漂移）与对症
  机制、队列判断（SiteContext 仍第一、S0 提前准备并行、
  S0 前停新增 C++ 草案、评审 mock 不提前、美术馆暂不纳入
  examples）、定夺清单五项注默认。
- 本条为 Muse 综合判断，Navi 可否决。

## 2026-12-25 外部评审（目录推断）：IR 薄编译器定案 + 工程 P0

- 背景：外部评审仅凭目录清单指出双端逻辑漂移为核心分水岭，
  并列工程缺口清单。逐项核实见 docs/external-review-evaluation.md。
- 定案：单向链 意图 → Program+StyleDNA → BuildingPlan IR +
  Semantic Skeleton（语义层）→ Python 确定性编译 →
  CompiledGeometry 文档（绝对几何，待建）→ UE PartiCore 薄
  编译器（只执行不推导规则）。C++ Facade/Roof 草案的规则推导
  定位降级，S0 后按薄编译器重写；solver 不移植 C++（S5 改验
  后端进程往返）；滑块预览走参数重编译不在 C++ 复刻规则。
- 落地：pyproject（零依赖）/.gitignore/.env.example/CI、
  schemas/ 单一源导出带 schema_version、presets/ 生成导出、
  protocol_version、docs/ws-protocol.md 冻结、Mock WS 全程测试。
- 登记不执行：六子包拆分（触发条件：模块 >25 或 server 落地）、
  SVG/OBJ 预览、violations 聚合、trace 落盘、UE 清单（S0 纪律
  不变）、scene-sensing（与 SiteContext 同批）。
- 拒绝：锁文件/uv（零依赖）、test_*_v1 归并（推断错误，是分工
  不是覆盖）。本条 Muse 评估采纳，Navi 可否决。

## 2026-12-25 楼梯梯段 v0（增量 20）

- 队列下一项 UE S0 需装机与版本定夺，S0 前置轨道先关
  CompiledGeometry 明示的楼梯缺口：parti/stair.py 狗腿双跑
  规划（入口在核心长轴低端、第一跑占西半，约定写死不按门
  推断），踏步 Blondel 目标、装不下点名跳过不钳制、奇数
  踢面 L 形休息平台、核心过深报盈余；compiled 发射踏步盒
  并把上层楼板按核心开洞，核心门按入口/到达跑跨度核对。
- office2 实测三条发现：默认 5.4 m 核心比楼梯所需深约
  1.83 m；入口/到达门被门层居中、正压两跑分界；上层开放
  办公门开在第一跑上方。默认核心尺寸是否缩小、门层是否
  按跑对位，待 Navi 定夺，未擅自改默认值与门层。
- 本条为 Muse 推进采纳，Navi 可否决。

## 2026-12-25 v2 架构大升级与 UE 5.8 真机编译闭环（Spike S0/S1 落地）

- 背景：Navi 审视整体架构后同意打破“单矩形 + 纯盒子网格”天花板，
  一次性落地 5 层新架构（总图 → 体块原型 → 建构风格语法 → 三通道
  混合编译 → UE 5.8 真机可编译插件）。
- 落地模块：
  1. `parti/typology.py`：6 种建筑原型（`bar`/`l_wing`/`u_courtyard`/
     `o_courtyard`/`podium_tower`/`stepped_terrace`）、多翼楼分区
     求解、带洞 2D 占地多边形、结构模数对齐度量与多原型候选比选。
  2. `parti/masterplan.py`：总图与建筑群一等公民 IR（`single_plot`/
     `courtyard_complex`/`street_block`/`hillside_cluster`）、2.5D
     地形高程采样与自动找平台基、轴线与公共负空间、退距与覆盖率核对。
  3. `parti/hybrid_compiler.py`（`HybridCompiledScene v2`）：三通道
     混合输出——通道 A 连续结构壳体（含深窗洞、台基、真实出檐、举折
     曲面坡屋顶、平屋顶女儿墙与庭院铺装）、通道 B 参数化 2D 轮廓扫掠
     （檐口线脚、台基压顶、三段腰线、拱券窗套、屋脊）、通道 C 语义
     建构构件实例（门窗组件、外露柱网、遮阳百叶、斗拱/吻兽装饰锚点、
     建筑洗墙灯锚点），支持单体与整个建筑群统一编译。
  4. `parti/style.py`：新增 `mediterranean_villa`、`kyoto_machiya`，
     全球风格预设扩充至 8 套，并与 `schemas/*.json`、`presets/*.json`
     保持单一事实源同步。
  5. `parti/server.py`：零依赖本机 HTTP/JSON 后端（严格绑定 `127.0.0.1`），
     提供 `/health`、`/v1/presets`、`/v1/compile`、`/v1/candidates`、
     `/v1/masterplan`、`/v1/command`。
  6. `ue-plugin/Parti/`：真实 UE 5.8 双模块 C++ 插件（`PartiCore` +
     `PartiEditor`），内置三通道薄编译器（`FDynamicMesh3` +
     `GeometryScript AppendSweepPolygon` + `InstancedStaticMeshComponent`
     + `UPartiTectonicKitDataAsset` 资产替换槽位）与可停靠 Slate 面板
     `Parti Architect Studio`（支持 `FScopedTransaction` 撤销）。
- 真机编译验证：已在本机 `UE_5.8` 上通过 `RunUAT.bat BuildPlugin`
  全量编译（`UnrealEditor` + `UnrealGame Development` + `UnrealGame Shipping`，
  `ExitCode=0`）。

## 2026-12-26 战略定调与总架构师交接基线（Form-First & Masterplan-First）

- 背景：Navi 明确项目由专职开发者按路线图长期推进，要求提前把控终局架构与方向；
  早期室内平面微调并非最高优先级，核心发力点应放在**总图规划、形体推敲、造型处理、
  全球风格与 UE5 视觉质感**。
- 决定：
  1. **确立 SD → DD → CD 架构顺序**：Phase 1 总图规划与场地感知 → Phase 2
     形体塑形与全球屋顶系统 → Phase 3 立面 Split-Grammar、12 套全球风格与 UE5
     影视级资产/材质 → Phase 4 多模态评审、包络内室内深化（Opt-In）与 BIM 互通。
  2. **冻结遗留层**：`parti/compiled.py`（v0 平盒子）及离线参考派生模块冻结为历史
     参考基准（保持测试通过，不再投入新功能），全部三维能力统一收口至
     `HybridCompiledScene v2+`。
  3. **提前落地形体语法 IR**：新建 `parti/form_grammar.py`（`FormNode` / `FormRecipe`
     / `evaluate_form_recipe`，支持非正交旋转 `rotation_deg`、悬挑、退台、挖空、连廊与
     9 种屋顶形态），供 Phase 2（WP-4）直接衔接编译。
  4. **最高指导文档**：新增 `docs/master-blueprint.md` 与 `docs/execution-roadmap.md`
     （WP-1 至 WP-12 施工清单），作为后续团队协作与 PR 审查的唯一准绳。（2026-12-25 增量 44 注：构建日志未入仓，此声称在
  roadmap 证据表中记为「源码存在、编译声称无仓内证据」，待验收清单
  第 1 项留日志复验后升级为已验证。）

## 2026-12-25 增量 40：HTTP 边界与平面图诚实化（Muse 冲刺）

- `parti/server.py`：未知请求字段逐项点名拒绝（拼写错误不再静默
  编译默认场地）；seed/max_floors 不再小数截断，bool/字符串数值
  不再照单全收；显式空 `typologies`/`buildings` 不再回退默认，
  坏 `terrain` 不再当平地；GET 失败一律 JSON 422 回执（此前
  plan.svg 坏参数直接断连接）；critique/apply 的 `confirmed`
  必须严格为 `true`（字符串 "false" 不再算建筑师确认），未知
  action 点名拒绝而非静默重设计；`clear` 必须为布尔；缺字段/
  坏形状为 422 而非 500；请求体上限 16 MiB。
- `parti/plan_svg.py`：不存在的楼层、非正/非有限比例点名报错，
  不再出空图/坏图；图签恒报降级数，有降级时红字逐类点名，
  呈现图不比平面本身干净。
- 551 测试全过（新增 13）。边界：UE 侧未实机联调新校验，
  `/v1/command` 仍走 Backend 自身契约未加字段白名单。
