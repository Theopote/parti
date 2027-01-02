"""Channel probe BYOK wiring (increment 236).

Increment 233 predeclared the probe criteria with a one-round
worst case of 120 calls (138 since increment 253 added the
footprint pair as set v2); 235 landed the scoring. This pins
the run selection: --byok-eval-set channel-probe plans at the
predeclared 138 (not five intent-harness rounds), a cap
below that blocks by name, subsets recompute and name their
incomplete pairing, unknown ids are refused, and the runner
executes exactly one design round per case with the probe
verdict in the archive shape. Fake provider / rule mode only --
no network, no key.
"""
import json
import os
import subprocess
import sys
import unittest
from unittest import mock

import parti.architect_agent as agent
import parti.eval_harness as harness
from parti.byok_eval import (build_byok_archive, byok_readiness,
                             plan_byok_eval, select_byok_cases)
from parti.eval_harness import (CHANNEL_PROBE_SET,
                                run_channel_probe_eval)
from parti.examples import house
from parti.ir import Program, Site

READY_ENV = {
    "PARTI_LLM_BASE_URL": "https://example.invalid/v1",
    "PARTI_LLM_API_KEY": "fake-key-for-tests",
    "PARTI_LLM_MODEL": "fake-model",
}


def _plan(selected, max_calls):
    return plan_byok_eval(
        len(selected), max_calls=max_calls,
        case_ids=[c.case_id for c in selected],
        masterplan_case_count=sum(
            1 for c in selected if c.expected_masterplan is True),
        design_rounds_per_case=1)


class ChannelProbeByokWiringTests(unittest.TestCase):
    def test_whole_set_plan_is_predeclared_138_not_five_rounds(self):
        cases = [p.case for p in CHANNEL_PROBE_SET]
        selected, selection = select_byok_cases(
            cases, None, set_label="channel_probe_set_v2")
        self.assertEqual(selection["selection"],
                         "all_channel_probe_set_v2")
        plan = _plan(selected, 138)
        self.assertEqual(plan["worst_case_calls"], 138)
        self.assertEqual(plan["design_rounds_per_case"], 1)
        self.assertEqual(plan["status"], "ready")
        below = _plan(selected, 137)
        self.assertEqual(below["status"], "blocked")
        self.assertIn("138", below["blocked_reasons"][0])

    def test_subset_recomputes_cap_and_unknown_id_refused(self):
        cases = [p.case for p in CHANNEL_PROBE_SET]
        selected, selection = select_byok_cases(
            cases, ["probe-density-explicit",
                    "probe-room-floor-explicit"],
            set_label="channel_probe_set_v2")
        # Fixed probe-set order regardless of request order.
        self.assertEqual(
            selection["selected_case_ids"],
            ["probe-room-floor-explicit",
             "probe-density-explicit"])
        # One single-building (2) + one masterplan (9) = 11.
        self.assertEqual(_plan(selected, 11)["worst_case_calls"],
                         11)
        with self.assertRaises(ValueError):
            select_byok_cases(cases, ["probe-nope"],
                              set_label="channel_probe_set_v2")

    def test_runner_one_round_per_case_rule_mode_named(self):
        probes = CHANNEL_PROBE_SET[:2]
        result = run_channel_probe_eval("rule", probes=probes)
        self.assertEqual(result["status"], "ok")
        prov = result["provenance"]
        self.assertEqual(prov["design_rounds_per_case"], 1)
        self.assertFalse(prov["pairing_complete"])
        self.assertEqual(prov["worst_case_calls"], 4)
        self.assertIn("NOT an LLM result",
                      prov["planner_label"])
        for case in result["cases"]:
            self.assertIn("channel_probe", case)
            # Rule round carries no LLM declaration record:
            # named not_scoreable, never model omission.
            self.assertEqual(
                case["channel_probe"]["verdict"],
                "not_scoreable_record_absent_named")
        summary = result["summary_by_dimension"]["channel_probe"]
        self.assertEqual(summary["case_count"], 2)
        self.assertNotIn("score", summary)

    def test_runner_llm_without_key_blocked_no_case_run(self):
        with mock.patch.dict(os.environ, {}, clear=True):
            result = run_channel_probe_eval("llm")
        self.assertEqual(result["status"], "blocked")
        self.assertEqual(result["cases"], [])
        self.assertEqual(
            result["provenance"]["worst_case_calls"], 138)
        self.assertTrue(result["provenance"]["pairing_complete"])

    def test_fake_provider_probe_archive_carries_verdict(self):
        base = house()
        rooms = []
        for room in base.rooms:
            floor = 1 if room.use.value == "bedroom" else 0
            rooms.append(type(room)(
                id=room.id, use=room.use,
                target_area_m2=room.target_area_m2,
                min_width_m=room.min_width_m,
                needs_daylight=room.needs_daylight,
                adjacent_to=tuple(
                    a for a in room.adjacent_to
                    if a in {r.id for r in base.rooms
                             if (r.use.value == "bedroom")
                             == (room.use.value == "bedroom")}),
                floor=floor))
        prog = Program(
            building_type=base.building_type, rooms=rooms,
            site=Site(width_m=30.0, depth_m=24.0, max_floors=2),
            corridor_width_m=base.corridor_width_m,
            stair_core=base.stair_core)
        probe = CHANNEL_PROBE_SET[0]
        with mock.patch.object(harness, "llm_configured",
                               return_value=True), \
                mock.patch.object(agent, "translate_description",
                                  return_value=(prog, [])):
            result = run_channel_probe_eval("llm", probes=[probe])
        self.assertEqual(
            result["cases"][0]["channel_probe"]["verdict"],
            "criterion_met_brief_required")
        archive = build_byok_archive(
            result, byok_readiness(READY_ENV),
            _plan([probe.case], 2), env=READY_ENV,
            selection={"selected_case_ids": [probe.case.case_id]})
        self.assertEqual(
            archive["summary_by_dimension"]["channel_probe"]
            ["by_credit_basis"], {"brief_required": 1})
        self.assertNotIn("fake-key-for-tests",
                         json.dumps(archive))

    def test_cli_plan_channel_probe_138(self):
        env = {k: v for k, v in os.environ.items()
               if not k.startswith("PARTI_LLM_")}
        out = subprocess.run(
            [sys.executable, "-m", "parti", "--byok-eval-plan",
             "--byok-eval-set", "channel-probe",
             "--byok-max-calls", "138"],
            capture_output=True, text=True, env=env, timeout=120)
        self.assertEqual(out.returncode, 0, out.stderr)
        payload = json.loads(out.stdout)
        self.assertEqual(payload["plan"]["worst_case_calls"], 138)
        self.assertEqual(payload["plan"]["status"], "ready")
        selection = payload["case_selection"]
        self.assertEqual(selection["case_set"], "channel-probe")
        self.assertTrue(selection["pairing_complete"])
        self.assertTrue(selection["channel_probe_coverage"]
                        ["wired_into_byok_run_selection"])


if __name__ == "__main__":
    unittest.main()
