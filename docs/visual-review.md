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
