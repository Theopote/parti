"""Increment 116: 60-second demo script (queue item 2, step 2)."""
import copy
import io
import unittest
from contextlib import redirect_stdout

from parti.demo_script import (
    SEGMENT_IDS, TOTAL_SECONDS, build_demo_script,
    render_demo_script, validate_demo_script)

PROMPT = "一座新中式合院住宅"


class DemoScriptTests(unittest.TestCase):
    def test_selected_script_is_exactly_sixty_seconds_recorded(self):
        script = build_demo_script(
            PROMPT,
            selected_candidate_id="cand_b_spatial_alternative",
            selection_reason="采光优先")
        self.assertEqual(script["status"], "selected")
        self.assertEqual(script["source"], "rule_planner")
        self.assertEqual(script["total_seconds"], TOTAL_SECONDS)
        self.assertEqual(TOTAL_SECONDS, 60)
        self.assertEqual(
            [s["segment_id"] for s in script["segments"]],
            list(SEGMENT_IDS))
        self.assertEqual(
            [(s["start_s"], s["end_s"])
             for s in script["segments"]],
            [(0, 5), (5, 20), (20, 35), (35, 55), (55, 60)])
        self.assertEqual(script["segment_status_counts"],
                         {"recorded": 5, "absent_named": 0})
        self.assertIsNone(script["merged_ranking"])
        candidates = script["segments"][1]["detail"]["candidates"]
        self.assertEqual(len(candidates), 3)
        self.assertEqual(
            [c["screen_window_s"] for c in candidates],
            [[5, 10], [10, 15], [15, 20]])
        losers = [c for c in candidates
                  if c["candidate_id"]
                  != "cand_b_spatial_alternative"]
        self.assertTrue(
            all(c["non_selection_reason"] for c in losers))
        deliberation = script["segments"][2]
        self.assertEqual(
            deliberation["detail"]["deliberation_trace"]["schema"],
            "parti-deliberation-trace-v1")
        walk_in = script["segments"][3]
        self.assertFalse(walk_in["detail"]["neighbors_scanned"])
        self.assertEqual(
            len(walk_in["detail"]["camera_plan"]["views"]), 4)
        self.assertIn("包围盒", walk_in["narration"][-1])
        text = render_demo_script(script)
        self.assertIn("[00-05s]", text)
        self.assertIn("[55-60s]", text)
        self.assertIn("非渲染视频", text)

    def test_no_selection_stops_at_candidates_absent_named(self):
        script = build_demo_script(PROMPT)
        self.assertEqual(script["status"],
                         "awaiting_architect_selection")
        self.assertIsNone(script["source"])
        self.assertIsNone(script["version"])
        self.assertEqual(
            [s["status"] for s in script["segments"]],
            ["recorded", "recorded", "absent_named",
             "absent_named", "absent_named"])
        self.assertEqual(script["segment_status_counts"],
                         {"recorded": 2, "absent_named": 3})
        # Planned windows kept; nothing fabricated to fill them.
        self.assertEqual(script["segments"][4]["end_s"], 60)
        self.assertIn("不自动选定",
                      script["segments"][2]["narration"][0])
        self.assertIn("［缺席·具名］", render_demo_script(script))

    def test_selection_without_reason_stays_not_provided(self):
        script = build_demo_script(
            PROMPT, selected_candidate_id="cand_a_brief_faithful")
        detail = script["segments"][1]["detail"]
        self.assertIsNone(detail["selection_reason"])
        self.assertEqual(detail["selection_reason_source"],
                         "not_provided")
        self.assertIn("not_provided", " ".join(
            script["segments"][2]["narration"]))

    def test_unknown_candidate_and_bad_inputs_refused_by_name(self):
        with self.assertRaisesRegex(ValueError,
                                    "unknown selected"):
            build_demo_script(PROMPT,
                              selected_candidate_id="cand_z")
        with self.assertRaisesRegex(ValueError, "non-empty string"):
            build_demo_script("  ")
        with self.assertRaisesRegex(ValueError,
                                    "selected_candidate_id"):
            build_demo_script(PROMPT, selected_candidate_id="")
        with self.assertRaisesRegex(ValueError,
                                    "use_llm must be a bool"):
            build_demo_script(PROMPT, use_llm="yes")

    def test_validate_refuses_tampered_timeline(self):
        script = build_demo_script(
            PROMPT, selected_candidate_id="cand_a_brief_faithful")
        broken = copy.deepcopy(script)
        broken["segments"][1]["end_s"] = 25
        with self.assertRaisesRegex(ValueError, "window must be"):
            validate_demo_script(broken)
        ranked = copy.deepcopy(script)
        ranked["merged_ranking"] = ["cand_a_brief_faithful"]
        with self.assertRaisesRegex(ValueError, "merged_ranking"):
            validate_demo_script(ranked)
        awaiting = build_demo_script(PROMPT)
        fabricated = copy.deepcopy(awaiting)
        fabricated["segments"][3]["status"] = "recorded"
        with self.assertRaisesRegex(ValueError, "absent_named"):
            validate_demo_script(fabricated)

    def test_cli_demo_script_prints_timeline(self):
        from parti.__main__ import main

        out = io.StringIO()
        with redirect_stdout(out):
            main(["--demo-script", PROMPT,
                  "--demo-select", "cand_b_spatial_alternative",
                  "--demo-selection-reason", "采光优先"])
        self.assertIn("60 秒演示脚本", out.getvalue())
        self.assertIn("[35-55s] 走进去（四机位）", out.getvalue())
        out = io.StringIO()
        with redirect_stdout(out):
            main(["--demo-script", PROMPT])
        self.assertIn("awaiting_architect_selection",
                      out.getvalue())
        self.assertIn("［缺席·具名］", out.getvalue())


if __name__ == "__main__":
    unittest.main()
