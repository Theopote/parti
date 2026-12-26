"""WP-2 remainder: hillside site works in the hybrid compiler.

Terraced platforms, retaining walls, entrance steps and corridor
paving are emitted only where terrain levelling actually drops;
flat masterplans must compile exactly as before. Placement limits
(no slope direction in MasterplanResult, blocked flights, clipped
margins, unstepped corridor rises) are named degradations, never
silent omissions.
"""
import math
import unittest
from dataclasses import replace

from parti.examples import house
from parti.hybrid_compiler import compile_masterplan_hybrid
from parti.masterplan import (BuildingSlot, MasterplanMetrics,
                              MasterplanResult, MasterplanSpec,
                              PublicSpace, TerrainGrid, solve_masterplan)
from parti.typology import solve_typology


def prog(floors):
    h = house()
    h.site = replace(h.site, max_floors=floors)
    return h


def hillside():
    terrain = TerrainGrid(
        cell_size_m=10.0,
        heights_m=tuple(tuple(float(r) for _ in range(8))
                        for r in range(7)))
    return solve_masterplan(MasterplanSpec(
        name="t", layout="hillside_cluster", site_width_m=70.0,
        site_depth_m=60.0, skyline_gradient=True, terrain=terrain,
        building_programs=[(f"B{i}", prog(3), "bar", "")
                           for i in range(6)]))


def site_works(scene):
    return next((s for s in scene.shells if s.id == "site:site_works"),
                None)


def semantic_ids(shell, kind):
    return {f.semantic_id for f in shell.faces if f.kind == kind}


def hand_masterplan(slots, public=(), width=60.0, depth=60.0):
    return MasterplanResult(
        schema_version="1", name="t", layout="single_plot",
        site_width_m=width, site_depth_m=depth, axes=[],
        public_spaces=list(public), buildings=slots,
        metrics=MasterplanMetrics(
            layout="single_plot", site_area_m2=width * depth,
            building_count=len(slots), total_footprint_m2=0.0,
            total_gfa_m2=0.0, coverage_ratio=0.0, far=0.0,
            public_space_area_m2=0.0, min_actual_spacing_m=0.0,
            max_plinth_height_m=0.0),
        degradations=[])


class TestHillsideSiteWorks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.mp = hillside()
        cls.scene = compile_masterplan_hybrid(cls.mp)
        cls.sw = site_works(cls.scene)

    def test_every_building_gets_terrace_and_retaining(self):
        self.assertIsNotNone(self.sw)
        self.assertEqual(
            semantic_ids(self.sw, "terrace_platform"),
            {f"site:{b.id}:terrace" for b in self.mp.buildings})
        walls = semantic_ids(self.sw, "retaining_wall")
        for b in self.mp.buildings:
            self.assertTrue(
                any(w.startswith(f"site:{b.id}:retaining_")
                    for w in walls), b.id)

    def test_entrance_steps_for_every_building_riser_bounded(self):
        steps = semantic_ids(self.sw, "site_steps")
        for b in self.mp.buildings:
            mine = [s for s in steps
                    if s.startswith(f"site:{b.id}:entrance_step_")]
            # drop 1.467m -> 9 risers -> 8 tread boxes, landing is
            # the ground / terrace platform itself.
            self.assertEqual(len(mine), 8, b.id)
        # Bottom row cannot run south (site bound): side flight is
        # used and named; the rest run south, also named.
        details = {d.element_id: d.detail
                   for d in self.scene.degradations
                   if d.element_id.startswith("site:bldg")}
        self.assertIn("descending west", details["site:bldg_0"])
        self.assertIn("steps placed south", details["site:bldg_2"])
        for detail in details.values():
            self.assertIn("no terrain slope direction", detail)

    def test_corridor_paving_links_rows_not_across_spine(self):
        corridors = semantic_ids(self.sw, "corridor_paving")
        self.assertEqual(corridors, {
            "site:corridor:bldg_0:bldg_2",
            "site:corridor:bldg_1:bldg_3",
            "site:corridor:bldg_2:bldg_4",
            "site:corridor:bldg_3:bldg_5"})
        steps = semantic_ids(self.sw, "site_steps")
        corridor_steps = [s for s in steps if ":corridor:" in s]
        # 1.867m rise -> 11 risers -> 10 tread boxes per corridor.
        self.assertEqual(len(corridor_steps), 40)

    def test_terrace_top_matches_finished_floor_level(self):
        # Terrace platform top (UE cm z) equals base + plinth for a
        # principal building: no floating or buried threshold.
        b = next(b for b in self.mp.buildings if b.id == "bldg_4")
        top_cm = max(self.sw.vertices_cm[i][2]
                     for f in self.sw.faces
                     if f.semantic_id == "site:bldg_4:terrace"
                     for i in f.vertices)
        # neo_chinese plinth 0.9 < slot plinth 1.467, slot wins.
        self.assertAlmostEqual(
            top_cm, (b.base_elevation_m + b.plinth_height_m) * 100,
            places=3)


class TestFlatUnchanged(unittest.TestCase):
    def test_flat_courtyard_emits_no_site_works(self):
        mp = solve_masterplan(MasterplanSpec(
            name="t", layout="courtyard_complex", site_width_m=80.0,
            site_depth_m=70.0,
            building_programs=[(n, prog(3), "bar", "")
                               for n in "ABCD"]))
        scene = compile_masterplan_hybrid(mp)
        self.assertIsNone(site_works(scene))
        self.assertFalse(any(
            "site works" in d.detail or "terrace" in d.detail
            for d in scene.degradations))


class TestSiteWorksHonesty(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tp = solve_typology(house(), typology="bar", seed=0)

    def slot(self, sid, x, y, base=0.0, plinth=0.3, **kw):
        return BuildingSlot(
            id=sid, name=sid, x_m=x, y_m=y, w_m=12.0, d_m=10.0,
            base_elevation_m=base, plinth_height_m=plinth,
            style_id="plain", typology_plan=self.tp, **kw)

    def test_margin_clipped_by_public_space_named(self):
        # Plaza 0.5m east of the slot: east terrace margin clips
        # from 1.5m to 0.5m and must say so.
        slot = self.slot("a", 10.0, 20.0, base=0.0, plinth=1.2)
        plaza = PublicSpace(id="p", kind="plaza", x_m=22.5, y_m=18.0,
                            w_m=10.0, d_m=14.0, elevation_m=0.0)
        scene = compile_masterplan_hybrid(
            hand_masterplan([slot], public=[plaza]))
        clipped = [d for d in scene.degradations
                   if "margin clipped" in d.detail]
        self.assertEqual(len(clipped), 1)
        self.assertIn("east 0.50m", clipped[0].detail)

    def test_rotated_slot_site_works_skipped_named(self):
        slot = self.slot("a", 10.0, 20.0, base=0.0, plinth=1.2,
                         rotation_deg=15.0)
        scene = compile_masterplan_hybrid(hand_masterplan([slot]))
        self.assertIsNone(site_works(scene))
        self.assertTrue(any(
            "site works not emitted" in d.detail
            and "rotation_deg 15" in d.detail
            for d in scene.degradations))

    def test_corridor_rise_too_steep_for_gap_named_unstepped(self):
        # Facing pair, 1.0m gap, 2.0m level difference: paving at
        # the lower level, rise named unstepped, no fake steps.
        lo = self.slot("lo", 10.0, 10.0, base=0.0, plinth=0.3)
        hi = self.slot("hi", 10.0, 21.0, base=2.0, plinth=0.3)
        scene = compile_masterplan_hybrid(hand_masterplan([lo, hi]))
        sw = site_works(scene)
        self.assertIsNotNone(sw)
        self.assertEqual(semantic_ids(sw, "corridor_paving"),
                         {"site:corridor:hi:lo"})
        self.assertFalse(any(":corridor:" in s
                             for s in semantic_ids(sw, "site_steps")))
        self.assertTrue(any("unstepped" in d.detail
                            for d in scene.degradations))

    def test_blocked_entrance_steps_withheld_named(self):
        # Slot hard against the south site bound with a neighbour
        # west: neither south nor side flight fits.
        a = self.slot("a", 1.0, 0.5, base=0.0, plinth=1.8)
        west = self.slot("w", 1.0, 20.0, base=0.0, plinth=0.3)
        scene = compile_masterplan_hybrid(
            hand_masterplan([a, west], width=30.0, depth=40.0))
        self.assertTrue(any(
            "entrance steps not emitted" in d.detail
            for d in scene.degradations
            if d.element_id == "site:a"))
        sw = site_works(scene)
        self.assertIn("site:a:terrace",
                      semantic_ids(sw, "terrace_platform"))

    def test_degenerate_slot_named_not_crash(self):
        slot = self.slot("a", 10.0, 20.0, base=0.0, plinth=1.2)
        slot.w_m = -3.0
        scene = compile_masterplan_hybrid(hand_masterplan([slot]))
        self.assertTrue(any(
            "degenerate slot geometry" in d.detail
            for d in scene.degradations))


if __name__ == "__main__":
    unittest.main()
