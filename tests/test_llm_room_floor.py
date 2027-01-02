"""LLM room floor / vertical organisation (increment 224).

The IR and solver have carried ``RoomProgram.floor`` since the
multi-floor examples, and the gene self-report channel has asked
the model to cite ``floor(room:<id>)=<int>`` against "that room's
floor in your own output" since increment 109 -- but the LLM
program contract had no room ``floor`` field at all, so every
model program put every room on the ground storey whatever
``site.max_floors`` said, and a two-storey brief's vertical
organisation (living below, bedrooms above) could only come back
as a capability gap. These tests pin the new channel: schema,
prompt, strict parsing, IR backstop, and solver placement.
Fake data only -- never the network.
"""
import copy
import json
import unittest

from parti.llm import (PROGRAM_JSON_SCHEMA, SYSTEM_PROMPT,
                       ProgramParseError, parse_program_json)
from parti.solver import solve

TWO_STOREY = {
    "building_type": "house",
    "site": {"width_m": 12, "depth_m": 10, "entrance_edge": "south",
             "max_floors": 2, "floor_height_m": 3.0},
    "rooms": [
        {"id": "living", "use": "living", "target_area_m2": 28,
         "floor": 0, "adjacent_to": ["kitchen"]},
        {"id": "kitchen", "use": "kitchen", "target_area_m2": 12,
         "floor": 0, "adjacent_to": ["living"]},
        {"id": "bed_main", "use": "bedroom", "target_area_m2": 16,
         "floor": 1},
        {"id": "bath", "use": "bathroom", "target_area_m2": 6,
         "floor": 1, "needs_daylight": False},
    ],
    "capability_gaps": [],
}


class LlmRoomFloorTests(unittest.TestCase):
    def test_schema_and_prompt_carry_the_floor_channel(self):
        room_schema = (PROGRAM_JSON_SCHEMA["properties"]["rooms"]
                       ["items"]["properties"])
        self.assertEqual(room_schema["floor"],
                         {"type": "integer", "minimum": 0})
        # The prompt tells the model vertical organisation is its
        # decision, adjacency is same-floor only, and multi-floor
        # layout is no longer listed as inexpressible.
        self.assertIn("Vertical organisation is yours to decide",
                      SYSTEM_PROMPT)
        self.assertIn("SAME floor", SYSTEM_PROMPT)
        self.assertNotIn("multi-floor layout", SYSTEM_PROMPT)
        self.assertIn("split levels", SYSTEM_PROMPT)

    def test_prompt_names_the_stair_landing_adjacency_trap(self):
        # Increment 266: footprint-reallocation real runs kept
        # losing bespoke programs to one declaration -- stair
        # (floor 0) adjacent_to corridor/landing (floor 1) --
        # despite the same-floor rule, because a stair feels
        # like it connects storeys. The prompt now names that
        # exact trap and routes vertical connection to
        # stair_core, not adjacency.
        self.assertIn("stair trap", SYSTEM_PROMPT)
        self.assertIn("ordinary single-floor room", SYSTEM_PROMPT)
        self.assertIn("vertical\n  connection is the stair_core",
                      SYSTEM_PROMPT)
        self.assertIn("invalidates the whole program", SYSTEM_PROMPT)

    def test_two_storey_program_floors_preserved(self):
        program, gaps = parse_program_json(json.dumps(TWO_STOREY))
        self.assertEqual(
            {r.id: r.floor for r in program.rooms},
            {"living": 0, "kitchen": 0, "bed_main": 1, "bath": 1})
        self.assertEqual(program.validate(), [])
        self.assertEqual(gaps, [])

    def test_omitted_floor_defaults_to_ground_back_compatible(self):
        data = copy.deepcopy(TWO_STOREY)
        for room in data["rooms"]:
            del room["floor"]
        program, _ = parse_program_json(json.dumps(data))
        self.assertEqual([r.floor for r in program.rooms],
                         [0, 0, 0, 0])

    def test_invalid_floor_values_rejected_by_name(self):
        for bad in (-1, 1.5, True, "1"):
            data = copy.deepcopy(TWO_STOREY)
            data["rooms"][2]["floor"] = bad
            with self.assertRaises(ProgramParseError,
                                   msg=repr(bad)) as ctx:
                parse_program_json(json.dumps(data))
            self.assertTrue(
                any("rooms[2].floor" in e
                    for e in ctx.exception.errors),
                ctx.exception.errors)

    def test_floor_beyond_max_floors_and_cross_floor_adjacency(self):
        # The IR validate() backstop names both, never clamps.
        data = copy.deepcopy(TWO_STOREY)
        data["rooms"][2]["floor"] = 2  # max_floors is 2: floors 0..1
        with self.assertRaises(ProgramParseError) as ctx:
            parse_program_json(json.dumps(data))
        self.assertTrue(any("exceeds site max_floors" in e
                            for e in ctx.exception.errors),
                        ctx.exception.errors)

        data = copy.deepcopy(TWO_STOREY)
        data["rooms"][0]["adjacent_to"] = ["bed_main"]  # floor 0 -> 1
        with self.assertRaises(ProgramParseError) as ctx:
            parse_program_json(json.dumps(data))
        self.assertTrue(any("cross-floor adjacency" in e
                            for e in ctx.exception.errors),
                        ctx.exception.errors)

    def test_solver_places_rooms_on_declared_floors(self):
        program, _ = parse_program_json(json.dumps(TWO_STOREY))
        plan = solve(program)
        placed = {r.id: r.floor for r in plan.rooms}
        self.assertEqual(placed["living"], 0)
        self.assertEqual(placed["kitchen"], 0)
        self.assertEqual(placed["bed_main"], 1)
        self.assertEqual(placed["bath"], 1)
        # The defaulted stair core is a named degradation, not a
        # silent invention.
        self.assertTrue(any(d.kind == "stair_core_defaulted"
                            for d in plan.degradations))


if __name__ == "__main__":
    unittest.main()
