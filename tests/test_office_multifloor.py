import subprocess
import sys
import unittest

from parti.examples import office, office_two_floor
from parti.ir import (FloorPlan, PlacedRoom, Program, RoomProgram, RoomUse,
                      Site, StairCore)
from parti.solver import candidates, evaluate, layout_distance, score, solve


def kinds(plan_or_degs):
    degs = getattr(plan_or_degs, "degradations", plan_or_degs)
    return {d.kind for d in degs}


class TestOffice(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.program = office()
        cls.plan = solve(cls.program)

    def test_office_clean(self):
        self.assertEqual(self.plan.degradations, [])
        s = score(self.program, self.plan)
        self.assertEqual(s["adjacency_satisfied"], "6/6")
        self.assertEqual(s["daylight_satisfied"], "3/3")
        self.assertEqual(s["min_width_satisfied"], "6/6")

    def test_office_program_shape(self):
        uses = {r.id: r.use for r in self.program.rooms}
        self.assertEqual(uses["reception"], RoomUse.ENTRY)
        self.assertEqual(uses["open_office"], RoomUse.OFFICE)
        self.assertEqual(uses["meeting"], RoomUse.MEETING)
        self.assertEqual(uses["pantry"], RoomUse.PANTRY)
        self.assertEqual(uses["wc"], RoomUse.WC)
        self.assertTrue(all(r.floor == 0 for r in self.program.rooms))


class TestTwoFloor(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.program = office_two_floor()
        cls.plan = solve(cls.program)

    def test_two_floor_clean(self):
        self.assertEqual(self.plan.degradations, [])
        s = score(self.program, self.plan)
        self.assertEqual(s["floors"], 2)
        self.assertEqual(s["core_aligned"], "2/2")
        self.assertEqual(s["adjacency_satisfied"], "10/10")
        self.assertEqual(s["daylight_satisfied"], "6/6")

    def test_core_aligned_and_rooms_on_their_floors(self):
        s0, s1 = self.plan.room("stair_0"), self.plan.room("stair_1")
        self.assertEqual((s0.x, s0.y, s0.w, s0.d), (s1.x, s1.y, s1.w, s1.d))
        self.assertEqual((s0.w, s0.d), (2.4, 5.4))
        for req in self.program.rooms:
            self.assertEqual(self.plan.room(req.id).floor, req.floor)

    def test_no_overlap_full_coverage_each_floor(self):
        for floor in (0, 1):
            rooms = self.plan.rooms_on_floor(floor)
            self.assertAlmostEqual(sum(r.area_m2 for r in rooms), 140.0,
                                   places=6)
            for i, a in enumerate(rooms):
                for b in rooms[i + 1:]:
                    x_ov = min(a.x + a.w, b.x + b.w) - max(a.x, b.x)
                    y_ov = min(a.y + a.d, b.y + b.d) - max(a.y, b.y)
                    self.assertFalse(x_ov > 0.01 and y_ov > 0.01,
                                     f"{a.id} overlaps {b.id}")

    def test_deterministic(self):
        key = lambda p: [(r.id, r.floor, r.x, r.y, r.w, r.d)
                         for r in p.rooms]
        a = solve(office_two_floor(), trials=300)
        b = solve(office_two_floor(), trials=300)
        self.assertEqual(key(a), key(b))

    def test_candidates_differ_and_keep_core(self):
        cands = candidates(office_two_floor(), count=2)
        self.assertGreater(layout_distance(cands[0].plan, cands[1].plan),
                           0.5)
        for c in cands:
            self.assertEqual(c.metrics["core_aligned"], "2/2")


class TestMultiFloorRules(unittest.TestCase):
    def base_rooms(self):
        return [RoomProgram("entry", RoomUse.ENTRY, 10, floor=0),
                RoomProgram("office", RoomUse.OFFICE, 30, floor=1)]

    def test_floor_beyond_max_floors_rejected(self):
        p = Program("small_office", site=Site(12, 10, max_floors=1),
                    rooms=self.base_rooms())
        with self.assertRaisesRegex(ValueError, "max_floors"):
            solve(p)

    def test_cross_floor_adjacency_rejected_not_faked(self):
        rooms = self.base_rooms()
        rooms[0].adjacent_to = ("office",)
        p = Program("small_office", site=Site(12, 10, max_floors=2),
                    rooms=rooms)
        with self.assertRaisesRegex(ValueError, "cross-floor"):
            solve(p)

    def test_bad_floor_and_oversized_core_rejected(self):
        p = Program("small_office", site=Site(12, 10, max_floors=2),
                    rooms=[RoomProgram("a", RoomUse.OFFICE, 10, floor=-1)])
        with self.assertRaises(ValueError):
            solve(p)
        p = Program("small_office", site=Site(12, 10, max_floors=2),
                    stair_core=StairCore(width_m=12.0),
                    rooms=self.base_rooms())
        with self.assertRaisesRegex(ValueError, "stair core"):
            solve(p)

    def test_default_core_inserted_and_reported(self):
        p = Program("small_office", site=Site(12, 10, max_floors=2),
                    corridor_width_m=0, rooms=self.base_rooms())
        plan = solve(p, trials=200)
        self.assertIn("stair_core_defaulted", kinds(plan))
        self.assertIsNotNone(plan.room("stair_0"))
        self.assertIsNotNone(plan.room("stair_1"))

    def test_west_anchor_and_empty_intermediate_floor(self):
        rooms = [RoomProgram("entry", RoomUse.ENTRY, 10, floor=0),
                 RoomProgram("office", RoomUse.OFFICE, 30, floor=2)]
        p = Program("small_office", site=Site(12, 10, max_floors=3),
                    corridor_width_m=0,
                    stair_core=StairCore(anchor="west"), rooms=rooms)
        plan = solve(p, trials=200)
        self.assertIn("empty_floor", kinds(plan))
        self.assertEqual(plan.room("stair_1").x, 0.0)
        self.assertAlmostEqual(
            sum(r.area_m2 for r in plan.rooms_on_floor(1)), 120.0,
            places=6)


class TestEvaluateSpeaks(unittest.TestCase):
    """Hand-built plans: the evaluator must catch what the solver's
    construction guarantees, so locked/hand edits cannot fake it."""

    def program(self):
        return Program("small_office", site=Site(12, 10, max_floors=2),
                       corridor_width_m=0, rooms=[
                           RoomProgram("entry", RoomUse.ENTRY, 10, floor=0,
                                       needs_daylight=False),
                           RoomProgram("office", RoomUse.OFFICE, 30, floor=1,
                                       needs_daylight=False)])

    def test_misaligned_and_missing_core(self):
        plan = FloorPlan(site=self.program().site, rooms=[
            PlacedRoom("entry", RoomUse.ENTRY, 0, 0, 5, 4, floor=0),
            PlacedRoom("stair_0", RoomUse.STAIR, 9.6, 4.6, 2.4, 5.4,
                       floor=0),
            PlacedRoom("office", RoomUse.OFFICE, 0, 0, 6, 5, floor=1),
            PlacedRoom("stair_1", RoomUse.STAIR, 0, 4.6, 2.4, 5.4,
                       floor=1)])
        self.assertIn("core_misaligned", kinds(evaluate(self.program(),
                                                        plan)))
        plan.rooms = [r for r in plan.rooms if r.id != "stair_1"]
        degs = evaluate(self.program(), plan)
        self.assertIn("stair_missing", kinds(degs))

    def test_stair_unreachable_overlap_floor_errors(self):
        prog = self.program()
        prog.rooms[1].adjacent_to = ("entry",)  # cross-floor wish
        plan = FloorPlan(site=prog.site, rooms=[
            PlacedRoom("entry", RoomUse.ENTRY, 0, 0, 5, 4, floor=0),
            PlacedRoom("stair_0", RoomUse.STAIR, 9.6, 4.6, 2.4, 5.4,
                       floor=0),
            # office isolated from stair_1, overlapping nothing, and
            # projected exactly over entry: projection is not adjacency.
            PlacedRoom("office", RoomUse.OFFICE, 0, 0, 5, 4, floor=1),
            PlacedRoom("stair_1", RoomUse.STAIR, 9.6, 4.6, 2.4, 5.4,
                       floor=1)])
        degs = evaluate(prog, plan)
        self.assertIn("stair_unreachable", kinds(degs))
        self.assertIn("adjacency_missed", kinds(degs))
        plan.rooms.append(PlacedRoom("office", RoomUse.OFFICE, 1, 1, 5, 4,
                                     floor=1))
        # duplicate id in plan: overlap check still fires on geometry
        self.assertIn("room_overlap", kinds(evaluate(prog, plan)))

    def test_floor_mismatch_and_overflow(self):
        prog = self.program()
        plan = FloorPlan(site=prog.site, rooms=[
            PlacedRoom("entry", RoomUse.ENTRY, 0, 0, 5, 4, floor=0),
            PlacedRoom("office", RoomUse.OFFICE, 0, 0, 6, 5, floor=2)])
        degs = evaluate(prog, plan)
        self.assertIn("floor_mismatch", kinds(degs))
        self.assertIn("floor_overflow", kinds(degs))


class TestCli(unittest.TestCase):
    def test_cli_office2(self):
        out = subprocess.run([sys.executable, "-m", "parti", "office2"],
                             capture_output=True, text=True, timeout=120)
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertIn("--- floor 1 ---", out.stdout)
        self.assertIn("stair_1", out.stdout)
        self.assertIn("degradations: none", out.stdout)


if __name__ == "__main__":
    unittest.main()
