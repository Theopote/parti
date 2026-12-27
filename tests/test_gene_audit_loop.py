"""Increment 84: gene_audit closed loop in architect_agent.

Critique gene self-evaluation lands in the decision record and
becomes the next round's proposal context; gap genes never get a
proposal (fake fix), and a style change does not silently apply
the old style's audit to the new one.
"""
import json
import unittest

from parti.architect_agent import ArchitectSession, DesignBrief


def _design(session, prompt="新中式合院住宅", **kw):
    return session.design(DesignBrief(prompt=prompt, use_llm=False, **kw))


class TestGeneAuditLoop(unittest.TestCase):
    def test_design_carries_gene_audit_in_decision(self):
        r = _design(ArchitectSession())
        audit = r.decision.gene_audit
        assert audit is not None
        assert audit["style_id"] == "neo_chinese"
        assert audit["gene_set"] == "chinese"
        total = (len(audit["expressed"]) + len(audit["partial"])
                 + len(audit["gap"]))
        assert total == 12
        # No merged score anywhere in the audit.
        assert "score" not in json.dumps(audit)


    def test_gap_genes_get_no_proposal(self):
        r = _design(ArchitectSession())
        gap_ids = [g["id"] for g in r.decision.gene_audit["gap"]]
        assert gap_ids  # neo_chinese has at least one gap gene
        for prop in r.decision.critique_proposals:
            for gid in gap_ids:
                assert gid not in prop["summary"]
                assert gid not in str(prop["args"])
            assert prop["requires_confirmation"] is True


    def test_first_design_has_no_proposal_context(self):
        r = _design(ArchitectSession())
        assert r.decision.proposal_context is None


    def test_second_design_carries_previous_audit_as_context(self):
        s = ArchitectSession()
        r1 = _design(s)
        r2 = _design(s, prompt="新中式合院住宅再深化")
        ctx = r2.decision.proposal_context
        assert ctx is not None
        assert ctx["source_version"] == r1.version
        assert ctx["style_id"] == "neo_chinese"
        assert ctx["partial_ids"] == [g["id"] for g in
                                      r1.decision.gene_audit["partial"]]
        assert ctx["gap_ids"] == [g["id"] for g in
                                  r1.decision.gene_audit["gap"]]
        assert "no proposal" in ctx["gap_policy"]
        assert any("proposal context" in a and "actionable focus" in a
                   for a in r2.decision.assumptions)


    def test_style_change_does_not_apply_old_audit(self):
        s = ArchitectSession()
        _design(s)
        r2 = _design(s, prompt="京都町屋住宅")
        assert r2.decision.style_id == "kyoto_machiya"
        assert r2.decision.proposal_context["style_id"] == "neo_chinese"
        assert any("not applied to the new style" in a
                   for a in r2.decision.assumptions)
        # The new design's own audit is for the new style.
        assert r2.decision.gene_audit["style_id"] == "kyoto_machiya"


    def test_plain_style_audit_says_no_gene_set(self):
        r = _design(ArchitectSession(), prompt="一栋住宅",
                    preferred_style="plain")
        assert r.decision.gene_audit["gene_set"] is None
        assert r.decision.gene_audit["gap"] == []
        # Design-choice proposal (switch style) still offered, gated.
        ids = [p["id"] for p in r.decision.critique_proposals]
        assert "prop_apply_neo_chinese" in ids


    def test_masterplan_audit_scope_named(self):
        r = _design(ArchitectSession(), prompt="新中式建筑群园区")
        assert r.decision.is_masterplan
        assert r.decision.gene_audit is not None
        assert any("gene audit scope" in a and "Main Hall" in a
                   for a in r.decision.assumptions)


    def test_decision_record_and_log_carry_audit(self):
        s = ArchitectSession()
        r = _design(s)
        snap = s.snapshots[-1]
        assert snap.decision.gene_audit == r.decision.gene_audit
        log = [e for e in s.design_log if e["event"] == "design"][-1]
        assert log["gene_audit"]["gene_set"] == "chinese"
        assert log["critique_proposal_ids"] == [
            p["id"] for p in r.decision.critique_proposals]
        # Whole result serializes (server returns to_dict()).
        json.dumps(r.to_dict())
