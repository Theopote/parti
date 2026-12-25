"""Increment 39: typology layer must not degrade silently.

Before this, the non-bar path clamped a floor-5 room onto floor 1,
misreported unknown adjacency as cross-wing separation, emitted
negative/NaN volumes for bad sites or oversized structure modules,
duplicated solver-synthesised ids (stair_0) across wings, capped
corridor width without a word, and returned [] for empty candidates.
"""
import math
import unittest

from parti.examples import house, office_two_floor
from parti.ir import Program, RoomProgram, RoomUse, Site
from parti.typology import (generate_typology_massing, solve_typology,
                            typology_candidates)


def prog(rooms, site=None, corridor=1.2):
    return Program("house", rooms, site or Site(20, 16, max_floors=2),
                   corridor_width_m=corridor)


class MassingInputGate(unittest.TestCase):
    def test_nan_and_negative_site_rejected(self):
        for site in (Site(float("nan"), 16), Site(-20, 16),
                     Site(20, float("inf")), Site(20, 16, floor_height_m=0)):
            with self.assertRaises(ValueError):
                generate_typology_massing(site, "l_wing")

    def test_bad_max_floors_rejected(self):
        for floors in (0, 1.5, True):
            with self.assertRaises(ValueError):
                generate_typology_massing(
                    Site(20, 16, max_floors=floors), "bar")

    def test_negative_or_nan_module_rejected(self):
        for module in (-4.5, float("nan"), float("inf")):
            with self.assertRaises(ValueError):
                generate_typology_massing(
                    Site(20, 16), "l_wing", structure_module_m=module)

    def test_oversized_module_falls_back_and_speaks(self):
        vols, courts, _fp, degs = generate_typology_massing(
            Site(20, 20, max_floors=2), "l_wing", structure_module_m=20.5)
        self.assertTrue(all(v.w_m > 0 and v.d_m > 0 for v in vols))
        self.assertTrue(all(c.w_m > 0 and c.d_m > 0 for c in courts))
        self.assertTrue(any("too large" in d.detail for d in degs))

    def test_normal_module_unchanged_no_fallback_deg(self):
        _v, _c, _fp, degs = generate_typology_massing(
            Site(20, 16, max_floors=2), "u_courtyard",
            structure_module_m=4.5)
        self.assertFalse(any("too large" in d.detail for d in degs))


class SolveGate(unittest.TestCase):
    def test_floor_past_max_floors_rejected_in_every_typology(self):
        p = prog([RoomProgram("a", RoomUse.LIVING, 30, floor=5)])
        for typ in ("bar", "l_wing", "u_courtyard", "o_courtyard",
                    "podium_tower", "stepped_terrace"):
            with self.assertRaises(ValueError, msg=typ):
                solve_typology(p, typology=typ)

    def test_unknown_adjacency_rejected_not_misreported(self):
        p = prog([RoomProgram("a", RoomUse.LIVING, 30,
                              adjacent_to=("ghost",))])
        with self.assertRaises(ValueError):
            solve_typology(p, typology="u_courtyard")

    def test_duplicate_room_ids_rejected(self):
        p = prog([RoomProgram("a", RoomUse.LIVING, 30),
                  RoomProgram("a", RoomUse.BEDROOM, 15)])
        with self.assertRaises(ValueError):
            solve_typology(p, typology="l_wing")

    def test_nan_room_and_corridor_rejected(self):
        with self.assertRaises(ValueError):
            solve_typology(prog([RoomProgram("a", RoomUse.LIVING,
                                             float("nan"))]),
                           typology="l_wing")
        with self.assertRaises(ValueError):
            solve_typology(prog([RoomProgram("a", RoomUse.LIVING, 30)],
                                corridor=float("nan")),
                           typology="l_wing")
        with self.assertRaises(ValueError):
            solve_typology(prog([RoomProgram("a", RoomUse.LIVING, 30)],
                                corridor=-1.0),
                           typology="l_wing")

    def test_unknown_strategy_rejected_even_without_rooms(self):
        with self.assertRaises(ValueError):
            solve_typology(prog([]), typology="l_wing", strategy="bogus")


class PlacedIdentity(unittest.TestCase):
    def test_synthetic_ids_unique_across_wings(self):
        for typ in ("l_wing", "u_courtyard", "o_courtyard",
                    "podium_tower", "stepped_terrace"):
            tp = solve_typology(office_two_floor(), typology=typ)
            ids = [r.id for r in tp.floor_plan.rooms]
            self.assertEqual(len(ids), len(set(ids)), f"{typ}: {ids}")

    def test_gallery_id_collision_renamed_and_named(self):
        # A program room literally named like the gallery of an empty
        # wing must keep its id; the gallery is renamed and reported.
        p = prog([RoomProgram("east_wing_gallery", RoomUse.LIVING, 40),
                  RoomProgram("b", RoomUse.BEDROOM, 15),
                  RoomProgram("c", RoomUse.KITCHEN, 10),
                  RoomProgram("d", RoomUse.BATHROOM, 6),
                  RoomProgram("e", RoomUse.STUDY, 12)])
        tp = solve_typology(p, typology="u_courtyard")
        ids = [r.id for r in tp.floor_plan.rooms]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertIn("east_wing_gallery", ids)


class HonestDegradations(unittest.TestCase):
    def test_wide_corridor_cap_named(self):
        p = prog([RoomProgram("a", RoomUse.LIVING, 40),
                  RoomProgram("b", RoomUse.BEDROOM, 15),
                  RoomProgram("c", RoomUse.KITCHEN, 10),
                  RoomProgram("d", RoomUse.BATHROOM, 6),
                  RoomProgram("e", RoomUse.STUDY, 12),
                  RoomProgram("f", RoomUse.DINING, 14),
                  RoomProgram("g", RoomUse.ENTRY, 8),
                  RoomProgram("h", RoomUse.UTILITY, 6)],
                 corridor=3.0)
        tp = solve_typology(p, typology="u_courtyard")
        self.assertTrue(any("corridor width 3.0m" in d.detail
                            for d in tp.degradations))

    def test_self_adjacency_named_not_counted_as_hit(self):
        p = prog([RoomProgram("a", RoomUse.LIVING, 40,
                              adjacent_to=("a",)),
                  RoomProgram("b", RoomUse.BEDROOM, 15),
                  RoomProgram("c", RoomUse.KITCHEN, 10),
                  RoomProgram("d", RoomUse.BATHROOM, 6)])
        tp = solve_typology(p, typology="l_wing")
        self.assertTrue(any("self-adjacency" in d.detail
                            for d in tp.degradations))
        self.assertEqual(tp.metrics.adjacency_total, 1)
        self.assertEqual(tp.metrics.adjacency_satisfied, 0)

    def test_examples_still_solve_all_typologies(self):
        for example in (house, office_two_floor):
            for typ in ("bar", "l_wing", "u_courtyard", "o_courtyard",
                        "podium_tower", "stepped_terrace"):
                tp = solve_typology(example(), typology=typ)
                self.assertTrue(tp.floor_plan.rooms)
                self.assertTrue(all(
                    math.isfinite(r.x) and math.isfinite(r.y)
                    for r in tp.floor_plan.rooms))


class Candidates(unittest.TestCase):
    def test_empty_and_duplicate_candidates_rejected(self):
        with self.assertRaises(ValueError):
            typology_candidates(house(), ())
        with self.assertRaises(ValueError):
            typology_candidates(house(), ("bar", "bar"))

    def test_strategy_passthrough(self):
        cands = typology_candidates(house(), ("l_wing",),
                                    strategy="daylight")
        self.assertEqual(len(cands), 1)
        with self.assertRaises(ValueError):
            typology_candidates(house(), ("l_wing",), strategy="bogus")


if __name__ == "__main__":
    unittest.main()
