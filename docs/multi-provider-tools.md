# 多供应商 Tool Calling + 视觉评审闭环 — 评估（第十四、十五份构思）

2026-12-24，Navi 转发第十四份（Gemini Tool Calling 替换模拟逻辑，
明示谷歌只是例子、实际需支持很多 AI API 供应商）与第十五份
（critique_views_ready 多模态视觉评审闭环）。落地
`parti/providers.py`（标准库、mock-first，未连真实 provider）。

## 第十四份：采纳方向，改造四处

采纳：关闭自动执行、接管 function_calls、工具强校验后执行、
单指令多工具、reason 进字幕/设计日志、轻量状态上下文、
低温求参数稳定（改为配置项，不硬编码 0.2 也不硬编码模型名
gemini-2.5-flash——模型名是用户 BYOK 事实）。

1. **多供应商抽象，不引入各家 SDK**。google-genai 只是例子；
   核心纯标准库纪律不变。每供应商 = 纯函数请求构建 + 响应
   解析适配器（OpenAI 兼容 / Gemini / Anthropic 三种 wire
   格式已落地，OpenAI 兼容一条覆盖多数供应商）。工具 schema
   单一事实源（TOOL_ARG_SCHEMAS，断言与 tools.TOOLS 对表），
   导出三格式；5 工具子集扩为注册表 12 工具全量，gap/rejected
   工具也在 schema 里——模型提议后回执出声，比藏起来诚实。
2. **密钥与端点绑定**。源构思读 GEMINI_API_KEY 通用名；Parti
   纪律是每供应商独立 `PARTI_LLM_<PROVIDER>_API_KEY`（通用
   PARTI_LLM_API_KEY 只属 openai_compatible），通用 key 不借给
   Gemini、命名供应商不接受自定义 base_url（防 key 去错端点，
   与 llm.py 同源纪律）。key 只进 header 不进 URL（URL 进日志）。
3. **多工具事务性**。源构思逐个执行、中途校验失败 continue——
   已执行的留在建筑上、失败的只剩字幕。改造为 atomic 默认：
   全量预校验（未知工具点名不静默跳过、所有错误收集不只报
   第一条、segment/zone/preset id 对骨架存在性校验——「严禁
   编造 id」靠 prompt 不够，执行期必须查）→ 执行 → 中途拒绝
   整批回滚（dna/facade/materials/state_version）回执明示
   rolled_back。best_effort 模式保留，partial 明示。
4. **上下文与回执**。style_dna 全量进上下文是 token 浪费，
   改 id + 关键法则；段清单截断时在上下文内明示。无工具
   文本回复不静默：text_only 回执、什么都没应用明说，与
   capability_gap 通道衔接。usage（calls/tokens）进回执；
   金额只按调用方价目表算，不编价格。API 异常不 continue
   吞掉：具名 LlmTransportError 上抛。

## 第十五份：技巧采纳，纪律冲突逐项拒绝

采纳：`arguments_json` 字符串绕 response_schema 不允许自由
dict 的限制——作为多供应商结构化输出适配技巧保留，解码后走
同一套批量校验，不是绕过校验的后门；双通道图（纯净 +
Set-of-Mark）与增量 6 契约一致；防震荡历史注入已在
review.check_oscillation。

拒绝/改造（代码写全了不构成采纳理由，与增量 6 契约冲突）：
- overall_score / PASS 8.5 / should_continue：parse_critique
  按名拒绝，分项量表保留。源构思 DimensionScores 定义了却
  未被 CritiqueReport 引用、且维度名与既有 rubric 不一致——
  死代码 + 双口径，点名不采。
- Best-of-N 按 overall_score 自动回滚：改快照全保留、建筑师
  pick_snapshot 选轮。模型分不是真值。
- proposed_tool_calls 自动执行：改 pending_confirmation，
  confirm_pending 才执行（atomic 批量）。
- 批注后 sleep 2.5 秒表演：拒绝，真实轨迹回放不需要假停顿。
- critique_session 全局单例：改 CritiqueLoop 每会话实例，
  与 backend 会话隔离一致。
- 校验失败 print 跳过、图片缺失静默 continue：改错误收集
  回执。本地读图加路径边界：必须解析在 allowed_root 内，
  穿越/缺失/类型不支持逐项点名；云端签名 URL 是另一适配器，
  不混。
- CRITIQUE_MODEL 硬编码 gemini-2.5-pro：模型名走 BYOK 配置，
  视觉模型与文本模型可不同供应商（同一 provider 层）。
- 费用：轮次上限 3 + estimate_review_cost 事前明示保留。

## 本轮落地与边界

`parti/providers.py`：三格式 schema 导出、ProviderConfig
（密钥绑定）、build_request/parse_reply 纯适配器、HttpProvider
（transport 可注入）、MockProvider（回执标注）、轻量上下文、
atomic/best_effort 批量、run_agent_directive 回执（usage/cost/
text_only）、decode_proposed_calls、load_capture_images 路径
安全、CritiqueLoop（确认门/快照选轮/轮次上限）。
测试 tests/test_providers.py 18 个。

边界：**未连任何真实 provider**，wire 格式按公开形状写、
首次真实调用须核实；真实冒烟需 Navi 提供 key。流式响应、
多轮 tool-result 回喂（模型看执行结果再决策）未做——当前是
单轮多工具，下一增量候选。

## 增量 45（2026-12-25）：超时重试、terrain 回退诚实化、degradations 呈现端契约

- providers：`ProviderConfig` 补 `timeout_s` 正数校验（此前
  未校验，0/负数/inf 可直达 urlopen）；新增有界重试
  `max_retries`（默认 2、上限 5，0=关）+ `retry_backoff_s`
  指数退避，`Retry-After` honoured 但封顶 30s。只重试瞬时
  失败（超时/连接错误/HTTP 429/5xx，由
  `ProviderTransportError.retryable` 分类）；其余 4xx、非 JSON、
  畸形回复、未分类的注入 transport 错误不重试（不靠猜）。
  每次重试进 `retry_notes`，`run_agent_directive` 回执
  `provider_calls/provider_attempts` 报实际尝试数（此前硬编码
  1）；耗尽时错误点名全部尝试。诚实边界：重试 POST 在
  provider 已处理但响应丢失时可能重复计费，`max_retries=0`
  可关；`parti/llm.py` 翻译路径仍无重试（其「no retry-and-
  repair」决定未改），两条路径口径不同已在此点名。
- terrain：公共空间标高改中心地形采样（street_block 的
  promenade/rear_garden、hillside 的 view_spine 此前硬编码
  0.0 忽略地形）；非平坦地形下公共空间越网格钳制、坡面单
  标高平铺（高差 >0.5m）逐项点名；`footprint_elevation_range`
  计入 footprint 内网格采样，内部峰/坑不再被四角齐平掩盖。
- degradations 呈现端：`/v1/compile`、`/v1/masterplan` 响应
  顶层新增 `degradation_count` + `degradations`（与
  `scene.degradations` 同一清单，与 `/v1/candidates` 口径
  一致），只读信封的客户端不再漏看埋在 scene 里的降级。
- 测试 `tests/test_retry_terrain_presentation.py` 14 个；
  `test_masterplan` 钳制计数断言随公共空间点名更新为
  {bldg_0, front_garden} 两处（加强非放宽）。
