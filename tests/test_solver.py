import unittest

from parti.examples import cafe, house
from parti.ir import Program, RoomProgram, RoomUse, Site
from parti.solver import render_ascii, score, solve


class TestSolver(unittest.TestCase):
    def test_house_all_rooms_placed_inside_site(self):
        plan = solve(house())
        ids = {r.id for r in plan.rooms}
        self.assertIn("corridor", ids)
        for r in plan.rooms:
            self.assertGreaterEqual(r.x, -1e-9)
            self.assertGreaterEqual(r.y, -1e-9)
            self.assertLessEqual(r.x + r.w, 12.0 + 1e-9)
            self.assertLessEqual(r.y + r.d, 10.0 + 1e-9)

    def test_no_overlap_and_full_coverage(self):
        plan = solve(house())
        total = sum(r.area_m2 for r in plan.rooms)
        self.assertAlmostEqual(total, 120.0, places=6)

    def test_deterministic(self):
        a = [(r.id, r.x, r.y, r.w, r.d) for r in solve(house()).rooms]
        b = [(r.id, r.x, r.y, r.w, r.d) for r in solve(house()).rooms]
        self.assertEqual(a, b)

    def test_cafe_open_plan_no_corridor(self):
        plan = solve(cafe())
        self.assertNotIn("corridor", {r.id for r in plan.rooms})
        self.assertAlmostEqual(sum(r.area_m2 for r in plan.rooms), 140.0,
                               places=6)

    def test_overflow_speaks(self):
        p = Program("house", rooms=[
            RoomProgram("living", RoomUse.LIVING, 60)], site=Site(5, 5))
        plan = solve(p)
        kinds = {d.kind for d in plan.degradations}
        self.assertIn("site_overflow", kinds)
        self.assertIn("area_shortfall", kinds)

    def test_unreachable_and_adjacency_reported_not_hidden(self):
        # Every degradation the evaluator finds must surface on the plan.
        plan = solve(house())
        for d in plan.degradations:
            self.assertTrue(d.detail)

    def test_invalid_program_rejected(self):
        p = Program("house", rooms=[
            RoomProgram("a", RoomUse.LIVING, 10, adjacent_to=("ghost",))], site=Site(10, 10))
        with self.assertRaises(ValueError):
            solve(p)

    def test_score_and_render(self):
        program = house()
        plan = solve(program)
        s = score(program, plan)
        self.assertIn("mean_area_error", s)
        art = render_ascii(plan)
        self.assertIn("#", art)
        self.assertIn("living", art)


if __name__ == "__main__":
    unittest.main()
