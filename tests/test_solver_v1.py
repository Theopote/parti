import unittest

from parti.examples import cafe, house
from parti.ir import Program, RoomProgram, RoomUse, Site
from parti.solver import (_adjacency_groups, _clamp_frac, candidates,
                          layout_distance, score, solve)


class TestSolverV1(unittest.TestCase):
    def test_house_degradations_cleared(self):
        # v0 reported living-room daylight + kids' bedroom width.
        program = house()
        plan = solve(program)
        self.assertEqual(plan.degradations, [])
        s = score(program, plan)
        self.assertEqual(s["adjacency_satisfied"], "6/6")
        self.assertEqual(s["daylight_satisfied"], "6/6")
        self.assertEqual(s["min_width_satisfied"], "8/8")

    def test_house_entry_meets_corridor(self):
        plan = solve(house())
        self.assertTrue(plan.room("entry").touches(plan.room("corridor")))

    def test_cafe_adjacency_full_and_clean(self):
        # v0 satisfied only 3/5 adjacencies (counter/kitchen split).
        program = cafe()
        plan = solve(program)
        self.assertEqual(plan.degradations, [])
        self.assertEqual(score(program, plan)["adjacency_satisfied"], "5/5")
        # Public room meets the entrance (south) edge.
        self.assertLess(plan.room("seating").y, 0.01)

    def test_adjacency_groups_merged(self):
        groups = _adjacency_groups(house())
        big = max(groups, key=len)
        self.assertEqual({r.id for r in big},
                         {"entry", "living", "kitchen", "dining"})

    def test_min_width_clamps_split(self):
        room = RoomProgram("a", RoomUse.BEDROOM, 10, min_width_m=2.4)
        other = RoomProgram("b", RoomUse.BEDROOM, 10, min_width_m=2.4)
        # Area ratio wants 10% of 12 m = 1.2 m; clamp lifts it to 2.4 m.
        self.assertAlmostEqual(
            _clamp_frac(0.1, [room], [other, other], 12.0, 8.0), 0.2)
        self.assertAlmostEqual(
            _clamp_frac(0.95, [other, other], [room], 12.0, 8.0), 0.8)

    def test_impossible_program_still_speaks(self):
        # Four 3 m-minimum daylight rooms cannot fit a 4x4 site; the
        # solver must report, not pretend.
        p = Program("house", site=Site(4, 4), corridor_width_m=0, rooms=[
            RoomProgram(f"r{i}", RoomUse.BEDROOM, 9, min_width_m=3.0)
            for i in range(4)])
        plan = solve(p, trials=500)
        self.assertTrue(plan.degradations)

    def test_unknown_strategy_rejected(self):
        with self.assertRaises(ValueError):
            solve(house(), strategy="magic")


class TestCandidates(unittest.TestCase):
    def test_three_candidates_really_differ(self):
        cands = candidates(house(), count=3)
        self.assertEqual(len(cands), 3)
        for i in range(3):
            for j in range(i + 1, 3):
                self.assertGreater(
                    layout_distance(cands[i].plan, cands[j].plan), 0.5)

    def test_candidates_deterministic(self):
        a = candidates(cafe(), count=2, seed=7)
        b = candidates(cafe(), count=2, seed=7)
        for ca, cb in zip(a, b):
            self.assertEqual(
                [(r.id, r.x, r.y, r.w, r.d) for r in ca.plan.rooms],
                [(r.id, r.x, r.y, r.w, r.d) for r in cb.plan.rooms])

    def test_metrics_separate_no_merged_grade(self):
        cands = candidates(cafe(), count=2)
        for c in cands:
            for key in ("mean_area_error", "adjacency_satisfied",
                        "daylight_satisfied", "min_width_satisfied",
                        "max_aspect_ratio", "degradations"):
                self.assertIn(key, c.metrics)
            self.assertNotIn("total", c.metrics)
            self.assertNotIn("grade", c.metrics)

    def test_candidate_count_bounds(self):
        with self.assertRaises(ValueError):
            candidates(house(), count=1)
        with self.assertRaises(ValueError):
            candidates(house(), count=4)


if __name__ == "__main__":
    unittest.main()
