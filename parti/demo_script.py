"""60-second demo script: one brief, three candidates, pick one,
walk in (increment 116, queue item 2 second step).

Queue item 2 asks for the deliberation made visible plus a
60-second demo. Increment 115 landed the five-stage deliberation
trace; this module turns one real design round into a timed demo
script of exactly 60 seconds:

    0-5s    brief          the one-sentence brief, as given
    5-20s   candidates     three candidates side by side, 5s each
    20-35s  deliberation   selection + the five-stage trace
    35-55s  walk_in        four camera views, 5s each
    55-60s  honesty_close  gaps/assumptions named, not hidden

Honesty rules, same as the rest of Parti:

- The script is assembled from records of a round that actually
  ran (candidate comparison, deliberation trace, camera plan);
  narration lines derive only from those records. It is a
  script, not a rendered video, and says so: no frame has been
  captured, the UE panel presentation is still pending, and the
  walk-in cameras are AABB placements, not a render.
- No selection is invented. Without an explicit
  ``selected_candidate_id`` the script stops at
  ``awaiting_architect_selection`` after the candidate segment;
  the remaining segments are absent_named with their planned
  time windows, never filled with a fabricated pick, walk-in or
  close. An unknown candidate id is refused by name.
- Candidate evaluations stay separate; no merged ranking is
  computed to justify the pick, and a selection reason the
  architect did not give stays not_provided.
- The default round is the rule planner (``use_llm=False``) and
  is labelled as such -- the demo never dresses a deterministic
  resolution up as LLM deliberation. Candidate generation never
  consults the LLM either way (named in the comparison basis);
  the BYOK extended-set true run closed 2026-12-31 (pipeline
  and discipline evidence only); deliberation quality is not
  thereby measured.
- The walk-in volume is the compiled shells' axis-aligned
  bounding box, named as an approximation; neighbours were not
  scanned, so no neighbour clearance is claimed. A scene with
  no shell vertices yields an absent_named walk-in segment
  instead of an invented interior.
"""
from __future__ import annotations

import copy
import math

SCHEMA = "parti-demo-script-v1"

TOTAL_SECONDS = 60

# (segment_id, title_zh, start_s, end_s) -- contiguous, summing
# to TOTAL_SECONDS; validate_demo_script pins this.
SEGMENT_PLAN = (
    ("brief", "一句 brief", 0, 5),
    ("candidates", "三候选同屏", 5, 20),
    ("deliberation", "选定与推敲链", 20, 35),
    ("walk_in", "走进去（四机位）", 35, 55),
    ("honesty_close", "缺口与假设收尾", 55, 60),
)

SEGMENT_IDS = tuple(s[0] for s in SEGMENT_PLAN)


def _segment(segment_id, status, narration, detail):
    plan = next(s for s in SEGMENT_PLAN if s[0] == segment_id)
    return {
        "segment_id": segment_id,
        "title_zh": plan[1],
        "start_s": plan[2],
        "end_s": plan[3],
        "status": status,  # "recorded" | "absent_named"
        "narration": narration,
        "detail": detail,
    }


def _brief_segment(prompt, comparison):
    return _segment("brief", "recorded", [
        f"brief：{prompt}",
        "接下来三候选并列呈现，评估分列、无合成排名，"
        "系统不自动选定。",
    ], {
        "prompt": prompt,
        "is_masterplan": comparison.get("is_masterplan"),
        "evaluation_basis": comparison.get("evaluation_basis"),
    })


def _candidates_segment(comparison):
    cands = comparison["candidates"]
    non_selection = comparison.get("non_selection_reasons") or {}
    selected = comparison.get("selected_candidate_id")
    lines = []
    rows = []
    per_candidate_s = 15 // len(cands) if cands else 0
    for i, cand in enumerate(cands):
        ev = cand.get("evaluation") or {}
        axes = cand.get("axes") or {}
        mark = ("（建筑师选定）" if cand["candidate_id"] == selected
                else "（落选，理由见推敲段）"
                if selected is not None else "")
        lines.append(
            f"候选 {cand['candidate_id']}{mark}：策略 "
            f"{cand.get('strategy')}，类型 {axes.get('typology')}、"
            f"风格 {axes.get('style_id')}；{cand.get('rationale')}；"
            f"降级 {ev.get('degradation_count')} 条"
            f"（{ev.get('degradation_kinds')}），评估分列不合成。")
        rows.append({
            "candidate_id": cand["candidate_id"],
            "strategy": cand.get("strategy"),
            "axes": copy.deepcopy(axes),
            "rationale": cand.get("rationale"),
            "departures_from_brief": copy.deepcopy(
                cand.get("departures_from_brief") or []),
            "evaluation": copy.deepcopy(ev),
            "notes": copy.deepcopy(cand.get("notes") or []),
            "non_selection_reason": non_selection.get(
                cand["candidate_id"]),
            "screen_window_s": [5 + i * per_candidate_s,
                                5 + (i + 1) * per_candidate_s],
        })
    return _segment("candidates", "recorded", lines, {
        "candidates": rows,
        "selected_candidate_id": selected,
        "selection_reason": comparison.get("selection_reason"),
        "selection_reason_source": comparison.get(
            "selection_reason_source"),
    })


def _absent_segment(segment_id, reason):
    return _segment(segment_id, "absent_named", [reason], {
        "absent_reason": reason,
    })


def _deliberation_segment(result):
    trace = result.decision.deliberation_trace
    if trace is None:
        return _absent_segment(
            "deliberation",
            "本轮决策记录无 deliberation_trace，推敲链缺席具名，"
            "不补写理由。")
    lines = [f"{s['title_zh']}：{s['one_line_reason']}"
             for s in trace["stages"]]
    return _segment("deliberation", "recorded", lines, {
        "version": result.version,
        "source": result.decision.source,
        "deliberation_trace": copy.deepcopy(trace),
    })


def _shell_aabb_volume(scene):
    """One MassingVolume from the shells' AABB, or None.

    Named approximation: the box is the compiled shells'
    axis-aligned bounding box in metres (vertices are cm), not
    a typology volume; floors/floor_height only carry the total
    height so camera placement sees the real extents.
    """
    from .typology import MassingVolume

    xs, ys, zs = [], [], []
    for shell in getattr(scene, "shells", []) or []:
        for vertex in getattr(shell, "vertices_cm", []) or []:
            if (isinstance(vertex, (list, tuple))
                    and len(vertex) == 3
                    and all(isinstance(v, (int, float))
                            and not isinstance(v, bool)
                            and math.isfinite(v) for v in vertex)):
                xs.append(vertex[0] / 100.0)
                ys.append(vertex[1] / 100.0)
                zs.append(vertex[2] / 100.0)
    if not xs:
        return None
    width = max(xs) - min(xs)
    depth = max(ys) - min(ys)
    height = max(zs) - min(zs)
    if width <= 0 or depth <= 0 or height <= 0:
        return None
    return MassingVolume(
        id="demo_shell_aabb", role="main",
        x_m=min(xs), y_m=min(ys), w_m=width, d_m=depth,
        base_floor=0, floors=1, floor_height_m=height)


def _walk_in_segment(result):
    from .camera_plan import plan_form_cameras

    volume = _shell_aabb_volume(result.scene)
    if volume is None:
        return _absent_segment(
            "walk_in",
            "编译场景无可用 shell 顶点，走进去一段缺席具名，"
            "不发明室内机位。")
    plan = plan_form_cameras([volume])
    plan_dict = plan.to_dict()
    lines = []
    for view in plan_dict["views"]:
        clear = ("视线无遮挡（AABB 判定）" if view["clear"]
                 else f"被 {view['occluded_by']} 遮挡，具名不藏")
        lines.append(
            f"机位 {view['name']}：{view['purpose']}；{clear}。")
    lines.append(
        "机位为 shell 包围盒上的确定性布机、非渲染画面；"
        "邻建未扫描，不声称邻建净空。")
    return _segment("walk_in", "recorded", lines, {
        "volume_basis": (
            "compiled shells' axis-aligned bounding box "
            "(approximation, named); neighbours not scanned, "
            "no neighbour clearance claimed"),
        "volume": {
            "x_m": volume.x_m, "y_m": volume.y_m,
            "w_m": volume.w_m, "d_m": volume.d_m,
            "height_m": volume.floor_height_m,
        },
        "camera_plan": plan_dict,
        "neighbors_scanned": False,
    })


def _honesty_segment(result):
    decision = result.decision
    gaps = list(decision.capability_gaps or [])
    assumptions = list(decision.assumptions or [])
    lines = [
        f"收尾如实报：能力缺口 {len(gaps)} 条、默认/钳制假设 "
        f"{len(assumptions)} 条、本轮降级 "
        f"{len(result.degradations)} 条，逐条在记录里具名，"
        f"不静默降级。",
        "本脚本是记录组装、非渲染视频；UE 面板同步呈现与真机"
        "录制仍待做；BYOK 扩展集真跑已于 2026-12-31 定论"
        "（16/16 consulted、silent_fallback 0，单次真跑），"
        "只证管道与纪律、不构成推敲质量结论。",
    ]
    return _segment("honesty_close", "recorded", lines, {
        "capability_gaps": copy.deepcopy(gaps),
        "assumptions": copy.deepcopy(assumptions),
        "degradation_count": len(result.degradations),
        "degradations": [
            {"kind": d.kind, "element_id": d.element_id,
             "detail": d.detail} for d in result.degradations],
    })


def build_demo_script(prompt, *, selected_candidate_id=None,
                      selection_reason="", seed=0,
                      use_llm=False) -> dict:
    """Run one round and assemble its 60-second demo script.

    Without ``selected_candidate_id`` nothing is built: the
    script carries the brief and candidate segments recorded and
    the remaining three absent_named, status
    ``awaiting_architect_selection``. With a selection the full
    five segments are recorded (walk-in may still be
    absent_named if the scene has no shell vertices).
    """
    if not isinstance(prompt, str) or not prompt.strip():
        raise ValueError(
            f"prompt must be a non-empty string, got {prompt!r}")
    if (selected_candidate_id is not None
            and (not isinstance(selected_candidate_id, str)
                 or not selected_candidate_id)):
        raise ValueError(
            f"selected_candidate_id must be a non-empty string "
            f"or None, got {selected_candidate_id!r}")
    if not isinstance(selection_reason, str):
        raise ValueError(
            f"selection_reason must be a string, got "
            f"{type(selection_reason).__name__}")
    if not isinstance(use_llm, bool):
        raise ValueError(
            f"use_llm must be a bool, got {use_llm!r}")

    from .architect_agent import ArchitectSession, DesignBrief

    session = ArchitectSession()
    outcome = session.design_candidates(
        DesignBrief(prompt=prompt, seed=seed, use_llm=use_llm),
        count=3,
        selected_candidate_id=selected_candidate_id,
        selection_reason=selection_reason)
    comparison = outcome["comparison"]
    segments = [_brief_segment(prompt, comparison),
                _candidates_segment(comparison)]
    if outcome["status"] == "awaiting_architect_selection":
        reason = (
            "建筑师尚未选定候选，系统不自动选定；本段缺席具名，"
            "选定后才有推敲链、走进去与收尾可演。")
        segments += [_absent_segment(sid, reason)
                     for sid in SEGMENT_IDS[2:]]
        status = "awaiting_architect_selection"
        source = None
        version = None
    else:
        result = outcome["result"]
        segments += [_deliberation_segment(result),
                     _walk_in_segment(result),
                     _honesty_segment(result)]
        status = "selected"
        source = result.decision.source
        version = result.version
    script = {
        "schema": SCHEMA,
        "status": status,
        "prompt": prompt,
        "source": source,
        "version": version,
        "use_llm_requested": use_llm,
        "total_seconds": TOTAL_SECONDS,
        "segments": segments,
        "segment_status_counts": {
            st: sum(1 for s in segments if s["status"] == st)
            for st in ("recorded", "absent_named")
        },
        "merged_ranking": None,
        "notes": [
            "a timed script assembled from one real round's "
            "records, not a rendered video; no frame has been "
            "captured and UE panel presentation is still pending",
            "candidate evaluations are listed separately; no "
            "merged score or ranking justifies the selection",
            "absent_named segments keep their planned time "
            "windows and invent no pick, walk-in or close",
            "rule_planner rounds are labelled as such; the BYOK "
            "extended-set true run closed 2026-12-31 (pipeline/"
            "discipline evidence, not a deliberation-quality "
            "verdict)",
        ],
    }
    validate_demo_script(script)
    return script


def validate_demo_script(script) -> None:
    """Refuse a malformed script by name instead of presenting
    an incoherent timeline."""
    if not isinstance(script, dict) or script.get("schema") != SCHEMA:
        raise ValueError(
            f"script schema must be {SCHEMA!r}, got "
            f"{(script or {}).get('schema')!r}")
    segments = script.get("segments")
    if (not isinstance(segments, list)
            or [s.get("segment_id") for s in segments]
            != list(SEGMENT_IDS)):
        raise ValueError(
            f"script segments must be {list(SEGMENT_IDS)} in order")
    cursor = 0
    for segment, plan in zip(segments, SEGMENT_PLAN):
        if (segment.get("start_s"), segment.get("end_s")) != (
                plan[2], plan[3]):
            raise ValueError(
                f"segment {plan[0]!r} window must be "
                f"{plan[2]}-{plan[3]}s, got "
                f"{segment.get('start_s')}-{segment.get('end_s')}s")
        if segment["start_s"] != cursor:
            raise ValueError(
                f"segment {plan[0]!r} starts at "
                f"{segment['start_s']}s, timeline gap after "
                f"{cursor}s")
        cursor = segment["end_s"]
        if segment.get("status") not in ("recorded",
                                         "absent_named"):
            raise ValueError(
                f"segment {plan[0]!r} status must be recorded "
                f"or absent_named, got "
                f"{segment.get('status')!r}")
        narration = segment.get("narration")
        if (not isinstance(narration, list) or not narration
                or not all(isinstance(line, str) and line
                           for line in narration)):
            raise ValueError(
                f"segment {plan[0]!r} narration must be a "
                f"non-empty list of lines")
    if cursor != TOTAL_SECONDS:
        raise ValueError(
            f"script total must be {TOTAL_SECONDS}s, got {cursor}s")
    if script.get("total_seconds") != TOTAL_SECONDS:
        raise ValueError(
            f"total_seconds must be {TOTAL_SECONDS}, got "
            f"{script.get('total_seconds')!r}")
    if script.get("merged_ranking") is not None:
        raise ValueError(
            "merged_ranking must be None; the demo computes no "
            "merged score or ranking")
    if script.get("status") not in (
            "selected", "awaiting_architect_selection"):
        raise ValueError(
            f"status must be selected or "
            f"awaiting_architect_selection, got "
            f"{script.get('status')!r}")
    if script["status"] == "awaiting_architect_selection":
        for segment in segments[2:]:
            if segment["status"] != "absent_named":
                raise ValueError(
                    f"segment {segment['segment_id']!r} must be "
                    f"absent_named before a selection exists; "
                    f"presenting it would fabricate the pick")


def render_demo_script(script) -> str:
    """Timeline text: one block per segment, absent named."""
    validate_demo_script(script)
    lines = [
        f"60 秒演示脚本（状态 {script['status']}，"
        f"来源 {script.get('source')}，版本 "
        f"{script.get('version')}）",
        f"brief：{script['prompt']}",
    ]
    for segment in script["segments"]:
        mark = ("" if segment["status"] == "recorded"
                else "［缺席·具名］")
        lines.append(
            f"[{segment['start_s']:02d}-{segment['end_s']:02d}s] "
            f"{segment['title_zh']}{mark}")
        for line in segment["narration"]:
            lines.append(f"   {line}")
    lines.append(
        "（脚本非渲染视频；评估分列，无合成总分/排名）")
    return "\n".join(lines)
