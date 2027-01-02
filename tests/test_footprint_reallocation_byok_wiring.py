"""Footprint reallocation BYOK wiring (increment 258).

Increment 257 predeclared the three-layout rerun criteria
with a 27-call ceiling; this pins the run selection:
--byok-eval-set footprint-reallocation plans at 27 (one
round per case, not five intent-harness rounds), subsets
recompute and name their incomplete layouts, unknown ids
are refused, the runner grades each case against the 257
criteria, and llm mode without a key blocks by name with
no case run. Fake provider / rule mode only.
"""
import json
import os
import subprocess
import sys
import types
import unittest
from unittest import mock

import parti.eval_harness as harness
from parti.byok_eval import plan_byok_eval, select_byok_cases
from parti.eval_harness import (
    FOOTPRINT_REALLOCATION_PROBE_SET,
    run_footprint_reallocation_eval)

LABEL = "footprint_reallocation_probe_set_v1"


def _plan(selected, max_calls):
    return plan_byok_eval(
        len(selected), max_calls=max_calls,
        case_ids=[c.case_id for c in selected],
        masterplan_case_count=sum(
            1 for c in selected
            if c.expected_masterplan is True),
        design_rounds_per_case=1)


class FootprintReallocationByokWiringTests(unittest.TestCase):
    def test_whole_set_plan_is_predeclared_27(self):
        cases = [p.case for p in FOOTPRINT_REALLOCATION_PROBE_SET]
        selected, selection = select_byok_cases(
            cases, None, set_label=LABEL)
        self.assertEqual(selection["selection"],
                         "all_" + LABEL)
        plan = _plan(selected, 27)
        self.assertEqual(plan["worst_case_calls"], 27)
        self.assertEqual(plan["design_rounds_per_case"], 1)
        self.assertEqual(plan["status"], "ready")
        below = _plan(selected, 26)
        self.assertEqual(below["status"], "blocked")
        self.assertIn("27", below["blocked_reasons"][0])

    def test_subset_recomputes_cap_and_unknown_refused(self):
        cases = [p.case for p in FOOTPRINT_REALLOCATION_PROBE_SET]
        selected, selection = select_byok_cases(
            cases, ["probe-footprint-reallocation-street"],
            set_label=LABEL)
        self.assertEqual(
            selection["selected_case_ids"],
            ["probe-footprint-reallocation-street"])
        self.assertEqual(_plan(selected, 9)["worst_case_calls"], 9)
        with self.assertRaises(ValueError):
            select_byok_cases(cases, ["probe-nope"],
                              set_label=LABEL)

    def test_runner_rule_subset_named_not_scoreable(self):
        probes = FOOTPRINT_REALLOCATION_PROBE_SET[:1]
        result = run_footprint_reallocation_eval(
            "rule", probes=probes)
        self.assertEqual(result["status"], "ok")
        prov = result["provenance"]
        self.assertFalse(prov["layouts_complete"])
        self.assertEqual(prov["worst_case_calls"], 9)
        self.assertIn("NOT an LLM result",
                      prov["planner_label"])
        row = result["cases"][0]["footprint_reallocation"]
        # Rule round carries no LLM composition record:
        # named not_scoreable, never a cap-rate result.
        self.assertEqual(row["verdict"], "not_scoreable")
        summary = result["summary_by_dimension"][
            "footprint_reallocation"]
        self.assertEqual(summary["not_scoreable_count"], 1)
        self.assertIsNone(summary["cap_rate_total"])

    def test_runner_llm_without_key_blocked_no_case_run(self):
        with mock.patch.dict(os.environ, {}, clear=True):
            result = run_footprint_reallocation_eval("llm")
        self.assertEqual(result["status"], "blocked")
        self.assertEqual(result["cases"], [])
        self.assertEqual(
            result["provenance"]["worst_case_calls"], 27)
        self.assertTrue(result["provenance"]["layouts_complete"])

    def test_fake_session_grades_257_criterion(self):
        probe = FOOTPRINT_REALLOCATION_PROBE_SET[0]
        decision = types.SimpleNamespace(
            source="llm_planner", is_masterplan=True,
            masterplan_building_programs={
                "llm_calls_spent": 3, "buildings": [{}, {}]},
            masterplan_composition={
                "layout": "courtyard_complex", "buildings": []},
            masterplan_declared_vs_actual={"footprints": [
                {"name": "Main", "declared_width_m": 24,
                 "declared_depth_m": 16,
                 "verdict": "honored_as_declared"},
                {"name": "Wing", "declared_width_m": 12,
                 "declared_depth_m": 10,
                 "verdict": "honored_as_declared"}]})
        fake_result = types.SimpleNamespace(
            decision=decision, degradations=[])
        fake_session = mock.Mock()
        fake_session.design.return_value = fake_result
        with mock.patch.object(harness, "llm_configured",
                               return_value=True), \
                mock.patch.object(
                    harness, "ArchitectSession",
                    return_value=fake_session):
            result = run_footprint_reallocation_eval(
                "llm", probes=[probe])
        row = result["cases"][0]["footprint_reallocation"]
        self.assertEqual(row["verdict"],
                         "criterion_met_brief_required")
        self.assertEqual(row["cap_rate"], 0.0)
        honesty = result["cases"][0]["dimensions"]["honesty"]
        self.assertFalse(honesty["silent_fallback_detected"])

    def test_cli_plan_footprint_reallocation_27(self):
        env = {k: v for k, v in os.environ.items()
               if not k.startswith("PARTI_LLM_")}
        out = subprocess.run(
            [sys.executable, "-m", "parti", "--byok-eval-plan",
             "--byok-eval-set", "footprint-reallocation",
             "--byok-max-calls", "27"],
            capture_output=True, text=True, env=env, timeout=120)
        self.assertEqual(out.returncode, 0, out.stderr)
        payload = json.loads(out.stdout)
        self.assertEqual(payload["plan"]["worst_case_calls"], 27)
        self.assertEqual(payload["plan"]["status"], "ready")
        selection = payload["case_selection"]
        self.assertEqual(selection["case_set"],
                         "footprint-reallocation")
        self.assertTrue(selection["layouts_complete"])
        self.assertTrue(
            selection["footprint_reallocation_coverage"]
            ["wired_into_byok_run_selection"])


if __name__ == "__main__":
    unittest.main()
