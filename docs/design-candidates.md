# 多候选 parti 推理（增量 85，2026-12-27）

AI 建筑师推理层候选 b：同一意图出 2–3 个真不同策略候选，
评估分列不合成总分，选定理由与落选理由入决策记录。

## 做法

- `ArchitectSession.design_candidates(brief, count=2|3,
  selected_candidate_id=None, selection_reason="")` +
  `POST /v1/design/candidates`。
- 三个策略轴组合真不同：
  - A `brief_faithful`：brief 解析结果 + balanced 排序；
  - B `spatial_alternative`：换空间组织（单体换 typology、
    总图换 layout）+ daylight 排序；
  - C `compact_contrast`：另一 typology/layout + compact
    排序；brief 未声明风格时换对照风格基因集探索，声明了
    则保留并明说（不静默换掉建筑师定的风格）。
- 锁定元素是硬约束：typology/style 锁定时所有候选都守锁，
  差异退到 solver 策略轴并明示 `lock_compliance`。偏离
  brief 已声明（未锁）值的候选逐条列 `departures_from_brief`，
  只能由建筑师显式选定才生效。
- 评估在方案层做（typology/masterplan 求解指标 + 降级种类
  + 风格基因 expressed/partial/gap id 分列），不编译三套
  场景；评估基础明说：rule_planner 示例程序、LLM 未参与
  候选生成。指标分列、**不计算合并排名、不自动选定**；
  轴不同但实测指标相同的候选在 notes 里明说，不暗示已证
  几何差异。
- 不选定：只回比较、不建版本（`awaiting_architect_selection`，
  design_log 记 `candidates_proposed`）。选定：该候选走
  `design()` 编译，完整比较进 `decision.candidate_comparison`
  （快照 + design_log + to_dict）：选定理由原样记录（未给
  明说 `not_provided`，不替建筑师编理由），每个落选候选
  有一条事实性 non-selection reason（策略/轴/降级/偏离），
  标注为比较记录而非系统排名。未知 candidate id 整单拒绝、
  不建版本。
- 选定是 session 记忆（增量 95）：后续轮次携带
  `candidate_comparison`（来源具名
  `carried_from_session`+源版本，简报与 assumptions 都明说
  本轮没有新选定、当前 brief 若要求不同方向以当前 brief
  为准），新选定取代旧选定，回滚到选定前版本清除携带、
  回滚到携带选定的版本按快照恢复。增量 95 之前选定只停
  在选定当轮，深化轮丢失选定/落选理由——评测基准
  `candidate_selection` 维度（见 eval-harness.md）逐例核
  携带契约。

## 博采众长（批判评估）

- 采纳：建筑方案比选的「多 parti 并置、评审分项、选定
  留痕」惯例（对应 solver 层已有的多策略候选与
  typology_candidates），升到 AI 建筑师会话层：候选轴含
  总图/形体/风格基因组合，选定与落选理由进决策记录供
  下一轮引用。
- 拒绝：Best-of-N 自动选优（合并总分选最高）——违反不
  合并总分与确认门纪律，Navi 此前选 B daylight 时明确
  采光优先于长厅比例，权重是建筑师的判断不是系统的。
- 拒绝：为凑差异静默换掉 brief 声明的风格/类型——偏离
  必须标注为探索项，选定才生效。

## 边界

- 候选是确定性策略组合（rule_planner 解析 + 固定替代
  表），不是 LLM 自由推理出的方案；LLM 参与候选生成
  待 provider key 与候选 d 评测 harness。
- 方案层评估不含渲染/视觉评审、不含编译后降级全集；
  选定候选的完整降级与基因自评在 design() 回执里。
- masterplan 候选的 solver_strategy 为 null 明示（总图
  求解无排序策略轴），差异在 layout + Main Hall typology。
