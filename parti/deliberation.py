"""Deliberation trace: the design reasoning chain, on one screen.

Increment 115 (queue item 2, first step: 推敲过程可见). Parti's
decision record already carries the pieces of an architect's
deliberation -- the resolved parti (typology/style/site), the
candidate comparison with non-selection reasons, the site
strategies, the style-gene audit and the named gaps/assumptions --
but scattered across a dozen receipt fields. This module assembles
them into one ordered trace of five stages

    parti_sketch -> candidates -> site_massing -> facade_genes
    -> gaps_assumptions

where every stage carries a one-line reason derived ONLY from
fields already on the record, plus the underlying detail for the
same screen (selected and non-selected candidates side by side).

Honesty rules, same as the rest of Parti:

- The trace is a presentation of the record, not new reasoning.
  It invents no reason: a selection made without a stated reason
  is shown as not_provided, a round with no candidate comparison
  is named single-path with no fabricated losers, and a missing
  SiteContext / gene audit is an absent_named stage, never a
  silently skipped one.
- No merged score and no ranking is computed here or smuggled in:
  candidate evaluations pass through separately, exactly as
  recorded.
- A rule_planner round says so; the trace never dresses a
  deterministic resolution up as LLM deliberation. Whether an
  LLM actually deliberates this way is what the BYOK true run
  (queue item 1, waiting on Navi's key) will measure.
- Malformed records are refused by name (duplicate candidate ids,
  a selected id not among the candidates, a loser with no
  recorded non-selection reason) instead of being presented as a
  coherent chain.
"""
from __future__ import annotations

import copy

SCHEMA = "parti-deliberation-trace-v1"

STAGE_IDS = (
    "parti_sketch",
    "candidates",
    "site_massing",
    "facade_genes",
    "gaps_assumptions",
)

_STAGE_TITLES_ZH = {
    "parti_sketch": "parti 草图",
    "candidates": "候选与落选",
    "site_massing": "场地与体量",
    "facade_genes": "立面与风格基因",
    "gaps_assumptions": "降级与假设",
}

_REQUIRED_DECISION_KEYS = (
    "source", "rationale", "typology", "style_id",
    "is_masterplan", "site_width_m", "site_depth_m", "max_floors",
)


def _stage(stage_id, status, one_line_reason, detail):
    return {
        "stage_id": stage_id,
        "title_zh": _STAGE_TITLES_ZH[stage_id],
        "status": status,  # "recorded" | "absent_named"
        "one_line_reason": one_line_reason,
        "detail": detail,
    }


def _sketch_stage(d, prompt):
    source = d["source"]
    planner = ("LLM 规划者" if source == "llm_planner"
               else "规则规划者（本轮未咨询 LLM）"
               if source == "rule_planner" else f"来源 {source!r}")
    scope = ("总图 " + str(d.get("masterplan_layout"))
             if d["is_masterplan"] else "单体")
    reason = (
        f"{planner}把 brief 解析为 {scope}、类型 {d['typology']}、"
        f"风格 {d['style_id']}，场地 {d['site_width_m']}x"
        f"{d['site_depth_m']}m、至多 {d['max_floors']} 层；"
        f"记录理由：{d['rationale']}")
    return _stage("parti_sketch", "recorded", reason, {
        "prompt": prompt,
        "source": source,
        "rationale": d["rationale"],
        "example_program": d.get("example_program"),
        "typology": d["typology"],
        "style_id": d["style_id"],
        "is_masterplan": d["is_masterplan"],
        "masterplan_layout": d.get("masterplan_layout"),
        "site_width_m": d["site_width_m"],
        "site_depth_m": d["site_depth_m"],
        "max_floors": d["max_floors"],
        "lock_notices": copy.deepcopy(d.get("lock_notices") or []),
    })


def _candidates_stage(d):
    comp = d.get("candidate_comparison")
    if comp is None:
        return _stage(
            "candidates", "absent_named",
            "本轮单路径设计，未做候选比较；没有落选方案可同屏，"
            "不发明落选理由。",
            {"candidate_comparison": None})
    if not isinstance(comp, dict):
        raise ValueError(
            f"candidate_comparison must be a dict or None, "
            f"got {type(comp).__name__}")
    cands = comp.get("candidates")
    if not isinstance(cands, list) or not cands:
        raise ValueError(
            "candidate_comparison.candidates must be a non-empty "
            "list when a comparison is recorded")
    ids = []
    for cand in cands:
        if not isinstance(cand, dict) or not cand.get("candidate_id"):
            raise ValueError(
                f"candidate row without candidate_id: {cand!r}")
        ids.append(cand["candidate_id"])
    if len(set(ids)) != len(ids):
        raise ValueError(f"duplicate candidate ids in comparison: {ids}")
    selected = comp.get("selected_candidate_id")
    if selected is not None and selected not in ids:
        raise ValueError(
            f"selected_candidate_id {selected!r} is not among "
            f"candidates {ids}")
    non_selection = comp.get("non_selection_reasons") or {}
    if not isinstance(non_selection, dict):
        raise ValueError("non_selection_reasons must be a dict")
    losers = []
    for cand in cands:
        cid = cand["candidate_id"]
        if cid == selected:
            continue
        if selected is not None and cid not in non_selection:
            raise ValueError(
                f"non-selected candidate {cid!r} has no recorded "
                f"non-selection reason; refusing to present a "
                f"chain with an unexplained loser")
        losers.append({
            "candidate_id": cid,
            "strategy": cand.get("strategy"),
            "rationale": cand.get("rationale"),
            "axes": copy.deepcopy(cand.get("axes")),
            "departures_from_brief": copy.deepcopy(
                cand.get("departures_from_brief") or []),
            "evaluation": copy.deepcopy(cand.get("evaluation")),
            "non_selection_reason": non_selection.get(cid),
        })
    chosen = next((c for c in cands
                   if c["candidate_id"] == selected), None)
    source = d.get("candidate_comparison_source") or {}
    origin = source.get("origin")
    if selected is None:
        reason = (
            f"{len(cands)} 个候选已并列呈现、尚未选定；系统不自动"
            f"选定、不合成排名，等建筑师选择。")
    else:
        sel_reason = comp.get("selection_reason")
        reason_text = (
            f"选定理由（建筑师给出）：{sel_reason}" if sel_reason
            else "选定理由未给出（not_provided），不替建筑师编造")
        carried = (
            f"；该选定为第 {source.get('source_version')} 版携带"
            f"（{origin}），非本轮新选"
            if origin and origin != "selected_this_round" else "")
        reason = (
            f"从 {len(cands)} 个候选中选定 {selected}，"
            f"{len(losers)} 个落选方案与理由同屏；{reason_text}"
            f"{carried}。")
    return _stage("candidates", "recorded", reason, {
        "selected_candidate_id": selected,
        "selection_reason": comp.get("selection_reason"),
        "selection_reason_source": comp.get(
            "selection_reason_source"),
        "candidate_comparison_source": copy.deepcopy(
            d.get("candidate_comparison_source")),
        "selected": copy.deepcopy(chosen),
        "non_selected": losers,
        "evaluation_basis": comp.get("evaluation_basis"),
    })


def _counts_or_refuse(value, field):
    if value is None:
        return {}
    if not isinstance(value, dict) or not all(
            isinstance(k, str) and isinstance(v, int)
            and not isinstance(v, bool) and v >= 0
            for k, v in value.items()):
        raise ValueError(
            f"{field} must be a dict of status -> count, "
            f"got {value!r}")
    return dict(value)


def _masterplan_summary(d):
    """Increment 201: composition + per-building disposition
    summary for the same screen.

    Increments 139/179/180 put the composition self-report
    channel and the bespoke parti_decision / gene-report
    dispositions on the record, but the deliberation trace --
    the text the UE panel presents verbatim -- never mentioned
    them: a masterplan round whose buildings argued against
    the composition or filed invalid gene claims presented as
    a clean five stages, with the evidence buried in the
    assumptions list. This summary derives ONLY from recorded
    fields (composition record, building-program receipt,
    composition self-report receipt): counts stay split by
    status, disagreeing / malformed / template-fallback /
    invalid-report buildings are named, bespoke claims stay
    uncredited, and no merged score is computed. None for a
    single-building round; a masterplan with no LLM
    composition record says so by name instead of implying
    one ran. Malformed records are refused by name, like the
    rest of this module.
    """
    if not d["is_masterplan"]:
        return None
    composition = d.get("masterplan_composition")
    programs = d.get("masterplan_building_programs")
    self_report = d.get("gene_deepening_self_report")
    if composition is not None and not isinstance(composition, dict):
        raise ValueError(
            f"masterplan_composition must be a dict or None, "
            f"got {type(composition).__name__}")
    if programs is not None and not isinstance(programs, dict):
        raise ValueError(
            f"masterplan_building_programs must be a dict or "
            f"None, got {type(programs).__name__}")
    if composition is None and programs is not None:
        raise ValueError(
            "masterplan_building_programs recorded without a "
            "masterplan_composition; refusing to present "
            "bespoke dispositions with no composition they "
            "were checked against")
    comp_buildings = []
    if composition is not None:
        rows = composition.get("buildings")
        if not isinstance(rows, list) or not rows:
            raise ValueError(
                "masterplan_composition.buildings must be a "
                "non-empty list when a composition is recorded")
        for row in rows:
            if not isinstance(row, dict) or not row.get("name"):
                raise ValueError(
                    f"composition building row without name: "
                    f"{row!r}")
            comp_buildings.append(row["name"])
    program_rows = []
    if programs is not None:
        rows = programs.get("buildings")
        if not isinstance(rows, list):
            raise ValueError(
                "masterplan_building_programs.buildings must "
                "be a list when the receipt is recorded")
        for row in rows:
            if (not isinstance(row, dict) or not row.get("name")
                    or not row.get("source")):
                raise ValueError(
                    f"building program row without name/source: "
                    f"{row!r}")
            program_rows.append(row)
    by_source = {}
    for row in program_rows:
        by_source.setdefault(row["source"], []).append(row["name"])

    def _named(status_key, status):
        return [row["name"] for row in program_rows
                if isinstance(row.get(status_key), dict)
                and row[status_key].get("status") == status]

    invalid_gene_buildings = []
    for row in program_rows:
        gd = row.get("gene_report_disposition")
        if not isinstance(gd, dict):
            continue
        reports = gd.get("reports") or []
        if "error" in gd or any(
                isinstance(r, dict)
                and str(r.get("status", "")).startswith("invalid_")
                for r in reports):
            invalid_gene_buildings.append(row["name"])
    sr_counts = {}
    sr_basis = None
    if isinstance(self_report, dict):
        sr_counts = _counts_or_refuse(
            self_report.get("counts"),
            "gene_deepening_self_report.counts")
        sr_basis = self_report.get("basis")
    elif self_report is not None:
        raise ValueError(
            f"gene_deepening_self_report must be a dict or "
            f"None, got {type(self_report).__name__}")
    return {
        "composition_source": (
            "llm_composition" if composition is not None
            else "no_llm_composition_recorded"),
        "layout": (composition.get("layout")
                   if composition is not None
                   else d.get("masterplan_layout")),
        "composition_buildings": comp_buildings,
        "llm_calls_spent": (programs.get("llm_calls_spent")
                            if programs is not None else None),
        "building_program_sources": {
            source: names for source, names
            in sorted(by_source.items())},
        "parti_decision_disposition_counts": _counts_or_refuse(
            programs.get("parti_decision_disposition_counts")
            if programs is not None else None,
            "parti_decision_disposition_counts"),
        "disagreeing_buildings": _named(
            "parti_decision_disposition",
            "disagrees_with_composition_not_applied"),
        "malformed_decision_buildings": _named(
            "parti_decision_disposition",
            "malformed_named_not_applied"),
        "gene_report_disposition_counts": _counts_or_refuse(
            programs.get("gene_report_disposition_counts")
            if programs is not None else None,
            "gene_report_disposition_counts"),
        "invalid_gene_report_buildings": invalid_gene_buildings,
        "composition_self_report": {
            "basis": sr_basis, "counts": sr_counts},
        "basis": (
            "presentation summary derived from "
            "decision.masterplan_composition, "
            "decision.masterplan_building_programs and "
            "decision.gene_deepening_self_report only; "
            "bespoke parti_decision/gene claims stay "
            "unapplied/uncredited, composition channel is "
            "the credited self-report one; counts split by "
            "status, no merged score"),
    }


def _masterplan_reason(summary):
    if summary is None:
        return ""
    if summary["composition_source"] != "llm_composition":
        return ("；总图无 LLM composition 记录（固定 composition "
                "或未咨询，逐栋 disposition 无从呈现，不冒充"
                "已规划）")
    parts = [
        f"LLM composition {len(summary['composition_buildings'])} "
        f"栋（{summary['layout']}）"]
    sources = summary["building_program_sources"]
    if sources:
        parts.append("室内程序来源 " + "、".join(
            f"{source} {len(names)} 栋"
            for source, names in sources.items()))
    disp = summary["parti_decision_disposition_counts"]
    if disp:
        parts.append("逐栋 parti_decision 处置 " + "、".join(
            f"{k} {v}" for k, v in sorted(disp.items()))
            + "（composition 决定保留、bespoke 不应用）")
    if summary["disagreeing_buildings"]:
        parts.append("与 composition 不一致的栋："
                     + "、".join(summary["disagreeing_buildings"]))
    if summary["malformed_decision_buildings"]:
        parts.append("parti_decision 畸形的栋："
                     + "、".join(
                         summary["malformed_decision_buildings"]))
    gene = summary["gene_report_disposition_counts"]
    if gene:
        parts.append("逐栋基因自报处置 " + "、".join(
            f"{k} {v}" for k, v in sorted(gene.items()))
            + "（bespoke 自报不记功）")
    if summary["invalid_gene_report_buildings"]:
        parts.append("基因自报无效/畸形的栋："
                     + "、".join(
                         summary["invalid_gene_report_buildings"]))
    sr = summary["composition_self_report"]["counts"]
    if sr:
        parts.append("composition 基因自报（记功通道）" + "、".join(
            f"{k} {v}" for k, v in sorted(sr.items())))
    return "；" + "；".join(parts)


def _site_massing_stage(d):
    strategies = d.get("site_strategies")
    base = {
        "site_width_m": d["site_width_m"],
        "site_depth_m": d["site_depth_m"],
        "max_floors": d["max_floors"],
        "is_masterplan": d["is_masterplan"],
        "masterplan_layout": d.get("masterplan_layout"),
        "typology": d["typology"],
    }
    # Increment 201: masterplan composition/disposition
    # summary rides this stage (status still names the site-
    # strategy presence, unchanged); single-building rounds
    # carry None and their reason text is untouched.
    summary = _masterplan_summary(d)
    base["masterplan_summary"] = summary
    if strategies is None:
        return _stage(
            "site_massing", "absent_named",
            f"体量按场地 {d['site_width_m']}x{d['site_depth_m']}m、"
            f"至多 {d['max_floors']} 层、类型 {d['typology']} 落位；"
            f"本轮未提供 SiteContext，无场地策略推导可呈现，"
            f"不从空场地发明借景/避让"
            f"{_masterplan_reason(summary)}。",
            {**base, "site_strategies": None})
    if not isinstance(strategies, dict):
        raise ValueError(
            f"site_strategies must be a dict or None, "
            f"got {type(strategies).__name__}")
    entries = strategies.get("entries")
    counts = {}
    if isinstance(entries, list):
        for entry in entries:
            if isinstance(entry, dict):
                status = entry.get("status", "unknown")
                counts[status] = counts.get(status, 0) + 1
    count_text = (
        "、".join(f"{k} {v}" for k, v in sorted(counts.items()))
        if counts else "无条目")
    return _stage(
        "site_massing", "recorded",
        f"场地策略 {count_text}（proposed/conflict/blocked 分列、"
        f"不排名不自动应用）；体量 {d['site_width_m']}x"
        f"{d['site_depth_m']}m、至多 {d['max_floors']} 层、"
        f"类型 {d['typology']}{_masterplan_reason(summary)}。",
        {**base, "site_strategies": copy.deepcopy(strategies),
         "strategy_status_counts": counts})


def _facade_genes_stage(d):
    audit = d.get("gene_audit")
    proposals = d.get("critique_proposals") or []
    if audit is None:
        return _stage(
            "facade_genes", "absent_named",
            f"风格 {d['style_id']} 本轮无基因审计记录；立面表达"
            f"程度不可测，不冒充已核。",
            {"style_id": d["style_id"], "gene_audit": None,
             "critique_proposal_ids": [p.get("id") for p in proposals
                                       if isinstance(p, dict)]})
    if not isinstance(audit, dict):
        raise ValueError(
            f"gene_audit must be a dict or None, "
            f"got {type(audit).__name__}")
    expressed = audit.get("expressed") or []
    partial = audit.get("partial") or []
    gap = audit.get("gap") or []
    return _stage(
        "facade_genes", "recorded",
        f"风格 {audit.get('style_id', d['style_id'])} 基因审计："
        f"已表达 {len(expressed)}、部分表达 {len(partial)}、"
        f"能力缺口 {len(gap)}，三类分列不合成总分；"
        f"确认门提案 {len(proposals)} 条待建筑师确认、不自动执行。",
        {
            "style_id": audit.get("style_id", d["style_id"]),
            "gene_set": audit.get("gene_set"),
            "expressed": copy.deepcopy(expressed),
            "partial": copy.deepcopy(partial),
            "gap": copy.deepcopy(gap),
            "critique_proposals": copy.deepcopy(proposals),
        })


def _gaps_stage(d):
    gaps = d.get("capability_gaps") or []
    assumptions = d.get("assumptions") or []
    if not isinstance(gaps, list) or not isinstance(assumptions, list):
        raise ValueError("capability_gaps/assumptions must be lists")
    if not gaps and not assumptions:
        reason = ("本轮无能力缺口、无默认假设记录：brief 完全决定了"
                  "方案（或记录为空，呈现端不替它补）。")
    else:
        reason = (
            f"能力缺口 {len(gaps)} 条、默认/钳制假设 "
            f"{len(assumptions)} 条逐条具名随附，不静默降级。")
    return _stage("gaps_assumptions", "recorded", reason, {
        "capability_gaps": copy.deepcopy(gaps),
        "assumptions": copy.deepcopy(assumptions),
    })


def build_deliberation_trace(decision, *, prompt=None,
                             version=None) -> dict:
    """Assemble the five-stage trace from a decision record dict.

    ``decision`` is the PartiDecision as a plain dict (dataclasses
    .asdict shape). Raises ValueError by name on a malformed
    record rather than presenting an incoherent chain.
    """
    if not isinstance(decision, dict):
        raise ValueError(
            f"decision must be a dict, got "
            f"{type(decision).__name__}")
    missing = [k for k in _REQUIRED_DECISION_KEYS
               if k not in decision]
    if missing:
        raise ValueError(
            f"decision record missing keys {missing}; refusing to "
            f"present a deliberation chain from an incomplete "
            f"record")
    stages = [
        _sketch_stage(decision, prompt),
        _candidates_stage(decision),
        _site_massing_stage(decision),
        _facade_genes_stage(decision),
        _gaps_stage(decision),
    ]
    return {
        "schema": SCHEMA,
        "version": version,
        "prompt": prompt,
        "source": decision["source"],
        "stages": stages,
        "stage_status_counts": {
            status: sum(1 for s in stages if s["status"] == status)
            for status in ("recorded", "absent_named")
        },
        "merged_ranking": None,
        "notes": [
            "trace is a presentation of the decision record, not "
            "new reasoning; every one-line reason derives from "
            "recorded fields only",
            "candidate evaluations are listed separately; no "
            "merged score or ranking is computed",
            "absent_named stages are named, never silently "
            "skipped, and no reason is invented for them",
        ],
    }


def render_deliberation_trace(trace) -> str:
    """Same-screen text rendering: one reason per stage, losers
    with their reasons beside the selection."""
    if not isinstance(trace, dict) or trace.get("schema") != SCHEMA:
        raise ValueError(
            f"trace schema must be {SCHEMA!r}, got "
            f"{(trace or {}).get('schema')!r}")
    stages = trace.get("stages")
    if (not isinstance(stages, list)
            or [s.get("stage_id") for s in stages] != list(STAGE_IDS)):
        raise ValueError(
            f"trace stages must be {list(STAGE_IDS)} in order")
    lines = [
        f"推敲过程（版本 {trace.get('version')}，"
        f"来源 {trace.get('source')}）",
    ]
    if trace.get("prompt"):
        lines.append(f"brief：{trace['prompt']}")
    for i, stage in enumerate(stages, 1):
        mark = "" if stage["status"] == "recorded" else "［缺席·具名］"
        lines.append(
            f"{i}. {stage['title_zh']}{mark}："
            f"{stage['one_line_reason']}")
        if stage["stage_id"] == "candidates":
            detail = stage["detail"]
            for loser in detail.get("non_selected") or []:
                lines.append(
                    f"   落选 {loser['candidate_id']}"
                    f"（{loser.get('strategy')}）："
                    f"{loser.get('non_selection_reason')}")
        if stage["stage_id"] == "site_massing":
            # Increment 201: named buildings behind the
            # summary counts, same screen as the reason.
            summary = stage["detail"].get("masterplan_summary")
            if summary:
                for name in summary["disagreeing_buildings"]:
                    lines.append(
                        f"   总图不一致：{name} 的 bespoke "
                        f"parti_decision 与 composition 不一致、"
                        f"未应用（composition 决定保留）")
                for name in summary["malformed_decision_buildings"]:
                    lines.append(
                        f"   总图畸形：{name} 的 bespoke "
                        f"parti_decision 畸形、未应用")
                for name in summary["building_program_sources"].get(
                        "template_fallback_named", []):
                    lines.append(
                        f"   总图回退：{name} 室内程序为具名"
                        f"模板回退（bespoke 翻译未落地）")
                for name in summary[
                        "invalid_gene_report_buildings"]:
                    lines.append(
                        f"   总图自报：{name} 基因自报无效/畸形、"
                        f"不记功")
        if stage["stage_id"] == "gaps_assumptions":
            for gap in stage["detail"].get("capability_gaps") or []:
                lines.append(f"   缺口：{gap}")
    lines.append("（评估分列呈现，无合成总分/排名）")
    return "\n".join(lines)
