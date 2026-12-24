"""Openings layer v0: generation rules, refined daylight evaluation,
elevation rendering, and the no-silent-degradation receipts."""
import unittest

from parti.examples import cafe, house
from parti.ir import (BuildingPlan, Facade, FloorPlan, PlacedRoom, Program,
                      RoomProgram, RoomUse, Site)
from parti.openings import (Opening, OpeningKind, OpeningParams, WallEdge,
                            evaluate_openings, exterior_segments,
                            generate_openings, render_elevation)
from parti.solver import solve


def kinds(degradations):
    return [(d.kind, d.element_id) for d in degradations]


class HouseOpeningsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.program = house()
        cls.plan = solve(cls.program)
        cls.result = generate_openings(cls.program, cls.plan)
        cls.evaluation = evaluate_openings(cls.program, cls.plan,
                                           cls.result.openings)

    def test_every_daylight_room_has_a_window(self):
        for req in self.program.rooms:
            if req.needs_daylight:
                metrics = self.evaluation.per_room[req.id]
                self.assertGreaterEqual(metrics.window_count, 1, req.id)
                self.assertTrue(metrics.daylight_satisfied, req.id)

    def test_no_daylight_rooms_get_no_window_by_default(self):
        window_rooms = {o.room_id for o in self.result.openings
                        if o.kind == OpeningKind.WINDOW}
        self.assertNotIn("entry", window_rooms)
        self.assertNotIn("bath", window_rooms)
        self.assertNotIn("corridor", window_rooms)

    def test_windows_inside_room_segment_and_never_overlap(self):
        rooms = {r.id: r for r in self.plan.rooms}
        for opening in self.result.openings:
            self.assertEqual(
                opening.validate(self.plan.site.floor_height_m), [])
            segments = [(s, e) for edge, s, e in
                        exterior_segments(rooms[opening.room_id],
                                          self.plan.site)
                        if edge == opening.edge]
            self.assertTrue(
                any(s <= opening.offset_m and opening.end_m <= e
                    for s, e in segments), opening.id)
        by_edge = {}
        for opening in self.result.openings:
            by_edge.setdefault(opening.edge, []).append(opening)
        for edge, openings in by_edge.items():
            ordered = sorted(openings, key=lambda o: o.offset_m)
            for a, b in zip(ordered, ordered[1:]):
                self.assertLessEqual(a.end_m, b.offset_m,
                                     f"{a.id} overlaps {b.id} on {edge}")

    def test_entrance_door_on_south_wall_aligned_with_entry(self):
        doors = [o for o in self.result.openings
                 if o.kind == OpeningKind.DOOR]
        self.assertEqual(len(doors), 1)
        door = doors[0]
        self.assertEqual(door.edge, WallEdge.SOUTH)
        self.assertTrue(1.0 <= door.width_m <= 1.5)
        # The corridor owns the south wall; the door is aligned with the
        # entry room behind it, not centred on the whole facade.
        entry = self.plan.room("entry")
        self.assertLessEqual(door.offset_m, entry.x + entry.w)
        self.assertGreaterEqual(door.end_m, entry.x)
        self.assertAlmostEqual(door.offset_m + door.width_m / 2,
                               entry.x + entry.w / 2, places=6)

    def test_generation_is_deterministic(self):
        again = generate_openings(self.program, self.plan)
        self.assertEqual(self.result.openings, again.openings)
        self.assertEqual(kinds(self.result.degradations),
                         kinds(again.degradations))

    def test_house_window_ratios_and_facade_deviation_speaks(self):
        ev = self.evaluation
        # Daylight minimums are met room by room, but the building
        # window/wall ratio honestly misses the 0.25 facade target:
        # that deviation must be reported, not hidden.
        self.assertTrue(0.10 < ev.building_window_wall_ratio < 0.16)
        self.assertLess(ev.facade_deviation, 0)
        self.assertIn(("facade_window_ratio_deviation", "facade"),
                      kinds(ev.degradations))
        self.assertEqual([k for k in kinds(ev.degradations)
                          if k[0].startswith("daylight")], [])
        living = ev.per_room["living"]
        self.assertAlmostEqual(
            living.window_floor_ratio,
            living.window_area_m2 / living.floor_area_m2)
        self.assertGreaterEqual(living.window_floor_ratio, 1 / 7)

    def test_south_elevation_shows_door_east_shows_windows(self):
        south = render_elevation(self.plan, self.result.openings, "south")
        self.assertIn("south elevation", south)
        self.assertIn("D", south)
        self.assertIn("entrance_door", south)
        east = render_elevation(self.plan, self.result.openings,
                                WallEdge.EAST)
        self.assertIn("W", east)
        self.assertIn("bed_main_win_1", east)
        north = render_elevation(self.plan, self.result.openings, "north")
        self.assertIn("dining_win_1", north)

    def test_building_plan_form_matches_program_plan_form(self):
        doc = BuildingPlan(program=self.program, plan=self.plan)
        via_doc = generate_openings(doc)
        self.assertEqual(via_doc.openings, self.result.openings)
        ev = evaluate_openings(doc, self.result.openings)
        self.assertAlmostEqual(ev.building_window_wall_ratio,
                               self.evaluation.building_window_wall_ratio)


class CafeOpeningsTest(unittest.TestCase):
    def test_door_and_storefront_windows_share_south_wall(self):
        program = cafe()
        plan = solve(program)
        result = generate_openings(program, plan)
        ev = evaluate_openings(program, plan, result.openings)
        self.assertEqual([k for k in kinds(ev.degradations)
                          if k[0] in ("opening_overlap",
                                      "daylight_window_missing",
                                      "daylight_ratio_below_threshold")],
                         [])
        door = next(o for o in result.openings
                    if o.kind == OpeningKind.DOOR)
        self.assertEqual(door.edge, WallEdge.SOUTH)
        self.assertEqual(door.room_id, "seating")
        seating_windows = [o for o in result.openings
                           if o.room_id == "seating"
                           and o.kind == OpeningKind.WINDOW]
        self.assertGreaterEqual(len(seating_windows), 2)
        for window in seating_windows:
            self.assertTrue(window.end_m <= door.offset_m
                            or window.offset_m >= door.end_m)


def synthetic_program_and_plan():
    """Entry on the south wall, a daylight bedroom stranded in the
    middle, a bathroom on the north wall."""
    site = Site(width_m=10.0, depth_m=10.0, entrance_edge="south")
    program = Program(
        building_type="house", site=site, corridor_width_m=0.0,
        rooms=[
            RoomProgram("entry", RoomUse.ENTRY, 10, needs_daylight=False),
            RoomProgram("inner_bed", RoomUse.BEDROOM, 16),
            RoomProgram("bath", RoomUse.BATHROOM, 6, needs_daylight=False),
        ])
    plan = FloorPlan(site=site, rooms=[
        PlacedRoom("entry", RoomUse.ENTRY, 0, 0, 10, 2),
        PlacedRoom("inner_bed", RoomUse.BEDROOM, 3, 3, 4, 4),
        PlacedRoom("bath", RoomUse.BATHROOM, 0, 8, 3, 2),
    ])
    return program, plan


class DegradationSpeaksTest(unittest.TestCase):
    def test_interior_daylight_room_gets_no_window_and_a_receipt(self):
        program, plan = synthetic_program_and_plan()
        result = generate_openings(program, plan)
        self.assertEqual([o for o in result.openings
                          if o.room_id == "inner_bed"], [])
        self.assertIn(("no_exterior_wall_for_window", "inner_bed"),
                      kinds(result.degradations))
        ev = evaluate_openings(program, plan, result.openings)
        self.assertIn(("daylight_window_missing", "inner_bed"),
                      kinds(ev.degradations))
        metrics = ev.per_room["inner_bed"]
        self.assertFalse(metrics.daylight_satisfied)
        self.assertIsNone(metrics.window_wall_ratio)

    def test_bathroom_high_window_is_opt_in(self):
        program, plan = synthetic_program_and_plan()
        default = generate_openings(program, plan)
        self.assertEqual([o for o in default.openings
                          if o.room_id == "bath"], [])
        opted = generate_openings(
            program, plan, params=OpeningParams(bathroom_high_window=True))
        bath_windows = [o for o in opted.openings if o.room_id == "bath"]
        self.assertEqual(len(bath_windows), 1)
        self.assertEqual(bath_windows[0].edge, WallEdge.NORTH)
        self.assertAlmostEqual(bath_windows[0].sill_m, 1.8)
        self.assertAlmostEqual(bath_windows[0].height_m, 0.6)

    def test_facade_entrance_mismatch_is_reported_not_obeyed(self):
        program, plan = synthetic_program_and_plan()
        result = generate_openings(program, plan,
                                   facade=Facade(entrance_edge="north"))
        self.assertIn(("entrance_edge_mismatch", "facade"),
                      kinds(result.degradations))
        door = next(o for o in result.openings
                    if o.kind == OpeningKind.DOOR)
        self.assertEqual(door.edge, WallEdge.SOUTH)   # site edge wins

    def test_short_segment_cannot_fit_a_window_and_says_so(self):
        site = Site(width_m=10.0, depth_m=10.0, entrance_edge="south")
        program = Program(
            building_type="house", site=site, corridor_width_m=0.0,
            rooms=[RoomProgram("entry", RoomUse.ENTRY, 10,
                               needs_daylight=False),
                   RoomProgram("slit", RoomUse.STUDY, 4)])
        plan = FloorPlan(site=site, rooms=[
            PlacedRoom("entry", RoomUse.ENTRY, 0, 0, 10, 2),
            # Only a 1.2 m slice of the east wall: 0.9 module + piers
            # (0.3 each end) needs 1.5 m.
            PlacedRoom("slit", RoomUse.STUDY, 8.8, 4, 1.2, 1.2),
        ])
        result = generate_openings(program, plan)
        self.assertIn(("window_segment_too_short", "slit"),
                      kinds(result.degradations))


class EvaluationMathTest(unittest.TestCase):
    def test_window_floor_ratio_calculation_and_threshold(self):
        site = Site(width_m=10.0, depth_m=10.0, entrance_edge="south")
        program = Program(
            building_type="house", site=site, corridor_width_m=0.0,
            rooms=[RoomProgram("bed", RoomUse.BEDROOM, 20)])
        plan = FloorPlan(site=site, rooms=[
            PlacedRoom("bed", RoomUse.BEDROOM, 0, 0, 4, 5)])
        # 1.5 x 1.5 m window on 20 m2 floor = 0.1125 < 1/7.
        small = [Opening("w1", OpeningKind.WINDOW, WallEdge.SOUTH,
                         offset_m=1.0, width_m=1.5, height_m=1.5,
                         sill_m=0.9, room_id="bed"),
                 Opening("d1", OpeningKind.DOOR, WallEdge.SOUTH,
                         offset_m=3.0, width_m=1.0, height_m=2.1,
                         sill_m=0.0, room_id="bed")]
        # Door at 3.0..4.0 fits the segment; window 1.0..2.5.
        ev = evaluate_openings(program, plan, small)
        metrics = ev.per_room["bed"]
        self.assertAlmostEqual(metrics.window_area_m2, 2.25)
        self.assertAlmostEqual(metrics.window_floor_ratio, 0.1125)
        self.assertFalse(metrics.daylight_satisfied)
        self.assertIn(("daylight_ratio_below_threshold", "bed"),
                      kinds(ev.degradations))
        # A second window lifts the ratio over the threshold.
        bigger = small + [Opening("w2", OpeningKind.WINDOW, WallEdge.WEST,
                                  offset_m=1.0, width_m=1.5, height_m=1.5,
                                  sill_m=0.9, room_id="bed")]
        ev2 = evaluate_openings(program, plan, bigger)
        self.assertAlmostEqual(ev2.per_room["bed"].window_floor_ratio,
                               0.225)
        self.assertTrue(ev2.per_room["bed"].daylight_satisfied)

    def test_overlap_and_outside_segment_are_caught(self):
        program, plan = synthetic_program_and_plan()
        bad = [Opening("a", OpeningKind.WINDOW, WallEdge.SOUTH,
                       offset_m=1.0, width_m=1.8, height_m=1.5, sill_m=0.9,
                       room_id="entry"),
               Opening("b", OpeningKind.WINDOW, WallEdge.SOUTH,
                       offset_m=2.0, width_m=1.8, height_m=1.5, sill_m=0.9,
                       room_id="entry"),
               Opening("c", OpeningKind.WINDOW, WallEdge.NORTH,
                       offset_m=5.0, width_m=1.5, height_m=1.5, sill_m=0.9,
                       room_id="bath")]
        ev = evaluate_openings(program, plan, bad)
        self.assertIn(("opening_overlap", "b"), kinds(ev.degradations))
        self.assertIn(("opening_outside_room_segment", "c"),
                      kinds(ev.degradations))
        self.assertIn(("entrance_door_missing", "entrance"),
                      kinds(ev.degradations))

    def test_south_gets_more_glass_than_north_for_same_room(self):
        site = Site(width_m=12.0, depth_m=10.0, entrance_edge="south")
        program = Program(
            building_type="house", site=site, corridor_width_m=0.0,
            rooms=[RoomProgram("south_bed", RoomUse.BEDROOM, 30),
                   RoomProgram("north_bed", RoomUse.BEDROOM, 30)])
        plan = FloorPlan(site=site, rooms=[
            PlacedRoom("south_bed", RoomUse.BEDROOM, 0, 0, 6, 5),
            PlacedRoom("north_bed", RoomUse.BEDROOM, 0, 5, 6, 5),
        ])
        result = generate_openings(program, plan)
        width = {rid: sum(o.width_m for o in result.openings
                          if o.room_id == rid)
                 for rid in ("south_bed", "north_bed")}
        self.assertGreater(width["south_bed"], width["north_bed"])
        ev = evaluate_openings(program, plan, result.openings)
        self.assertTrue(ev.per_room["south_bed"].daylight_satisfied)
        self.assertTrue(ev.per_room["north_bed"].daylight_satisfied)


class OpeningValidationTest(unittest.TestCase):
    def test_validate_catches_bad_geometry(self):
        bad = Opening("x", OpeningKind.WINDOW, WallEdge.SOUTH,
                      offset_m=9.5, width_m=1.8, height_m=2.5, sill_m=0.9,
                      room_id="bed")
        errors = bad.validate(floor_height_m=3.0, wall_length_m=10.0)
        self.assertTrue(any("exceeds floor height" in e for e in errors))
        self.assertTrue(any("beyond" in e for e in errors))
        door_with_sill = Opening("y", OpeningKind.DOOR, WallEdge.SOUTH,
                                 offset_m=1.0, width_m=1.2, height_m=2.1,
                                 sill_m=0.3, room_id="entry")
        self.assertTrue(door_with_sill.validate(3.0, 10.0))
        good = Opening("z", OpeningKind.WINDOW, WallEdge.SOUTH,
                       offset_m=1.0, width_m=1.5, height_m=1.5, sill_m=0.9,
                       room_id="bed")
        self.assertEqual(good.validate(3.0, 10.0), [])

    def test_params_reject_implausible_rules(self):
        with self.assertRaises(ValueError):
            OpeningParams(entrance_door_width_m=2.0)
        with self.assertRaises(ValueError):
            OpeningParams(window_widths_m=(0.0,))
        with self.assertRaises(ValueError):
            OpeningParams(daylight_min_window_floor_ratio=1.5)


if __name__ == "__main__":
    unittest.main()
