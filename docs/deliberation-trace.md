# 推敲过程可见：deliberation trace（增量 115）

队列第 2 项第一步。Parti 的决策记录里已有建筑师推敲的零件——
parti 解析、候选比较与落选理由、场地策略、风格基因审计、
具名缺口与假设——但散在十几个回执字段里。
`parti/deliberation.py` 把它们组装成一条五阶段同屏链：

1. **parti 草图**：brief 解析为类型/风格/场地，一句理由源于
   记录的 `rationale`；规则规划轮次明说「未咨询 LLM」。
2. **候选与落选**：选定方案、建筑师给出的选定理由（未给则
   `not_provided`，不编造）、每个落选方案与落选理由同屏；
   携带的旧选定具名「非本轮新选」。单路径轮次该阶段
   `absent_named`，不发明落选者。
3. **场地与体量**：场地策略 proposed/conflict/blocked 分列
   计数；未提供 SiteContext 时具名缺席，不从空场地发明
   借景/避让。
4. **立面与风格基因**：已表达/部分表达/能力缺口三类分列，
   确认门提案计数待确认、不自动执行。
5. **降级与假设**：能力缺口、默认/钳制假设与本轮真实降级逐条随附（降级按 kind 分列、相同条目分组计次、原文不动；增量 207 前降级不进 trace，通道未供给时具名缺席、不读作零降级）。

纪律：trace 是记录的呈现、不是新推理；每步一句理由只源于
已记录字段；评估分列、`merged_ranking` 恒为 `None`；
畸形记录（候选 id 重复、选定 id 不在候选中、落选无理由）
具名拒绝，不呈现成连贯链条。`decision.deliberation_trace`
与 `design_log` 每轮携带，`render_deliberation_trace` 出
同屏文本。

边界：呈现的是已记录的推敲，不证明 LLM 真这样思考——那是
BYOK 真跑（等 Navi key）要测的。60 秒演示脚本已于增量 116
落地（`docs/demo-script.md`）。

## UE 面板呈现（增量 119）

设计响应信封新增 `deliberation_trace_text`（渲染好的同屏
文本，与结构化 trace 并列）与
`deliberation_trace_text_status`（`rendered` /
`absent_no_trace_named`）；无 trace 时文本为 `None` 且状态
具名缺席，畸形 trace 在渲染处具名报错、不半截呈现。UE 侧：
解析器从信封读该字段进 `FPartiHybridScene.
DeliberationTraceText`（旧后端/非设计路由缺席留空、不
发明），Actor 把推敲链原文附在编译回执状态之下、缺席时
状态里具名「response carried no deliberation_trace_text」，
面板 `Tick` 在设计请求在途时把 Actor 最终状态（回执+推敲
链或具名错误）同步进状态框，不再停在「正在规划」。

边界：C++ 未在此编译、面板呈现未进 UE 真机（Navi 机器
UE 5.8.4 验收）；Python 侧只钉响应文本与源码落点。呈现的
仍是已记录推敲，LLM 是否真这样思考待 BYOK 真跑。
