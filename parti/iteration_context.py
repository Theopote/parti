"""Iteration context brief for the LLM prompt (increment 92).

Candidate f③ of the AI-architect reasoning line. Two pieces of
session memory used to stop at the decision record: the previous
version's gene audit distilled as ``proposal_context`` (increment
84) and the candidate comparison a design was selected from
(increment 85). The LLM translating the next brief never saw
either, so it could neither deepen the partial genes the audit
flagged nor respect why the architect picked this candidate over
the others.

This module renders both into one intent-trimmed brief:

* Gene audit: partial genes are the actionable focus, trimmed to
  the intent-retrieved gene subset (increment 89) when one was
  selected -- partial genes outside the subset are named as
  withheld from this round's focus, not dropped silently. Gap
  genes are always named in full: trimming a capability gap out
  of the prompt is how a model fakes it. Expressed genes are
  trimmed to a count (their ids stay in the decision record).
  An audit from a different style is carried as a named
  non-application, never applied to the new style.
* Candidate comparison: only the selected candidate's strategy,
  axes and departures, the selection reason exactly as given
  (``not_provided`` stays explicit -- no reason is invented),
  and the factual non-selection reason per other candidate.
  Evaluation metrics are withheld from the prompt (they remain
  in ``decision.candidate_comparison``); no merged ranking is
  computed or implied.

The receipt returned alongside the brief records exactly what
was supplied and what was withheld, mirroring
``site_strategy_prompt`` (increment 91).
"""
from __future__ import annotations

from typing import Optional


def _id_list(value, field: str) -> list:
    if value is None:
        return []
    if not isinstance(value, (list, tuple)) or not all(
            isinstance(v, str) for v in value):
        raise ValueError(
            f"proposal_context.{field} must be a list of gene id "
            f"strings, got {value!r}")
    return list(value)


def iteration_brief(proposal_context: Optional[dict],
                    candidate_comparison: Optional[dict],
                    *, current_style_id: str,
                    selected_gene_ids: Optional[list] = None,
                    candidate_source: Optional[dict] = None):
    """Render the trimmed brief; return ``(brief, receipt)``.

    Both are ``None`` when neither source exists -- the caller
    names that absence instead of inventing context. Malformed
    input is refused by name rather than silently skipped.
    """
    if proposal_context is None and candidate_comparison is None:
        return None, None
    for name, value in (("proposal_context", proposal_context),
                        ("candidate_comparison",
                         candidate_comparison)):
        if value is not None and not isinstance(value, dict):
            raise ValueError(
                f"{name} must be a dict or None, got "
                f"{type(value).__name__}")

    lines = [
        "Iteration context from this design session follows. It "
        "is the architect's own previous-round record, not a "
        "template: deepen what it flags, respect the choice it "
        "records, and name in capability_gaps any gap gene your "
        "program leans on instead of faking it."]
    receipt = {
        "supplied_to_llm_prompt": True,
        "sources": [],
        "proposal_context": None,
        "candidate_comparison": None,
        "note": ("trimmed for the prompt: expressed gene ids and "
                 "candidate evaluation metrics stay in the "
                 "decision record; gap genes are never trimmed; "
                 "no merged ranking computed"),
    }

    if proposal_context is not None:
        receipt["sources"].append("proposal_context")
        ctx = proposal_context
        partial = _id_list(ctx.get("partial_ids"), "partial_ids")
        gap = _id_list(ctx.get("gap_ids"), "gap_ids")
        expressed = _id_list(ctx.get("expressed_ids"),
                             "expressed_ids")
        proposals = _id_list(ctx.get("proposal_ids"),
                             "proposal_ids")
        applied = ctx.get("style_id") == current_style_id
        if applied and selected_gene_ids is not None:
            selected = set(selected_gene_ids)
            focus = [g for g in partial if g in selected]
            withheld = [g for g in partial if g not in selected]
            trim_basis = ("intent-retrieved gene subset "
                          "(increment 89)")
        elif applied:
            focus, withheld = partial, []
            trim_basis = ("no intent subset selected (style has "
                          "no gene set); all partial genes listed")
        else:
            focus, withheld = [], partial
            trim_basis = ("audit style differs from current "
                          "style; not applied")
        receipt["proposal_context"] = {
            "source_version": ctx.get("source_version"),
            "audit_style_id": ctx.get("style_id"),
            "current_style_id": current_style_id,
            "applied": applied,
            "partial_focus_ids": focus,
            "partial_withheld_ids": withheld,
            "gap_ids": gap,
            "expressed_count": len(expressed),
            "expressed_ids_withheld_from_prompt": expressed,
            "proposal_ids": proposals,
            "trim_basis": trim_basis,
        }
        if applied:
            lines.append(
                f"Previous version {ctx.get('source_version')} "
                f"gene audit (style {ctx.get('style_id')!r}, "
                f"gene set {ctx.get('gene_set')!r}): "
                f"{len(expressed)} gene(s) expressed (ids in "
                f"the decision record).")
            lines.append(
                "PARTIAL genes to deepen this round "
                f"({len(focus)}): {focus or 'none'}")
            if withheld:
                lines.append(
                    "Partial genes withheld from this round's "
                    "focus by the intent-retrieved subset "
                    f"(named, not dropped): {withheld}")
            lines.append(
                "GAP genes (engine capability gaps; no proposal "
                "is offered for them and they must not be "
                f"faked): {gap or 'none'}")
            if proposals:
                lines.append(
                    "Confirmation-gated proposals from that "
                    f"audit (not auto-executed): {proposals}")
        else:
            lines.append(
                f"Previous version {ctx.get('source_version')} "
                f"gene audit was for style "
                f"{ctx.get('style_id')!r}; this design uses "
                f"{current_style_id!r}. Carried for the record "
                "only -- do not apply the old style's audit to "
                "the new style.")

    if candidate_comparison is not None:
        receipt["sources"].append("candidate_comparison")
        comp = candidate_comparison
        candidates = comp.get("candidates")
        if not isinstance(candidates, list) or not candidates:
            raise ValueError(
                "candidate_comparison.candidates must be a "
                "non-empty list")
        selected_id = comp.get("selected_candidate_id")
        chosen = next(
            (c for c in candidates
             if isinstance(c, dict)
             and c.get("candidate_id") == selected_id), None)
        if chosen is None:
            raise ValueError(
                f"candidate_comparison selected_candidate_id "
                f"{selected_id!r} is not among its candidates; "
                "refusing to render a selection that does not "
                "exist")
        non_selected = [c["candidate_id"] for c in candidates
                        if c.get("candidate_id") != selected_id]
        reasons = comp.get("non_selection_reasons") or {}
        if not isinstance(reasons, dict):
            raise ValueError(
                "candidate_comparison.non_selection_reasons "
                "must be a dict")
        # Increment 95: a selection carried from an earlier
        # round is named as carried, with its source version --
        # rendering it as a fresh choice would misstate when
        # the architect decided. Unknown origin (caller did
        # not supply candidate_source) is named as unknown.
        origin = (candidate_source or {}).get("origin")
        source_version = (candidate_source or {}).get(
            "source_version")
        receipt["candidate_comparison"] = {
            "selected_candidate_id": selected_id,
            "selected_strategy": chosen.get("strategy"),
            "non_selected_ids": non_selected,
            "selection_reason_source": comp.get(
                "selection_reason_source"),
            "origin": origin,
            "source_version": source_version,
            "evaluation_metrics_withheld_from_prompt": True,
        }
        if origin == "carried_from_session":
            lead = (f"Architect selected candidate "
                    f"{selected_id!r} in version "
                    f"{source_version} of this session "
                    f"(carried into this round; no new "
                    f"selection was made) ")
        elif origin == "rollback_snapshot":
            lead = (f"Architect selected candidate "
                    f"{selected_id!r} in version "
                    f"{source_version} (restored by rollback) ")
        else:
            lead = f"Architect selected candidate {selected_id!r} "
        lines.append(
            f"{lead}"
            f"(strategy {chosen.get('strategy')!r}, axes "
            f"{chosen.get('axes')}) from "
            f"{len(candidates)} candidates. Selection reason: "
            f"{comp.get('selection_reason')!r} "
            f"({comp.get('selection_reason_source')}); if the "
            "reason was not provided, do not invent one.")
        if chosen.get("departures_from_brief"):
            lines.append(
                "Selected candidate departures from the brief: "
                f"{chosen['departures_from_brief']}")
        for cid in non_selected:
            lines.append(
                f"Not selected {cid!r}: "
                f"{reasons.get(cid, 'no reason recorded')}")
        lines.append(
            "Do not silently switch to a non-selected "
            "candidate's strategy; if the current brief "
            "explicitly asks for a different direction, the "
            "current brief wins and the change is the "
            "architect's new instruction, not a ranking.")

    brief = "\n".join(lines)
    receipt["chars"] = len(brief)
    return brief, receipt
