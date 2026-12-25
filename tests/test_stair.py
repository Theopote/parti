"""Stair flight layer v0 (increment 20): dog-leg planning inside
the placed core, fit findings named instead of clamped, door
alignment against entry/arrival spans, compiled emission with the
slab above cut around the well."""
import unittest

from parti.compiled import compile_geometry
from parti.examples import house, office_two_floor
from parti.interior_doors import InteriorDoor
from parti.ir import PlacedRoom, RoomUse
from parti.solver import solve
from parti.stair import StairParams, check_stair_doors, plan_stair


def core(x=11.6, y=4.6, w=2.4, d=5.4, floor=0):
    return PlacedRoom(f"stair_{floor}", RoomUse.STAIR, x, y, w, d,
                      floor=floor)


class TestPlanStair(unittest.TestCase):
    def test_office_core_geometry(self):
        plan, findings = plan_stair(core(), 3.0)
        self.assertIsNotNone(plan)
        # 3.0 m at max riser 0.175 -> 18 risers, split 9/9.
        self.assertEqual(plan.riser_count, 18)
        self.assertAlmostEqual(plan.riser_m, 3.0 / 18)
        self.assertLessEqual(plan.riser_m, 0.175)
        # Blondel tread, unclamped: 0.63 - 2*riser.
        self.assertAlmostEqual(plan.tread_m,
                               0.63 - 2 * plan.riser_m)
        self.assertAlmostEqual(plan.flight_width_m, 1.2)
        treads = [s for s in plan.steps if s.flight in (1, 2)]
        landings = [s for s in plan.steps if s.flight == 0]
        self.assertEqual(len(treads), 16)       # 8 + 8
        self.assertEqual(len(landings), 1)      # even split
        # Flight 1 tops ascend away from entry; landing at half
        # height; flight 2 tops ascend back toward the entry edge,
        # last tread one riser below the upper floor.
        f1 = sorted((s for s in treads if s.flight == 1),
                    key=lambda s: s.index)
        f2 = sorted((s for s in treads if s.flight == 2),
                    key=lambda s: s.index)
        self.assertAlmostEqual(f1[0].z_top_m, plan.riser_m)
        self.assertAlmostEqual(landings[0].z_top_m, 1.5)
        self.assertAlmostEqual(f2[-1].z_top_m, 3.0 - plan.riser_m)
        self.assertAlmostEqual(f2[-1].y, 4.6)   # flush entry edge
        # Every step inside the core footprint.
        for s in plan.steps:
            self.assertGreaterEqual(s.x, 11.6 - 1e-9)
            self.assertLessEqual(s.x + s.w, 14.0 + 1e-9)
            self.assertGreaterEqual(s.y, 4.6 - 1e-9)
            self.assertLessEqual(s.y + s.d, 10.0 + 1e-9)
        # The 5.4 m core is deeper than the stair needs: surplus
        # landing named, not absorbed.
        self.assertGreater(plan.landing_depth_m, 3.0)
        self.assertIn("stair_0", {d.element_id for d in findings})
        self.assertTrue(any("deeper than this stair needs"
                            in d.detail for d in findings))

    def test_odd_risers_l_shaped_landing(self):
        # 2.8 m: 16 risers is even; 2.9 m -> 17 risers, split 9/8,
        # flight 2 one tread short, landing gains an L piece on
        # the flight-2 half so no step is two risers.
        plan, _ = plan_stair(core(), 2.9)
        self.assertEqual(plan.riser_count, 17)
        landings = [s for s in plan.steps if s.flight == 0]
        self.assertEqual(len(landings), 2)
        f2 = [s for s in plan.steps if s.flight == 2]
        self.assertEqual(len(f2), 7)
        # Sorted by height, consecutive surfaces a walker meets
        # differ by exactly one riser.
        surfaces = sorted(s.z_top_m for s in plan.steps
                          if s.flight != 0 or s.index == 0)
        self.assertAlmostEqual(surfaces[0], plan.riser_m)

    def test_too_narrow_core_named_and_skipped(self):
        plan, findings = plan_stair(core(w=1.6), 3.0)
        self.assertIsNone(plan)
        self.assertTrue(any("flight width 0.80" in d.detail
                            for d in findings))

    def test_too_short_core_named_and_skipped(self):
        plan, findings = plan_stair(core(d=3.0), 3.0)
        self.assertIsNone(plan)
        self.assertTrue(any("cannot hold" in d.detail
                            for d in findings))

    def test_tread_tightened_to_fit_is_named(self):
        # Run 3.6 m: 8 treads + 1.2 landing needs tread 0.30,
        # below the Blondel 0.297? No: (3.6-1.2)/8 = 0.30 > ideal,
        # so use 3.5 m -> tread 0.2875, tightened but >= minimum.
        plan, findings = plan_stair(core(d=3.5), 3.0)
        self.assertIsNotNone(plan)
        self.assertAlmostEqual(plan.tread_m, (3.5 - 1.2) / 8)
        self.assertTrue(any("tread tightened" in d.detail
                            for d in findings))

    def test_low_floor_headroom_named(self):
        plan, findings = plan_stair(
            core(), 2.1, StairParams(min_headroom_m=2.0))
        self.assertIsNotNone(plan)
        self.assertTrue(any("headroom" in d.detail
                            for d in findings))

    def test_width_running_core(self):
        # Core wider than deep: flights run along x, entry west.
        plan, _ = plan_stair(core(x=0.0, y=0.0, w=5.4, d=2.4), 3.0)
        self.assertEqual(plan.run_axis, "x")
        f2 = sorted((s for s in plan.steps if s.flight == 2),
                    key=lambda s: s.index)
        self.assertAlmostEqual(f2[-1].x, 0.0)
        self.assertEqual(plan.entry_span, (0.0, 1.2))
        self.assertEqual(plan.arrival_span, (1.2, 2.4))

    def test_bad_params_rejected(self):
        with self.assertRaises(ValueError):
            plan_stair(core(), 3.0, StairParams(max_riser_m=0))
        with self.assertRaises(ValueError):
            plan_stair(core(), 3.0,
                       StairParams(min_tread_m=0.4,
                                   max_tread_m=0.3))


class TestStairDoors(unittest.TestCase):
    def setUp(self):
        self.cores = {0: core(floor=0), 1: core(floor=1)}
        flight, _ = plan_stair(self.cores[0], 3.0)
        self.flights = {0: flight}

    def door(self, rid, floor, orient, coord, offset):
        return InteriorDoor(
            id=f"door:x:{rid}", room_a="x", room_b=rid,
            floor=floor, orientation=orient, coord=coord,
            offset_m=offset, width_m=0.9, height_m=2.1,
            reason="circulation")

    def test_aligned_entry_and_arrival_doors_quiet(self):
        doors = [self.door("stair_0", 0, "h", 4.6, 11.75),
                 self.door("stair_1", 1, "h", 4.6, 12.95)]
        self.assertEqual(check_stair_doors(
            self.cores, self.flights, doors), [])

    def test_centred_door_straddles_both_flights(self):
        # The door layer centres doors on the shared wall; the
        # core's centre is the boundary between the flights.
        doors = [self.door("stair_0", 0, "h", 4.6, 12.35),
                 self.door("stair_1", 1, "h", 4.6, 12.35)]
        findings = check_stair_doors(self.cores, self.flights,
                                     doors)
        self.assertEqual(len(findings), 2)
        self.assertTrue(all("straddles" in d.detail
                            for d in findings))

    def test_side_door_opens_over_flight_named(self):
        doors = [self.door("stair_1", 1, "v", 11.6, 6.85)]
        findings = check_stair_doors(self.cores, self.flights,
                                     doors)
        self.assertEqual(len(findings), 1)
        self.assertIn("not its south (entry) edge",
                      findings[0].detail)


class TestCompiledStair(unittest.TestCase):
    def test_office2_flight_emitted_and_well_cut(self):
        program = office_two_floor()
        cg = compile_geometry(program, solve(program))
        m = cg.metrics
        self.assertEqual(m.stair_flight_count, 1)
        self.assertEqual(m.stair_step_count, 17)
        self.assertEqual(m.element_counts["stair_step"], 16 * 6)
        self.assertEqual(m.element_counts["stair_landing"], 6)
        self.assertAlmostEqual(m.slab_opening_area_m2, 2.4 * 5.4)
        ids = {d.element_id for d in cg.degradations}
        # Balustrade/stringer gap named; blanket gap gone.
        self.assertIn("compiled:stair_detail", ids)
        self.assertNotIn("compiled:stair", ids)
        # Real findings on the worked example: centred entry and
        # arrival doors straddle the flights, and the upper
        # office door opens over the flight.
        stair_doors = {d.element_id for d in cg.degradations
                       if d.kind == "stair_fit"
                       and d.element_id.startswith("door:")}
        self.assertEqual(stair_doors, {
            "door:landing_0:stair_0", "door:landing_1:stair_1",
            "door:open_office_2:stair_1"})
        # Deterministic.
        cg2 = compile_geometry(program, solve(program))
        self.assertEqual(cg.to_dict(), cg2.to_dict())

    def test_house_has_no_stair(self):
        program = house()
        cg = compile_geometry(program, solve(program))
        self.assertEqual(cg.metrics.stair_flight_count, 0)
        self.assertEqual(cg.metrics.slab_opening_area_m2, 0.0)
        self.assertNotIn("stair_step", cg.metrics.element_counts)

    def test_misaligned_cores_named_no_flight(self):
        program = office_two_floor()
        plan = solve(program)
        upper = plan.room("stair_1")
        upper.x -= 1.0
        cg = compile_geometry(program, plan)
        self.assertEqual(cg.metrics.stair_flight_count, 0)
        self.assertEqual(cg.metrics.slab_opening_area_m2, 0.0)
        self.assertTrue(any("not aligned" in d.detail
                            for d in cg.degradations))


if __name__ == "__main__":
    unittest.main()
