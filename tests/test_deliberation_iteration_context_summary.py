"""Increment 212: iteration-context receipt on the same screen.

Increment 92 recorded what previous-round memory was supplied
to the LLM prompt (gene-audit proposal context + candidate
selection, trimmed/withheld split, fallback consumption), but
the parti_sketch stage never presented it: an unapplied audit,
withheld partial genes, a carried candidate choice, or a brief
the fallback never consumed read on screen like no previous
round at all.
"""
import copy
import unittest
from dataclasses import asdict
from unittest import mock

import parti.architect_agent as agent
from parti.architect_agent import ArchitectSession, DesignBrief
from parti.deliberation import (build_deliberation_trace,
                                render_deliberation_trace)
from parti.examples import house
from parti.iteration_context import iteration_brief
from parti.llm import LlmConfigError

CTX = {
    "source_version": 3,
    "style_id": "neo_chinese",
    "gene_set": "chinese",
    "expressed_ids": ["courtyard_axis"],
    "partial_ids": ["roof_ridge", "lattice_screen"],
    "gap_ids": ["dougong_full"],
    "proposal_ids": ["prop_deepen_roof"],
}

COMP = {
    "candidates": [
        {"candidate_id": "cand_a", "strategy": "brief_faithful",
         "axes": {"typology": "courtyard"},
         "departures_from_brief": []},
        {"candidate_id": "cand_b",
         "strategy": "spatial_alternative",
         "axes": {"typology": "bar"},
         "departures_from_brief": ["typology explores bar"]},
    ],
    "selected_candidate_id": "cand_a",
    "selection_reason": None,
    "selection_reason_source": "not_provided",
    "non_selection_reasons": {"cand_b": "not selected"},
}


def _stage(trace):
    return [s for s in trace["stages"]
            if s["stage_id"] == "parti_sketch"][0]


def _fake(prompt, **kw):
    return house(), []


def _second_round():
    s = ArchitectSession("t212")
    s.design(DesignBrief(prompt="新中式合院住宅", use_llm=False))
    with mock.patch.object(agent, "translate_description",
                           _fake):
        return s.design(DesignBrief(
            prompt="新中式合院住宅再深化", use_llm=True))


class IterationContextSummaryTests(unittest.TestCase):
    def test_real_second_round_recorded_and_rendered(self):
        r2 = _second_round()
        receipt = r2.decision.iteration_context_prompt
        self.assertIsNotNone(receipt)
        stage = _stage(r2.decision.deliberation_trace)
        summary = stage["detail"]["iteration_context_summary"]
        self.assertEqual(summary["channel"], "recorded")
        self.assertEqual(summary["sources"],
                         ["proposal_context"])
        self.assertTrue(summary["supplied_to_llm_prompt"])
        # Success appends no consumed_by_fallback; absence is
        # named, never invented as consumed.
        self.assertNotIn("consumed_by_fallback", receipt)
        self.assertEqual(summary["consumed_by_fallback"],
                         "not_recorded")
        self.assertEqual(summary["chars"], receipt["chars"])
        self.assertEqual(summary["note"], receipt["note"])
        proposal = summary["proposal_context"]
        self.assertTrue(proposal["applied"])
        self.assertEqual(
            proposal["partial_focus_ids"],
            receipt["proposal_context"]["partial_focus_ids"])
        self.assertEqual(
            proposal["counts"]["gap"],
            len(receipt["proposal_context"]["gap_ids"]))
        self.assertIsNone(summary["candidate_comparison"])
        reason = stage["one_line_reason"]
        self.assertIn("上一轮迭代上下文已供给 LLM prompt",
                      reason)
        self.assertIn("供给不证明模型采用", reason)
        self.assertIn("not_recorded", reason)
        self.assertIn("基因审计已应用", reason)
        text = render_deliberation_trace(
            r2.decision.deliberation_trace)
        for gid in (proposal["partial_focus_ids"]
                    + proposal["partial_withheld_ids"]
                    + proposal["gap_ids"]):
            self.assertIn(gid, text)
        self.assertIn("trim_basis", text)
        self.assertIn(proposal["trim_basis"], text)
        self.assertIn(receipt["note"], text)

    def test_absent_receipt_named_not_proof(self):
        d = ArchitectSession("t212-absent").design(
            DesignBrief(prompt="一栋住宅",
                        use_llm=False)).decision
        self.assertIsNone(d.iteration_context_prompt)
        stage = _stage(d.deliberation_trace)
        summary = stage["detail"]["iteration_context_summary"]
        self.assertEqual(summary["channel"], "absent_named")
        self.assertIsNone(summary["sources"])
        self.assertIsNone(summary["proposal_context"])
        self.assertIn("not that there was no previous round",
                      summary["basis"])
        self.assertIn("回执缺席具名", stage["one_line_reason"])
        self.assertIn("不证明无上一轮",
                      stage["one_line_reason"])
        text = render_deliberation_trace(d.deliberation_trace)
        self.assertIn("上一轮迭代上下文：回执缺席具名", text)

    def test_fallback_not_consumed_not_read_as_consumed(self):
        s = ArchitectSession("t212-fallback")
        s.design(DesignBrief(prompt="新中式合院住宅",
                             use_llm=False))

        def failing(prompt, **kw):
            raise LlmConfigError("no key")

        with mock.patch.object(agent, "translate_description",
                               failing):
            r = s.design(DesignBrief(
                prompt="新中式合院住宅深化", use_llm=True))
        self.assertIs(
            r.decision.iteration_context_prompt[
                "consumed_by_fallback"], False)
        stage = _stage(r.decision.deliberation_trace)
        summary = stage["detail"]["iteration_context_summary"]
        self.assertIs(summary["consumed_by_fallback"], False)
        self.assertIn("回退未消费", stage["one_line_reason"])
        self.assertIn("不读作已消费", stage["one_line_reason"])
        text = render_deliberation_trace(
            r.decision.deliberation_trace)
        self.assertIn("回退未消费（consumed_by_fallback=False",
                      text)

    def test_style_mismatch_unapplied_and_candidate_carried(self):
        # Genuine receipt shape from iteration_brief itself:
        # audit style differs (not applied, all partial
        # withheld) plus a carried candidate selection.
        _, receipt = iteration_brief(
            CTX, COMP, current_style_id="kyoto_machiya",
            selected_gene_ids=["roof_ridge"],
            candidate_source={
                "origin": "carried_from_session",
                "source_version": 2,
                "selected_candidate_id": "cand_a"})
        d = asdict(ArchitectSession("t212-mismatch").design(
            DesignBrief(prompt="一栋住宅",
                        use_llm=False)).decision)
        d["iteration_context_prompt"] = receipt
        stage = _stage(build_deliberation_trace(d))
        summary = stage["detail"]["iteration_context_summary"]
        proposal = summary["proposal_context"]
        self.assertFalse(proposal["applied"])
        self.assertEqual(proposal["audit_style_id"],
                         "neo_chinese")
        self.assertEqual(proposal["current_style_id"],
                         "kyoto_machiya")
        self.assertEqual(proposal["partial_focus_ids"], [])
        self.assertEqual(
            sorted(proposal["partial_withheld_ids"]),
            ["lattice_screen", "roof_ridge"])
        self.assertEqual(proposal["gap_ids"], ["dougong_full"])
        self.assertEqual(proposal["expressed_count"], 1)
        candidate = summary["candidate_comparison"]
        self.assertEqual(candidate["selected_candidate_id"],
                         "cand_a")
        self.assertEqual(candidate["non_selected_ids"],
                         ["cand_b"])
        self.assertEqual(candidate["origin"],
                         "carried_from_session")
        self.assertEqual(candidate["source_version"], 2)
        self.assertTrue(candidate[
            "evaluation_metrics_withheld_from_prompt"])
        reason = stage["one_line_reason"]
        self.assertIn("基因审计未应用（风格不符）", reason)
        self.assertIn("partial focus 0、withheld 2、gap 1",
                      reason)
        self.assertIn("origin=carried_from_session", reason)
        text = render_deliberation_trace(
            build_deliberation_trace(d))
        self.assertIn("迭代上下文 partial withheld：", text)
        self.assertIn("roof_ridge", text)
        self.assertIn("迭代上下文候选落选：cand_b", text)
        self.assertIn("prop_deepen_roof", text)

    def test_malformed_receipts_refused_by_name(self):
        _, receipt = iteration_brief(
            CTX, COMP, current_style_id="neo_chinese",
            selected_gene_ids=["roof_ridge"])
        base = asdict(ArchitectSession("t212-bad").design(
            DesignBrief(prompt="一栋住宅",
                        use_llm=False)).decision)

        def mutated(fn):
            d = copy.deepcopy(base)
            r = copy.deepcopy(receipt)
            fn(r)
            d["iteration_context_prompt"] = r
            return d

        cases = [
            ("not a dict", "iteration_context_prompt must be",
             lambda r: None),
            ("sources not list", r"sources must be a list",
             lambda r: r.update(sources="proposal_context")),
            ("sources disagree", r"sources .* disagrees",
             lambda r: r.update(sources=["proposal_context"])),
            ("section not dict",
             r"proposal_context must be a dict",
             lambda r: r.update(proposal_context=["x"])),
            ("id list not list[str]", r"gap_ids must be a list",
             lambda r: r["proposal_context"].update(
                 gap_ids="dougong_full")),
            ("focus/withheld overlap", "overlap",
             lambda r: r["proposal_context"].update(
                 partial_withheld_ids=["roof_ridge"])),
            ("duplicate id", "duplicate",
             lambda r: r["proposal_context"].update(
                 gap_ids=["dougong_full", "dougong_full"])),
            ("expressed count mismatch",
             r"expressed_count .* disagrees",
             lambda r: r["proposal_context"].update(
                 expressed_count=5)),
            ("applied not bool", r"applied must be a bool",
             lambda r: r["proposal_context"].update(
                 applied="yes")),
            ("chars bool", r"chars must be a non-negative int",
             lambda r: r.update(chars=True)),
            ("chars negative",
             r"chars must be a non-negative int",
             lambda r: r.update(chars=-1)),
            ("supplied not bool",
             r"supplied_to_llm_prompt must be a bool",
             lambda r: r.update(supplied_to_llm_prompt=1)),
            ("consumed not bool",
             r"consumed_by_fallback must be a bool",
             lambda r: r.update(consumed_by_fallback="no")),
            ("selected also non-selected",
             "also appears in non_selected_ids",
             lambda r: r["candidate_comparison"].update(
                 non_selected_ids=["cand_a", "cand_b"])),
        ]
        for label, pattern, fn in cases:
            with self.subTest(label=label):
                if label == "not a dict":
                    d = copy.deepcopy(base)
                    d["iteration_context_prompt"] = ["x"]
                else:
                    d = mutated(fn)
                with self.assertRaisesRegex(ValueError,
                                            pattern):
                    build_deliberation_trace(d)

    def test_old_trace_without_summary_invents_no_lines(self):
        r2 = _second_round()
        old = copy.deepcopy(r2.decision.deliberation_trace)
        _stage(old)["detail"].pop("iteration_context_summary")
        text = render_deliberation_trace(old)
        self.assertNotIn("\n   上一轮迭代上下文", text)
        self.assertNotIn("\n   迭代上下文", text)


if __name__ == "__main__":
    unittest.main()
