# 60 秒演示脚本（增量 116，队列第 2 项第二步）

`parti/demo_script.py` 把一轮真实设计组装成恰好 60 秒的演示脚本：
一句 brief → 三候选同屏 → 选定与五阶段推敲链（增量 115）→
四机位走进去 → 缺口与假设收尾。

| 时间 | 段 | 内容来源 |
| --- | --- | --- |
| 0–5s | 一句 brief | 调用方给的 prompt 原样 |
| 5–20s | 三候选同屏 | `design_candidates` 比较记录，每候选 5s，评估分列 |
| 20–35s | 选定与推敲链 | `decision.deliberation_trace` 五阶段一句理由，落选理由同屏 |
| 35–55s | 走进去（四机位） | WP-10 `plan_form_cameras`，每机位 5s |
| 55–60s | 缺口与假设收尾 | `capability_gaps` / `assumptions` / 降级计数逐条具名 |

## 诚实边界

- 脚本是记录组装，**非渲染视频**：没有一帧被拍下，UE 面板同步
  呈现与真机录制仍待做（队列第 2 项余项）。
- 不发明选定：不给 `selected_candidate_id` 时脚本停在
  `awaiting_architect_selection`，后三段 `absent_named` 保留
  计划时间窗，不拿假选定/假走进去填满 60 秒。未知候选 id
  具名拒绝。选定理由未给保持 `not_provided`。
- 评估分列、永不合成排名（`merged_ranking` 恒 None，
  `validate_demo_script` 篡改即拒）。
- 默认规则规划者并明标；候选生成从不咨询 LLM。LLM 推敲质量
  待 BYOK 真跑（队列第 1 项，等 Navi 的 key）。
- 走进去的体量是编译 shell 的轴对齐包围盒（具名近似），
  邻建未扫描、不声称邻建净空；场景无 shell 顶点时该段
  `absent_named`，不发明室内机位。

## 用法

```bash
python -m parti --demo-script "一座新中式合院住宅" \
  --demo-select cand_b_spatial_alternative \
  --demo-selection-reason "采光优先"
# 不给 --demo-select：停在三候选，等建筑师选定
python -m parti --demo-script "一座新中式合院住宅"
```

Python：`build_demo_script(prompt, selected_candidate_id=...,
selection_reason=...)` 返回 `parti-demo-script-v1` dict，
`render_demo_script(script)` 出时间线文本，
`validate_demo_script(script)` 对篡改时间窗/合成排名/未选定
却呈现后段具名拒绝。
