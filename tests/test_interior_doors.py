"""Interior doors v0 (increment 19): doorway placement + cuts.

Pins: every worked example connects all rooms through placed
doors, requested adjacencies get doors, circulation is preferred
over through-room access, too-short shared walls and unreachable
rooms are named (never stretched/clamped), partition area
conservation in CompiledGeometry, and stale door input named.
"""
import unittest

from parti.compiled import compile_geometry
from parti.examples import cafe, house, office, office_two_floor
from parti.interior_doors import (InteriorDoor, InteriorDoorParams,
                                  generate_interior_doors)
from parti.ir import (FloorPlan, PlacedRoom, Program, RoomProgram,
                      RoomUse, Site)
from parti.solver import solve


def _connected(plan, doors):
    """Rooms reachable from the first via doors (+ stair links)."""
    seen = {plan.rooms[0].id}
    changed = True
    while changed:
        changed = False
        for d in doors:
            if (d.room_a in seen) != (d.room_b in seen):
                seen.update((d.room_a, d.room_b))
                changed = True
        for a in plan.rooms:
            if a.id in seen and a.use is RoomUse.STAIR:
                for b in plan.rooms:
                    if b.use is RoomUse.STAIR and b.id not in seen \
                            and abs(a.floor - b.floor) == 1:
                        seen.add(b.id)
                        changed = True
    return seen


class TestWorkedExamples(unittest.TestCase):
    def test_all_examples_fully_connected_no_findings(self):
        for make in (house, cafe, office, office_two_floor):
            program = make()
            plan = solve(program)
            result = generate_interior_doors(program, plan)
            self.assertEqual(result.degradations, [],
                             program.building_type)
            self.assertEqual(_connected(plan, result.doors),
                             {r.id for r in plan.rooms},
                             program.building_type)
            # One door per pair, ids unique.
            pairs = [tuple(sorted((d.room_a, d.room_b)))
                     for d in result.doors]
            self.assertEqual(len(pairs), len(set(pairs)))

    def test_requested_adjacencies_get_doors(self):
        program = house()
        plan = solve(program)
        result = generate_interior_doors(program, plan)
        by_pair = {tuple(sorted((d.room_a, d.room_b))): d
                   for d in result.doors}
        for req in program.rooms:
            for other in req.adjacent_to:
                pair = tuple(sorted((req.id, other)))
                self.assertIn(pair, by_pair)
                self.assertEqual(by_pair[pair].reason,
                                 "requested_adjacency")

    def test_circulation_preferred_where_plan_allows(self):
        program = house()
        result = generate_interior_doors(program, solve(program))
        by_pair = {tuple(sorted((d.room_a, d.room_b))): d
                   for d in result.doors}
        # bed_main touches the corridor: its door is off the
        # corridor, not through a neighbouring room.
        self.assertIn(("bed_main", "corridor"), by_pair)
        self.assertEqual(by_pair[("bed_main", "corridor")].reason,
                         "circulation")

    def test_deterministic(self):
        program = office_two_floor()
        plan = solve(program)
        a = generate_interior_doors(program, plan)
        b = generate_interior_doors(program, plan)
        self.assertEqual(a.doors, b.doors)
        self.assertEqual(a.degradations, b.degradations)

    def test_doorway_fits_its_shared_segment(self):
        program = house()
        plan = solve(program)
        params = InteriorDoorParams()
        by_id = {r.id: r for r in plan.rooms}
        for door in generate_interior_doors(program, plan).doors:
            a, b = by_id[door.room_a], by_id[door.room_b]
            if door.orientation == "v":
                seg = (max(a.y, b.y),
                       min(a.y + a.d, b.y + b.d))
            else:
                seg = (max(a.x, b.x),
                       min(a.x + a.w, b.x + b.w))
            self.assertGreaterEqual(
                door.offset_m, seg[0] + params.clearance_m - 1e-9,
                door.id)
            self.assertLessEqual(
                door.offset_m + door.width_m,
                seg[1] - params.clearance_m + 1e-9, door.id)


class TestNamedShortfalls(unittest.TestCase):
    def _program(self, rooms):
        return Program(building_type="house",
                       site=Site(width_m=10.0, depth_m=10.0),
                       corridor_width_m=0.0, rooms=rooms)

    def test_too_short_shared_wall_named_not_stretched(self):
        # entry and bed share only 1.0 m of wall (< 1.2 m needed).
        program = self._program([
            RoomProgram("entry", RoomUse.ENTRY, 10,
                        adjacent_to=("bed",)),
            RoomProgram("bed", RoomUse.BEDROOM, 10)])
        plan = FloorPlan(site=program.site, rooms=[
            PlacedRoom("entry", RoomUse.ENTRY, 0, 0, 5, 5),
            PlacedRoom("bed", RoomUse.BEDROOM, 5, 4, 5, 1.0)])
        result = generate_interior_doors(program, plan)
        self.assertEqual(result.doors, [])
        ids = {d.element_id for d in result.degradations}
        self.assertIn("door:bed:entry", ids)   # requested, too short
        self.assertIn("bed", ids)              # unreachable, named

    def test_isolated_room_named(self):
        program = self._program([
            RoomProgram("entry", RoomUse.ENTRY, 10),
            RoomProgram("bed", RoomUse.BEDROOM, 10)])
        plan = FloorPlan(site=program.site, rooms=[
            PlacedRoom("entry", RoomUse.ENTRY, 0, 0, 4, 4),
            PlacedRoom("bed", RoomUse.BEDROOM, 6, 6, 4, 4)])
        result = generate_interior_doors(program, plan)
        self.assertEqual(result.doors, [])
        self.assertIn("bed",
                      {d.element_id for d in result.degradations})

    def test_door_taller_than_floor_named(self):
        program = house()
        result = generate_interior_doors(
            program, solve(program),
            InteriorDoorParams(height_m=3.0))
        self.assertEqual(result.doors, [])
        self.assertIn("interior_doors",
                      {d.element_id for d in result.degradations})

    def test_params_validated(self):
        with self.assertRaises(ValueError):
            generate_interior_doors(
                house(), solve(house()),
                InteriorDoorParams(width_m=0))


class TestCompiledCuts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.program = house()
        cls.plan = solve(cls.program)
        cls.doors = generate_interior_doors(cls.program, cls.plan)
        cls.cg = compile_geometry(cls.program, cls.plan)

    def test_partition_area_conservation(self):
        m = self.cg.metrics
        self.assertAlmostEqual(
            m.partition_net_area_m2 + m.partition_cut_area_m2,
            m.partition_gross_area_m2, places=9)
        self.assertAlmostEqual(
            m.partition_cut_area_m2,
            sum(d.width_m * d.height_m for d in self.doors.doors),
            places=9)
        self.assertEqual(m.interior_door_count,
                         len(self.doors.doors))
        self.assertAlmostEqual(
            m.partition_gross_area_m2,
            m.partition_length_m
            * self.program.site.floor_height_m, places=9)

    def test_leaf_boxes_match_doors(self):
        leaves = [f for f in self.cg.faces
                  if f.kind == "interior_door_leaf"]
        self.assertEqual(len(leaves), 6 * len(self.doors.doors))
        self.assertEqual({f.semantic_id for f in leaves},
                         {d.id for d in self.doors.doors})

    def test_blanket_gap_replaced_by_swing_gap(self):
        ids = {d.element_id for d in self.cg.degradations}
        self.assertNotIn("compiled:interior_doors", ids)
        self.assertIn("compiled:door_swing", ids)

    def test_explicit_no_doors_named_solid(self):
        cg = compile_geometry(self.program, self.plan,
                              interior_doors=[])
        self.assertIn("compiled:interior_doors",
                      {d.element_id for d in cg.degradations})
        self.assertEqual(cg.metrics.interior_door_count, 0)
        self.assertAlmostEqual(cg.metrics.partition_net_area_m2,
                               cg.metrics.partition_gross_area_m2)

    def test_stale_door_line_named_and_skipped(self):
        stale = InteriorDoor(
            id="door:ghost:room", room_a="ghost", room_b="room",
            floor=0, orientation="v", coord=3.33, offset_m=1.0,
            width_m=0.9, height_m=2.1, reason="connectivity")
        cg = compile_geometry(self.program, self.plan,
                              interior_doors=[stale])
        self.assertIn("door:ghost:room",
                      {d.element_id for d in cg.degradations})
        self.assertEqual(cg.metrics.interior_door_count, 0)

    def test_door_outside_partition_interval_named(self):
        # Real line (corridor north edge y=1.2) but offset beyond
        # every interval on it.
        bad = InteriorDoor(
            id="door:bad:offset", room_a="a", room_b="b", floor=0,
            orientation="h", coord=1.2, offset_m=50.0,
            width_m=0.9, height_m=2.1, reason="connectivity")
        cg = compile_geometry(self.program, self.plan,
                              interior_doors=[bad])
        self.assertIn("door:bad:offset",
                      {d.element_id for d in cg.degradations})
        self.assertEqual(cg.metrics.interior_door_count, 0)


if __name__ == "__main__":
    unittest.main()
