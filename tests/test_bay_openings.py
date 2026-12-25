"""Increment 18: openings laid out on the structural bay rhythm.

Priority under test: daylight minimum (when achievable) > bay
clearance > desired glazed area; every trade-off is named, and
the default (no structure_params) behaviour is unchanged.
"""
import unittest

from parti.examples import cafe, house, office, office_two_floor
from parti.ir import FloorPlan, PlacedRoom, Program, RoomProgram, RoomUse, Site
from parti.openings import (OpeningKind, OpeningParams, evaluate_openings,
                            generate_openings)
from parti.solver import solve
from parti.structure import StructureParams, evaluate_structure

EXAMPLES = [("house", house), ("cafe", cafe), ("office", office),
            ("office2", office_two_floor)]


def kinds(degradations):
    return [(d.kind, d.element_id) for d in degradations]


def daylight_shortfall(program, plan, openings):
    ev = evaluate_openings(program, plan, openings)
    total = 0.0
    for metrics in ev.per_room.values():
        if metrics.needs_daylight:
            required = metrics.floor_area_m2 / 7.0
            total += max(0.0, required - metrics.window_area_m2)
    return total


class BayRhythmExamplesTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cases = {}
        for name, fn in EXAMPLES:
            program = fn()
            plan = solve(program)
            cls.cases[name] = (
                program, plan,
                generate_openings(program, plan),
                generate_openings(program, plan,
                                  structure_params=StructureParams()))

    def test_default_behaviour_unchanged_and_unchecked(self):
        for _name, (_p, _plan, plain, _bay) in self.cases.items():
            self.assertFalse(plain.bay_rhythm_applied)
            # Not checked is None, never a fake 0.
            self.assertIsNone(plain.opening_column_conflicts)
            self.assertNotIn("opening_bay_rhythm_unmet",
                             [k for k, _e in kinds(plain.degradations)])

    def test_conflict_counts_repaired_where_geometry_allows(self):
        # Measured on the worked examples (seed 0): generation-time
        # repair where the segment allows it, named unmet where
        # daylight geometry forbids it. Counts cross-checked
        # against evaluate_structure, an independent reader.
        expected = {"house": (5, 3), "cafe": (5, 4),
                    "office": (2, 2), "office2": (6, 6)}
        for name, (program, plan, plain, bay) in self.cases.items():
            before = evaluate_structure(
                program, plan, openings=plain.openings)
            after = evaluate_structure(
                program, plan, openings=bay.openings)
            self.assertEqual(
                (before.metrics.opening_conflict_count,
                 after.metrics.opening_conflict_count),
                expected[name], name)
            self.assertTrue(bay.bay_rhythm_applied)
            self.assertEqual(bay.opening_column_conflicts,
                             expected[name][1], name)

    def test_daylight_never_regresses(self):
        for name, (program, plan, plain, bay) in self.cases.items():
            ev_plain = evaluate_openings(program, plan, plain.openings)
            ev_bay = evaluate_openings(program, plan, bay.openings)
            for room_id, metrics in ev_plain.per_room.items():
                if metrics.daylight_satisfied:
                    self.assertTrue(
                        ev_bay.per_room[room_id].daylight_satisfied,
                        f"{name}/{room_id}")
            self.assertLessEqual(
                daylight_shortfall(program, plan, bay.openings),
                daylight_shortfall(program, plan, plain.openings) + 1e-9,
                name)

    def test_every_remaining_conflict_is_named(self):
        for name, (program, plan, _plain, bay) in self.cases.items():
            after = evaluate_structure(program, plan,
                                       openings=bay.openings)
            conflicted = {d.element_id for d in after.degradations
                          if d.kind == "opening_column_conflict"}
            unmet_rooms = {element for kind, element
                           in kinds(bay.degradations)
                           if kind == "opening_bay_rhythm_unmet"}
            for opening in bay.openings:
                if opening.id in conflicted:
                    self.assertIn(opening.room_id
                                  if opening.kind == OpeningKind.WINDOW
                                  else opening.id,
                                  unmet_rooms,
                                  f"{name}/{opening.id}")

    def test_house_door_moves_into_its_bay(self):
        _p, _plan, plain, bay = self.cases["house"]
        plain_door = next(o for o in plain.openings
                          if o.kind == OpeningKind.DOOR)
        bay_door = next(o for o in bay.openings
                        if o.kind == OpeningKind.DOOR)
        # Centred door died into the x=8 column line; bay-clean
        # candidate ends exactly at the keep-out boundary 7.5.
        self.assertGreater(plain_door.end_m, 7.5)
        self.assertAlmostEqual(bay_door.offset_m, 6.3)
        self.assertAlmostEqual(bay_door.end_m, 7.5)
        self.assertEqual(
            {e for k, e in kinds(bay.degradations)
             if k == "opening_bay_rhythm_unmet"},
            {"living", "dining", "bed_kid"})

    def test_cafe_door_stays_and_says_why(self):
        # Every bay-clean cafe door position starves the seating
        # daylight minimum, so the centred door (on the x=5 line)
        # stays — named, with the reason, not silently kept.
        _p, _plan, _plain, bay = self.cases["cafe"]
        door = next(o for o in bay.openings
                    if o.kind == OpeningKind.DOOR)
        self.assertAlmostEqual(door.offset_m, 4.4)
        unmet = [d for d in bay.degradations
                 if d.kind == "opening_bay_rhythm_unmet"
                 and d.element_id == "entrance_door"]
        self.assertEqual(len(unmet), 1)
        self.assertIn("daylight", unmet[0].detail)

    def test_office2_door_move_gives_reception_a_window(self):
        # Joint scoring: the bay-clean door also frees the
        # reception segment, which had no window at all before.
        _p, _plan, plain, bay = self.cases["office2"]
        self.assertEqual([o for o in plain.openings
                          if o.room_id == "reception"
                          and o.kind == OpeningKind.WINDOW], [])
        self.assertEqual(len([o for o in bay.openings
                              if o.room_id == "reception"
                              and o.kind == OpeningKind.WINDOW]), 1)

    def test_deterministic(self):
        program, plan, _plain, bay = self.cases["house"]
        again = generate_openings(program, plan,
                                  structure_params=StructureParams())
        self.assertEqual(again.openings, bay.openings)
        self.assertEqual(kinds(again.degradations),
                         kinds(bay.degradations))


class BayRhythmSyntheticTest(unittest.TestCase):
    def test_reduced_desired_area_is_named(self):
        # South bedroom whose segment crosses the x=4 line:
        # bay-clean windows meet daylight but give up desired
        # width, and the receipt says so.
        site = Site(width_m=12.0, depth_m=10.0, entrance_edge="north")
        program = Program(
            building_type="house", site=site, corridor_width_m=0.0,
            rooms=[RoomProgram("entry", RoomUse.ENTRY, 10,
                               needs_daylight=False),
                   RoomProgram("bed", RoomUse.BEDROOM, 27)])
        plan = FloorPlan(site=site, rooms=[
            PlacedRoom("entry", RoomUse.ENTRY, 0, 8, 12, 2),
            PlacedRoom("bed", RoomUse.BEDROOM, 0, 0, 5.92, 4.56),
        ])
        bay = generate_openings(program, plan,
                                structure_params=StructureParams())
        self.assertEqual(bay.opening_column_conflicts, 0)
        self.assertIn(("window_area_reduced_for_bay_rhythm", "bed"),
                      kinds(bay.degradations))
        ev = evaluate_openings(program, plan, bay.openings)
        self.assertTrue(ev.per_room["bed"].daylight_satisfied)

    def test_bathroom_window_centres_in_its_bay(self):
        site = Site(width_m=10.0, depth_m=10.0, entrance_edge="south")
        program = Program(
            building_type="house", site=site, corridor_width_m=0.0,
            rooms=[RoomProgram("entry", RoomUse.ENTRY, 10,
                               needs_daylight=False),
                   RoomProgram("bath", RoomUse.BATHROOM, 6,
                               needs_daylight=False)])
        plan = FloorPlan(site=site, rooms=[
            PlacedRoom("entry", RoomUse.ENTRY, 0, 0, 10, 2),
            PlacedRoom("bath", RoomUse.BATHROOM, 0, 8, 3, 2),
        ])
        bay = generate_openings(
            program, plan,
            params=OpeningParams(bathroom_high_window=True),
            structure_params=StructureParams())
        bath = [o for o in bay.openings if o.room_id == "bath"]
        self.assertEqual(len(bath), 1)
        # Corner keep-out [−0.5, 0.5] shifts the centre right.
        self.assertAlmostEqual(bath[0].offset_m, 1.3)

    def test_tighter_clearance_repairs_more(self):
        # The trade-off is parametric, not hard-coded: with a
        # slim column and no clearance the house repairs fully.
        program = house()
        plan = solve(program)
        bay = generate_openings(
            program, plan,
            structure_params=StructureParams(
                column_size_m=0.1, min_opening_clearance_m=0.0))
        self.assertEqual(bay.opening_column_conflicts, 0)
        self.assertNotIn("opening_bay_rhythm_unmet",
                         [k for k, _e in kinds(bay.degradations)])


if __name__ == "__main__":
    unittest.main()
