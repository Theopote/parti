"""Increment 85: multi-candidate parti reasoning.

One brief yields 2-3 genuinely different strategies (typology /
layout / solver strategy / style gene set), evaluated side by side
with no merged ranking and no auto-selection. Selection is the
architect's explicit act; its reason and factual non-selection
reasons land in the decision record. Locks constrain every
candidate; departing from a brief-stated value is a labelled
exploration.
"""
import json
import unittest

from parti.architect_agent import ArchitectSession, DesignBrief


def _propose(session, prompt="新中式合院住宅", **kw):
    return session.design_candidates(
        DesignBrief(prompt=prompt, use_llm=False), **kw)


class TestDesignCandidates(unittest.TestCase):
    def test_three_distinct_strategies_no_auto_selection(self):
        s = ArchitectSession()
        out = _propose(s)
        assert out["status"] == "awaiting_architect_selection"
        assert out["result"] is None
        assert s.version == 0 and s.snapshots == []
        cands = out["comparison"]["candidates"]
        assert len(cands) == 3
        axes = [tuple(sorted(c["axes"].items())) for c in cands]
        assert len(set(axes)) == 3
        # Stated style (新中式) is kept by every candidate.
        assert {c["axes"]["style_id"] for c in cands} == {"neo_chinese"}
        # Typology explores alternatives, labelled as departures.
        assert cands[0]["departures_from_brief"] == []
        assert any("typology" in d
                   for d in cands[1]["departures_from_brief"])
        # Evaluation listed separately; no merged ranking anywhere.
        for c in cands:
            assert "metrics" in c["evaluation"]
            assert c["evaluation"]["gene_summary"]["gene_set"] == "chinese"
        assert "score" not in json.dumps(out["comparison"])
        assert "no candidate auto-selected" in \
            out["comparison"]["evaluation_basis"]

    def test_count_two_and_invalid_count(self):
        out = _propose(ArchitectSession(), count=2)
        assert len(out["comparison"]["candidates"]) == 2
        for bad in (1, 4, True, "3"):
            try:
                _propose(ArchitectSession(), count=bad)
            except ValueError:
                pass
            else:
                raise AssertionError(f"count={bad!r} accepted")

    def test_selection_lands_in_decision_record(self):
        s = ArchitectSession()
        out = _propose(
            s, selected_candidate_id="cand_b_spatial_alternative",
            selection_reason="围合感优先，采光排序")
        assert out["status"] == "selected"
        result = out["result"]
        # cand_b explores o_courtyard for a u_courtyard brief.
        assert result.decision.typology == "o_courtyard"
        comp = result.decision.candidate_comparison
        assert comp["selected_candidate_id"] == \
            "cand_b_spatial_alternative"
        assert comp["selection_reason"] == "围合感优先，采光排序"
        assert comp["selection_reason_source"] == "architect"
        assert set(comp["non_selection_reasons"]) == {
            "cand_a_brief_faithful", "cand_c_compact_contrast"}
        assert all("not a system ranking" in r
                   for r in comp["non_selection_reasons"].values())
        assert any("candidate selection" in a
                   for a in result.decision.assumptions)
        # Snapshot + log carry the comparison; result serializes.
        assert s.snapshots[-1].decision.candidate_comparison == comp
        log = [e for e in s.design_log if e["event"] == "design"][-1]
        assert log["candidate_comparison"] == comp
        json.dumps(result.to_dict())

    def test_selection_without_reason_is_named_not_invented(self):
        out = _propose(ArchitectSession(),
                       selected_candidate_id="cand_a_brief_faithful")
        comp = out["comparison"]
        assert comp["selection_reason"] is None
        assert comp["selection_reason_source"] == "not_provided"

    def test_unknown_selection_rejected_nothing_built(self):
        s = ArchitectSession()
        try:
            _propose(s, selected_candidate_id="cand_z")
        except ValueError as exc:
            assert "cand_a_brief_faithful" in str(exc)
        else:
            raise AssertionError("unknown candidate accepted")
        assert s.version == 0

    def test_locks_constrain_every_candidate(self):
        s = ArchitectSession()
        s.lock("typology", "typology", "u_courtyard")
        s.lock("style_id", "style", "neo_chinese")
        out = _propose(s, prompt="一栋住宅")
        cands = out["comparison"]["candidates"]
        assert {c["axes"]["typology"] for c in cands} == {"u_courtyard"}
        assert {c["axes"]["style_id"] for c in cands} == {"neo_chinese"}
        # Still genuinely different: solver strategies differ.
        assert len({c["axes"]["solver_strategy"]
                    for c in cands}) == 3
        assert all(len(c["lock_compliance"]) == 2 for c in cands)

    def test_unstated_style_gets_labelled_contrast(self):
        out = _propose(ArchitectSession(), prompt="一栋住宅")
        cands = out["comparison"]["candidates"]
        assert cands[0]["axes"]["style_id"] == "neo_chinese"
        assert cands[2]["axes"]["style_id"] == "kyoto_machiya"
        assert any("style_id" in d
                   for d in cands[2]["departures_from_brief"])
        assert cands[2]["evaluation"]["gene_summary"]["gene_set"] == \
            "kyoto_machiya"

    def test_masterplan_candidates_vary_layout(self):
        out = _propose(ArchitectSession(), prompt="新中式建筑群园区")
        comp = out["comparison"]
        assert comp["is_masterplan"]
        layouts = [c["axes"]["masterplan_layout"]
                   for c in comp["candidates"]]
        assert len(set(layouts)) == 3
        assert all(c["axes"]["solver_strategy"] is None
                   for c in comp["candidates"])
        assert all("coverage_ratio" in c["evaluation"]["metrics"]
                   for c in comp["candidates"])


if __name__ == "__main__":
    unittest.main()
