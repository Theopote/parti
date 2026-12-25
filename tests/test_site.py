"""SiteContext IR v0 (increment 14): plot/footprint split."""
import unittest

from parti.examples import cafe, house
from parti.ir import FloorPlan, PlacedRoom, Program, RoomUse, Site
from parti.massing import MassingParams, derive_massing
from parti.site import (Setbacks, SiteContext, buildable_envelope,
                        compass_of_edge, evaluate_site)
from parti.solver import solve


def kinds(result):
    return [d.kind for d in result.degradations]


def hand_plan(rooms, w=10.0, d=8.0, entrance="south"):
    site = Site(width_m=w, depth_m=d, entrance_edge=entrance)
    program = Program(building_type="house", rooms=[], site=site)
    return program, FloorPlan(rooms=rooms, site=site)


class TestValidation(unittest.TestCase):
    def test_bad_facts_rejected_by_name(self):
        with self.assertRaises(ValueError):
            Setbacks(south=-1)
        with self.assertRaises(ValueError):
            SiteContext(0, 10)
        with self.assertRaises(ValueError):
            SiteContext(10, 10, street_edges=())
        with self.assertRaises(ValueError):
            SiteContext(10, 10, street_edges=("up",))
        with self.assertRaises(ValueError):
            SiteContext(10, 10, street_edges=("south", "south"))
        with self.assertRaises(ValueError):
            SiteContext(10, 10, north_offset_deg=270)
        with self.assertRaises(ValueError):
            SiteContext(10, 10, preferred_main_orientation="south")
        with self.assertRaises(ValueError):
            SiteContext(10, 10, max_coverage=1.5)


class TestEnvelope(unittest.TestCase):
    def test_setbacks_shrink_envelope(self):
        ctx = SiteContext(16, 14, setbacks=Setbacks(
            south=3, north=1, east=2, west=2))
        env = buildable_envelope(ctx)
        self.assertEqual((env.x, env.y, env.w, env.d), (2, 3, 12, 10))
        self.assertEqual(env.area_m2, 120)

    def test_empty_envelope_named_not_clamped(self):
        prog, plan = hand_plan([])
        ctx = SiteContext(10, 8, setbacks=Setbacks(east=6, west=6))
        result = evaluate_site(prog, plan, ctx)
        self.assertIn("buildable_envelope_empty", kinds(result))
        self.assertEqual(result.metrics.envelope_area_m2, 0)

    def test_footprint_exceeds_envelope_named(self):
        prog = cafe()                      # footprint 10 x 14
        plan = solve(prog)
        ctx = SiteContext(12, 16, setbacks=Setbacks(
            south=3, north=1, east=2, west=2))   # envelope 8 x 12
        result = evaluate_site(prog, plan, ctx)
        self.assertIn("footprint_exceeds_envelope", kinds(result))

    def test_fitting_footprint_quiet(self):
        prog = house()                     # footprint 12 x 10
        plan = solve(prog)
        ctx = SiteContext(16, 14, setbacks=Setbacks(
            south=3, north=1, east=2, west=2))   # envelope 12 x 10
        result = evaluate_site(prog, plan, ctx)
        self.assertNotIn("footprint_exceeds_envelope", kinds(result))
        self.assertAlmostEqual(result.metrics.coverage, 120 / 224)
        self.assertAlmostEqual(result.metrics.open_area_m2, 104)


class TestDefaulted(unittest.TestCase):
    def test_no_context_speaks(self):
        prog = house()
        result = evaluate_site(prog, solve(prog))
        self.assertTrue(result.defaulted)
        self.assertIn("site_context_defaulted", kinds(result))
        self.assertEqual(result.metrics.coverage, 1.0)
        self.assertEqual(result.context.street_edges, ("south",))


class TestStreetAndEntrance(unittest.TestCase):
    def test_entrance_not_on_street(self):
        prog, plan = hand_plan([
            PlacedRoom("entry", RoomUse.ENTRY, 0, 0, 3, 2)])
        ctx = SiteContext(10, 8, street_edges=("north",))
        result = evaluate_site(prog, plan, ctx)
        self.assertIn("entrance_not_on_street", kinds(result))
        self.assertFalse(result.metrics.entrance_on_street)

    def test_corner_plot_frontage_sums(self):
        prog, plan = hand_plan([])
        ctx = SiteContext(16, 14, street_edges=("south", "east"))
        result = evaluate_site(prog, plan, ctx)
        self.assertEqual(result.metrics.street_frontage_m, 30)
        self.assertEqual(
            result.metrics.footprint_street_frontage_m, 18)

    def test_entry_off_street_named(self):
        prog, plan = hand_plan([
            PlacedRoom("entry", RoomUse.ENTRY, 3, 6, 3, 2),
            PlacedRoom("living", RoomUse.LIVING, 0, 0, 10, 6)])
        result = evaluate_site(prog, plan, SiteContext(10, 8))
        self.assertIn("entrance_room_off_street", kinds(result))

    def test_corridor_mediated_arrival_ok(self):
        prog = house()   # corridor strip on the south entrance edge
        result = evaluate_site(prog, solve(prog), SiteContext(12, 10))
        self.assertNotIn("entrance_room_off_street", kinds(result))

    def test_no_entry_room_not_judged_here(self):
        prog = cafe()    # enters through seating; openings owns door
        result = evaluate_site(prog, solve(prog), SiteContext(10, 14))
        self.assertNotIn("entrance_room_off_street", kinds(result))


class TestFrontage(unittest.TestCase):
    def test_compass_rotation(self):
        self.assertEqual(compass_of_edge("south", 0), "S")
        self.assertEqual(compass_of_edge("south", 45), "SW")
        self.assertEqual(compass_of_edge("north", -45), "NW")
        self.assertEqual(compass_of_edge("east", 180), "W")
        with self.assertRaises(ValueError):
            compass_of_edge("up")

    def test_preferred_orientation_share(self):
        prog, plan = hand_plan([
            PlacedRoom("living", RoomUse.LIVING, 0, 0, 6, 8)])
        ctx = SiteContext(10, 8, preferred_main_orientation="S")
        result = evaluate_site(prog, plan, ctx)
        # living touches south 6, north 6, west 8 -> S share 6/20
        self.assertAlmostEqual(
            result.metrics.preferred_frontage_share, 0.3)
        self.assertNotIn("main_room_frontage_missed", kinds(result))

    def test_preferred_orientation_missed_named(self):
        prog = house()   # living frontage is west only (solver v1)
        ctx = SiteContext(12, 10, preferred_main_orientation="S")
        result = evaluate_site(prog, solve(prog), ctx)
        self.assertIn("main_room_frontage_missed", kinds(result))
        self.assertEqual(result.metrics.preferred_frontage_share, 0.0)

    def test_north_offset_moves_frontage(self):
        prog, plan = hand_plan([
            PlacedRoom("living", RoomUse.LIVING, 0, 0, 6, 8)])
        ctx = SiteContext(10, 8, north_offset_deg=90,
                          preferred_main_orientation="W")
        result = evaluate_site(prog, plan, ctx)
        # south edge now faces W: 6 of 20 m
        self.assertAlmostEqual(
            result.metrics.preferred_frontage_share, 0.3)

    def test_no_exterior_main_room_share_is_none(self):
        prog, plan = hand_plan([
            PlacedRoom("living", RoomUse.LIVING, 3, 3, 4, 3)])
        ctx = SiteContext(10, 8, preferred_main_orientation="S")
        result = evaluate_site(prog, plan, ctx)
        self.assertIsNone(result.metrics.preferred_frontage_share)
        self.assertIn("main_room_frontage_missed", kinds(result))


class TestCoverageLimitAndMassing(unittest.TestCase):
    def test_coverage_limit_opt_in(self):
        prog, plan = hand_plan([])
        ctx = SiteContext(20, 16, max_coverage=0.2)  # 80/320=0.25
        result = evaluate_site(prog, plan, ctx)
        self.assertIn("coverage_exceeded", kinds(result))
        quiet = evaluate_site(prog, plan, SiteContext(20, 16))
        self.assertNotIn("coverage_exceeded", kinds(quiet))

    def test_massing_coverage_uses_plot_when_context_given(self):
        prog = house()
        plan = solve(prog)
        bare = derive_massing(prog, plan)
        self.assertEqual(bare.metrics.site_coverage, 1.0)
        ctx = SiteContext(24, 20)
        with_ctx = derive_massing(prog, plan, site_context=ctx)
        self.assertAlmostEqual(with_ctx.metrics.site_coverage, 0.25)
        limited = derive_massing(
            prog, plan, MassingParams(max_coverage=0.2),
            site_context=ctx)
        self.assertIn("coverage_exceeded",
                      [d.kind for d in limited.degradations])


if __name__ == "__main__":
    unittest.main()
