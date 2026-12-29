"""Rule-planner honesty: defaults, clamps and unhonoured locks are named.

The deterministic planner always produces a plan, but anything the
brief did not determine must appear in ``decision.assumptions`` (or
``lock_notices`` for locks), and explicit invalid numerics are caller
errors rather than quietly replaced defaults.
"""
import math
import os
import unittest
from unittest import mock

import parti.architect_agent as agent
from parti.architect_agent import (ArchitectSession, DesignBrief,
                                   LockedElement, plan_from_brief)
from parti.examples import house
from parti.ir import Program, Site
from parti.llm import LlmTransportError


class TestAssumptions(unittest.TestCase):
    def test_empty_brief_names_every_default(self):
        d = plan_from_brief(DesignBrief(prompt=""))
        self.assertEqual(d.style_id, "neo_chinese")
        self.assertEqual(d.typology, "u_courtyard")
        joined = "\n".join(d.assumptions)
        for label in ("style:", "typology:", "program:",
                      "site width:", "site depth:", "max_floors:"):
            self.assertIn(label, joined)
        # Layout default is not reported for a single building.
        self.assertNotIn("masterplan_layout:", joined)

    def test_fully_stated_brief_has_no_assumptions(self):
        d = plan_from_brief(DesignBrief(
            prompt="24x20米两层新中式合院别墅",
            site_width_m=24.0, site_depth_m=20.0, max_floors=2,
            preferred_style="neo_chinese", preferred_typology="u_courtyard",
        ))
        self.assertEqual(d.assumptions, [])

    def test_unknown_preference_falls_back_to_keyword_named(self):
        d = plan_from_brief(DesignBrief(
            prompt="北欧木屋住宅", preferred_style="bogus_style"))
        self.assertEqual(d.style_id, "nordic_timber")
        self.assertTrue(any("bogus_style" in a and "keyword" in a
                            for a in d.assumptions))

    def test_unknown_preference_without_keyword_defaults_named(self):
        d = plan_from_brief(DesignBrief(
            prompt="住宅", preferred_typology="castle"))
        self.assertEqual(d.typology, "u_courtyard")
        self.assertTrue(any("castle" in a and "defaulted" in a
                            for a in d.assumptions))

    def test_prompt_clamps_are_named(self):
        d = plan_from_brief(DesignBrief(prompt="200x3米9层住宅"))
        self.assertEqual(d.site_width_m, 120.0)
        self.assertEqual(d.site_depth_m, 6.0)
        self.assertEqual(d.max_floors, 6)
        joined = "\n".join(d.assumptions)
        self.assertIn("200m clamped to 120m", joined)
        self.assertIn("3m clamped to 6m", joined)
        self.assertIn("9 clamped to 6", joined)

    def test_masterplan_layout_default_named_only_for_masterplan(self):
        d = plan_from_brief(DesignBrief(prompt="建筑群"))
        self.assertTrue(d.is_masterplan)
        self.assertTrue(any(a.startswith("masterplan_layout:")
                            for a in d.assumptions))
        # Program default is unused for a masterplan: not reported.
        self.assertFalse(any(a.startswith("program:")
                             for a in d.assumptions))


class TestExplicitValidation(unittest.TestCase):
    def test_non_positive_site_rejected(self):
        for kwargs in ({"site_width_m": 0}, {"site_width_m": -5.0},
                       {"site_depth_m": math.inf},
                       {"site_depth_m": "wide"}):
            with self.assertRaises(ValueError):
                plan_from_brief(DesignBrief(prompt="住宅", **kwargs))

    def test_bad_floors_rejected(self):
        for floors in (0, -1, 2.5, True):
            with self.assertRaises(ValueError):
                plan_from_brief(DesignBrief(prompt="住宅",
                                            max_floors=floors))


class TestLockHonesty(unittest.TestCase):
    def test_invalid_lock_value_named_not_dropped(self):
        locks = {"typology": LockedElement("typology", "typology", "castle")}
        d = plan_from_brief(DesignBrief(prompt="合院住宅"), locks=locks)
        self.assertTrue(any("castle" in n for n in d.lock_notices))

    def test_room_lock_named_as_capability_gap(self):
        locks = {"room:living": LockedElement("room:living", "room", "south")}
        d = plan_from_brief(DesignBrief(prompt="合院住宅"), locks=locks)
        self.assertTrue(any("room:living" in n and "not applied" in n
                            for n in d.lock_notices))

    def test_valid_lock_still_wins(self):
        locks = {"style_id": LockedElement("style_id", "style", "classical")}
        d = plan_from_brief(DesignBrief(prompt="新中式住宅"), locks=locks)
        self.assertEqual(d.style_id, "classical")
        self.assertTrue(any("kept locked style" in n
                            for n in d.lock_notices))


class TestSessionExecutionHonesty(unittest.TestCase):
    """design()/rollback()/lock() name what execution actually did."""

    def test_rule_design_names_inherited_example_fields(self):
        s = ArchitectSession("t1")
        r = s.design(DesignBrief(prompt="24x20米两层新中式合院别墅",
                                 use_llm=False))
        self.assertTrue(any("inherited from" in a and "example program" in a
                            for a in r.decision.assumptions))

    def test_relock_names_replaced_pin(self):
        s = ArchitectSession("t2")
        first = s.lock("style_id", "style", "classical")
        self.assertIsNone(first.replaced_pinned_value)
        second = s.lock("style_id", "style", "nordic_timber")
        self.assertEqual(second.replaced_pinned_value, "classical")

    def test_llm_requested_empty_prompt_named(self):
        s = ArchitectSession("t3")
        r = s.design(DesignBrief(prompt="  ", use_llm=True))
        self.assertEqual(r.decision.source, "rule_planner")
        self.assertTrue(any("prompt is empty" in d.detail
                            for d in r.degradations))

    def test_llm_site_divergence_named(self):
        base = house()
        llm_prog = Program(
            building_type=base.building_type, rooms=list(base.rooms),
            site=Site(width_m=30.0, depth_m=25.0, max_floors=3),
            corridor_width_m=base.corridor_width_m,
            stair_core=base.stair_core)
        s = ArchitectSession("t4")
        with mock.patch.object(agent, "translate_description",
                               return_value=(llm_prog, [])):
            r = s.design(DesignBrief(prompt="一栋住宅", use_llm=True,
                                     site_width_m=14.0, site_depth_m=12.0,
                                     max_floors=1))
        self.assertEqual(r.decision.source, "llm_planner")
        self.assertTrue(any("differs from decision site" in a
                            for a in r.decision.assumptions))
        self.assertTrue(any("not built" in a
                            for a in r.decision.assumptions))

    def test_masterplan_fixed_composition_and_floors_named(self):
        # Increment 135: use_llm=True now consults the LLM for
        # composition; a failed call falls back to the fixed
        # composition BY NAME (was: never consulted, increment
        # 134 pin flipped with attribution).
        s = ArchitectSession("t5")
        with mock.patch.object(
                agent, "translate_masterplan_description",
                side_effect=LlmTransportError("fake provider down")):
            r = s.design(DesignBrief(prompt="新中式建筑群",
                                     use_llm=True, max_floors=4))
        joined = "\n".join(r.decision.assumptions)
        self.assertIn("fixed 4-building program", joined)
        self.assertIn("not applied to masterplan buildings", joined)
        self.assertEqual(r.decision.source, "rule_planner")
        self.assertIsNone(r.decision.masterplan_composition)
        self.assertTrue(any(
            "LLM masterplan planning unavailable" in d.detail
            and "fell back to fixed rule composition" in d.detail
            for d in r.degradations))

    def test_masterplan_auto_mode_consults_and_names_fallback(self):
        # Increment 135 (flips the 134 pin): auto mode with
        # PARTI_LLM_* configured consults the LLM for the
        # masterplan composition; failure is a named fallback,
        # and explicit use_llm=False never calls it.
        env = {"PARTI_LLM_BASE_URL": "https://fake.invalid",
               "PARTI_LLM_API_KEY": "fake-not-a-key",
               "PARTI_LLM_MODEL": "fake-model"}
        with mock.patch.dict(os.environ, env), \
                mock.patch.object(
                    agent, "translate_masterplan_description",
                    side_effect=LlmTransportError("fake down")) as mp:
            r = ArchitectSession("t5-auto").design(
                DesignBrief(prompt="新中式建筑群"))
        self.assertEqual(mp.call_count, 1)
        self.assertTrue(any(
            "fell back to fixed rule composition" in d.detail
            for d in r.degradations))
        self.assertTrue(any(
            "fell back to fixed rule composition" in g
            for g in r.decision.capability_gaps))
        with mock.patch.object(
                agent, "translate_masterplan_description") as mp2:
            r2 = ArchitectSession("t5-off").design(
                DesignBrief(prompt="新中式建筑群", use_llm=False))
        self.assertEqual(mp2.call_count, 0)
        self.assertFalse(any("LLM masterplan" in d.detail
                             for d in r2.degradations))

    def test_rollback_preserves_seed_and_names_rederivation(self):
        s = ArchitectSession("t6")
        s.design(DesignBrief(prompt="24x20米两层新中式合院别墅",
                             use_llm=False, seed=7))
        rb = s.rollback(1)
        self.assertIsNotNone(rb)
        self.assertTrue(any("rollback: re-derived" in a and "seed 7" in a
                            for a in rb.decision.assumptions))
        self.assertEqual(s.snapshots[-1].seed, 7)

    def test_eviction_named_and_version_status_distinguishes(self):
        s = ArchitectSession("t7")
        with mock.patch.object(agent, "MAX_SNAPSHOTS", 2):
            for _ in range(3):
                r = s.design(DesignBrief(prompt="合院住宅", use_llm=False))
        self.assertEqual(s.evicted_versions, [1])
        self.assertTrue(any("snapshot version 1 evicted" in d.detail
                            for d in r.degradations))
        self.assertEqual(s.version_status(1), "evicted")
        self.assertEqual(s.version_status(99), "unknown")
        self.assertEqual(s.version_status(3), "available")
        self.assertIsNone(s.rollback(1))


if __name__ == "__main__":
    unittest.main()
