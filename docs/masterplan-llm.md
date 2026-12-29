# LLM 总图规划（增量 135 第一步、136 供给上下文）

## 为什么

2026-12-28 BYOK 首跑归因（增量 134）：总图分支根本不咨询 LLM，
固定 4 栋 composition 与 brief 无关——AI 建筑师只在单体层思考，
与纲领 SD（总图/场地）第一的顺序相反。Navi 2026-12-29 定夺：
先修回退标签（134），再把 LLM 总图规划排队列头。本增量是第一步。

## 形状（与单体同构）

- LLM 推理层（`parti/masterplan_llm.py`）：读 brief + 场地尺寸 +
  风格基因子集，输出 composition 意图——layout 选择、建筑清单
  （放置顺序即语义：合院北主厅/西翼/东翼/南门房、街区自西向东、
  山地自下而上）、每栋 typology/style_id/program_template 与
  逐栋 rationale、整图 rationale、capability_gaps。
- 确定性校验执行层（`solve_masterplan`，未改）：槽位锚点、间距、
  覆盖率、溢出全部实测具名。LLM 不放几何。
- 严格解析（镜像 `parse_program_json`）：未知字段、未知
  layout/typology/style/template、重名、栋数越界（合院 2–4、
  单地块 1、街区/山地 1–8，即求解器不走具名跳过路径的界）全部
  收集报错，不猜不修不截断。表达不了的意图走 capability_gaps。
- 接线（`architect_agent` 总图分支）：`use_llm=True` 或 auto
  已配置且 prompt 非空时咨询；成功 `source="llm_planner"`、
  composition 全文进 `decision.masterplan_composition`、LLM 选的
  layout 覆盖规则解析值并具名；失败/空 prompt 具名回退固定
  composition（degradation + capability_gaps 双记）；
  `use_llm=False` 不调用、无 gap（调用方选规则规划）。
- eval honesty：`not_consulted_by_design` 改为读具名 degradation
  本身，不再按例形状假设；总图 llm 例失败与单体同口径计
  attempted_fell_back。BYOK 计划最坏调用数口径同步（总图轮次
  现咨询 LLM，5 次/例封顶不变）。

## 诚实边界（第一步未做）

- 每栋室内程序仍是四个示例模板（house/cafe/office/office2）
  之一，LLM 选模板、逐栋具名 "example template"——定制程序
  （每栋走单体 LLM 翻译）是下一步，不冒充已做。
- ~~总图 prompt 未供给场地策略与迭代上下文~~ 增量 136 已供给：
  与单体同口径派生/裁剪/回执（`site_strategy_prompt` /
  `iteration_context_prompt`），处置回执转真核对实际供给条目；
  无 site_context / 无上一轮时缺席具名、不发明；回退固定
  composition 时双回执标 `consumed_by_fallback=False`。
  composition 仍无基因自报通道（prompt 明令不许发明字段，
  深化表达不了走 capability_gaps）。
- composition 无基因自报通道，basis 具名
  `masterplan_llm_consulted_no_gene_report_channel_yet`，
  not_reported 不读作规划者拒绝自报。
- 回滚不重跑 LLM、composition 不随快照重导：回退固定
  composition（既有 rollback 具名口径覆盖）。
- 未做真实 LLM 总图真跑：假 provider 只证契约。真跑等 Navi
  提供 BYOK key（跑完轮换、绝不入仓），届时总图例与单体
  同口径计分。

## 下一步候选

1. 每栋定制程序：composition 选定的建筑逐栋走单体 LLM 翻译
   （调用数与费用封顶须先算清，BYOK 计划口径同步）。
3. BYOK 真跑扩例含总图例（等 key 插队）。
