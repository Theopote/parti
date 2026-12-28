"""Increment 115: deliberation trace (推敲过程可见, first step)."""
import copy
import unittest
from dataclasses import asdict

from parti.architect_agent import ArchitectSession, DesignBrief
from parti.deliberation import (SCHEMA, STAGE_IDS,
                                build_deliberation_trace,
                                render_deliberation_trace)


def _selected():
    s = ArchitectSession()
    r = s.design_candidates(
        DesignBrief(prompt="一座临水的中式茶馆，南向临街"), count=3,
        selected_candidate_id="cand_b_spatial_alternative",
        selection_reason="采光优先")
    return s, r["result"].decision


class DeliberationTraceTests(unittest.TestCase):
    def test_five_stages_in_order_with_losers_same_screen(self):
        _, d = _selected()
        trace = d.deliberation_trace
        self.assertEqual(trace["schema"], SCHEMA)
        self.assertEqual([s["stage_id"] for s in trace["stages"]],
                         list(STAGE_IDS))
        self.assertIsNone(trace["merged_ranking"])
        cand = trace["stages"][1]
        self.assertEqual(cand["status"], "recorded")
        self.assertEqual(cand["detail"]["selected_candidate_id"],
                         "cand_b_spatial_alternative")
        self.assertEqual(cand["detail"]["selection_reason"], "采光优先")
        losers = cand["detail"]["non_selected"]
        self.assertEqual(len(losers), 2)
        self.assertTrue(all(l["non_selection_reason"] for l in losers))
        self.assertTrue(all(l["evaluation"] for l in losers))
        text = render_deliberation_trace(trace)
        self.assertIn("采光优先", text)
        self.assertIn("落选 cand_a_brief_faithful", text)
        self.assertIn("无合成总分", text)
        # rule round named as such, never dressed as LLM reasoning
        self.assertIn("未咨询 LLM",
                      trace["stages"][0]["one_line_reason"])

    def test_single_path_absent_stages_named_not_invented(self):
        s = ArchitectSession()
        d = s.design(DesignBrief(prompt="一座小住宅")).decision
        trace = d.deliberation_trace
        by_id = {x["stage_id"]: x for x in trace["stages"]}
        self.assertEqual(by_id["candidates"]["status"], "absent_named")
        self.assertIn("不发明落选理由",
                      by_id["candidates"]["one_line_reason"])
        self.assertEqual(by_id["site_massing"]["status"],
                         "absent_named")
        self.assertIn("SiteContext",
                      by_id["site_massing"]["one_line_reason"])
        self.assertEqual(
            trace["stage_status_counts"]["absent_named"], 2)
        self.assertIs(s.design_log[-1]["deliberation_trace"], trace)

    def test_selection_without_reason_not_provided(self):
        s = ArchitectSession()
        r = s.design_candidates(
            DesignBrief(prompt="一座茶馆"), count=2,
            selected_candidate_id="cand_a_brief_faithful")
        cand = r["result"].decision.deliberation_trace["stages"][1]
        self.assertIsNone(cand["detail"]["selection_reason"])
        self.assertIn("not_provided", cand["one_line_reason"])
        self.assertIn("不替建筑师编造", cand["one_line_reason"])

    def test_carried_selection_named_not_fresh_choice(self):
        s, _ = _selected()
        d2 = s.design(DesignBrief(prompt="再深化一版")).decision
        cand = d2.deliberation_trace["stages"][1]
        self.assertEqual(
            cand["detail"]["candidate_comparison_source"]["origin"],
            "carried_from_session")
        self.assertIn("非本轮新选", cand["one_line_reason"])

    def test_malformed_records_refused_by_name(self):
        _, d = _selected()
        rec = asdict(d)
        rec["deliberation_trace"] = None
        with self.assertRaisesRegex(ValueError, "missing keys"):
            build_deliberation_trace(
                {k: v for k, v in rec.items() if k != "typology"})
        dup = copy.deepcopy(rec)
        dup["candidate_comparison"]["candidates"][1][
            "candidate_id"] = dup["candidate_comparison"][
                "candidates"][0]["candidate_id"]
        with self.assertRaisesRegex(ValueError,
                                    "duplicate candidate ids"):
            build_deliberation_trace(dup)
        bad_sel = copy.deepcopy(rec)
        bad_sel["candidate_comparison"][
            "selected_candidate_id"] = "nope"
        with self.assertRaisesRegex(ValueError, "not among candidates"):
            build_deliberation_trace(bad_sel)
        no_reason = copy.deepcopy(rec)
        no_reason["candidate_comparison"][
            "non_selection_reasons"] = {}
        with self.assertRaisesRegex(ValueError, "no recorded"):
            build_deliberation_trace(no_reason)
        with self.assertRaisesRegex(ValueError, "schema"):
            render_deliberation_trace({"schema": "other",
                                       "stages": []})

    def test_trace_detached_from_decision_record(self):
        _, d = _selected()
        d.deliberation_trace["stages"][1]["detail"][
            "non_selected"][0]["candidate_id"] = "mutated"
        self.assertNotIn(
            "mutated",
            d.candidate_comparison["non_selection_reasons"])


if __name__ == "__main__":
    unittest.main()
