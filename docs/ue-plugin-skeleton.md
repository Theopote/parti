# UE 插件工程骨架 — 评估（第九、十份构思）

2026-12-24，Navi 转发第九份（UE5.7 插件 TectonicAI 工程目录 +
「可直接编译」配置）与第十份（第 1 周 C++ 头文件 Skeleton/StyleDNA
USTRUCT + JSON 解析工具）。本机无 UE、无法编译：本文做评估与契约
落地，草案文件在 `ue-skeleton/`，**全部标注 UNVERIFIED，未编译
验证**；模块名/API 名以装机后引擎头文件为准（spike S0 首项）。
一致性由 tests/test_ue_skeleton.py 对表（草案 ↔ 本文 ↔ Python
契约），测试通过只证明三者一致，不证明能编译。

## 总判定

目录结构与 Runtime/Editor 拆分方向采纳；「放入 Plugins 右键重新
生成工程文件即可编译」**拒绝采信**——源构思只有目录清单和配置，
没有任何 .h/.cpp 实现（连模块入口 IMPLEMENT_MODULE 都没有），
配置本身也未经任何引擎验证。UE5.7 版本声称同样未验证：我们未
定版（既有计划按 5.8 装机假设写），Fab 目标版本是 Navi 的定夺，
草案 uplugin 不写 EngineVersion 锁版，S0 先定装机版本再谈矩阵。

## 命名映射（项目已定名 Parti）

TectonicAI 只是外部构思名，全部映射，不留双名：

| 外部构思 | Parti | | 外部构思 | Parti |
|---|---|---|---|---|
| TectonicAI 插件 | Parti | | TectonicEdMode/Toolkit | PartiEdMode/Toolkit |
| TectonicCore (Runtime) | PartiCore | | TectonicSemanticBrushTool | PartiSemanticBrushTool |
| TectonicEditor (Editor) | PartiEditor | | TectonicCameraDirector | PartiCameraDirector |
| TectonicSkeletonTypes | PartiSkeletonTypes | | TectonicLumenCapturer | PartiLumenCapturer |
| TectonicStyleDNATypes | PartiStyleDNATypes | | STectonicInspector | SPartiInspector |
| TectonicDesignAsset | PartiDesignAsset | | STectonicTheaterOverlay | SPartiTheaterOverlay |
| TectonicCompiler/*Builder | PartiCompiler/*Builder | | TectonicNaniteBaker | PartiNaniteBaker |
| TectonicWebSocketClient | PartiWebSocketClient | | M_Tectonic_Master | M_Parti_Master |
| TectonicBuildingActor | PartiBuildingActor | | StyleDNA_AndoConcrete.json | 预设 ando_concrete 导出 |
| FTectonicPolygon2D | FPartiPolygon2D | | StyleDNA_NeoChineseTang.json | 预设 neo_chinese 导出 |

预设 JSON 不手写第二份：由 Python PRESETS 导出生成，单一事实源；
导出器等 Content 资产排期时再做。

## 模块合并：四模块计划 × 两模块骨架

既有计划 PartiCore/Editor/Backends/LLM，外部骨架 Core/Editor 两
模块。合并判定：**M1 先两模块**，Backends/LLM 不单独成模块——

- PartiCore (Runtime)：IR/骨架/StyleDNA 类型、JSON 解析（唯一
  换算点）、几何编译核心（带洞拉伸等 FDynamicMesh3 构建）、
  WebSocket 信令客户端。求解器移植与否未定（Python 核心是事实
  源；C++ 移植 vs 本地后端进程，S0/S5 定），不在骨架里预设。
- PartiEditor (Editor)：Slate 面板、EdMode/笔刷、抓图、Nanite
  烘焙与资产暂存晋升、LLM BYOK 客户端。LLM 放 Editor 不放
  Runtime：密钥处理不进游戏包。Backends 的烘焙/装配是编辑器
  操作，归 Editor；纯网格构建归 Core。
- 后续若编译时间或打包边界需要，再拆 PartiBackends/PartiLLM；
  现在拆是为不存在的代码付模块税。

生成物落原生 Actor/Component、卸载不破关卡（既有纪律不变）。

## uplugin / Build.cs 逐项判定

草案：ue-skeleton/Parti.uplugin、Source/PartiCore/PartiCore.Build.cs、
Source/PartiEditor/PartiEditor.Build.cs。差异与理由：

- CanContainContent：外部 true → 草案 **false**。我们没有
  Content 资产（见下清单），声明有内容是假的；资产落地再改。
- VersionName 0.1.0-mvp → 0.0.1-draft-unverified；IsExperimental
  true。诚实标注优先于好看。
- 插件依赖 GeometryScripting：保留待 S0 核实插件真实名。
  ModelingToolsEditorMode（正文又写 MeshModelingToolsEditorMode，
  **源构思内名称不一致**）：草案**不声明**——是否真需要建模模式
  插件未证明，强行启用重型编辑器插件是侵入；S0 查引擎插件表
  后按需加。
- PartiCore 公开依赖 Core/CoreUObject/Engine（必需）、
  GeometryCore/GeometryFramework（几何核心，S0 核实类归属）。
  DynamicMesh（外部列）：**存疑**，与 GeometryCore 是否重叠、
  模块是否存在未核实，草案省略，S0 证明存在且需要再加。
  GeometryScriptingCore：计划直用 GeometryCore，暂缓，S1 需要
  再加（少一层封装是第四份已采纳的路线）。
- PartiCore 私有依赖 Json/JsonUtilities（必需）、WebSockets
  （信令演进，懒加载）、HTTP（抓图上传/LLM）。MeshDescription/
  StaticMeshDescription/MeshConversion 移到 PartiEditor：烘焙是
  编辑器操作，不进 Runtime。
- PartiEditor 私有依赖 Slate/SlateCore/InputCore（必需）、
  UnrealEd（FScopedTransaction）、LevelEditor（视口 overlay）、
  EditorFramework（UEdMode 基类，S0 核实）、ToolMenus、Projects
  （插件路径）、InteractiveToolsFramework/
  EditorInteractiveToolsFramework（语义笔刷，S0 核实）、
  ImageWrapper（抓图编码）、GeometryScriptingEditor（烘焙，
  S0 核实）、AssetTools/AssetRegistry（资产晋升）。
  RenderCore/RHI（外部列）：省略，SceneCapture 在 Engine，
  抓图实现证明需要再加。
- bEnableExceptions=false（外部）：**不采纳**。注释称「后台线程
  安全」是错的——异常模式是 ABI/工程设置，与线程安全无关；
  擅自改会与宿主工程其他模块不一致。保持默认。
- LoadingPhase Editor=PostEngineInit：保留草案，EdMode 注册
  时机 S0 验证。
- WebSockets 预加载（外部：StartupModule 里 LoadModuleChecked
  防空指针）：**改造**。LoadModuleChecked 加载失败是崩溃不是
  防崩；且 Runtime 启动预加载让所有游戏包付费。改为首次连接
  时懒加载 + 检查结果 + 失败点名出声（信令不可用不拖垮生成）。

## Substrate 开关的侵入性

外部要求宿主项目 DefaultEngine.ini 写 r.Substrate=True（键名/
格式未装机核实）。这是改用户整个工程的渲染管线：影响既有材质、
性能与观感，需重启，Fab 用户大概率拒绝。判定：

- 插件**永不静默改用户 ini**。检测 Substrate 状态；开则用
  Substrate 分层主材质，关则降级标准材质（顶点色遮罩 +
  HeightLerp 破形在传统材质同样成立，见 weathering 契约），
  降级在回执里点名。
- 提供显式 opt-in 按钮（说明代价：全工程渲染变更+重启）才写
  ini，且写前备份、写后回执。做旧默认近零，降级路径的视觉
  损失本来就小——这正是默认克制的回报。

## Content 资产：没有的清单（不假装有）

| 资产 | 状态 | 替代/排期 |
|---|---|---|
| M_Parti_Master.uasset（Substrate 主材质） | 不存在 | S2 在编辑器里建；参数契约已在 weathering 文档 |
| 标准材质降级版 .uasset | 不存在 | 同上，与 Substrate 版成对 |
| NoiseTextures（水渍/青苔/崩裂噪点图） | 不存在 | 先用材质 Noise 节点程序化；不够再由 Python 生成 PNG 入仓 |
| Icon128.png | 不存在 | Fab 上架前补；开发期用默认图标，不阻塞 |
| Fonts 矢量图标字体 | 不做 | 用引擎字体+单色图标，避免字体授权与体积 |
| Presets StyleDNA JSON | 不手写 | Python PRESETS 导出，单一事实源 |

## 第十份：头文件与解析契约判定

草案头文件（声明级，无 .cpp，故意）：ue-skeleton/Source/
PartiCore/Public/Data/PartiSkeletonTypes.h、PartiStyleDNATypes.h、
PartiJsonParser.h。UHT 不支持嵌套 TArray、FJsonObjectConverter
映射不了 [[x,y]] 故包装 FPartiPolygon2D + 显式解析——采纳，
这是真约束（S0 仍需核实 UHT 细节）。

字段对表（Python IR/StyleDNA v1/skeleton 派生层为准）：

- 外部缺、契约已补进草案头文件：site 语义（north/ground/
  access/best_view/noise，未知用 bHas* 不编造）、privacy_level、
  double_height、cantilever_edges、roof role/max_ridge、
  tripartite/symmetry_bias/rhythm_pattern/palette/lighting/
  ornament_nodes（无 prompt 字段，GenAI 拒绝不变）、
  unsupported_traits（不许解析时丢弃）、content_hash（脏段
  diff）、adjacent_use、WWR 四向（外部只有三向，补 west，
  -1=未设明示）。
- 第 1 周可缺、已记账：Cores（楼梯核 footprint，Python 有、
  头文件暂缺，多层 UE 工作前补 FPartiCore）；era/climate 等
  描述性 meta（无生成效应，不进 C++ 契约， stated）。
- GridIndexX/Y 整数索引替代 grid_ref 字符串：采纳（C++ 侧
  类型安全），但解析期必须范围校验、越界点名；字符串 ref
  留 Python 侧标签。
- Function 自由 FName → EPartiRoomUse 枚举（镜像 RoomUse）：
  自由字符串会让未知功能静默穿过；未知值是解析错误。
- double vs float：草案全 double（UE5 FVector 本就是 double；
  厘米量级 float 精度其实够，但与 FVector2D 一致少转换，
  S0 按真实类型核对）。
- cm 入内存与 IR 米制双轨：纪律不变——JSON/IR 米制右手，
  解析器是唯一换算点（米→厘米、Y 取反），其余文件禁止换算；
  字段名带 Cm 后缀防混。
- 静默回退（外部：未知枚举→South/FlatParapet、缺字段
  Get*Field 硬取崩溃）：**拒绝**，与不静默纪律正面冲突。
  草案解析器改为错误收集（FPartiParseResult：Errors 逐条
  「路径: 原因」+ Warnings 点名未知额外字段），镜像
  parti/llm.py 严格解析；墙段层底标高自动匹配保留但必须
  校验 floor 存在、匹配不上点名。
- Y 翻转绕序：采纳并已在 Python 验证——geometry.signed_area /
  to_ue_polygon_cm，翻转反转绕序、解析期归一化恢复，测试钉住
  （tests/test_ue_skeleton.py）；C++ SlabBuilder 三角化前再查
  orientation，纵深防御。

## Spike 顺序更新（合并进 ue-plugin-plan.md）

S0 扩为：定装机 UE 版本（Fab 目标版 Navi 定夺）→ 空两模块
插件真编译 → 对照引擎头文件/插件表核实全部模块名与插件名
（GeometryCore/GeometryFramework/DynamicMesh 是否存在、
GeometryScripting/ModelingTools 插件真名、EditorFramework/
ITF 模块名）→ UHT 对草案头文件的真实报错清单。S0 不过，
后面 spike 的 API 假设全部作废重排。新增 S2b：Substrate
检测+标准材质降级路径实测。余序不变：S1 带洞拉伸 → S1b
线程 → S2 烘焙/Lumen/材质 → S3 ISM 对照 → S4 预览闭环 →
S5 LLM → S6 PCG。

## 第十一份：FacadeBuilder 完整代码判定

声称「完整可编译」**不采信**：本机无 UE，API 名（FExtrudeMesh
字段、MeshTransforms、DynamicMeshEditor、PlanarPolygon 生成器、
AddHole/Reverse 语义）全部未装机核实，S1 对照头文件逐个验。
代码不整体搬入；只留映射命名后的声明草案
ue-skeleton/Source/PartiCore/Public/Compiler/PartiFacadeBuilder.h，
且接口改造为带回执（FPartiBuildReceipt）。

与 Python 契约（geometry.layout_wall_windows / openings）对照，
C++ 版缺失清单——这些不是「以后优化」，是契约已有、C++ 必须实现：

- 不避 semantic_anchors（主入口会被窗洞压住）与柱位 keep-out；
- 无 rhythm_pattern 排布（只有面积均分跨数）；
- 无 daylight_priority/privacy（仓储墙照样开窗、展厅漫射光
  不触发遮阳，与骨架语义脱钩）；
- 无采光下限（WWR 目标低就整墙无窗，采光房间静默变暗）；
  ServiceBack×0.35、Clamp 0.78 等魔法系数无出处、无回执；
- 窗台 90/过梁 60 写死，不读 StyleDNA 的 sill/height。

静默失败三处，全部拒绝：宽高 <10cm 静默 return、WWR<0.05
静默无窗、WinW<40/WinH<60 静默无窗。改造：每处进回执
Degradations 点名（段 id + 原因 + 达成/目标 WWR 并列）。

段方向契约（本轮钉死）：外部代码 W=U×V 且提示「方向反了改
V×U」——根源是段端点顺序未定义。Python start_m/end_m 是
openings 约定（沿 +x/+y 递增），该约定下 U×V 只在南/东朝外、
北/西朝内，照抄会把北/西墙挤进建筑内部。契约改为导出端点
绕 footprint CCW 序（南 W→E、东 S→N、北 E→W、西 N→S），
U×V 四边皆朝外；parti.skeleton.segment_endpoints_m +
outward_normal 已落地并测试钉住，C++ 不得自行猜方向。

其余差距：UV=(U+W)/100 在转角/洞口侧壁接缝处不连续（世界尺度
对齐声称打折，S2 实测接缝）；逐顶点 UV/Color 无锐边分裂时
B 通道「转角磨损」只是左右 15cm 二值带、法线被 QuickCompute
抹平，与第七份锐边宣称差距明示——要么分裂顶点，要么不宣称；
玻璃单面片法线朝向与双面材质未定（S2 定，室内向外看机位
会直接暴露）；百叶单位立方体 100cm 缩放约定可采纳为 ISM
契约，但实例数/间距与 shading 字段的对应、ISM vs HISM 仍
S3 对照实测，不预设。MatID 1 墙 2 玻璃、局部 UVW 三层结构、
拱窗采样、洞 CW 绕序与 Python 契约一致，采纳。

## 第十二份：Python 后端 MVP 脚手架判定

FastAPI+WebSocket+Pydantic+jsonpatch 脚手架：结构（信封/状态机/
快照回滚/工具执行）采纳，三依赖**不引入**——信封校验、严格工具
边界、白名单 patch diff 核心已有（tools.py），为脚手架加三依赖
违反纯标准库纪律；真要服务器时在核心外包一层可选隔离层。
落地为 parti/backend.py 状态机原型（标准库、传输无关）+ 测试。

与现有对照：5 工具是 12 工具注册表的子集（层高/体块/锚点在
注册表里是 gap/implemented 分列，脚手架把它们当已实现是假的）；
预设只有 ando/tang 两份部分字段，Parti 已有六预设全字段，
不另起 presets 文件。逐项改造：

- patch 点分路径 setdefault 任意写 → 白名单路径 + patch 后
  重校验（已有）；diff 只出白名单 replace，其余走全量快照。
- 目标未命中静默 no-op 仍 commit 空 patch → 点名拒绝；
  未知 session/action 同样点名，不隐式建会话。
- sculpt 直接换外轮廓无校验（自交/退台语义未定义）、层高
  重算屋顶层 floor0 处理含糊 → 两工具在注册表保持 gap，
  校验与语义定清前不假装执行。
- 关键词模拟 Agent + sleep 假思考 → mock 默认关、开启后每份
  回执标 mock_agent、无假思考流；回执是真实工具结果。
- 单全局 manager → 按 session_id 隔离；history 无上限 →
  上限 50、淘汰版本记录在案、回滚不到点名。
- 无鉴权 127.0.0.1:8765 → 本模块不开 socket；未来服务器层
  默认绑本地、非本地暴露前必须加鉴权，边界明示不假设安全。
- critique_views_ready 占位 → capability_gap 出声，不假装
  已评审。

## 第十三份：WebSocket 客户端判定

结构采纳（非 UObject + TSharedFromThis/TWeakPtr 防野指针、
FTSTicker 重连不依赖 WorldTimer、多播委托解耦）；「完整可编译」
不采信，API 名 S0/S1 核实；只留声明草案
ue-skeleton/Source/PartiCore/Public/Network/PartiWebSocketClient.h，
且把修正编码进接口。差异清单：

- 重连固定 3 秒无退避无上限 → su2mc 教训原样重演（自维持忙碌
  环）。改为预算 8 次 + 指数退避 1→30 秒 + 连接状态委托驱动
  UI 指示灯；耗尽后停并呈现，不无限重试。
- 未连接发送只打日志丢弃 → 用户指令丢失不可见，拒绝。发送
  返回 Sent/Queued/Rejected：离线排队、重连 flush、队列满
  点名拒绝并呈现待发数。
- 未知 action 静默忽略、解析失败只日志 → OnProtocolError
  委托上抛（协议漂移要当场看见，不是查日志考古）。
- 无心跳/无确认/无版本对齐 → 信封加 seq + state_version，
  patch 乱序由接收端点名拒绝；ticker 心跳、漏 pong 走同一
  有预算重连；重连后 OnResyncRequired 触发 owner 重发
  init_session 带 last known version，后端对齐或拒绝——
  「重连后谁同步状态」在契约里有主。
- AsShared 契约：Connect 前对象必须已被 TSharedPtr 持有，
  写进头文件注释与工厂约定，栈上创建即崩的坑明示。
- clean 关闭不重连、Disconnect 停重连清委托：采纳。
  绑定示例三步（应用 patch/FScopedTransaction/后台重编译）
  未实现部分仍是 spike 工作，不因注释存在算完成。

## 第十九份：BuildingActor 串联层（增量 11）

Actor 把骨架/风格 JSON 编译成 DynamicMesh+百叶 ISM+MID 的完整
C++。**可编译与「数十毫秒」耗时不采信**，只留声明草案
`ue-skeleton/.../Actors/PartiBuildingActor.h`（UNVERIFIED）；
回执契约 `parti/compile.py`，测试 `tests/test_compile_receipt.py`。

采纳结构：CompiledResult 纯数据载荷、代数计数丢弃过期异步
结果、Worker 按值拷贝零 UObject、GameThread 提交、MID 复用、
PolyGroup→SemanticId 反查与语义包围盒（笔刷/批注共用）、
5 材质槽 0 楼板 1 墙 2 玻璃 3 屋面 4 Trim（与立面/屋顶契约
拼成单一槽表，compile.py MATERIAL_SLOTS 为源）。

静默面逐项改造（本份问题最集中）：

- 解析失败保留旧/演示数据只打 Warning、文件不存在静默演示
  兜底——用户以为加载成功、看着美术馆演示。改
  `resolve_data_source`：请求文件不存在是可见错误，演示兜底
  须显式 opt-in 且回执/UI 明示 data_source=demo。
- ApplyJsonStrings 部分成功返回 true——改返回回执，部分成功
  是降级清单不是布尔。
- 柱 GridIndex 越界 continue、楼板多边形失败 return、屋顶
  兜底 roof_auto（限高+500cm 编造）不报、材质槽 nullptr
  静默——逐项进回执 degradations；roof_auto 须写明假设的
  限高，编造的限高不许冒充骨架事实。
- 编译回执只有耗时——回执以回执纪律为准：降级清单、代数、
  丢弃的过期结果计数（GenerationGuard，丢弃也计数出声）、
  数据来源、材质槽绑定表，耗时只是其中一项且须实测。
- 演示骨架与双预设硬编码进 Actor：数值已漂移（安藤南向 WWR
  外部 0.35，style.py 无逐向 WWR、总比 0.18；唐风挑檐 1.8/
  举折 0.18/南 0.48 与 neo_chinese 一致，ID 命名不同）。
  预设与演示数据由 Python 单一事实源导出，C++ 不重打一份。
- bUseAsyncCompile 默认 false 同步卡 GameThread——线程 spike
  S1b 验证所有权后默认异步，同步是显式调试选择。
- 百叶 ISM 无碰撞与防遮挡射线交互：射线须忽略百叶或计入
  遮挡，二选一写进布机契约，不留给现场发现。
- JsonParser 提醒属实且已在契约内：roof_zones 未读、
  shading enabled 硬编码 true 误启——解析错误全收集、字段
  缺失点名（增量 7），不靠提醒清单。
- 验收「拖入关卡点按钮看日志」不够：验收看回执（降级清单
  为空或逐项可解释）+ 视口实物，日志不是证据。
