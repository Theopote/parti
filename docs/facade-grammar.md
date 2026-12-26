# WP-7 Split-Grammar 立面分划引擎 v0

`parti/facade_grammar.py`：仅靠 StyleDNA 参数（不靠 `if style == X`）
决定立面分划，form 编译器（`compile_form_recipe_hybrid`）逐墙段消费。

## 两次 split

- **垂直**：`tripartite_ratio`（base/shaft/crown）按最大余数法分摊到
  整楼层；正比例分区至少占一层（从最大分区借），声明的顶冠不会
  被四舍五入吞掉。非平凡比例在 <3 层时无法成三段，逐节点具名
  降级、全层用 shaft 比例，不假装一层小屋有顶冠。分区改变洞口
  比例：base 洞高 ×1.15 且窗台 ≤0.45m（拱廊感），crown ×0.80，
  shaft ×1.0。
- **水平**：`rhythm_pattern` 字母为开间宽度级（A 最宽，权重
  1.30/0.85/0.65/0.55，与 `geometry.layout_wall_windows` 的
  A 1.5m/B 0.9m 级宽同源），整图案重复（不截断，保住收尾 A）
  取平均开间最接近模块（max(最大窗宽+0.8, 3.0)m）的重复数；
  洞口宽随开间级成比例。无图案保持原均匀开间与原洞口公式不变。
- **转角收口**：`solid_pier`/`chamfered_pilaster` 转角洞口 ×0.60
  （实墙收口）；`wrapped_glass` 转角洞口延伸至距角 0.15m；
  `plain` 不动。跨度 <2.2m 墙段保持实墙（原阈值）。

`plan_facade(...)` 返回 `FacadePlan`（分区、开间、降级，
`opening_span_ratio` 是洞宽/跨度，明确不是 WWR——各分区洞高不同，
叫 WWR 就是撒谎），`to_dict()` 可 JSON 化供后续端点使用。

## 借鉴与取舍

借鉴 Esri CityEngine CGA 的 split 规则思想（采纳分划语义），改造为
受楼层结构约束、短缺具名降级（CGA 的 scope 静默收缩拒绝）；拒绝
CGA 贴图式立面操作与任何立面合并总分。开间级宽与既有
`geometry.py` 韵律排窗对齐，避免两套韵律语义漂移。

## 诚实边界

- 本模块只定分划与洞口比例，不发几何；form 编译器逐分解墙段消费，
  被 carve 实体的韵律在每个分解段重新起算（非整立面连续韵律）。
- masterplan 路径仍均匀开间：其回执继续具名
  `rhythm_pattern ... (bay rhythm is uniform)`，只有 form 路径
  消费后才不再报该项；三段式在 form 路径为部分消费（分区洞口
  比例已应用、string-course sweep 未发射），回执如实具名。
- 真弧拱/尖券洞口形状、loggia 内凹深度、斗拱/檐廊/格栅/斜撑
  仍未建，继续逐项具名（WP-7 余项）；未进 UE 真机。
