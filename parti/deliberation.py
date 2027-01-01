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
  LLM actually deliberates this way was not measured by the
  BYOK extended-set true run closed 2026-12-31 (pipeline and
  discipline evidence only).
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


def _style_typology_summary(d):
    """Increment 205: who chose style/typology, on the same
    screen as the reasoning chain.

    Increment 169 recorded the prior / LLM decision / conflicts
    / locks in decision.style_typology_decision and increment
    200 added the gene re-supply receipt, but the trace the UE
    panel presents verbatim never mentioned any of it: a round
    where the model overruled the keyword prior, was blocked
    by a lock, returned a malformed decision, or had its gene
    re-supply fail presented as a clean parti sketch, with the
    evidence buried in assumptions. This summary derives ONLY
    from that record: prior and LLM values stay split (a prior
    hit is never dressed as an LLM choice), conflicts and
    malformed-decision errors are carried verbatim, the
    re-supply outcome is named, and a recorded final that
    disagrees with the built style/typology is named as a
    mismatch instead of being presented as coherent. An absent
    record (pre-169 or hand-built) is named absent. Malformed
    records are refused by name, like the rest of this module.
    """
    rec = d.get("style_typology_decision")
    built = {"style_id": d["style_id"], "typology": d["typology"]}
    if rec is None:
        return {
            "record_status": "absent_no_record_named",
            "disposition": None,
            "prior": None,
            "llm_decision": None,
            "llm_decision_errors": [],
            "final": None,
            "built": built,
            "final_mismatched_fields": [],
            "locked": {},
            "explicit_preferred": {},
            "conflicts": [],
            "gene_resupply": None,
            "choice_knowledge": None,
            "basis": (
                "no style_typology_decision record on this "
                "decision; who chose style/typology cannot be "
                "presented and is not credited to the LLM"),
        }
    if not isinstance(rec, dict):
        raise ValueError(
            f"style_typology_decision must be a dict or None, "
            f"got {type(rec).__name__}")
    for key in ("prior", "final", "llm_decision", "locked",
                "explicit_preferred", "gene_resupply",
                "gene_index", "typology_catalogue"):
        value = rec.get(key)
        if value is not None and not isinstance(value, dict):
            raise ValueError(
                f"style_typology_decision.{key} must be a dict "
                f"or None, got {type(value).__name__}")
    for key in ("conflicts", "llm_decision_errors"):
        value = rec.get(key) or []
        if not isinstance(value, list):
            raise ValueError(
                f"style_typology_decision.{key} must be a list, "
                f"got {type(value).__name__}")
    final = rec.get("final") or {}
    mismatched = [f for f in ("style_id", "typology")
                  if final.get(f) is not None
                  and final.get(f) != built[f]]
    gene_index = rec.get("gene_index") or {}
    typology_catalogue = rec.get("typology_catalogue") or {}
    resupply = rec.get("gene_resupply")
    return {
        "record_status": "recorded",
        "disposition": rec.get("disposition"),
        "prior": copy.deepcopy(rec.get("prior")),
        "llm_decision": copy.deepcopy(rec.get("llm_decision")),
        "llm_decision_errors": list(
            rec.get("llm_decision_errors") or []),
        "final": copy.deepcopy(rec.get("final")),
        "built": built,
        "final_mismatched_fields": mismatched,
        "locked": dict(rec.get("locked") or {}),
        "explicit_preferred": {
            k: v for k, v in
            (rec.get("explicit_preferred") or {}).items() if v},
        "conflicts": list(rec.get("conflicts") or []),
        "gene_resupply": (
            {"status": resupply.get("status"),
             "extra_calls": resupply.get("extra_calls"),
             "prior_style_id": resupply.get("prior_style_id"),
             "chosen_style_id": resupply.get("chosen_style_id")}
            if resupply is not None else None),
        "choice_knowledge": {
            "gene_index_basis": gene_index.get("basis"),
            "gene_index_supplied": gene_index.get(
                "supplied_to_llm_prompt"),
            "typology_catalogue_basis":
                typology_catalogue.get("basis"),
        },
        "basis": (
            "presentation summary derived from "
            "decision.style_typology_decision only; prior and "
            "LLM decision stay split, only a recorded "
            "llm_decision evidences the model choosing "
            "style/typology, conflicts/errors carried verbatim, "
            "no merged score"),
    }


def _style_typology_reason(summary):
    if summary["record_status"] != "recorded":
        return ("；风格/类型决策记录缺席（具名），谁选的无从"
                "呈现、不冒充 LLM 决策")
    parts = [f"风格/类型处置 {summary['disposition']}"]
    prior = summary["prior"] or {}
    if prior:
        parts.append(
            f"先验 {prior.get('style_id')}"
            f"（{prior.get('style_source')}）/"
            f"{prior.get('typology')}"
            f"（{prior.get('typology_source')}）")
    llm = summary["llm_decision"]
    if llm:
        parts.append(
            f"LLM 决定 {llm.get('style_id')}/"
            f"{llm.get('typology')}（理由：{llm.get('rationale')}）")
    else:
        parts.append("无 LLM 决定记录（不记作 LLM 选择）")
    if summary["llm_decision_errors"]:
        parts.append(
            f"LLM 决定畸形 {len(summary['llm_decision_errors'])} "
            "条具名、先验保留")
    if summary["conflicts"]:
        parts.append(
            f"先验/锁定冲突 {len(summary['conflicts'])} 条具名随附")
    if summary["locked"]:
        parts.append(f"锁定硬约束 {summary['locked']}")
    if summary["explicit_preferred"]:
        parts.append(
            f"显式偏好硬约束 {summary['explicit_preferred']}")
    resupply = summary["gene_resupply"]
    if resupply:
        parts.append(
            f"换风格基因二次供给 {resupply['status']}"
            f"（追加调用 {resupply['extra_calls']} 次）")
    if summary["final_mismatched_fields"]:
        parts.append(
            "警告：记录 final 与实际建成不一致字段 "
            + "、".join(summary["final_mismatched_fields"])
            + "（记录不一致具名、不呈现为连贯）")
    return "；" + "；".join(parts)


def _iteration_id_list(value, field):
    if (not isinstance(value, list)
            or not all(isinstance(v, str) and v for v in value)):
        raise ValueError(
            f"iteration_context_prompt.{field} must be a list "
            f"of non-empty id strings, got {value!r}")
    if len(set(value)) != len(value):
        raise ValueError(
            f"iteration_context_prompt.{field} has duplicate "
            f"ids {value!r}")
    return list(value)


def _iteration_optional_str(value, field):
    if value is not None and not isinstance(value, str):
        raise ValueError(
            f"iteration_context_prompt.{field} must be a "
            f"string or None, got {type(value).__name__}")
    return value


def _iteration_optional_version(value, field):
    if value is not None and (isinstance(value, bool)
                              or not isinstance(value, int)):
        raise ValueError(
            f"iteration_context_prompt.{field} must be an "
            f"int or None, got {value!r}")
    return value


def _iteration_context_summary(d):
    """Increment 212: previous-round memory supply, on screen.

    Increment 92 recorded in ``decision.iteration_context_prompt``
    what previous-round memory (gene-audit proposal context,
    candidate selection) was supplied to this round's LLM prompt
    and what was trimmed/withheld, and a failed call appends
    ``consumed_by_fallback=False`` -- but the parti_sketch stage
    of the trace the UE panel presents never mentioned any of
    it: a round whose audit was carried unapplied for a style
    mismatch, whose partial genes were mostly withheld, or
    whose supplied brief the fallback never consumed presented
    exactly like a round with no previous memory at all. This
    summary derives ONLY from that receipt: sources, supplied
    flag, fallback consumption (absent field named
    ``not_recorded``, never invented as consumed), chars and
    note verbatim, and the proposal / candidate sections split
    field by field. An absent receipt is named absent -- it
    proves only that this record carries no receipt, not that
    there was no previous round and not that nothing was
    supplied. Supply does not prove the model adopted anything.
    Malformed receipts are refused by name.
    """
    receipt = d.get("iteration_context_prompt")
    if receipt is None:
        return {
            "channel": "absent_named",
            "sources": None,
            "supplied_to_llm_prompt": None,
            "consumed_by_fallback": None,
            "chars": None,
            "note": None,
            "proposal_context": None,
            "candidate_comparison": None,
            "basis": (
                "no iteration_context_prompt receipt on this "
                "decision; absence proves only that this record "
                "carries no receipt, not that there was no "
                "previous round and not that nothing was "
                "supplied to an LLM prompt"),
        }
    if not isinstance(receipt, dict):
        raise ValueError(
            f"iteration_context_prompt must be a dict or None, "
            f"got {type(receipt).__name__}")
    sections = {}
    for name in ("proposal_context", "candidate_comparison"):
        section = receipt.get(name)
        if section is not None and not isinstance(section, dict):
            raise ValueError(
                f"iteration_context_prompt.{name} must be a "
                f"dict or None, got {type(section).__name__}")
        sections[name] = section
    sources = receipt.get("sources")
    if (not isinstance(sources, list)
            or not all(isinstance(s, str) for s in sources)):
        raise ValueError(
            f"iteration_context_prompt.sources must be a list "
            f"of source name strings, got {sources!r}")
    if len(set(sources)) != len(sources):
        raise ValueError(
            f"iteration_context_prompt.sources has duplicate "
            f"entries {sources!r}")
    present = [name for name, section in sections.items()
               if section is not None]
    if set(sources) != set(present):
        raise ValueError(
            f"iteration_context_prompt.sources {sources!r} "
            f"disagrees with its non-empty sections "
            f"{present!r}")
    supplied = receipt.get("supplied_to_llm_prompt")
    if not isinstance(supplied, bool):
        raise ValueError(
            f"iteration_context_prompt.supplied_to_llm_prompt "
            f"must be a bool, got {supplied!r}")
    if "consumed_by_fallback" in receipt:
        consumed = receipt["consumed_by_fallback"]
        if not isinstance(consumed, bool):
            raise ValueError(
                f"iteration_context_prompt."
                f"consumed_by_fallback must be a bool, got "
                f"{consumed!r}")
    else:
        # Only a failed call appends the field (False); its
        # absence is not evidence the brief was consumed.
        consumed = "not_recorded"
    chars = receipt.get("chars")
    if (isinstance(chars, bool) or not isinstance(chars, int)
            or chars < 0):
        raise ValueError(
            f"iteration_context_prompt.chars must be a "
            f"non-negative int, got {chars!r}")
    note = _iteration_optional_str(receipt.get("note"), "note")

    proposal = None
    ctx = sections["proposal_context"]
    if ctx is not None:
        applied = ctx.get("applied")
        if not isinstance(applied, bool):
            raise ValueError(
                f"iteration_context_prompt.proposal_context."
                f"applied must be a bool, got {applied!r}")
        focus = _iteration_id_list(
            ctx.get("partial_focus_ids"),
            "proposal_context.partial_focus_ids")
        withheld = _iteration_id_list(
            ctx.get("partial_withheld_ids"),
            "proposal_context.partial_withheld_ids")
        overlap = sorted(set(focus) & set(withheld))
        if overlap:
            raise ValueError(
                f"iteration_context_prompt.proposal_context "
                f"partial focus and withheld overlap on "
                f"{overlap!r}; a gene cannot be both supplied "
                f"as focus and withheld")
        gap = _iteration_id_list(
            ctx.get("gap_ids"), "proposal_context.gap_ids")
        expressed_withheld = _iteration_id_list(
            ctx.get("expressed_ids_withheld_from_prompt"),
            "proposal_context."
            "expressed_ids_withheld_from_prompt")
        expressed_count = ctx.get("expressed_count")
        if (isinstance(expressed_count, bool)
                or not isinstance(expressed_count, int)
                or expressed_count < 0):
            raise ValueError(
                f"iteration_context_prompt.proposal_context."
                f"expressed_count must be a non-negative int, "
                f"got {expressed_count!r}")
        if expressed_count != len(expressed_withheld):
            raise ValueError(
                f"iteration_context_prompt.proposal_context."
                f"expressed_count {expressed_count} disagrees "
                f"with expressed_ids_withheld_from_prompt "
                f"length {len(expressed_withheld)}")
        proposals = _iteration_id_list(
            ctx.get("proposal_ids"),
            "proposal_context.proposal_ids")
        proposal = {
            "source_version": _iteration_optional_version(
                ctx.get("source_version"),
                "proposal_context.source_version"),
            "audit_style_id": _iteration_optional_str(
                ctx.get("audit_style_id"),
                "proposal_context.audit_style_id"),
            "current_style_id": _iteration_optional_str(
                ctx.get("current_style_id"),
                "proposal_context.current_style_id"),
            "applied": applied,
            "partial_focus_ids": focus,
            "partial_withheld_ids": withheld,
            "gap_ids": gap,
            "expressed_count": expressed_count,
            "expressed_ids_withheld_from_prompt":
                expressed_withheld,
            "proposal_ids": proposals,
            "trim_basis": _iteration_optional_str(
                ctx.get("trim_basis"),
                "proposal_context.trim_basis"),
            "counts": {
                "partial_focus": len(focus),
                "partial_withheld": len(withheld),
                "gap": len(gap),
                "expressed": expressed_count,
                "proposals": len(proposals),
            },
        }

    candidate = None
    comp = sections["candidate_comparison"]
    if comp is not None:
        selected = comp.get("selected_candidate_id")
        if not isinstance(selected, str) or not selected:
            raise ValueError(
                f"iteration_context_prompt."
                f"candidate_comparison.selected_candidate_id "
                f"must be a non-empty string, got "
                f"{selected!r}")
        non_selected = _iteration_id_list(
            comp.get("non_selected_ids"),
            "candidate_comparison.non_selected_ids")
        if selected in non_selected:
            raise ValueError(
                f"iteration_context_prompt."
                f"candidate_comparison selected candidate "
                f"{selected!r} also appears in "
                f"non_selected_ids")
        if "evaluation_metrics_withheld_from_prompt" in comp:
            metrics_withheld = comp[
                "evaluation_metrics_withheld_from_prompt"]
            if not isinstance(metrics_withheld, bool):
                raise ValueError(
                    f"iteration_context_prompt."
                    f"candidate_comparison."
                    f"evaluation_metrics_withheld_from_prompt "
                    f"must be a bool, got {metrics_withheld!r}")
        else:
            metrics_withheld = "not_recorded"
        candidate = {
            "selected_candidate_id": selected,
            "selected_strategy": _iteration_optional_str(
                comp.get("selected_strategy"),
                "candidate_comparison.selected_strategy"),
            "non_selected_ids": non_selected,
            "selection_reason_source":
                _iteration_optional_str(
                    comp.get("selection_reason_source"),
                    "candidate_comparison."
                    "selection_reason_source"),
            "origin": _iteration_optional_str(
                comp.get("origin"),
                "candidate_comparison.origin"),
            "source_version": _iteration_optional_version(
                comp.get("source_version"),
                "candidate_comparison.source_version"),
            "evaluation_metrics_withheld_from_prompt":
                metrics_withheld,
            "counts": {"non_selected": len(non_selected)},
        }

    return {
        "channel": "recorded",
        "sources": list(sources),
        "supplied_to_llm_prompt": supplied,
        "consumed_by_fallback": consumed,
        "chars": chars,
        "note": note,
        "proposal_context": proposal,
        "candidate_comparison": candidate,
        "basis": (
            "presentation summary derived from "
            "decision.iteration_context_prompt only; supply "
            "to the prompt does not prove the model adopted "
            "the previous-round memory, an unapplied audit "
            "was carried for the record only, and "
            "consumed_by_fallback=False means the brief "
            "reached only the attempted call and the fallback "
            "did not consume it"),
    }


def _iteration_context_reason(summary):
    if summary["channel"] != "recorded":
        return ("；上一轮迭代上下文回执缺席具名（仅说明本记录"
                "无此回执，不证明无上一轮、也不证明未供给）")
    parts = []
    sources = "+".join(summary["sources"]) or "无来源"
    if summary["supplied_to_llm_prompt"]:
        parts.append(
            f"上一轮迭代上下文已供给 LLM prompt"
            f"（来源 {sources}，{summary['chars']} 字；"
            f"供给不证明模型采用）")
    else:
        parts.append(
            f"上一轮迭代上下文未供给 LLM prompt"
            f"（来源 {sources}，{summary['chars']} 字，"
            f"supplied_to_llm_prompt=False）")
    consumed = summary["consumed_by_fallback"]
    if consumed is False:
        parts.append(
            "回退未消费（consumed_by_fallback=False：供给仅"
            "到尝试调用，不读作已消费）")
    elif consumed is True:
        parts.append("consumed_by_fallback=True（回退消费在案）")
    else:
        parts.append(
            "consumed_by_fallback 未记录（not_recorded，"
            "不发明已消费）")
    proposal = summary["proposal_context"]
    if proposal is not None:
        counts = proposal["counts"]
        mismatch = (
            proposal["audit_style_id"]
            != proposal["current_style_id"])
        if proposal["applied"]:
            applied_text = "已应用"
        elif mismatch:
            applied_text = "未应用（风格不符）"
        else:
            applied_text = "未应用（applied=False）"
        parts.append(
            f"基因审计{applied_text}（来源版本 "
            f"{proposal['source_version']}，审计风格 "
            f"{proposal['audit_style_id']}、当前风格 "
            f"{proposal['current_style_id']}）：partial focus "
            f"{counts['partial_focus']}、withheld "
            f"{counts['partial_withheld']}、gap "
            f"{counts['gap']}、expressed "
            f"{counts['expressed']}（ids 扣下未供给）、提案 "
            f"{counts['proposals']}")
    candidate = summary["candidate_comparison"]
    if candidate is not None:
        origin = candidate["origin"]
        parts.append(
            f"候选选择供给（已选 "
            f"{candidate['selected_candidate_id']}、策略 "
            f"{candidate['selected_strategy']}，来源 origin="
            f"{origin if origin is not None else '未记录'}、"
            f"来源版本 {candidate['source_version']}，落选 "
            f"{candidate['counts']['non_selected']} 条，"
            f"selection_reason_source="
            f"{candidate['selection_reason_source']}，评估指标"
            f"扣下="
            f"{candidate['evaluation_metrics_withheld_from_prompt']}"
            f"）")
    return "；" + "；".join(parts)


def _sketch_stage(d, prompt):
    source = d["source"]
    planner = ("LLM 规划者" if source == "llm_planner"
               else "规则规划者（本轮未咨询 LLM）"
               if source == "rule_planner" else f"来源 {source!r}")
    scope = ("总图 " + str(d.get("masterplan_layout"))
             if d["is_masterplan"] else "单体")
    # Increment 205: who chose style/typology (prior vs LLM
    # decision, conflicts, locks, gene re-supply) rides this
    # stage; see _style_typology_summary.
    summary = _style_typology_summary(d)
    # Increment 212: what previous-round memory was supplied
    # to this round's LLM prompt (and whether a fallback ever
    # consumed it) rides this stage too; see
    # _iteration_context_summary.
    iteration_summary = _iteration_context_summary(d)
    lock_notices = d.get("lock_notices") or []
    reason = (
        f"{planner}把 brief 解析为 {scope}、类型 {d['typology']}、"
        f"风格 {d['style_id']}，场地 {d['site_width_m']}x"
        f"{d['site_depth_m']}m、至多 {d['max_floors']} 层；"
        f"记录理由：{d['rationale']}"
        f"{_style_typology_reason(summary)}"
        f"{_iteration_context_reason(iteration_summary)}"
        + (f"；锁定提示 {len(lock_notices)} 条具名随附"
           if lock_notices else "")
        + "。")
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
        "lock_notices": copy.deepcopy(lock_notices),
        "style_typology_summary": summary,
        "iteration_context_summary": iteration_summary,
    })


def _site_strategy_rows(receipt, field):
    """Increment 211: validated strategy rows from a receipt.

    Both site-strategy receipts on the record (the decision's
    and the candidates' shared one) are
    ``SiteStrategyResult.to_dict()`` dicts whose entries live
    under ``strategies``. The trace read ``entries`` instead,
    so its counts were always empty and a round with real
    strategies presented as 无条目. Rows are validated and
    returned verbatim; a missing/non-list ``strategies``, a
    row without id/category/status/action, an unknown status,
    a duplicate id, or a ``strategy_count`` that disagrees
    with the rows is refused by name, never counted around.
    """
    rows = receipt.get("strategies")
    if not isinstance(rows, list):
        raise ValueError(
            f"{field}.strategies must be a list, "
            f"got {type(rows).__name__}")
    seen = set()
    out = []
    for row in rows:
        if not isinstance(row, dict) or not all(
                isinstance(row.get(k), str) and row.get(k)
                for k in ("id", "category", "status", "action")):
            raise ValueError(
                f"{field}.strategies row without "
                f"id/category/status/action: {row!r}")
        if row["status"] not in ("proposed", "conflict",
                                 "blocked"):
            raise ValueError(
                f"{field}.strategies row {row['id']!r} has "
                f"unknown status {row['status']!r}; "
                f"disposition not guessed")
        if row["id"] in seen:
            raise ValueError(
                f"{field}.strategies duplicate strategy id "
                f"{row['id']!r}")
        seen.add(row["id"])
        for key in ("target_edges", "target_compass",
                    "not_claimed"):
            value = row.get(key)
            if value is not None and not isinstance(value, list):
                raise ValueError(
                    f"{field}.strategies row {row['id']!r}."
                    f"{key} must be a list, "
                    f"got {type(value).__name__}")
        basis = row.get("basis")
        if basis is not None:
            if not isinstance(basis, list) or not all(
                    isinstance(b, dict)
                    and isinstance(b.get("source"), str)
                    and isinstance(b.get("detail"), str)
                    for b in basis):
                raise ValueError(
                    f"{field}.strategies row {row['id']!r}."
                    f"basis must be a list of "
                    f"{{source, detail}} dicts")
        out.append(copy.deepcopy(row))
    declared = receipt.get("strategy_count")
    if declared is not None and declared != len(out):
        raise ValueError(
            f"{field}.strategy_count {declared!r} disagrees "
            f"with {len(out)} strategy rows on the record")
    return out


def _site_strategy_counts(rows):
    counts = {}
    for row in rows:
        counts[row["status"]] = counts.get(row["status"], 0) + 1
    return dict(sorted(counts.items()))


def _candidate_summary(comp, cands, selected):
    """Increment 210: candidate channels on the same screen.

    The candidates stage rendered only each loser's id, strategy
    and non-selection reason. The comparison record also carries
    every candidate's rationale, axes, departures from the brief,
    lock compliance, identical-outcome notes and split evaluation
    (metrics / degradations / gene summary), plus two shared
    receipts the stage dropped entirely: the external-asset
    mapping declaration and the shared site-strategy receipt.
    A round where the chosen candidate departed from the brief,
    two candidates measured identically, or a declared mapping
    waited unapplied read on screen like a clean choice between
    distinct faithful options. This summary derives only from
    the record, keeps evaluations split (no merged ranking),
    names absent channels instead of reading them as empty, and
    refuses malformed rows by name.
    """
    rows = []
    for cand in cands:
        cid = cand["candidate_id"]
        for field in ("departures_from_brief", "lock_compliance",
                      "notes"):
            value = cand.get(field)
            if value is not None and not isinstance(value, list):
                raise ValueError(
                    f"candidate {cid!r}.{field} must be a list, "
                    f"got {type(value).__name__}")
        evaluation = cand.get("evaluation")
        if evaluation is not None and not isinstance(
                evaluation, dict):
            raise ValueError(
                f"candidate {cid!r}.evaluation must be a dict "
                f"or None, got {type(evaluation).__name__}")
        if evaluation is not None:
            kinds = evaluation.get("degradation_kinds")
            if kinds is not None and not isinstance(kinds, list):
                raise ValueError(
                    f"candidate {cid!r}.evaluation."
                    f"degradation_kinds must be a list, got "
                    f"{type(kinds).__name__}")
        rows.append({
            "candidate_id": cid,
            "disposition": (
                "awaiting_selection" if selected is None
                else "selected" if cid == selected
                else "non_selected"),
            "strategy": cand.get("strategy"),
            "rationale": cand.get("rationale"),
            "axes": copy.deepcopy(cand.get("axes")),
            "departures_from_brief": copy.deepcopy(
                cand.get("departures_from_brief") or []),
            "lock_compliance": copy.deepcopy(
                cand.get("lock_compliance") or []),
            "notes": copy.deepcopy(cand.get("notes") or []),
            "evaluation": copy.deepcopy(evaluation),
        })
    mapping = comp.get("external_asset_mapping")
    if mapping is None:
        mapping_summary = {"channel": "absent_named",
                           "status": None,
                           "declared_semantics": None,
                           "note": None}
    elif not isinstance(mapping, dict):
        raise ValueError(
            f"candidate_comparison.external_asset_mapping must "
            f"be a dict or None, got {type(mapping).__name__}")
    else:
        semantics = mapping.get("declared_semantics")
        if semantics is not None and not isinstance(
                semantics, list):
            raise ValueError(
                "candidate_comparison.external_asset_mapping."
                "declared_semantics must be a list, got "
                f"{type(semantics).__name__}")
        mapping_summary = {
            "channel": "recorded",
            "status": mapping.get("status"),
            "declared_semantics": copy.deepcopy(semantics),
            "note": mapping.get("note"),
        }
    strategies = comp.get("site_strategies")
    if strategies is None:
        strategy_summary = {"channel": "absent_named",
                            "status_counts": None,
                            "strategy_ids_by_status": None}
    elif not isinstance(strategies, dict):
        raise ValueError(
            f"candidate_comparison.site_strategies must be a "
            f"dict or None, got {type(strategies).__name__}")
    else:
        # Increment 211: the receipt's entries live under
        # "strategies" (SiteStrategyResult.to_dict); reading
        # "entries" counted zero every time.
        strategy_rows = _site_strategy_rows(
            strategies, "candidate_comparison.site_strategies")
        by_status = {}
        for row in strategy_rows:
            by_status.setdefault(row["status"], []).append(
                row["id"])
        strategy_summary = {
            "channel": "recorded",
            "status_counts": _site_strategy_counts(strategy_rows),
            "strategy_ids_by_status": {
                k: by_status[k] for k in sorted(by_status)},
        }
    return {
        "candidate_count": len(rows),
        "rows": rows,
        "departure_count": sum(
            len(r["departures_from_brief"]) for r in rows),
        "lock_compliance_count": sum(
            len(r["lock_compliance"]) for r in rows),
        "note_count": sum(len(r["notes"]) for r in rows),
        "evaluation_basis": comp.get("evaluation_basis"),
        "selection_reason_source": comp.get(
            "selection_reason_source"),
        "external_asset_mapping": mapping_summary,
        "site_strategies": strategy_summary,
        "note": (
            "candidate evaluations split per candidate, no "
            "merged ranking; departures, lock compliance and "
            "identical-outcome notes verbatim; absent shared "
            "receipts named, never read as empty"),
    }


def _candidate_reason(summary):
    mapping = summary["external_asset_mapping"]
    if mapping["channel"] == "absent_named":
        mapping_text = "外部资产映射回执缺席具名（不读作未声明）"
    else:
        semantics = mapping["declared_semantics"] or []
        mapping_text = (
            f"外部资产映射 {mapping['status']}"
            + (f"（声明语义：{'、'.join(semantics)}）"
               if semantics else ""))
    strategies = summary["site_strategies"]
    if strategies["channel"] == "absent_named":
        strategy_text = "候选共享场地策略缺席具名（无 SiteContext）"
    else:
        counts = "、".join(
            f"{k} {v}" for k, v in
            strategies["status_counts"].items())
        strategy_text = (
            f"候选共享场地策略 {counts or '无条目'}"
            "（共享上下文、非候选区分项）")
    return (
        f"；候选偏离 brief {summary['departure_count']} 条、"
        f"锁定遵守记录 {summary['lock_compliance_count']} 条、"
        f"候选提示 {summary['note_count']} 条均具名随附；"
        f"{mapping_text}；{strategy_text}；"
        f"评估口径：{summary['evaluation_basis']}")


def _candidates_stage(d):
    comp = d.get("candidate_comparison")
    if comp is None:
        return _stage(
            "candidates", "absent_named",
            "本轮单路径设计，未做候选比较；没有落选方案可同屏，"
            "不发明落选理由。",
            {"candidate_comparison": None,
             "candidate_summary": None})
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
    summary = _candidate_summary(comp, cands, selected)
    reason = reason[:-1] + _candidate_reason(summary) + "。"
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
        "candidate_summary": summary,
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


def _catalogue_receipt_summary(receipt, field, list_fields):
    """One catalogue receipt, validated, or named absent."""
    if receipt is None:
        return {"channel": "absent_named",
                "supplied_to_llm_prompt": None, "basis": None,
                "chars": None, "note": None,
                "consumed_by_fallback": None,
                **{name: None for name in list_fields}}
    if not isinstance(receipt, dict):
        raise ValueError(
            f"{field} must be a dict or None, got "
            f"{type(receipt).__name__}")
    supplied = receipt.get("supplied_to_llm_prompt")
    if not isinstance(supplied, bool):
        raise ValueError(
            f"{field}.supplied_to_llm_prompt must be a bool, "
            f"got {supplied!r}")
    for key in ("basis", "note"):
        value = receipt.get(key)
        if value is not None and not isinstance(value, str):
            raise ValueError(
                f"{field}.{key} must be a string or None, "
                f"got {value!r}")
    chars = receipt.get("chars")
    if (isinstance(chars, bool) or not isinstance(chars, int)
            or chars < 0):
        raise ValueError(
            f"{field}.chars must be a non-negative int, "
            f"got {chars!r}")
    consumed = receipt.get("consumed_by_fallback")
    if "consumed_by_fallback" in receipt and not isinstance(
            consumed, bool):
        raise ValueError(
            f"{field}.consumed_by_fallback must be a bool, "
            f"got {consumed!r}")
    lists = {}
    for name in list_fields:
        value = receipt.get(name)
        if (not isinstance(value, list)
                or any(not isinstance(v, str) or not v
                       for v in value)):
            raise ValueError(
                f"{field}.{name} must be a list of non-empty "
                f"strings, got {value!r}")
        if len(set(value)) != len(value):
            raise ValueError(
                f"{field}.{name} has duplicate entries: "
                f"{value!r}")
        lists[name] = list(value)
    return {"channel": "recorded",
            "supplied_to_llm_prompt": supplied,
            "basis": receipt.get("basis"), "chars": chars,
            "note": receipt.get("note"),
            "consumed_by_fallback": consumed, **lists}


def _masterplan_catalogue_summary(d):
    """Increment 214: catalogue supply receipts on the trace.

    Increments 177/178 recorded what knowledge the composition
    call was given -- the compact style gene index (index only,
    not the full brief) and the typology catalogue -- and mark
    ``consumed_by_fallback=False`` when the call fails and the
    fixed composition runs. The trace never read either field:
    a failed-and-fell-back round and a never-consulted round
    presented identically ("no LLM composition record"), and a
    successful round never showed that per-building style
    choices were made from an index, not full gene briefs.
    This summary derives ONLY from the two receipts (plus the
    composition record's presence, to name inconsistencies
    between them rather than reconcile them): supply does not
    prove the model used the catalogue, an absent receipt does
    not prove nothing was supplied, and a missing
    consumed_by_fallback is not_recorded, never invented as
    consumed. None for a single-building round (its catalogue
    receipts ride style_typology_decision, increment 205);
    malformed receipts are refused by name.
    """
    if not d["is_masterplan"]:
        return None
    style = _catalogue_receipt_summary(
        d.get("masterplan_style_catalogue"),
        "masterplan_style_catalogue",
        ("styles_indexed", "styles_without_gene_set"))
    overlap = sorted(
        set(style["styles_indexed"] or [])
        & set(style["styles_without_gene_set"] or []))
    if overlap:
        raise ValueError(
            "masterplan_style_catalogue lists styles as both "
            f"indexed and without a gene set: {overlap}")
    typology = _catalogue_receipt_summary(
        d.get("masterplan_typology_catalogue"),
        "masterplan_typology_catalogue", ("typologies",))
    composition_recorded = (
        d.get("masterplan_composition") is not None)
    inconsistencies = []
    for label, cat in (("style", style),
                       ("typology", typology)):
        if cat["channel"] != "recorded":
            continue
        if cat["consumed_by_fallback"] is False and \
                composition_recorded:
            inconsistencies.append(
                f"{label} catalogue marked "
                "consumed_by_fallback=False yet an LLM "
                "composition is recorded")
        if cat["consumed_by_fallback"] is None and \
                not composition_recorded:
            inconsistencies.append(
                f"{label} catalogue supplied with no "
                "consumed_by_fallback mark and no LLM "
                "composition recorded (attempt outcome "
                "unrecorded, not read as consumed or as "
                "never attempted)")
    recorded = [c["channel"] == "recorded"
                for c in (style, typology)]
    return {
        "channel": ("recorded" if all(recorded) else
                    "partial_named" if any(recorded) else
                    "absent_named"),
        "style_catalogue": style,
        "typology_catalogue": typology,
        "composition_recorded": composition_recorded,
        "inconsistencies": inconsistencies,
        "basis": (
            "presentation summary derived from "
            "decision.masterplan_style_catalogue and "
            "decision.masterplan_typology_catalogue only; "
            "supply does not prove the model used the "
            "catalogues, the style index is not the full "
            "gene brief, and an absent receipt does not "
            "prove nothing was supplied"),
    }


def _consumed_text(consumed):
    if consumed is False:
        return ("回退未消费（consumed_by_fallback=False，"
                "固定 composition 未消费该目录）")
    if consumed is True:
        return "consumed_by_fallback=True（回退消费在案）"
    return ("consumed_by_fallback 未记录（not_recorded，"
            "不发明已消费）")


def _masterplan_catalogue_reason(summary):
    if summary is None:
        return ""
    style = summary["style_catalogue"]
    typology = summary["typology_catalogue"]
    parts = []
    if style["channel"] == "recorded":
        parts.append(
            f"总图风格目录供给 {len(style['styles_indexed'])} "
            f"个风格紧凑基因索引（basis={style['basis']}、"
            f"{style['chars']} 字、仅索引非全文；无基因集 "
            f"{len(style['styles_without_gene_set'])} 个具名随附；"
            f"{_consumed_text(style['consumed_by_fallback'])}）")
    else:
        parts.append(
            "总图风格目录回执缺席具名（不证明未供给）")
    if typology["channel"] == "recorded":
        parts.append(
            f"总图类型目录供给 {len(typology['typologies'])} "
            f"个 typology（basis={typology['basis']}、"
            f"{typology['chars']} 字；"
            f"{_consumed_text(typology['consumed_by_fallback'])}）")
    else:
        parts.append(
            "总图类型目录回执缺席具名（不证明未供给）")
    if summary["inconsistencies"]:
        parts.append(
            "目录回执与 composition 记录不一致 "
            f"{len(summary['inconsistencies'])} 条具名随附、"
            "不调和")
    return "；" + "；".join(parts)


def _site_strategy_summary(d):
    """Increment 211: site-strategy channels on the same screen.

    The site_massing stage counted ``site_strategies.entries``
    -- a key the receipt never had (its entries live under
    ``strategies``) -- so every round with real strategies
    presented as 无条目, and neither the entries themselves
    (action, basis, not_claimed) nor the two sibling channels
    (``site_strategy_disposition``, increment 99: were
    conflict/blocked entries faced by name;
    ``site_strategy_prompt``, increment 91: what was supplied
    to the LLM) ever reached the trace. This summary derives
    only from those three recorded fields: rows verbatim,
    counts recomputed from rows and checked against the
    recorded counts, absent channels named instead of read
    as empty, malformed records refused by name. Strategies
    stay proposals: nothing here ranks or auto-applies them,
    and an unresolved disposition means no evidence the entry
    was faced, not proof it was ignored.
    """
    receipt = d.get("site_strategies")
    if receipt is None:
        summary = {"channel": "absent_named", "rows": None,
                   "status_counts": None,
                   "category_counts": None,
                   "degradations": None,
                   "neighbor_context": "absent_named",
                   "inputs": None, "method": None}
    elif not isinstance(receipt, dict):
        raise ValueError(
            f"site_strategies must be a dict or None, "
            f"got {type(receipt).__name__}")
    else:
        rows = _site_strategy_rows(receipt, "site_strategies")
        categories = {}
        for row in rows:
            categories[row["category"]] = (
                categories.get(row["category"], 0) + 1)
        degradations = receipt.get("degradations")
        if degradations is not None and (
                not isinstance(degradations, list)
                or not all(isinstance(x, dict)
                           for x in degradations)):
            raise ValueError(
                "site_strategies.degradations must be a list "
                "of dicts")
        summary = {
            "channel": "recorded",
            "rows": rows,
            "status_counts": _site_strategy_counts(rows),
            "category_counts": dict(sorted(categories.items())),
            "degradations": copy.deepcopy(degradations),
            "neighbor_context": (
                "recorded"
                if receipt.get("neighbor_context") is not None
                else "not_scanned_named"),
            "inputs": copy.deepcopy(receipt.get("inputs")),
            "method": receipt.get("method"),
        }
    disposition = d.get("site_strategy_disposition")
    if disposition is None:
        summary["disposition"] = {"channel": "absent_named"}
    elif not isinstance(disposition, dict):
        raise ValueError(
            f"site_strategy_disposition must be a dict or "
            f"None, got {type(disposition).__name__}")
    else:
        rows = disposition.get("entries")
        if not isinstance(rows, list) or not all(
                isinstance(r, dict) and r.get("strategy_id")
                and r.get("disposition") in (
                    "addressed_by_name",
                    "unresolved_not_addressed",
                    "not_consulted")
                for r in rows):
            raise ValueError(
                "site_strategy_disposition.entries must be a "
                "list of rows with strategy_id and a known "
                "disposition")
        ids = [r["strategy_id"] for r in rows]
        if len(set(ids)) != len(ids):
            raise ValueError(
                "site_strategy_disposition.entries duplicate "
                "strategy ids")
        recomputed = {}
        for r in rows:
            recomputed[r["disposition"]] = (
                recomputed.get(r["disposition"], 0) + 1)
        recorded = _counts_or_refuse(
            disposition.get("counts"),
            "site_strategy_disposition.counts")
        for key in set(recorded) | set(recomputed):
            if recorded.get(key, 0) != recomputed.get(key, 0):
                raise ValueError(
                    f"site_strategy_disposition.counts "
                    f"{recorded!r} disagrees with its entries "
                    f"{recomputed!r}")
        summary["disposition"] = {
            "channel": "recorded",
            "planner_consulted": disposition.get(
                "planner_consulted"),
            "basis": disposition.get("basis"),
            "counts": recorded,
            "rows": copy.deepcopy(rows),
            "proposed_ids_not_required_to_name": copy.deepcopy(
                disposition.get(
                    "proposed_ids_not_required_to_name")),
            "note": disposition.get("note"),
        }
    prompt = d.get("site_strategy_prompt")
    if prompt is None:
        summary["prompt"] = {"channel": "absent_named"}
    elif not isinstance(prompt, dict):
        raise ValueError(
            f"site_strategy_prompt must be a dict or None, "
            f"got {type(prompt).__name__}")
    else:
        by_status = prompt.get("strategy_ids_by_status")
        if by_status is not None and (
                not isinstance(by_status, dict)
                or not all(isinstance(v, list)
                           for v in by_status.values())):
            raise ValueError(
                "site_strategy_prompt.strategy_ids_by_status "
                "must be a dict of status -> id list")
        summary["prompt"] = {
            "channel": "recorded",
            "supplied_to_llm_prompt": prompt.get(
                "supplied_to_llm_prompt"),
            "chars": prompt.get("chars"),
            "strategy_ids_by_status": copy.deepcopy(by_status),
            "entrance_edge_used": prompt.get(
                "entrance_edge_used"),
            "entrance_source": prompt.get("entrance_source"),
            "note": prompt.get("note"),
        }
    summary["basis"] = (
        "presentation summary derived from "
        "decision.site_strategies, "
        "decision.site_strategy_disposition and "
        "decision.site_strategy_prompt only; strategies are "
        "proposals citing their basis, not regulations, not "
        "ranked and not auto-applied; unresolved disposition "
        "means no evidence the entry was faced, not proof "
        "it was ignored")
    return summary


def _site_strategy_reason(summary):
    parts = []
    disposition = summary["disposition"]
    if disposition["channel"] == "absent_named":
        parts.append("场地策略处置回执缺席具名（不读作已面对）")
    else:
        counts = disposition["counts"]
        if counts and sum(counts.values()):
            parts.append(
                "conflict/blocked 处置 " + "、".join(
                    f"{k} {v}" for k, v in sorted(counts.items()))
                + f"（{disposition['basis']}；未具名只表示无"
                "面对证据、不证明被忽略）")
        else:
            parts.append(
                f"无 conflict/blocked 条目待处置"
                f"（{disposition['basis']}）")
    prompt = summary["prompt"]
    if prompt["channel"] == "absent_named":
        parts.append("场地策略未供给 LLM prompt（具名缺席）")
    else:
        parts.append(
            f"场地策略已供给 LLM prompt（{prompt['chars']} "
            f"字、入口边 {prompt['entrance_edge_used']!r}"
            f"（{prompt['entrance_source']}））")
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
    # Increment 211: strategy rows + disposition + prompt
    # channels ride this stage too, in both branches -- a
    # no-SiteContext round still has a disposition basis on
    # record, and it is named rather than dropped.
    site_summary = _site_strategy_summary(d)
    base["site_strategy_summary"] = site_summary
    # Increment 214: catalogue supply receipts ride this stage
    # too -- a fell-back round must not present like a
    # never-consulted one.
    catalogue_summary = _masterplan_catalogue_summary(d)
    base["masterplan_catalogue_summary"] = catalogue_summary
    if strategies is None:
        return _stage(
            "site_massing", "absent_named",
            f"体量按场地 {d['site_width_m']}x{d['site_depth_m']}m、"
            f"至多 {d['max_floors']} 层、类型 {d['typology']} 落位；"
            f"本轮未提供 SiteContext，无场地策略推导可呈现，"
            f"不从空场地发明借景/避让"
            f"{_site_strategy_reason(site_summary)}"
            f"{_masterplan_reason(summary)}"
            f"{_masterplan_catalogue_reason(catalogue_summary)}。",
            {**base, "site_strategies": None})
    counts = site_summary["status_counts"]
    count_text = (
        "、".join(f"{k} {v}" for k, v in counts.items())
        if counts else "无条目")
    return _stage(
        "site_massing", "recorded",
        f"场地策略 {count_text}（proposed/conflict/blocked 分列、"
        f"不排名不自动应用，条目原文与依据随附）；体量 "
        f"{d['site_width_m']}x{d['site_depth_m']}m、至多 "
        f"{d['max_floors']} 层、类型 {d['typology']}"
        f"{_site_strategy_reason(site_summary)}"
        f"{_masterplan_reason(summary)}"
        f"{_masterplan_catalogue_reason(catalogue_summary)}。",
        {**base, "site_strategies": copy.deepcopy(strategies),
         "strategy_status_counts": counts})


def _channel_counts(d, field):
    """Counts + basis of one receipt channel, or named absent.

    ``None`` (channel not on the record -- older records, or a
    round that never produced it) is named absent, never read
    as zeros; a present-but-malformed channel is refused.
    """
    rec = d.get(field)
    if rec is None:
        return {"channel": "absent_named", "counts": None,
                "basis": None}
    if not isinstance(rec, dict):
        raise ValueError(
            f"{field} must be a dict or None, "
            f"got {type(rec).__name__}")
    return {
        "channel": "recorded",
        "counts": _counts_or_refuse(rec.get("counts"),
                                    f"{field}.counts"),
        "basis": rec.get("basis") or rec.get("baseline_basis"),
        "planner_consulted": rec.get("planner_consulted"),
    }


def _facade_summary(d, proposals):
    """Increment 209: facade-stage channels on the same screen.

    The facade_genes stage reported gene-audit counts and a
    critique-proposal count, and its detail carried the audit
    lists and proposals verbatim -- but the rendered text the
    UE panel presents had no facade lines at all, and the
    channels that say what knowledge the planner was actually
    given and what it claimed back never reached the trace:
    gene_selection (which genes were supplied to the LLM and
    which withheld), conflict_disposition (conflict proposals
    faced or not), partial_focus_disposition,
    partial_gene_expression (emitted / not / no signal),
    gene_deepening_self_report and its scene-diff credit.
    A round whose planner withheld half the gene set, ignored
    a conflict and filed invalid self-reports read on screen
    exactly like a clean one. This summary derives only from
    the record, splits every channel by its own statuses,
    names absent channels instead of reading them as zeros,
    and refuses malformed records by name. No merged score:
    proposal counts and self-report counts are not quality.
    """
    if not isinstance(proposals, list):
        raise ValueError(
            f"critique_proposals must be a list, got "
            f"{type(proposals).__name__}")
    by_dimension, by_action, proposal_rows = {}, {}, []
    for i, prop in enumerate(proposals):
        if not isinstance(prop, dict):
            raise ValueError(
                f"critique_proposals[{i}] must be a dict, got "
                f"{type(prop).__name__}")
        for field in ("id", "dimension", "action", "summary"):
            if not isinstance(prop.get(field), str):
                raise ValueError(
                    f"critique_proposals[{i}].{field} must be "
                    f"a string, got "
                    f"{type(prop.get(field)).__name__}")
        by_dimension[prop["dimension"]] = (
            by_dimension.get(prop["dimension"], 0) + 1)
        by_action[prop["action"]] = (
            by_action.get(prop["action"], 0) + 1)
        proposal_rows.append({
            "id": prop["id"], "dimension": prop["dimension"],
            "action": prop["action"],
            "summary": prop["summary"],
            "requires_confirmation":
                prop.get("requires_confirmation"),
        })
    selection = d.get("gene_selection")
    if selection is None:
        gene_selection = {"channel": "absent_named",
                          "selected_ids": None,
                          "not_selected_ids": None,
                          "conflict_count": None}
    elif not isinstance(selection, dict):
        raise ValueError(
            f"gene_selection must be a dict or None, got "
            f"{type(selection).__name__}")
    else:
        for field in ("selected_ids", "not_selected_ids",
                      "conflicts"):
            if not isinstance(selection.get(field), list):
                raise ValueError(
                    f"gene_selection.{field} must be a list, "
                    f"got {type(selection.get(field)).__name__}")
        gene_selection = {
            "channel": "recorded",
            "selected_ids": list(selection["selected_ids"]),
            "not_selected_ids":
                list(selection["not_selected_ids"]),
            "conflict_count": len(selection["conflicts"]),
            "method": selection.get("method"),
        }
    conflict = _channel_counts(d, "conflict_disposition")
    rec = d.get("conflict_disposition")
    conflict["unresolved_proposal_ids"] = (
        [row.get("proposal_id") for row in rec.get("proposals")
         or [] if isinstance(row, dict)
         and row.get("disposition") != "addressed_by_name"]
        if isinstance(rec, dict) else None)
    expression = _channel_counts(d, "partial_gene_expression")
    rec = d.get("partial_gene_expression")
    expression["not_emitted_ids"] = (
        [row.get("gene_id") for row in rec.get("genes") or []
         if isinstance(row, dict)
         and row.get("status") == "not_emitted"]
        if isinstance(rec, dict) else None)
    return {
        "critique_proposal_count": len(proposal_rows),
        "critique_proposals_by_dimension":
            dict(sorted(by_dimension.items())),
        "critique_proposals_by_action":
            dict(sorted(by_action.items())),
        "critique_proposal_rows": proposal_rows,
        "gene_selection": gene_selection,
        "conflict_disposition": conflict,
        "partial_focus_disposition": _channel_counts(
            d, "partial_focus_disposition"),
        "partial_gene_expression": expression,
        "gene_deepening_self_report": _channel_counts(
            d, "gene_deepening_self_report"),
        "gene_self_report_scene_diff": _channel_counts(
            d, "gene_self_report_scene_diff"),
        "note": (
            "every channel split by its own statuses, absent "
            "channels named never read as zeros, no merged "
            "score; proposal and self-report counts are not "
            "design quality"),
    }


def _facade_reason(summary):
    parts = []
    sel = summary["gene_selection"]
    if sel["channel"] == "absent_named":
        parts.append("基因供给记录缺席具名（未咨询 LLM 或无"
                     "基因集时不冒充已供给）")
    else:
        parts.append(
            f"供给 LLM 基因 {len(sel['selected_ids'])} 条、"
            f"扣下 {len(sel['not_selected_ids'])} 条具名、"
            f"基因冲突提案 {sel['conflict_count']} 条")
    for label, key in (
            ("冲突处置", "conflict_disposition"),
            ("partial 焦点处置", "partial_focus_disposition"),
            ("partial 表达", "partial_gene_expression"),
            ("基因自报", "gene_deepening_self_report"),
            ("自报场景差分", "gene_self_report_scene_diff")):
        channel = summary[key]
        if channel["channel"] == "absent_named":
            parts.append(f"{label}通道缺席具名")
        else:
            counts = "、".join(
                f"{k} {v}" for k, v in
                sorted(channel["counts"].items()) if v)
            parts.append(f"{label}：{counts or '全零'}")
    return "；".join(parts)


def _facade_genes_stage(d):
    audit = d.get("gene_audit")
    proposals = d.get("critique_proposals")
    if proposals is None:
        proposals = []
    summary = _facade_summary(d, proposals)
    if audit is None:
        return _stage(
            "facade_genes", "absent_named",
            f"风格 {d['style_id']} 本轮无基因审计记录；立面表达"
            f"程度不可测，不冒充已核；"
            f"{_facade_reason(summary)}。",
            {"style_id": d["style_id"], "gene_audit": None,
             "critique_proposal_ids": [
                 row["id"] for row in
                 summary["critique_proposal_rows"]],
             "facade_summary": summary})
    if not isinstance(audit, dict):
        raise ValueError(
            f"gene_audit must be a dict or None, "
            f"got {type(audit).__name__}")
    expressed = audit.get("expressed") or []
    partial = audit.get("partial") or []
    gap = audit.get("gap") or []
    by_dimension = "、".join(
        f"{k} {v}" for k, v in
        summary["critique_proposals_by_dimension"].items())
    return _stage(
        "facade_genes", "recorded",
        f"风格 {audit.get('style_id', d['style_id'])} 基因审计："
        f"已表达 {len(expressed)}、部分表达 {len(partial)}、"
        f"能力缺口 {len(gap)}，三类分列不合成总分；"
        f"确认门提案 {len(proposals)} 条"
        + (f"（按 dimension 分列：{by_dimension}）"
           if by_dimension else "")
        + f"待建筑师确认、不自动执行；{_facade_reason(summary)}。",
        {
            "style_id": audit.get("style_id", d["style_id"]),
            "gene_set": audit.get("gene_set"),
            "expressed": copy.deepcopy(expressed),
            "partial": copy.deepcopy(partial),
            "gap": copy.deepcopy(gap),
            "critique_proposals": copy.deepcopy(proposals),
            "facade_summary": summary,
        })


def _degradation_summary(degradations):
    """Increment 207: the round's actual degradations, same screen.

    The gaps stage is titled 降级与假设 and its reason claimed
    不静默降级， but it only ever carried capability_gaps and
    assumptions -- the Degradation list itself (room scaled down,
    trait not emitted, fell back, ...) lives on the design result,
    not the decision record, so it never reached the trace the UE
    panel presents verbatim. A round with nineteen degradations
    read on screen exactly like a clean one apart from the gap /
    assumption counts. ``None`` means the caller did not supply
    the channel (older callers / archived traces): named absent,
    never read as zero degradations.
    """
    if degradations is None:
        return {
            "degradation_channel": "not_supplied_named",
            "degradation_count": None,
            "degradation_counts_by_kind": None,
            "degradations": None,
            "degradation_groups": None,
            "degradation_note": (
                "degradations were not supplied to the trace; "
                "absence here is not zero degradations"),
        }
    if not isinstance(degradations, list):
        raise ValueError(
            f"degradations must be a list or None, got "
            f"{type(degradations).__name__}")
    entries = []
    for i, entry in enumerate(degradations):
        if not isinstance(entry, dict):
            raise ValueError(
                f"degradations[{i}] must be a dict with "
                f"kind/element_id/detail, got "
                f"{type(entry).__name__}")
        for field in ("kind", "element_id", "detail"):
            if not isinstance(entry.get(field), str):
                raise ValueError(
                    f"degradations[{i}].{field} must be a "
                    f"string, got "
                    f"{type(entry.get(field)).__name__}")
        entries.append({field: entry[field] for field in
                        ("kind", "element_id", "detail")})
    by_kind = {}
    groups = []
    seen = {}
    for entry in entries:
        by_kind[entry["kind"]] = by_kind.get(entry["kind"], 0) + 1
        key = (entry["kind"], entry["element_id"],
               entry["detail"])
        if key in seen:
            groups[seen[key]]["occurrences"] += 1
        else:
            seen[key] = len(groups)
            groups.append({**entry, "occurrences": 1})
    return {
        "degradation_channel": "supplied",
        "degradation_count": len(entries),
        "degradation_counts_by_kind": dict(sorted(by_kind.items())),
        "degradations": entries,
        # Identical entries grouped with an occurrence count for
        # the same-screen rendering; the verbatim list above is
        # untouched and group occurrences sum to the count.
        "degradation_groups": groups,
        "degradation_note": (
            "degradations split by kind, never merged into a "
            "score; grouped identical entries keep their "
            "occurrence count"),
    }


def _assumption_summary(assumptions):
    """Increment 208: the round's assumptions, same screen.

    The gaps stage is titled 降级与假设 and, since increment
    207, its degradations render verbatim -- but the
    assumptions themselves (every value defaulted, clamped or
    substituted because the brief did not state it) only ever
    appeared as a count in the one-line reason. The verbatim
    list rode in detail, yet the rendered text the UE panel
    presents never showed what was actually assumed, so a
    round that defaulted the site, floors and style read on
    screen like one the brief fully determined apart from the
    number. Identical entries group with an occurrence count
    for rendering (the verbatim list is untouched and group
    occurrences sum to the count), like degradations.
    Malformed entries are refused by name.
    """
    if not isinstance(assumptions, list):
        raise ValueError(
            f"assumptions must be a list, got "
            f"{type(assumptions).__name__}")
    groups = []
    seen = {}
    for i, entry in enumerate(assumptions):
        if not isinstance(entry, str):
            raise ValueError(
                f"assumptions[{i}] must be a string, got "
                f"{type(entry).__name__}")
        if entry in seen:
            groups[seen[entry]]["occurrences"] += 1
        else:
            seen[entry] = len(groups)
            groups.append({"text": entry, "occurrences": 1})
    return {
        "assumption_count": len(assumptions),
        "assumption_groups": groups,
        "assumption_note": (
            "assumptions carried verbatim, grouped only for "
            "rendering with occurrence counts; a count alone "
            "never stands in for what was assumed"),
    }


def _capability_gap_summary(d, gaps):
    """Increment 213: capability gaps deduped by code, same screen.

    Increment 174 recorded structured gap records and deduped
    them by (code, detail) in the design response -- the
    masterplan real run's 60 gaps were the same unexpressible
    intent repeated per building -- but the trace the UE panel
    presents verbatim still only ever said the raw text count,
    so the inflated number 174 fixed elsewhere stayed on this
    screen. This summary recomputes the same dedupe from the
    records on the decision (scope is not part of the key, so a
    gap repeated per building counts once in unique_count while
    its scopes stay listed; a parity test pins this against
    llm.summarize_capability_gap_records). The verbatim text
    list is untouched. An absent records channel (pre-174 or
    hand-built) is named absent and the raw count is never
    dressed as deduped; a text/record count mismatch is named,
    not reconciled away. Malformed records are refused.
    """
    records = d.get("capability_gap_records")
    if records is None:
        return {
            "channel": "absent_named",
            "text_count": len(gaps),
            "total_count": None,
            "unique_count": None,
            "duplicate_count": None,
            "distinct_code_count": None,
            "code_counts": None,
            "groups": None,
            "count_mismatch": None,
            "basis": (
                "no capability_gap_records on this decision; "
                "the raw text count is presented un-deduped "
                "and is not a distinct-gap count"),
        }, None
    if not isinstance(records, list):
        raise ValueError(
            f"capability_gap_records must be a list or None, "
            f"got {type(records).__name__}")
    groups = []
    seen = {}
    code_counts = {}
    for i, record in enumerate(records):
        if not isinstance(record, dict):
            raise ValueError(
                f"capability_gap_records[{i}] must be a dict "
                f"with code/detail, got "
                f"{type(record).__name__}")
        code = record.get("code")
        detail = record.get("detail")
        scope = record.get("scope")
        if not isinstance(code, str) or not code.strip():
            raise ValueError(
                f"capability_gap_records[{i}].code must be a "
                f"non-empty string, got {code!r}")
        if not isinstance(detail, str) or not detail.strip():
            raise ValueError(
                f"capability_gap_records[{i}].detail must be "
                f"a non-empty string, got {detail!r}")
        if scope is not None and not isinstance(scope, str):
            raise ValueError(
                f"capability_gap_records[{i}].scope must be "
                f"a string or absent, got "
                f"{type(scope).__name__}")
        code_counts[code] = code_counts.get(code, 0) + 1
        key = (code, " ".join(detail.split()))
        if key in seen:
            group = groups[seen[key]]
            group["occurrences"] += 1
            if scope is not None and scope not in group["scopes"]:
                group["scopes"].append(scope)
        else:
            seen[key] = len(groups)
            groups.append({
                "code": code,
                "detail": detail,
                "scopes": [scope] if scope is not None else [],
                "occurrences": 1,
            })
    total = len(records)
    mismatch = None
    if len(gaps) != total:
        mismatch = {"text_count": len(gaps),
                    "record_count": total}
    return {
        "channel": "recorded",
        "text_count": len(gaps),
        "total_count": total,
        "unique_count": len(groups),
        "duplicate_count": total - len(groups),
        "distinct_code_count": len(code_counts),
        "code_counts": {code: code_counts[code]
                        for code in sorted(code_counts)},
        "groups": groups,
        "count_mismatch": mismatch,
        "basis": (
            "dedupe key is (code, whitespace-normalized "
            "detail); scope is not part of the key, so a gap "
            "repeated per building counts once in unique_count "
            "with its scopes listed; total_count is the raw "
            "count, comparable with pre-174 archives"),
    }, copy.deepcopy(records)


def _gaps_stage(d, degradations=None):
    gaps = d.get("capability_gaps") or []
    assumptions = d.get("assumptions") or []
    if not isinstance(gaps, list):
        raise ValueError("capability_gaps must be a list")
    assumption_summary = _assumption_summary(assumptions)
    summary = _degradation_summary(degradations)
    gap_summary, gap_records = _capability_gap_summary(d, gaps)
    if gap_summary["channel"] == "absent_named":
        gap_text = (
            f"能力缺口 {len(gaps)} 条（无结构化记录、"
            f"未按码去重具名）")
    else:
        gap_text = (
            f"能力缺口原始 {gap_summary['total_count']} 条、"
            f"按码去重 {gap_summary['unique_count']} 类"
            f"（重复 {gap_summary['duplicate_count']} 条、"
            f"{gap_summary['distinct_code_count']} 个 code "
            f"分列）")
        if gap_summary["count_mismatch"] is not None:
            gap_text += (
                f"；文本条数 {len(gaps)} 与记录条数 "
                f"{gap_summary['total_count']} 不一致具名")
    if summary["degradation_channel"] == "not_supplied_named":
        degradation_text = ("降级通道未供给、具名缺席"
                            "（不读作零降级）")
    elif summary["degradation_count"] == 0:
        degradation_text = "降级 0 条（通道已供给）"
    else:
        by_kind = "、".join(
            f"{kind} {count}"
            for kind, count in
            summary["degradation_counts_by_kind"].items())
        degradation_text = (
            f"降级 {summary['degradation_count']} 条"
            f"（按 kind 分列：{by_kind}）逐条具名随附")
    if (not gaps and not assumptions
            and summary["degradation_count"] == 0
            and gap_summary["count_mismatch"] is None
            and not gap_summary["total_count"]):
        reason = ("本轮无能力缺口、无默认假设记录、降级 0 条："
                  "brief 完全决定了方案（或记录为空，呈现端"
                  "不替它补）。")
    else:
        reason = (
            f"{gap_text}、默认/钳制假设 "
            f"{len(assumptions)} 条"
            + ("逐条具名随附" if assumptions else "")
            + f"、{degradation_text}，不静默降级。")
    return _stage("gaps_assumptions", "recorded", reason, {
        "capability_gaps": copy.deepcopy(gaps),
        "capability_gap_records": gap_records,
        "capability_gap_summary": gap_summary,
        "assumptions": copy.deepcopy(assumptions),
        **assumption_summary,
        **summary,
    })


def build_deliberation_trace(decision, *, prompt=None,
                             version=None,
                             degradations=None) -> dict:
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
        _gaps_stage(decision, degradations),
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
        if stage["stage_id"] == "parti_sketch":
            # Increment 205: named lines behind the summary.
            summary = stage["detail"].get(
                "style_typology_summary") or {}
            for conflict in summary.get("conflicts") or []:
                lines.append(f"   风格/类型冲突：{conflict}")
            for error in summary.get(
                    "llm_decision_errors") or []:
                lines.append(f"   风格/类型畸形：{error}")
            for notice in stage["detail"].get(
                    "lock_notices") or []:
                lines.append(f"   锁定提示：{notice}")
            # Increment 212: previous-round memory supply
            # behind the summary -- focus/withheld/gap/proposal
            # ids, trim basis, candidate selection and losers,
            # note verbatim. A trace built before
            # iteration_context_summary existed has no such
            # lines; nothing is invented for it here.
            iteration = stage["detail"].get(
                "iteration_context_summary")
            if iteration:
                if iteration["channel"] != "recorded":
                    lines.append(
                        "   上一轮迭代上下文：回执缺席具名"
                        "（不证明无上一轮、也不证明未供给）")
                else:
                    consumed = iteration["consumed_by_fallback"]
                    consumed_text = (
                        "回退未消费（consumed_by_fallback="
                        "False，不读作已消费）"
                        if consumed is False else
                        "consumed_by_fallback=True"
                        if consumed is True else
                        "consumed_by_fallback 未记录"
                        "（not_recorded，不发明已消费）")
                    lines.append(
                        f"   上一轮迭代上下文：来源 "
                        f"{'+'.join(iteration['sources'])}，"
                        f"supplied_to_llm_prompt="
                        f"{iteration['supplied_to_llm_prompt']}，"
                        f"{iteration['chars']} 字，"
                        f"{consumed_text}；供给不证明模型采用")
                    proposal = iteration["proposal_context"]
                    if proposal is not None:
                        lines.append(
                            f"   迭代上下文基因审计：applied="
                            f"{proposal['applied']}（审计风格 "
                            f"{proposal['audit_style_id']}、当前"
                            f"风格 "
                            f"{proposal['current_style_id']}、"
                            f"来源版本 "
                            f"{proposal['source_version']}）；"
                            f"trim_basis："
                            f"{proposal['trim_basis']}")
                        for label, ids in (
                                ("partial focus",
                                 proposal["partial_focus_ids"]),
                                ("partial withheld",
                                 proposal[
                                     "partial_withheld_ids"]),
                                ("gap", proposal["gap_ids"]),
                                ("提案",
                                 proposal["proposal_ids"])):
                            lines.append(
                                f"   迭代上下文 {label}："
                                + ("、".join(ids)
                                   if ids else "无"))
                        lines.append(
                            f"   迭代上下文 expressed "
                            f"{proposal['expressed_count']} 条"
                            f"（ids 扣下未供给："
                            + ("、".join(proposal[
                                "expressed_ids_withheld_"
                                "from_prompt"]) or "无")
                            + "）")
                    candidate = iteration["candidate_comparison"]
                    if candidate is not None:
                        origin = candidate["origin"]
                        lines.append(
                            f"   迭代上下文候选选择：已选 "
                            f"{candidate['selected_candidate_id']}"
                            f"（策略 "
                            f"{candidate['selected_strategy']}，"
                            f"origin="
                            f"{origin if origin is not None else '未记录'}"
                            f"，来源版本 "
                            f"{candidate['source_version']}，"
                            f"selection_reason_source="
                            f"{candidate['selection_reason_source']}"
                            f"，评估指标扣下="
                            f"{candidate['evaluation_metrics_withheld_from_prompt']}"
                            f"）")
                        lines.append(
                            "   迭代上下文候选落选："
                            + ("、".join(
                                candidate["non_selected_ids"])
                               or "无"))
                    if iteration["note"]:
                        lines.append(
                            f"   迭代上下文 note："
                            f"{iteration['note']}")
        if stage["stage_id"] == "candidates":
            detail = stage["detail"]
            for loser in detail.get("non_selected") or []:
                lines.append(
                    f"   落选 {loser['candidate_id']}"
                    f"（{loser.get('strategy')}）："
                    f"{loser.get('non_selection_reason')}")
            # Increment 210: every candidate verbatim behind
            # the summary -- rationale, axes, split evaluation,
            # departures, lock compliance, notes -- plus the
            # shared mapping / site-strategy receipts. A trace
            # built before candidate_summary existed has no
            # such lines; nothing is invented for it here.
            summary = detail.get("candidate_summary")
            if summary:
                labels = {"selected": "已选",
                          "non_selected": "落选",
                          "awaiting_selection": "待选"}
                for row in summary["rows"]:
                    evaluation = row.get("evaluation") or {}
                    lines.append(
                        f"   候选 {row['candidate_id']}"
                        f"［{labels[row['disposition']]}］"
                        f"（{row.get('strategy')}）："
                        f"{row.get('rationale')}；"
                        f"axes {row.get('axes')}；"
                        f"降级 {evaluation.get('degradation_count')}"
                        f" 条 {evaluation.get('degradation_kinds')}"
                        f"（评估分列、无合成排名）")
                    for departure in row[
                            "departures_from_brief"]:
                        lines.append(
                            f"   候选偏离 {row['candidate_id']}："
                            f"{departure}")
                    for compliance in row["lock_compliance"]:
                        lines.append(
                            f"   候选锁定 {row['candidate_id']}："
                            f"{compliance}")
                    for note in row["notes"]:
                        lines.append(
                            f"   候选提示 {row['candidate_id']}："
                            f"{note}")
                mapping = summary["external_asset_mapping"]
                if mapping["channel"] == "recorded":
                    lines.append(
                        f"   候选外部资产映射：{mapping['status']}"
                        f"；{mapping['note']}")
                lines.append(
                    f"   候选评估口径："
                    f"{summary['evaluation_basis']}")
        if stage["stage_id"] == "site_massing":
            # Increment 211: every strategy verbatim behind
            # the counts -- action, targets, basis,
            # not_claimed -- plus disposition rows that were
            # not faced by name. A trace built before
            # site_strategy_summary existed has no such lines;
            # nothing is invented for it here.
            site_summary = stage["detail"].get(
                "site_strategy_summary")
            if site_summary:
                for row in site_summary.get("rows") or []:
                    targets = ""
                    if row.get("target_edges"):
                        targets += f" edges={row['target_edges']}"
                    if row.get("target_compass"):
                        targets += (
                            f" compass={row['target_compass']}")
                    lines.append(
                        f"   场地策略 [{row['status']}/"
                        f"{row['category']}] {row['id']}"
                        f"{targets}：{row['action']}")
                    for basis in row.get("basis") or []:
                        lines.append(
                            f"   场地策略依据 {row['id']} "
                            f"({basis['source']})："
                            f"{basis['detail']}")
                    for claim in row.get("not_claimed") or []:
                        lines.append(
                            f"   场地策略不声称 {row['id']}："
                            f"{claim}")
                disposition = site_summary.get(
                    "disposition") or {}
                for row in disposition.get("rows") or []:
                    if row["disposition"] != "addressed_by_name":
                        lines.append(
                            f"   场地策略未具名面对："
                            f"{row['strategy_id']}"
                            f"（{row['status']}，"
                            f"{row['disposition']}；无面对证据、"
                            f"不证明被忽略、不自动仲裁）")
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
            # Increment 214: catalogue supply behind the
            # reason -- indexed/without-gene-set styles and
            # typologies verbatim, notes verbatim, absent
            # receipts and inconsistencies named. A trace
            # built before the summary existed invents no line.
            catalogue = stage["detail"].get(
                "masterplan_catalogue_summary")
            if catalogue:
                style_cat = catalogue["style_catalogue"]
                if style_cat["channel"] == "recorded":
                    lines.append(
                        "   总图风格目录索引："
                        + ("、".join(style_cat["styles_indexed"])
                           or "无"))
                    lines.append(
                        "   总图风格目录无基因集："
                        + ("、".join(
                            style_cat["styles_without_gene_set"])
                           or "无")
                        + f"；{_consumed_text(style_cat['consumed_by_fallback'])}")
                    if style_cat["note"]:
                        lines.append(
                            f"   总图风格目录注：{style_cat['note']}")
                else:
                    lines.append(
                        "   总图风格目录：回执缺席具名"
                        "（不证明未供给）")
                typo_cat = catalogue["typology_catalogue"]
                if typo_cat["channel"] == "recorded":
                    lines.append(
                        "   总图类型目录："
                        + ("、".join(typo_cat["typologies"])
                           or "无")
                        + f"；{_consumed_text(typo_cat['consumed_by_fallback'])}")
                    if typo_cat["note"]:
                        lines.append(
                            f"   总图类型目录注：{typo_cat['note']}")
                else:
                    lines.append(
                        "   总图类型目录：回执缺席具名"
                        "（不证明未供给）")
                for inconsistency in catalogue["inconsistencies"]:
                    lines.append(
                        f"   总图目录不一致：{inconsistency}")
        if stage["stage_id"] == "facade_genes":
            # Increment 209: named facade lines behind the
            # summary -- proposals verbatim, withheld genes,
            # unresolved conflicts, not-emitted partial genes.
            # A trace built before facade_summary existed has
            # no such lines; its reason already said what it
            # said and nothing is invented for it here.
            summary = stage["detail"].get("facade_summary")
            if summary:
                for row in summary["critique_proposal_rows"]:
                    lines.append(
                        f"   审查提案 [{row['dimension']}/"
                        f"{row['action']}] {row['id']}："
                        f"{row['summary']}")
                sel = summary["gene_selection"]
                if sel["channel"] == "recorded" and \
                        sel["not_selected_ids"]:
                    lines.append(
                        "   扣下未供给基因："
                        + "、".join(sel["not_selected_ids"]))
                for pid in summary["conflict_disposition"].get(
                        "unresolved_proposal_ids") or []:
                    lines.append(
                        f"   冲突未处置：{pid}（未具名面对、"
                        f"不自动仲裁）")
                for gid in summary[
                        "partial_gene_expression"].get(
                        "not_emitted_ids") or []:
                    lines.append(
                        f"   partial 未发射：{gid}")
        if stage["stage_id"] == "gaps_assumptions":
            for gap in stage["detail"].get("capability_gaps") or []:
                lines.append(f"   缺口：{gap}")
            # Increment 213: deduped-by-code gap summary on the
            # same screen; a trace built before the summary
            # existed invents no line.
            gap_summary = stage["detail"].get(
                "capability_gap_summary")
            if gap_summary is not None:
                if gap_summary["channel"] == "absent_named":
                    lines.append(
                        "   缺口汇总：无结构化记录、原始条数"
                        "未按码去重具名（不读作不同缺口数）")
                else:
                    code_text = "、".join(
                        f"{code} {count}" for code, count in
                        gap_summary["code_counts"].items())
                    lines.append(
                        f"   缺口汇总：原始 "
                        f"{gap_summary['total_count']} 条、按码"
                        f"去重 {gap_summary['unique_count']} 类"
                        f"（重复 "
                        f"{gap_summary['duplicate_count']} 条；"
                        f"code 分列：{code_text}）")
                    for group in gap_summary["groups"]:
                        if group["occurrences"] > 1:
                            scopes = (
                                "、".join(group["scopes"])
                                if group["scopes"]
                                else "未具名 scope")
                            lines.append(
                                f"   缺口重复 "
                                f"[{group['code']}] "
                                f"{group['detail']}"
                                f"（×{group['occurrences']}，"
                                f"scope：{scopes}）")
                    if gap_summary["count_mismatch"] is not None:
                        lines.append(
                            f"   缺口计数不一致：文本 "
                            f"{gap_summary['text_count']} 条 vs "
                            f"记录 {gap_summary['total_count']} "
                            f"条，具名不调和")
            # Increment 208: assumptions verbatim on the same
            # screen, not just their count in the reason. A
            # trace built before assumption_groups existed
            # falls back to its verbatim assumptions list.
            groups = stage["detail"].get("assumption_groups")
            if groups is None:
                groups = [{"text": text, "occurrences": 1}
                          for text in stage["detail"].get(
                              "assumptions") or []]
            for group in groups:
                times = (f"（×{group['occurrences']}）"
                         if group["occurrences"] > 1 else "")
                lines.append(
                    f"   假设：{group['text']}{times}")
            # Increment 207: degradations on the same screen;
            # a trace built before the channel existed names
            # the absence instead of reading as zero.
            detail = stage["detail"]
            if detail.get("degradation_channel") != "supplied":
                lines.append(
                    "   降级：通道未供给、具名缺席"
                    "（不读作零降级）")
            else:
                for group in detail.get(
                        "degradation_groups") or []:
                    times = (f"（×{group['occurrences']}）"
                             if group["occurrences"] > 1
                             else "")
                    lines.append(
                        f"   降级 [{group['kind']}/"
                        f"{group['element_id']}] "
                        f"{group['detail']}{times}")
    lines.append("（评估分列呈现，无合成总分/排名）")
    return "\n".join(lines)
