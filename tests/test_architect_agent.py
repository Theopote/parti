"""Rule-planner honesty: defaults, clamps and unhonoured locks are named.

The deterministic planner always produces a plan, but anything the
brief did not determine must appear in ``decision.assumptions`` (or
``lock_notices`` for locks), and explicit invalid numerics are caller
errors rather than quietly replaced defaults.
"""
import math
import unittest

from parti.architect_agent import DesignBrief, LockedElement, plan_from_brief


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


if __name__ == "__main__":
    unittest.main()
