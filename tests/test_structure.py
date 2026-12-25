"""Structure layer v0 (increment 15): column-grid overlay."""
import io
import unittest
from contextlib import redirect_stdout

from parti.__main__ import main
from parti.examples import cafe, house, office, office_two_floor
from parti.ir import (BuildingPlan, FloorPlan, PlacedRoom, Program,
                      RoomUse, Site)
from parti.openings import Opening, OpeningKind, WallEdge, \
    generate_openings
from parti.solver import solve
from parti.structure import (CantileverSpec, StructureParams,
                             choose_bay_count, evaluate_structure)


def kinds(result):
    return [d.kind for d in result.degradations]


def hand_plan(rooms, w=10.0, d=8.0, entrance="south", floors=1):
    site = Site(width_m=w, depth_m=d, entrance_edge=entrance,
                max_floors=floors)
    program = Program(building_type="house", rooms=[], site=site)
    return program, FloorPlan(rooms=rooms, site=site)


class TestValidation(unittest.TestCase):
    def test_bad_params_rejected_by_name(self):
        with self.assertRaises(ValueError):
            StructureParams(target_bay_m=0)
        with self.assertRaises(ValueError):
            StructureParams(min_bay_m=5.0)      # min > target
        with self.assertRaises(ValueError):
            StructureParams(max_span_m=4.0)     # max < target
        with self.assertRaises(ValueError):
            StructureParams(column_size_m=-0.4)
        with self.assertRaises(ValueError):
            StructureParams(min_opening_clearance_m=-0.1)
        with self.assertRaises(ValueError):
            StructureParams(max_cantilever_ratio=0)
        with self.assertRaises(ValueError):
            StructureParams(min_clear_height_m=0)

    def test_bad_cantilever_rejected_by_name(self):
        with self.assertRaises(ValueError):
            CantileverSpec("up", 1.0)
        with self.assertRaises(ValueError):
            CantileverSpec("south", 0)
        with self.assertRaises(ValueError):
            CantileverSpec("south", 1.0, floor=0)


class TestBayChoice(unittest.TestCase):
    def test_closest_to_target_inside_bounds(self):
        p = StructureParams()
        self.assertEqual(choose_bay_count(12.0, p), 3)   # 4.0 m
        self.assertEqual(choose_bay_count(10.0, p), 2)   # 5.0 m
        self.assertEqual(choose_bay_count(14.0, p), 3)   # 4.67 m
        self.assertEqual(choose_bay_count(9.0, p), 2)    # exact 4.5

    def test_choice_is_deterministic(self):
        p = StructureParams()
        self.assertEqual([choose_bay_count(13.7, p)
                          for _ in range(3)], [3, 3, 3])
        with self.assertRaises(ValueError):
            choose_bay_count(0, p)

    def test_infeasible_bounds_least_violation_wins(self):
        # min 6 / max 7: 13 m -> 2x6.5 feasible; 15 m -> 2x7.5
        # (0.5 over) vs 3x5.0 (1.0 under): least violation is 2.
        p = StructureParams(target_bay_m=6.5, min_bay_m=6.0,
                            max_span_m=7.0)
        self.assertEqual(choose_bay_count(15.0, p), 2)
        prog, plan = hand_plan([], w=15.0, d=6.5)
        result = evaluate_structure(prog, plan, p, openings=[])
        self.assertIn("span_exceeded", kinds(result))
        self.assertEqual(result.metrics.bays_x_m, (7.5, 7.5))

    def test_tiny_footprint_bay_below_minimum_named(self):
        prog, plan = hand_plan([], w=2.0, d=2.0)
        result = evaluate_structure(prog, plan, openings=[])
        self.assertEqual(kinds(result).count("bay_below_minimum"), 2)
        self.assertEqual(result.metrics.column_count, 4)


class TestGridAndColumns(unittest.TestCase):
    def test_house_grid(self):
        prog = house()
        result = evaluate_structure(prog, solve(prog), openings=[])
        m = result.metrics
        self.assertEqual(m.grid_x_m, (0.0, 4.0, 8.0, 12.0))
        self.assertEqual(m.grid_y_m, (0.0, 5.0, 10.0))
        self.assertEqual(m.column_count, 12)
        self.assertEqual(m.interior_column_count, 2)
        self.assertEqual(m.max_span_m, 5.0)
        self.assertEqual(m.slab_span_m, 4.0)
        self.assertAlmostEqual(m.indicative_beam_depth_m, 5.0 / 12)
        positions = {c.position for c in result.columns}
        self.assertEqual(positions,
                         {"corner", "perimeter", "interior"})
        self.assertEqual(result.column("col_x1y1").x_m, 4.0)
        self.assertIsNone(result.column("col_nope"))

    def test_same_grid_every_floor(self):
        prog = office_two_floor()
        result = evaluate_structure(prog, solve(prog), openings=[])
        self.assertTrue(all(c.floors == (0, 1)
                            for c in result.columns))

    def test_building_plan_form_and_unsolved_rejected(self):
        prog = house()
        doc = BuildingPlan(program=prog, plan=solve(prog))
        self.assertEqual(
            evaluate_structure(doc, openings=[]).metrics.column_count,
            12)
        with self.assertRaises(ValueError):
            evaluate_structure(BuildingPlan(program=prog))
        with self.assertRaises(ValueError):
            evaluate_structure(prog)


class TestIntrusion(unittest.TestCase):
    def test_house_columns_named_in_rooms(self):
        # Solver v1 house: grid (4,5) lands in living, (8,5) in
        # bath. Surfaced, not hidden behind a clean span check.
        prog = house()
        result = evaluate_structure(prog, solve(prog), openings=[])
        self.assertEqual(result.metrics.column_intrusions,
                         {"living": ("col_x1y1",),
                          "bath": ("col_x2y1",)})
        self.assertEqual(kinds(result).count("column_intrudes_room"),
                         2)

    def test_column_on_partition_line_is_coordination(self):
        # Rooms split exactly on grid lines x=5 (10 m -> 2 bays)
        # and y=4 (8 m -> 2 bays of 4): interior column (5,4) is
        # the four rooms' shared corner, not an intrusion.
        rooms = [PlacedRoom("a", RoomUse.LIVING, 0, 0, 5, 4),
                 PlacedRoom("b", RoomUse.BEDROOM, 5, 0, 5, 4),
                 PlacedRoom("c", RoomUse.BEDROOM, 0, 4, 5, 4),
                 PlacedRoom("d", RoomUse.BATHROOM, 5, 4, 5, 4)]
        prog, plan = hand_plan(rooms)
        result = evaluate_structure(prog, plan, openings=[])
        self.assertEqual(result.metrics.column_intrusions, {})
        self.assertNotIn("column_intrudes_room", kinds(result))

    def test_stair_and_corridor_get_own_kinds(self):
        rooms = [PlacedRoom("stair", RoomUse.STAIR, 3, 2, 4, 4),
                 PlacedRoom("corridor", RoomUse.CORRIDOR, 0, 6, 10, 1.2)]
        prog, plan = hand_plan(rooms)
        # Grid x (0,5,10), y (0,4,8): (5,4) inside stair;
        # corridor y 6-7.2 contains no grid line, so widen it.
        rooms[1] = PlacedRoom("corridor", RoomUse.CORRIDOR,
                              0, 3.5, 10, 1.2)
        prog, plan = hand_plan(rooms)
        result = evaluate_structure(prog, plan, openings=[])
        self.assertIn("column_in_stair_core", kinds(result))
        self.assertIn("column_in_corridor", kinds(result))

    def test_open_office_intrusion_is_named_not_failed_silently(self):
        prog = office()
        result = evaluate_structure(prog, solve(prog), openings=[])
        self.assertEqual(
            result.metrics.column_intrusions.get("open_office"),
            ("col_x1y1", "col_x2y1"))


class TestOpeningRhythm(unittest.TestCase):
    def test_no_openings_speaks_and_count_is_none(self):
        prog = house()
        result = evaluate_structure(prog, solve(prog))
        self.assertIsNone(result.metrics.opening_conflict_count)
        self.assertIn("opening_rhythm_not_checked", kinds(result))

    def test_generated_openings_conflicts_counted(self):
        # Current generator centres windows in room segments, not
        # bays: house 5, cafe 5, office 2 conflicts. Pinned so a
        # rhythm-aware generator must update this deliberately.
        for fn, expected in ((house, 5), (cafe, 5), (office, 2)):
            prog = fn()
            plan = solve(prog)
            openings = generate_openings(prog, plan).openings
            result = evaluate_structure(prog, plan,
                                        openings=openings)
            self.assertEqual(result.metrics.opening_conflict_count,
                             expected, fn.__name__)
            self.assertEqual(
                kinds(result).count("opening_column_conflict"),
                expected, fn.__name__)

    def test_opening_inside_bay_is_quiet(self):
        prog, plan = hand_plan(
            [PlacedRoom("living", RoomUse.LIVING, 0, 0, 10, 8)])
        # South wall grid x (0,5,10); window 1.0-2.5 m clears
        # corner column face+clearance (0.5 m) and x=5 line.
        win = Opening(id="w1", kind=OpeningKind.WINDOW,
                      edge=WallEdge.SOUTH, offset_m=1.0,
                      width_m=1.5, height_m=1.5, sill_m=0.9,
                      room_id="living")
        result = evaluate_structure(prog, plan, openings=[win])
        self.assertEqual(result.metrics.opening_conflict_count, 0)
        self.assertNotIn("opening_column_conflict", kinds(result))

    def test_clearance_boundary(self):
        prog, plan = hand_plan(
            [PlacedRoom("living", RoomUse.LIVING, 0, 0, 10, 8)])
        # Jamb exactly at column face + clearance (5 - 0.2 - 0.3
        # = 4.5): touching the clearance line is not a conflict;
        # 1 cm closer is.
        for end, expected in ((4.5, 0), (4.51, 1)):
            win = Opening(id="w1", kind=OpeningKind.WINDOW,
                          edge=WallEdge.SOUTH, offset_m=end - 1.5,
                          width_m=1.5, height_m=1.5, sill_m=0.9,
                          room_id="living")
            result = evaluate_structure(prog, plan, openings=[win])
            self.assertEqual(result.metrics.opening_conflict_count,
                             expected, end)


class TestCantileverAndClearHeight(unittest.TestCase):
    def test_ratio_ok_but_geometry_gap_named(self):
        prog = office_two_floor()   # y bays 5.0; 1.5/5 = 0.3
        result = evaluate_structure(
            prog, solve(prog), openings=[],
            cantilevers=(CantileverSpec("south", 1.5, floor=1),))
        self.assertAlmostEqual(
            result.metrics.cantilever_ratios["south_f1"], 0.3)
        self.assertNotIn("cantilever_ratio_exceeded", kinds(result))
        self.assertIn("capability_gap", kinds(result))

    def test_ratio_exceeded_and_missing_floor_named(self):
        prog = house()              # y bays 5.0; 3.0/5 = 0.6 > 0.4
        result = evaluate_structure(
            prog, solve(prog), openings=[],
            cantilevers=(CantileverSpec("north", 3.0, floor=1),))
        self.assertIn("cantilever_ratio_exceeded", kinds(result))
        self.assertIn("cantilever_floor_missing", kinds(result))
        self.assertIn("capability_gap", kinds(result))

    def test_clear_height_opt_in_only(self):
        prog = house()              # beam 0.42, clear 2.58 of 3.0
        quiet = evaluate_structure(prog, solve(prog), openings=[])
        self.assertNotIn("clear_height_below_minimum", kinds(quiet))
        strict = evaluate_structure(
            prog, solve(prog),
            StructureParams(min_clear_height_m=2.7), openings=[])
        self.assertIn("clear_height_below_minimum", kinds(strict))


class TestCli(unittest.TestCase):
    def test_structure_flag_prints_grid_and_findings(self):
        out = io.StringIO()
        with redirect_stdout(out):
            main(["house", "--structure"])
        text = out.getvalue()
        self.assertIn("structure: grid x [0.0, 4.0, 8.0, 12.0]",
                      text)
        self.assertIn("[structure:column_intrudes_room] living",
                      text)
        self.assertIn("[structure:opening_column_conflict]", text)


if __name__ == "__main__":
    unittest.main()
