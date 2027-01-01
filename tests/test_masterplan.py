"""Masterplan honesty: nothing the spec asked for may vanish silently.

Extra buildings, unhonored spec fields, slots spilling past the site,
terrain edge-clamping, and per-building degradations must all reach the
top-level receipt; malformed numerics/terrain raise instead of being
absorbed.
"""
import math
import unittest
from dataclasses import replace

from parti.examples import cafe, house
from parti.ir import StairCore
from parti.masterplan import MasterplanSpec, TerrainGrid, solve_masterplan


def spec(**kw):
    base = dict(
        name="t", layout="single_plot", site_width_m=30.0, site_depth_m=30.0,
        building_programs=[("A", house(), "bar", "")],
    )
    base.update(kw)
    return MasterplanSpec(**base)


def details(mp, needle):
    return [d for d in mp.degradations if needle in d.detail]


class TestMasterplanHonesty(unittest.TestCase):
    def test_single_plot_extra_buildings_named_not_dropped(self):
        mp = solve_masterplan(spec(building_programs=[
            ("A", house(), "bar", ""), ("B", cafe(), "bar", "")]))
        self.assertEqual(mp.metrics.building_count, 1)
        skipped = details(mp, "extra buildings skipped")
        self.assertEqual(len(skipped), 1)
        self.assertIn("B", skipped[0].detail)

    def test_unhonored_street_edge_and_north_offset_named(self):
        mp = solve_masterplan(spec(street_edge="north", north_offset_deg=45.0))
        self.assertEqual(len(details(mp, "street_edge='north' is not honored")), 1)
        self.assertEqual(len(details(mp, "north_offset_deg=45.0 is not applied")), 1)
        clean = solve_masterplan(spec())
        self.assertEqual(details(clean, "not honored"), [])
        self.assertEqual(details(clean, "not applied"), [])

    def test_invalid_spec_numerics_raise(self):
        for kw in (dict(site_width_m=math.nan), dict(site_depth_m=-1.0),
                   dict(min_building_spacing_m=-2.0),
                   dict(max_coverage_ratio=1.5), dict(max_coverage_ratio=0.0),
                   dict(street_edge="up"), dict(north_offset_deg=math.inf)):
            with self.assertRaises(ValueError, msg=str(kw)):
                solve_masterplan(spec(**kw))

    def test_slots_beyond_site_named_per_building(self):
        mp = solve_masterplan(spec(
            layout="street_block",
            building_programs=[(f"B{i}", house(), "bar", "") for i in range(8)]))
        over = details(mp, "extends beyond")
        self.assertGreaterEqual(len(over), 4)
        self.assertTrue(all(d.kind == "site_overflow" for d in over))
        self.assertIn("east by", over[-1].detail)

    def test_in_bounds_layout_has_no_boundary_overflow(self):
        mp = solve_masterplan(spec(site_width_m=48.0, site_depth_m=42.0))
        self.assertEqual(details(mp, "extends beyond"), [])

    def test_terrain_grid_validation(self):
        for kw in (dict(heights_m=()), dict(heights_m=((0.0, 0.0), (1.0,))),
                   dict(cell_size_m=0.0), dict(heights_m=((math.nan,),)),
                   dict(origin_x_m=math.inf)):
            with self.assertRaises(ValueError, msg=str(kw)):
                TerrainGrid(**kw)
        # List input is normalized to tuples, not rejected.
        grid = TerrainGrid(heights_m=[[0.0, 1.0], [2.0, 3.0]])
        self.assertEqual(grid.heights_m, ((0.0, 1.0), (2.0, 3.0)))
        self.assertFalse(grid.is_flat)
        self.assertTrue(TerrainGrid().is_flat)

    def test_nonflat_terrain_clamping_named_flat_default_quiet(self):
        terrain = TerrainGrid(cell_size_m=5.0,
                              heights_m=((0.0, 0.0), (3.0, 3.0)))
        mp = solve_masterplan(spec(terrain=terrain))
        # Building footprint AND front garden both reach past the
        # 5m grid; both clampings are named (increment 45 — the
        # public-space one was previously silent).
        clamped = details(mp, "edge-clamped")
        self.assertEqual({d.element_id for d in clamped},
                         {"bldg_0", "front_garden"})
        flat = solve_masterplan(spec())
        self.assertEqual(details(flat, "edge-clamped"), [])

    def test_building_degradations_reach_top_level_receipt(self):
        mp = solve_masterplan(spec(
            site_width_m=12.0, site_depth_m=12.0,
            building_programs=[("A", house(), "u_courtyard", "")]))
        slot_degs = mp.buildings[0].typology_plan.degradations
        self.assertGreater(len(slot_degs), 0)
        propagated = [d for d in mp.degradations
                      if d.element_id.startswith("bldg_0:")]
        self.assertEqual(len(propagated), len(slot_degs))
        self.assertEqual({d.kind for d in propagated},
                         {d.kind for d in slot_degs})

    def test_slot_shallower_than_declared_core_degrades_not_crashes(self):
        # Increment 247, channel-probe real run: bespoke program
        # declared a 5.4 m-deep stair core, the courtyard north
        # slot is 5.0 m deep, and the refit kept the core unchanged
        # so IR validation raised out of the whole design (4 campus
        # cases errored). The slot is system-chosen, so the core
        # fits to it with a named degradation, anchor kept.
        prog = replace(house(), stair_core=StairCore(
            width_m=2.4, depth_m=5.4, anchor="west"))
        mp = solve_masterplan(spec(
            layout="courtyard_complex",
            building_programs=[("A", prog, "bar", "")],
            bespoke_program_buildings=("A",),
            interior_fitout=True))
        self.assertEqual(mp.metrics.building_count, 1)
        shrunk = details(mp, "stair core depth 5.40m exceeds "
                             "site depth 5.00m")
        self.assertEqual(len(shrunk), 1)
        self.assertEqual(shrunk[0].kind, "capability_gap")
        self.assertIn("not honored as declared", shrunk[0].detail)
        stairs = [r for r in
                  mp.buildings[0].typology_plan.floor_plan.rooms
                  if r.id.startswith("stair_")]
        self.assertTrue(stairs)
        for stair in stairs:
            self.assertGreaterEqual(stair.y, 0.0)
            self.assertLessEqual(stair.y + stair.d, 5.0 + 1e-9)
            self.assertEqual(stair.x, 0.0)  # west anchor kept

    def test_slot_narrower_than_declared_core_degrades_not_crashes(self):
        prog = replace(house(), stair_core=StairCore(
            width_m=2.4, depth_m=5.4, anchor="east"))
        mp = solve_masterplan(spec(
            site_width_m=6.0,
            building_programs=[("A", prog, "bar", "")]))
        shrunk = details(mp, "stair core width 2.40m leaves no "
                             "room width")
        self.assertEqual(len(shrunk), 1)
        self.assertIn("shrunk to 1.00m", shrunk[0].detail)

    def test_core_that_fits_slot_is_not_adjusted_or_named(self):
        prog = replace(house(), stair_core=StairCore(
            width_m=2.4, depth_m=5.4, anchor="east"))
        mp = solve_masterplan(spec(
            building_programs=[("A", prog, "bar", "")]))
        self.assertEqual(details(mp, "stair core depth"), [])
        self.assertEqual(details(mp, "stair core width"), [])


if __name__ == "__main__":
    unittest.main()
