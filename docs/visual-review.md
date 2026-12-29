# 视觉评审 Agent 工作流 — 评估（第六份构思）

2026-12-24，Navi 转发第六份：语义自动布机 → Set-of-Mark 视觉 ID
锚定 → 结构化挑刺补丁 → 收敛防震荡。对照既定纪律（只读第二
意见：固定机位、分项量表、费用明示、自动迭代默认 0 轮）评估，
落地 `parti/review.py` 契约原型。

## 采纳：自动布机与 Set-of-Mark（确定性、可测）

- **四机位算法采纳**并已在 Python 实现（plan_cameras，从骨架
  派生）：主入口人视点（锚点法线外推 D=max(12,H×1.4)、偏 15°
  两点透视、高 1.65m、看 0.35H、35mm）、鸟瞰（best_view 偏 35°、
  俯 32.5°、距离按约 70% 画面占比、50mm；best_view 未知时用
  入口边并出声说明，不编造场地事实）、室内向外（最大 daylight
  high 空间质心+1.6m、24mm）、立面特写（primary 最大墙法线
  外推 8m、85mm）。机位是几何，几何可测——这正是它与「模型
  觉得好看」的分界。
- **Set-of-Mark 双通道采纳**：纯净图+语义 ID 标注图并排，批注
  必须指向骨架 mark id（wall segment/zone/column/roof），
  schema 校验拒绝「那边那面墙」式无锚批注。像素→ID 映射把
  评审意见变成可执行、可审计的对象引用。
- **防震荡历史注入采纳**：同工具同目标反向微调被标记
  （review_oscillation），须显式确认；MAX_ROUNDS=3 上限保留。
- **避坑项进 spike 清单**：LineTrace 遮挡避让、Lumen 预热
  6–8 帧再读像素、异步 JPG——都是 UE 侧实现细节，未实测，
  S5/评审 spike 时验证帧数与延迟，不采信为事实。

## 改造：评分、达标与回滚

- **overall_score / pass_threshold 8.5：拒绝**，schema 按名拒绝。
  视觉模型美学总分无真值、跨模型/版本漂移、同图重评方差未知；
  「迭代到 8.5 达标」是把抽卡换成更贵的抽卡，且达标线是模型
  口味。与 Parti 分列不合成总分纪律正面冲突，不因构思写得
  详细就破例。
- **dimension_scores 分项保留**：固定量表六维（入口仪式感/立面
  韵律/体块场地衔接/采光感/比例/材质协调），逐项 0–10，
  不合成、不设通过线。早停条件改为：合规检查无新增降级 +
  用户确认，而不是分数达标。
- **Best-of-N 按 score 回滚：改造为快照保留+用户选轮**。每轮
  state_version 快照都在，用户看分项与批注选轮次；模型分数
  不替用户做设计决定。回滚机制本身（版本快照）已在 tools 层。
- **proposed_tool_calls 自动执行：拒绝**。提案先过注册表校验
  （工具存在、reason 必填、拒绝类工具不可提案），回执给用户
  确认后才 execute_tool。UE 先渲染批注框 2 秒再自动执行——
  批注可视化采纳（推演回放），自动执行不采纳：2 秒倒计时
  不是确认。

## 费用明示

4 机位 × 双图 × 3 轮 = 24 次视觉调用（estimate_review_cost
事前算清并封顶轮次）。BYOK 下是用户真金白银；单价是 provider
事实，Parti 只报次数不编价格。无 key 路径不受影响：评审是
可选第二意见，不是核心体验门槛。

## 本轮落地

`parti/review.py`：plan_cameras 四机位派生、mark_targets、
estimate_review_cost、parse_critique 严格 schema（总分按名拒绝、
无锚批注拒绝、提案校验）、check_oscillation。测试
tests/test_review.py。UE 侧渲染/投影/预热进 spike，未实测。

## 第十六份：LumenCapturer 代码判定（增量 9）

外部构思第十六份给出 SceneCapture2D 8 帧预热+SoM 投影的
「完整可编译」C++。判定：结构采纳进草案
（ue-skeleton/.../Capture/PartiLumenCapturer.h，声明 only，
UNVERIFIED），代码不采纳、声称不采信——本机无 UE，
bAlwaysPersistRenderingState、SCS_FinalToneCurveHDR、
GetViewProjectionMatrix、ProjectWorldToScreen、Canvas 绘制、
ImageWrapper 等 API 名与「720p 单张约 150KB、3 机位 1.5 秒」
耗时全部装机 spike 实测后才算事实。编辑器无 PIE 不用
PlayerController 投影、预热保 Lumen 历史两个要点方向采纳，
帧数是待测参数不是常数。

失败静默面逐项改造（编码进草案接口+Python 契约）：

- **Save 返回值不查、路径照样进结果**：最重。存盘失败时评审
  拿到不存在的文件路径。改每图 bCleanSaved/bSoMSaved+Error，
  Python validate_capture_results 校验回执（路径不是存盘证明）。
- **Spawn 失败/组件为空**：源代码直接解引用。改整批点名错误
  结束，不静默空结果。
- **标签静默丢弃**：背后/画面外/安全区过滤全部 continue，
  评审会以为构件不存在。改 DroppedLabels 逐 id 带原因返回；
  Python project_marks 同契约，降级逐条点名。
- **被墙挡住仍标注**：无深度遮挡测试，背立面标签画在正立面
  图上误导评审。改 occluded 状态：UE 侧深度/LineTrace 判定，
  被遮挡不画、点名出声。
- **标签重叠**：源代码无处理，密集墙段标签互相覆盖。spike
  时定避让/聚合策略，未定前在回执里报重叠数，不假装可读。
- **FOV 硬编码 60°**：与 plan_cameras 四焦段（24/35/50/85mm
  → 水平 FOV 约 73.7/54.4/39.6/23.9°）无一对应。改单一换算点
  focal_to_hfov_deg，请求带 HorizontalFovDegrees。
- **时间戳秒级文件名**：同机位同秒重抓覆盖上一轮图，评审
  对照失效。改轮次+机位+内容哈希命名。
- **ReadPixels 同步读**：卡主线程，与 Async 命名不符。spike
  实测卡顿，异步读回或明示同步代价，二选一不含糊。
- **CaptureSource HDR + RGBA8 RT**：搭配是否截断/色调映射
  重复，spike 对照实测，不预设正确。
- **Cancel 后回调不触发**：调用方无限等待。改 Completed/
  Cancelled 恰好触发其一、恰好一次，编码进接口注释。
- **GC 保护**：UPROPERTY 持有为契约，AddToRoot 不替代所有者。

Python 落地：review.py 新增 focal_to_hfov_deg、project_marks
（visible/behind/out_of_frame/edge_clipped/occluded 五状态，
非 visible 逐条降级点名）、validate_capture_results；
tests/test_capture_contract.py 11 测试。费用口径不变：
4 机位×双图×轮次，抓图本身不产生视觉调用费。

## 第十八份：CameraDirector（增量 10）

自动布机+LineTrace 防遮挡的完整 C++。**可编译不采信**，只留
声明草案 `ue-skeleton/.../PartiCameraDirector.h`（UNVERIFIED）；
回执契约进 `parti/review.py`，测试 `tests/test_camera_receipt.py`。

与四机位契约对表：人视点（锚点外法线偏 15°、D=max(12,H×1.4)、
看 0.35H、35mm）、鸟瞰（偏 35° 俯 32°、50mm）、室内（质心
+1.6m、24mm）公式与 plan_cameras 一致，采纳。差异三处点名：
**缺 facade_detail_crop 第四机位**（85mm 特写不许省，评审证据
少一类）；鸟瞰改主立面偏转、不用 best_view_dir——与既有
「best view 未知即 stated fallback」冲突，改回 best-view 优先；
移轴/垂直矫正未做，列 gap 不假装。FOV 换算走
focal_to_hfov_deg 单一换算点（增量 9），鸟瞰系数是可调质量
参数、spike 实测构图再定，不写死为事实。

采纳的工程：防遮挡确定性候选序（小角度 yaw 备选→最远无遮挡
距离退化+缓冲）、室内球扫横移避让、地形贴合（法线/落差门槛）、
质心面积加权、标签点位结构。

静默面逐项改造：

- Bounds 无效 `return` 空数组无回执——`validate_camera_plan`
  逐机位点名缺失，空计划必须说话。
- 兜底选墙三级、室内评分选空间、退化机位、地形贴合失败、
  横移失败、GetLevelElevation 未找到回地坪——全部不报，评审
  不知道机位已偏离标准。改 `adjust_camera`：每次偏离带理由
  记录在机位 adjustments + 计划降级，评审回执写明哪张证据
  来自挪过的机位。
- 外法线双重校验（Orientation 映射+包围盒中心向量、dot 0.35
  切换判据）：段方向 CCW 契约增量 7 已钉死（U×V 四边朝外），
  校验应变**断言报警**而非猜——双判据切换恰好掩盖契约破裂。
  Y 翻转在坐标换算一处处理，不在布机层再猜一次。
- 评分魔法权重（High10/Diffused6/Low2+关联墙3+scenic8+
  main4）：标注约定非测量，进 review.py 命名常数；
  `choose_interior_zone` 选中与分数进回执，非 high 采光兜底
  点名。屋顶 Z 取限高×0.85 估算不采——高度来自 massing
  真值，估算值进布机是编造场地事实。
- 标签点位：楼板标签取「最南边中点」实现取的是顶点非边中点，
  点名修正；墙/屋顶标签点位与 project_marks 契约一致，
  遮挡标签不画且点名（增量 9）。
- ActorsToIgnore 靠用户记得填、漏填建筑自遮挡误判——接口
  强制必填参数，无默认空表；TraceChannel 同理。

## 增量 34：critique_pipeline 静默回退诚实化（2026-12-25）

确定性评审（`parti/critique_pipeline.py`，`POST /v1/critique`）此前
有四处静默：未知 `style_id` 静默换成 plain 还照常提案换新中式；
未知 typology 一律报「多体量 strong」；degradations 只消费 3 个
kind、其余（含 no_daylight、stair_unreachable）被丢弃且场地维度
声称连 spacing 都干净；传入截图只计数、不说明确定性审计根本没看
图。现全部出声：未知风格/原型点名并降为 needs_attention（未知
风格不发 switch_style 提案，先修 id）；采光维度消费 no_daylight，
流线维度消费 adjacency/unreachable/stair_missing/
stair_unreachable/room_missing，未被任何维度消费的 kind 在
degradation_notes 逐项计数列为未评审（不是干净）；畸形条目计数
点名；截图明示 NOT inspected、缺 image_path 与未知机位名点名。
边界不变：仍是确定性审计、未接视觉模型，五维分列不合成总分，
提案仍须人工确认。测试 tests/test_critique_pipeline.py（12 个）。

## 增量 54：critique 风格维度接入基因自评（2026-12-26）

确定性评审的 `style_tectonic_fidelity` 此前只看预设字段
（roof/eave/shading）就报 `strong`——neo_chinese 明明有
2 条 gap、8 条 partial 基因（回廊/灰空间、彩画/藻井做不出），
自评却说满分，是过声称。现该维度对风格的文化基因集
（`parti.style_genes`，七站已齐）做自评：expressed / partial /
gap 分列计数，gap 基因逐条点名（id+中文名），报告新增结构化
`gene_audit`（style_id/gene_set/三列条目，gap 条目带 gap_note）
供 AI 建筑师与面板消费；有 gap 的风格最高 `acceptable`，
expressed 为 0 时 `needs_attention`，全 expressed 才 `strong`。
关键区分：gap 基因是引擎能力缺口，换风格/换种子提案关不掉，
所以不发假提案、只点名（notes 明示）；设计选择类发现
（bar→院落、plain→新中式、流线→换种子）仍走确认门提案。
`plain` 无基因集（设计如此、不借用）与未知 style_id 分别以
`gene_set: null` / `gene_audit: null` 明示，不冒充已审。
同类项目对照：Archistar×Forma 的生成—评估—排名回路
（https://www.archistar.ai/blog/archistar-3d-generative-design/）
采纳其「生成后立即评估反馈」形态，拒绝其排名/合成分数
（Parti 五维分列、基因三列分列，不合成总分）；其评估对象是
法规/环境指标，Parti 补的是文化基因表达度这一维。
边界：仍是确定性审计、未接视觉模型；基因 capability 是
引擎现状标注，不是本方案的实测表达度——同一风格不同方案
的基因表达差异要等几何层能逐基因检测后才谈得上。
测试 tests/test_critique_pipeline.py（17 个，旧 strong 断言
按设计翻转为 acceptable 并注明归因）。

## 增量 130：确定性先行 VLM 门控（2026-12-28）

外部美学文件采纳清单第 2 条落地为 `visual_review_gate`
（`parti/review.py`，schema `parti-visual-review-gate-v1`）：BYOK
视觉评审花钱之前先跑确定性立面检查（增量 124–129），已具名的
硬伤不再烧 VLM 调用去重新发现。采纳的是**顺序与花费决定**，
拒绝原链的自动 patch、服务端重算总分与未校准硬门槛。

- 阈值只来自调用方声明或 StyleDNA 声明字段（`max_materials`/
  `preferred_entry_cue`，逐键 provenance 具名，调用方同键覆盖）；
  什么都没声明则只测量、放行，不发明一条线来拦。
- 有具名警告默认 `blocked_deterministic_warnings_named`：
  `vision_calls_planned: 0` 并明说省下几次调用；调用方显式
  `proceed_despite_warnings=True` 才放行且 override 记录在案，
  警告仍逐条列出，不静默。
- `max_vision_calls` 封顶超限具名 `blocked_vision_call_cap`，
  不静默裁剪机位/轮次；两因并存时 blocking_reasons 双列、
  警告优先。轮次上限沿用 `estimate_review_cost` 的 MAX_ROUNDS。
- 不可测检查具名列入 `not_measurable_named` 且永不拦截：
  没有测量不等于测出了硬伤。
- 边界：门控只排花费顺序，警告是对声明线的偏离、不是美学
  真值；本函数不调用任何视觉模型、不发设计等级、不自动
  patch。VLM 真评审仍等 BYOK 视觉模型真跑（采纳清单 defer），
  届时先过本门控；分维度评级锚点（采纳第 6 条）为余项。
  测试 `tests/test_review.py` 新增 7 个，旧断言零改。

## 增量 131：分维度评级锚点（2026-12-28）

外部美学文件采纳清单第 6 条、亦即最后一条落地为
`RATING_ANCHORS` + `build_visual_review_prompt`
（`parti/review.py`，schema `parti-visual-review-prompt-v1`）：
原 vlm prompt 把**一个合并总分**锚在四档数字带（发表级/专业
基线/CG 感/不合格），采纳的是每档的建筑学含义，拒绝合并数字。
改写为视觉评审六维（入口存在感/立面韵律/体量与场地/采光感/
比例/材质协调）逐维 strong/acceptable/weak 的**定性证据描述**，
供 BYOK 视觉评审提示词：先选锚点等级、再给分维分数。

- 锚点不带任何数字带：数字边界是未校准阈值穿锚点的衣服；
  `validate_rating_anchors` 按名拒绝数字、合并分词汇
  （overall/average/weighted 等）、缺维、多维与两级同文。
- 两条原纪律保留：不给礼貌性虚高分；按声明的风格意图评，
  不拿正交网格罚有机建筑。风格意图由调用方原样带入，未给时
  提示词明说 NONE 并禁止评审模型自行发明风格。
- 提示词可显式收窄维度子集，被省略维度在回执
  `dimensions_omitted_named` 具名，不静默丢；未知/重复维度
  具名拒绝。输出契约要求 `dimension_ratings` 与分维分数并列，
  `parse_critique` 严格校验等级词表、回执携带，
  providers 呈现端（pending 回执与确认历史）同步露出；
  未送评级时为空、永不由分数反推补填。
- 边界：锚点描述要找的证据、不是美学真值，不同模型的评级
  仍是意见、逐项比对永不平均；本增量不调用视觉模型、不花
  BYOK 调用，花钱前先过增量 130 的 `visual_review_gate`。
  至此外部美学采纳 8 条全部落地（124–131）；VLM 真评审仍等
  BYOK 视觉模型真跑。测试 `tests/test_review.py` 新增 7 个，
  旧断言零改。

## 增量 165：UE critique/apply 客户端与确认门（2026-12-29）

审计发现：增量 160 给 `/v1/critique/apply` 接了外部资产
映射，但 UE 侧根本没有 critique/apply 客户端，且
`RequestCritique` 只呈现五维、把报告的 `proposals` 与
`degradation_notes` 静默丢弃——确认门在编辑器里够不着，
提案在呈现边界消失。本轮补齐：

- `RequestCritique` 呈现每条提案（id/action/summary/
  requires_confirmation，明说 not applied）与 degradation
  notes；proposals 字段缺席具名（旧后端？）、为空明说
  none offered；提案数组原样经新回调
  `FOnPartiCritiqueReceived` 交面板，收到审查不应用任何
  东西。
- 新增 `RequestCritiqueApply`：确认门客户端镜像——
  `bConfirmedByArchitect=false` 具名拒绝、什么都不发，
  客户端永不自动确认；未知 action、畸形 args JSON 同法
  具名不发送；外部资产映射文本同 158 口径预校验附带
  （160 服务端已接），畸形整单不发。
- 面板存提案、新增「确认应用下一条审查提案」按钮：一次
  点击即建筑师对恰好一条提案的显式确认；无提案/已全部
  应用具名提示不发送；失败不推进下标、同一提案可重试；
  成功后换场景并更新后续提案的基底（change_typology/
  switch_style 改基底、adjust_seed 累加 CurrentSeed），
  后续提案在已应用状态上重设计、不回退到审查前选择。
- 边界：C++ 未进 UE 编译、按钮手感与真机换场景待 Navi
  UE 5.8.4；提案仍是确定性审查的意见、逐条确认不批量
  自动执行；真跑待 key。测试
  `tests/test_critique_apply_client.py` 新增 5 个逐函数
  源码钉（159 教训），旧断言零改。
