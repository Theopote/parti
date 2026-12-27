# 场地分析→设计策略推理（增量 86，2026-12-27；增量 91 注入 LLM 提示词；增量 99 处置回执）

AI 建筑师推理层候选 c：把已有场地回执（`SiteContext` 事实 +
WP-3 邻建评估）转成设计策略条目，每条注明依据回执，
不发明法规。

## 做法

- `parti/site_strategy.py::derive_site_strategies(context, *,
  neighbors=None, entrance_edge=None, view_compass=None,
  terrain_drop_m=None, terrain_high_edge=None, ...)` +
  `POST /v1/site/strategy`。`ArchitectSession.design()` 的
  `DesignBrief` 接受同样的场地事实字段，策略回执进
  `decision.site_strategies`（快照 + design_log + to_dict，
  回滚携带输入重推导）；`design_candidates()` 的比较里带
  同一份共享场地回执（场地对所有候选相同，是选择语境
  不是候选差异轴）。
- 条目类别：`borrow_view` 借景 / `avoid` 避让 /
  `step_back` 退台 / `opening_orientation` 开口朝向 /
  `street_interface` 临街界面 / `envelope` 包络覆盖 /
  `resolve_first` 先解决。状态 `proposed` / `conflict` /
  `blocked` 分列，**不合成排名、不自动应用到几何**。
- 每条带 `basis`（来源回执 + 实测值：退界/包络尺寸、
  临街面宽、邻建方位/间隙/高度/遮挡角、地形高差）与
  `not_claimed`（这条没有声称什么）。无 basis 的条目在
  代码里是断言错误，不是策略。
- 借景只在调用方声明 `view_compass` 时成立：扫描显示
  该扇区被高邻建挡住 → `conflict`，并给出扫描证明显
  通畅的相邻扇区作为替代轴；未扫描 → `blocked`；
  未声明景观方向 → 不从空扫描发明借景（开阔 ≠ 风景）。
- 避让：南扇区遮挡角达阈值的邻建（采光风险）、间隙
  低于调用方最小值的邻建、以及非南向但高/近的邻建
  （对视压力）各出缓冲条目（服务核朝它、开口错位/
  筛选、上层退台）；与地块重叠的邻建先 `resolve_first`，
  不对其出策略。
- 退台：深退界一侧作前场/台地过渡（退界是调用方
  声明值，原文引用不冒充法规）；地形高差按既有
  Parti 启发式分档（≤0.45m 单一标高、>0.45m 台地、
  >2.5m 分段退台，阈值来源在 basis 里明说），高边
  未声明时退台方向 `blocked` 不猜坡向。
- 开口朝向：主房开口朝调用方声明的
  `preferred_main_orientation`（含真北偏移换算、斜向
  偏好落在两条边时两条都点名）；该扇区被邻建挡住
  → `conflict`；临街面与偏好朝向背离 → 前后分置/
  院落组织条目。未声明偏好时**不假设南向好**
  （气候/半球是调用方的判断）。
- 缺数据出声：邻建未扫描、景观方向未声明、地形未给、
  偏好朝向未声明、覆盖率上限未声明、入口边未声明，
  各自具名降级；给了场地事实却没给 `site_context`
  时点名不用；`site_context` 地块与决策场地不一致
  时点名、两边都不缩放。

## 博采众长（批判评估）

- 采纳：场地分析把调查事实转成 parti 动作（朝向、
  借景、缓冲、剖面）的惯例，改造为带 basis 回执的
  结构化条目，供建筑师/LLM 推理引用，而不是散文
  建议。
- 拒绝：把遮挡角说成日照时长、把空扫描说成有景、
  给策略打分排序、按假定法规生成退距/覆盖率——
  都违反不静默与不合并总分纪律。
- 改造：既有阈值（邻建 35°、场地件 0.45m、总图
  坡度 2.5m）复用但逐条标注为 Parti 启发式，
  不新造魔法数冒充规范。

## 边界

- 确定性规则推导，不是 LLM 自由推理；策略本身未自动
  改变 typology/masterplan 布局。
- 增量 91（候选 f②）：`strategy_brief()` 把条目按
  proposed/conflict/blocked 分列、连 basis 与
  not_claimed 一起渲染，`ArchitectSession.design()` 在
  LLM 调用前用调用方声明事实推导并经
  `build_messages(site_strategy_context=...)` 注入系统
  提示；简报明令模型：靠 conflict 条目取舍或需要
  blocked 条目的缺失事实时，以 capability_gaps 点名
  策略 id，不静默选边、不发明事实、不把 not_claimed
  说成已成立。决策记录新增
  `decision.site_strategy_prompt` 回执（条目 id 分列、
  字符数、入口边来源）；入口边未声明时 LLM 前如实
  记为未声明，最终 `site_strategies` 回执在编译后
  以程序入口边重推导、可能不同，回执中明说。无
  `site_context` 时提示词无场地策略且具名（不发明）；
  LLM 失败回退规则规划时明说回退未消费该简报。
  边界：注入的是确定性推导的策略知识，模型是否真正
  采纳只能在有 BYOK key 时用增量 88 基准实测；总图
  路径 LLM 未咨询、策略仍只进回执。
- 增量 99（候选 l）：`decision.site_strategy_disposition`
  逐 conflict/blocked 条目三态回执（与增量 98 基因冲突
  提案同构）——`addressed_by_name`（capability_gaps 点名
  策略 id）/ `unresolved_not_addressed` / `not_consulted`
  （rule/回退/总图/回滚/无场地，basis 具名）；核对对象是
  实际供给 LLM 的条目（LLM 前推导），不是编译后重推导的
  最终回执，免得为没见过的条目记功/记过。proposed 不
  要求点名、单列不计三态。与基因提案的关键区别：简报
  只在倚靠 conflict 一边或需要 blocked 缺失事实时才要求
  点名，所以未点名只是「无面对证据」，不证明被忽略、
  也不证明方案倚靠了它；点名也不证明选边正确。重复 id
  与未知 status 具名拒绝。eval `site_strategy` 维度与
  汇总单列三态计数，假 provider 验点名/未点名/回退三
  分支（非 LLM 成绩）。
- 邻建仍是 AABB 几何（非立面、非日照模拟）；借景的
  景观内容本身是调用方声明、未核实，扫描半径外
  不声称。
- 地形只有高差+高边两个声明值，没有地形网格接入
  本层；土方量/挡土设计不建模。
