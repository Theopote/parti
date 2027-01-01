"""Design pipeline stages extracted from architect_agent (increment 222).

The session-context carry stage (increment 185), the disposition
receipt stage (increment 186) and their sole helper
``attach_site_strategies`` (increment 86, promoted to a
public name on extraction so the re-export is not a new
cross-module private import; the old private name stays as an
alias in this module) moved verbatim from
``parti.architect_agent`` into ``DesignStagesMixin`` here.
``ArchitectSession`` inherits the mixin, so every existing call
(``session._carry_session_context(...)`` etc.) is unchanged, and
``architect_agent`` re-exports ``_attach_site_strategies``.
Dependency is one-way: this module never imports
``architect_agent`` at runtime (``DesignBrief`` is annotation-only),
so the receipt wording can be read without the full pipeline.
Behaviour, bases and wording are unchanged; only ownership moved.
"""
from __future__ import annotations

import copy
from typing import TYPE_CHECKING, Optional

from .gene_retrieval import (conflict_disposition_receipt,
                             select_genes_for_intent)
from .ir import Degradation
from .iteration_context import partial_focus_disposition_receipt
from .site_strategy import (derive_site_strategies,
                            site_strategy_disposition_receipt)

if TYPE_CHECKING:
    from .architect_agent import DesignBrief
    from .session_state import PartiDecision


def attach_site_strategies(brief: DesignBrief,
                            decision: PartiDecision,
                            degs: list,
                            entrance_edge: Optional[str],
                            entrance_source: str) -> None:
    """Increment 86: derive site strategies into the decision.

    Only from caller-stated facts. Site facts given without a
    SiteContext to attach them to are named and not used; a
    context whose plot differs from the decision site is named,
    never silently rescaled to fit the scene.
    """
    if brief.site_context is None:
        orphaned = [name for name, value in (
            ("site_neighbors", brief.site_neighbors),
            ("view_compass", brief.view_compass),
            ("terrain_drop_m", brief.terrain_drop_m),
            ("terrain_high_edge", brief.terrain_high_edge),
        ) if value is not None]
        if orphaned:
            note = (f"site strategy: {orphaned} supplied without "
                    "a site_context; not used (no plot/street/"
                    "north facts to attach them to)")
            decision.assumptions.append(note)
            degs.append(Degradation("capability_gap",
                                    "site_strategy", note))
        return
    result = derive_site_strategies(
        brief.site_context,
        neighbors=brief.site_neighbors,
        entrance_edge=entrance_edge,
        view_compass=brief.view_compass,
        terrain_drop_m=brief.terrain_drop_m,
        terrain_high_edge=brief.terrain_high_edge)
    decision.site_strategies = result.to_dict()
    degs.extend(result.degradations)
    statuses = {}
    for entry in result.strategies:
        statuses[entry.status] = statuses.get(entry.status, 0) + 1
    decision.assumptions.append(
        f"site strategy: {len(result.strategies)} entr"
        f"{'y' if len(result.strategies) == 1 else 'ies'} "
        f"derived from stated site receipts "
        f"(categories {result.to_dict()['categories']}, "
        f"statuses {statuses}); each cites its basis in "
        f"decision.site_strategies; entrance edge "
        f"{entrance_edge!r} ({entrance_source}); strategies are "
        "proposals for the architect, not auto-applied to the "
        "compiled geometry")
    ctx = brief.site_context
    if (abs(ctx.plot_width_m - decision.site_width_m) > 0.01
            or abs(ctx.plot_depth_m - decision.site_depth_m) > 0.01):
        note = (f"site strategy plot {ctx.plot_width_m:g}x"
                f"{ctx.plot_depth_m:g}m differs from decision "
                f"site {decision.site_width_m:g}x"
                f"{decision.site_depth_m:g}m; strategies argue "
                "from the stated plot, the scene was built on "
                "the decision site, neither was rescaled")
        decision.assumptions.append(note)
        degs.append(Degradation("capability_gap",
                                "site_strategy", note))


_attach_site_strategies = attach_site_strategies


class DesignStagesMixin:
    """Session-context carry + disposition receipt stages.

    Mixed into ``ArchitectSession``; methods run under the
    instance lock taken by ``design()`` (increment 184) and
    take no lock of their own.
    """

    def _carry_session_context(self, decision, degs,
                               _rollback_of,
                               _candidate_comparison) -> None:
        """Design pipeline stage: carry session memory into a round.

        Increment 185 (architecture queue P1-2, first step):
        extracted verbatim from design() -- candidate-selection
        carry (increment 95), proposal-context carry (increment
        84) and the rollback re-derivation note. Mutates
        ``decision`` (assumptions / candidate_comparison /
        proposal_context) and appends to ``degs``; behaviour and
        wording are unchanged, only the seam is new so later
        stages can be extracted the same way.
        """
        # Candidate selection is session memory (increment 95):
        # a fresh selection this round, else the live selection
        # carried from the round that made it, else -- on
        # rollback -- whatever selection the target snapshot
        # itself carried (rolling back past a selection clears
        # it; the newest selection must not leak into a rewound
        # timeline). Origin is recorded by name either way.
        comparison = None
        comparison_origin = None
        comparison_source_version = None
        if _candidate_comparison is not None:
            comparison = _candidate_comparison
            comparison_origin = "selected_this_round"
            comparison_source_version = self.version + 1
        elif _rollback_of is not None:
            if _rollback_of.decision.candidate_comparison is not None:
                comparison = (
                    _rollback_of.decision.candidate_comparison)
                comparison_origin = "rollback_snapshot"
                prior_source = (
                    _rollback_of.decision
                    .candidate_comparison_source or {})
                comparison_source_version = prior_source.get(
                    "source_version", _rollback_of.version)
        elif self._last_candidate_comparison is not None:
            comparison = self._last_candidate_comparison
            comparison_origin = "carried_from_session"
            comparison_source_version = (
                self._last_candidate_source_version)
        if comparison is not None:
            # Deep copy: the remembered selection and every
            # snapshot carrying it must not mutate each other
            # through a shared dict.
            decision.candidate_comparison = copy.deepcopy(
                comparison)
            sel = comparison["selected_candidate_id"]
            decision.candidate_comparison_source = {
                "origin": comparison_origin,
                "source_version": comparison_source_version,
                "selected_candidate_id": sel,
            }
            if comparison_origin == "selected_this_round":
                lead = (f"candidate selection: architect "
                        f"selected {sel!r}")
            elif comparison_origin == "carried_from_session":
                lead = (f"candidate selection carried from "
                        f"version {comparison_source_version}: "
                        f"architect selected {sel!r} then, no "
                        f"new selection was made this round, and "
                        f"the current brief wins if it asks for "
                        f"a different direction; the selection "
                        f"was")
            else:
                lead = (f"candidate selection restored from "
                        f"rollback snapshot (selected in version "
                        f"{comparison_source_version}): architect "
                        f"selected {sel!r} then")
            decision.assumptions.append(
                f"{lead} "
                f"from {len(comparison['candidates'])} "
                f"candidates; selection reason "
                f"{comparison['selection_reason']!r} "
                f"({comparison['selection_reason_source']}); "
                f"full comparison and non-selection reasons are in "
                f"decision.candidate_comparison")

        # Carry the previous version's gene audit into this round
        # as proposal context (increment 84): partial genes are
        # where a design move can still deepen expression; gap
        # genes stay named capability gaps and are never re-offered
        # as proposals. A style change makes the old audit
        # inapplicable to the new style -- say so, do not apply it.
        if self._last_proposal_context is not None:
            ctx = self._last_proposal_context
            decision.proposal_context = ctx
            if ctx["style_id"] == decision.style_id:
                decision.assumptions.append(
                    f"proposal context: version {ctx['source_version']} "
                    f"gene audit carried in for style "
                    f"{decision.style_id!r}; partial gene(s) "
                    f"{ctx['partial_ids']} are the actionable focus, "
                    f"gap gene(s) {ctx['gap_ids']} remain engine "
                    f"capability gaps with no proposal offered")
            else:
                decision.assumptions.append(
                    f"proposal context: version {ctx['source_version']} "
                    f"gene audit was for style {ctx['style_id']!r}, "
                    f"this design uses {decision.style_id!r}; carried "
                    f"for the record, not applied to the new style")

        if _rollback_of is not None:
            # Rollback re-derives from the stored decision, it does not
            # restore a stored scene: say so, and name what can differ.
            decision.assumptions.append(
                f"rollback: re-derived deterministically from version "
                f"{_rollback_of.version} decision with its original seed "
                f"{_rollback_of.seed}; LLM not re-run, current locks applied")
            if _rollback_of.decision.source == "llm_planner":
                degs.append(Degradation(
                    "capability_gap", "rollback",
                    f"version {_rollback_of.version} was LLM-planned; its "
                    "program is not stored, so rollback rebuilt the "
                    "rule-planner example program instead"))

    def _build_disposition_receipts(
            self, brief, decision, degs, entrance_for_strategy,
            entrance_source, _llm_consulted, _llm_attempt_failed,
            _llm_gap_texts, _site_prompt_entries,
            _gene_selection_obj, _rollback_of) -> None:
        """Design pipeline stage: disposition receipts.

        Increment 186 (architecture queue P1-2, second step):
        extracted verbatim from design() -- site-strategy
        attach, then the site-strategy (increment 99),
        conflict-proposal (increment 98) and partial-focus
        (increment 100) disposition receipts. Mutates
        ``decision`` (site_strategies / the three disposition
        records / assumptions) and appends to ``degs``;
        behaviour and wording are unchanged, only the seam is
        new. The LLM-tracking locals design() accumulated are
        passed in by name; nothing computed here leaks back.
        """
        attach_site_strategies(brief, decision, degs,
                                entrance_for_strategy,
                                entrance_source)

        # Increment 99: site-strategy disposition receipt. When
        # consulted (or attempted then failed), the entries
        # checked are the ones actually supplied to the LLM --
        # the final receipt re-derives after compilation and can
        # differ, and checking against it would credit/blame the
        # planner for entries it never saw. Otherwise the final
        # receipt's entries are enumerated as not_consulted.
        _final_site_entries = (
            (decision.site_strategies or {}).get("strategies", []))
        if _llm_consulted and _site_prompt_entries is not None:
            _site_disp_entries = _site_prompt_entries
            _site_disp_basis = (
                "llm_capability_gaps_checked_for_strategy_id")
            _site_consulted = True
        elif _llm_attempt_failed and _site_prompt_entries is not None:
            _site_disp_entries = _site_prompt_entries
            _site_disp_basis = (
                "llm_call_failed_rule_fallback_"
                "did_not_consume_site_strategies")
            _site_consulted = False
        elif _rollback_of is not None:
            _site_disp_entries = _final_site_entries
            _site_disp_basis = (
                "rollback_rederived_llm_not_rerun_"
                "original_disposition_not_carried")
            _site_consulted = False
        elif decision.is_masterplan:
            _site_disp_entries = _final_site_entries
            # Increment 136: a consulted masterplan with
            # site_context supplies strategies and is checked
            # above; reaching here consulted means no
            # site_context was given, named as such.
            _site_disp_basis = (
                "masterplan_llm_consulted_no_site_context_"
                "supplied" if _llm_consulted else
                "masterplan_llm_not_consulted")
            _site_consulted = False
        elif brief.site_context is None:
            _site_disp_entries = []
            _site_disp_basis = (
                "no_site_context_no_strategies_supplied")
            _site_consulted = False
        elif _llm_attempt_failed:
            _site_disp_entries = _final_site_entries
            _site_disp_basis = (
                "llm_call_failed_rule_fallback_"
                "did_not_consume_site_strategies")
            _site_consulted = False
        elif not brief.prompt.strip():
            _site_disp_entries = _final_site_entries
            _site_disp_basis = (
                "empty_prompt_no_strategies_supplied_to_llm")
            _site_consulted = False
        else:
            _site_disp_entries = _final_site_entries
            _site_disp_basis = "rule_planner_llm_not_consulted"
            _site_consulted = False
        decision.site_strategy_disposition = (
            site_strategy_disposition_receipt(
                _site_disp_entries, _llm_gap_texts,
                consulted=_site_consulted,
                basis=_site_disp_basis))
        _site_disp_counts = (
            decision.site_strategy_disposition["counts"])
        if sum(_site_disp_counts.values()):
            decision.assumptions.append(
                f"site strategy conflict/blocked entries: "
                f"{_site_disp_counts['addressed_by_name']} "
                f"addressed_by_name / "
                f"{_site_disp_counts['unresolved_not_addressed']} "
                f"unresolved_not_addressed / "
                f"{_site_disp_counts['not_consulted']} "
                f"not_consulted ({_site_disp_basis}); naming a "
                f"strategy id in capability_gaps is required "
                f"only when leaning on a conflict side or "
                f"needing a blocked fact, so unnamed is no "
                f"evidence faced, not proof ignored, and no "
                f"entry was auto-resolved")

        # Increment 98: conflict-proposal disposition receipt.
        # When no selection was supplied to an LLM (rule round,
        # masterplan, rollback), retrieval still runs here --
        # deterministically, for the record only -- so the
        # proposals the round did not face are enumerated as
        # not_consulted instead of invisible. gene_selection
        # stays None in those rounds: the planner did not
        # consult the subset, and this receipt must not imply
        # it did.
        if _gene_selection_obj is None and brief.prompt.strip():
            _gene_selection_obj = select_genes_for_intent(
                decision.style_id, brief.prompt)
        if _llm_consulted:
            _disp_basis = "llm_capability_gaps_checked_for_proposal_id"
        elif _llm_attempt_failed:
            _disp_basis = ("llm_call_failed_rule_fallback_"
                           "did_not_consume_proposals")
        elif _rollback_of is not None:
            _disp_basis = ("rollback_rederived_llm_not_rerun_"
                           "original_disposition_not_carried")
        elif decision.is_masterplan:
            _disp_basis = "masterplan_llm_not_consulted"
        elif not brief.prompt.strip():
            _disp_basis = "empty_prompt_no_selection_supplied"
        elif _gene_selection_obj is None:
            _disp_basis = "no_gene_set_for_style"
        else:
            _disp_basis = "rule_planner_llm_not_consulted"
        decision.conflict_disposition = (
            conflict_disposition_receipt(
                _gene_selection_obj.conflicts
                if _gene_selection_obj is not None else (),
                _llm_gap_texts,
                consulted=_llm_consulted,
                basis=_disp_basis))
        _disp_counts = decision.conflict_disposition["counts"]
        if sum(_disp_counts.values()):
            decision.assumptions.append(
                f"gene conflict proposals: "
                f"{_disp_counts['addressed_by_name']} "
                f"addressed_by_name / "
                f"{_disp_counts['unresolved_not_addressed']} "
                f"unresolved_not_addressed / "
                f"{_disp_counts['not_consulted']} not_consulted "
                f"({_disp_basis}); naming a proposal_id in "
                f"capability_gaps is not proof the choice was "
                f"sound, and no proposal was auto-arbitrated")

        # Increment 100: partial-focus disposition receipt.
        # When the iteration brief reached an LLM call (or an
        # attempted one), the focus checked is the trimmed set
        # actually supplied; otherwise the previous audit's
        # partial genes are enumerated untrimmed as
        # not_consulted (no subset trimming was performed for a
        # prompt that never happened), and a previous style's
        # partial genes are listed not-applied, never counted.
        _ctx = decision.proposal_context
        _receipt_pc = ((decision.iteration_context_prompt or {})
                       .get("proposal_context"))
        if _ctx is None:
            _pf_focus, _pf_withheld = [], []
            _pf_not_applied, _pf_gap = [], []
            _pf_consulted = False
            _pf_basis = ("no_previous_gene_audit_"
                         "no_partial_focus")
        elif _receipt_pc is not None and (
                _llm_consulted or _llm_attempt_failed):
            _pf_focus = _receipt_pc["partial_focus_ids"]
            _pf_gap = _receipt_pc["gap_ids"]
            if _receipt_pc["applied"]:
                _pf_withheld = _receipt_pc[
                    "partial_withheld_ids"]
                _pf_not_applied = []
            else:
                _pf_withheld = []
                _pf_not_applied = _receipt_pc[
                    "partial_withheld_ids"]
            _pf_consulted = _llm_consulted
            if _llm_consulted and _receipt_pc["applied"]:
                _pf_basis = ("llm_capability_gaps_checked_"
                             "for_partial_gene_id")
            elif _llm_consulted:
                _pf_basis = ("llm_consulted_previous_audit_"
                             "style_mismatch_not_applied")
            else:
                _pf_basis = ("llm_call_failed_rule_fallback_"
                             "did_not_consume_iteration_context")
        else:
            _pf_gap = _ctx["gap_ids"]
            _pf_withheld = []
            if _ctx["style_id"] == decision.style_id:
                _pf_focus = _ctx["partial_ids"]
                _pf_not_applied = []
                _pf_suffix = ""
            else:
                _pf_focus = []
                _pf_not_applied = _ctx["partial_ids"]
                _pf_suffix = ("_previous_audit_style_"
                              "mismatch_not_applied")
            _pf_consulted = False
            if _rollback_of is not None:
                _pf_basis = ("rollback_rederived_llm_not_"
                             "rerun_original_disposition_not_"
                             "carried" + _pf_suffix)
            elif decision.is_masterplan:
                _pf_basis = (
                    "masterplan_llm_consulted_iteration_"
                    "context_not_supplied" if _llm_consulted
                    else "masterplan_llm_not_consulted"
                ) + _pf_suffix
            elif not brief.prompt.strip():
                _pf_basis = ("empty_prompt_no_iteration_"
                             "context_supplied_to_llm"
                             + _pf_suffix)
            else:
                _pf_basis = ("rule_planner_llm_not_consulted"
                             + _pf_suffix)
        decision.partial_focus_disposition = (
            partial_focus_disposition_receipt(
                _pf_focus, _llm_gap_texts,
                consulted=_pf_consulted, basis=_pf_basis,
                withheld_ids=_pf_withheld,
                not_applied_ids=_pf_not_applied,
                gap_ids=_pf_gap))
        _pf_counts = decision.partial_focus_disposition["counts"]
        if sum(_pf_counts.values()):
            decision.assumptions.append(
                f"partial focus genes: "
                f"{_pf_counts['named_in_capability_gaps']} "
                f"named_in_capability_gaps / "
                f"{_pf_counts['unnamed_no_evidence']} "
                f"unnamed_no_evidence / "
                f"{_pf_counts['not_consulted']} not_consulted "
                f"({_pf_basis}); naming a partial gene in "
                f"capability_gaps reports it could not be "
                f"deepened or the program leans on its missing "
                f"part, and unnamed is deepened-or-ignored "
                f"indistinguishable (gene capability is a "
                f"static gene-set classification), so no "
                f"deepening is credited without evidence")
