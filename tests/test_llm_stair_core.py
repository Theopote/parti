"""LLM stair-core side decision (increment 225).

The IR and solver have carried ``Program.stair_core`` (an east or
west strip reserved on every floor) since the multi-floor
examples, and the solver's ``stair_core_defaulted`` degradation
even says "specify stair_core to choose it explicitly" -- but the
LLM program contract had no such field, so every multi-storey
model program triggered that default and the model could never
decide which side the vertical core takes, however the brief
organised entrance and rooms. These tests pin the new channel:
schema, prompt, strict parsing, IR backstop, and solver
placement. Fake data only -- never the network.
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
    "stair_core": {"anchor": "west"},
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


class LlmStairCoreTests(unittest.TestCase):
    def test_schema_and_prompt_carry_the_stair_core_channel(self):
        core_schema = PROGRAM_JSON_SCHEMA["properties"]["stair_core"]
        self.assertEqual(core_schema["required"], ["anchor"])
        self.assertEqual(
            core_schema["properties"]["anchor"]["enum"],
            ["east", "west"])
        self.assertFalse(core_schema["additionalProperties"])
        # The prompt makes the core side the model's decision on a
        # multi-storey program; only the exact position within the
        # strip stays inexpressible.
        self.assertIn("decide the stair core like an architect",
                      SYSTEM_PROMPT)
        self.assertIn("exact stair position within that strip",
                      SYSTEM_PROMPT)
        self.assertIn("Omit stair_core for a", SYSTEM_PROMPT)

    def test_west_core_preserved_with_ir_dimension_defaults(self):
        program, gaps = parse_program_json(json.dumps(TWO_STOREY))
        self.assertIsNotNone(program.stair_core)
        self.assertEqual(program.stair_core.anchor, "west")
        self.assertEqual(program.stair_core.width_m, 2.4)
        self.assertEqual(program.stair_core.depth_m, 5.4)
        self.assertEqual(program.validate(), [])
        self.assertEqual(gaps, [])

    def test_stated_dimensions_preserved(self):
        data = copy.deepcopy(TWO_STOREY)
        data["stair_core"] = {"anchor": "east", "width_m": 3.0,
                              "depth_m": 6.0}
        program, _ = parse_program_json(json.dumps(data))
        self.assertEqual(
            (program.stair_core.anchor, program.stair_core.width_m,
             program.stair_core.depth_m), ("east", 3.0, 6.0))

    def test_omitted_core_stays_none_and_default_is_named(self):
        # Back-compatible: no field, no explicit core, and the
        # solver default remains a named degradation.
        data = copy.deepcopy(TWO_STOREY)
        del data["stair_core"]
        program, _ = parse_program_json(json.dumps(data))
        self.assertIsNone(program.stair_core)
        plan = solve(program)
        self.assertTrue(any(d.kind == "stair_core_defaulted"
                            for d in plan.degradations))

    def test_default_core_on_shallow_site_fits_and_names_shrink(self):
        # Increment 247: omitted core + site depth 5.0 m < default
        # core depth 5.4 m used to place the stair overflowing the
        # site (y=-0.4) while the degradation claimed the full
        # default size was reserved.
        data = copy.deepcopy(TWO_STOREY)
        del data["stair_core"]
        data["site"]["depth_m"] = 5.0
        program, _ = parse_program_json(json.dumps(data))
        plan = solve(program)
        stairs = [r for r in plan.rooms if r.id.startswith("stair_")]
        self.assertTrue(stairs)
        for stair in stairs:
            self.assertGreaterEqual(stair.y, 0.0)
            self.assertLessEqual(stair.y + stair.d, 5.0 + 1e-9)
        defaulted = [d for d in plan.degradations
                     if d.kind == "stair_core_defaulted"]
        self.assertEqual(len(defaulted), 1)
        self.assertIn("2.4 x 5.0 m core reserved",
                      defaulted[0].detail)
        self.assertIn("stair core depth 5.40m exceeds site depth "
                      "5.00m", defaulted[0].detail)

    def test_solver_places_chosen_core_without_defaulting(self):
        program, _ = parse_program_json(json.dumps(TWO_STOREY))
        plan = solve(program)
        self.assertFalse(any(d.kind == "stair_core_defaulted"
                             for d in plan.degradations))
        stairs = {r.id: r for r in plan.rooms
                  if r.id.startswith("stair_")}
        self.assertEqual(sorted(stairs), ["stair_0", "stair_1"])
        for stair in stairs.values():
            # West strip: identical footprint on every floor.
            self.assertEqual(stair.x, 0.0)
            self.assertEqual(stair.w, 2.4)

    def test_invalid_core_values_rejected_by_name(self):
        cases = [
            ({"anchor": "north"}, "stair_core.anchor"),
            ({}, "stair_core.anchor"),  # no fake chosen core
            ({"anchor": "west", "width_m": 0}, "stair_core.width_m"),
            ({"anchor": "west", "depth_m": True},
             "stair_core.depth_m"),
            ({"anchor": "west", "x_m": 1}, "stair_core"),
            ("west", "stair_core"),
        ]
        for bad, needle in cases:
            data = copy.deepcopy(TWO_STOREY)
            data["stair_core"] = bad
            with self.assertRaises(ProgramParseError,
                                   msg=repr(bad)) as ctx:
                parse_program_json(json.dumps(data))
            self.assertTrue(
                any(needle in e for e in ctx.exception.errors),
                (bad, ctx.exception.errors))

    def test_core_that_swallows_the_site_rejected_by_ir_backstop(self):
        # Width leaving no room width, depth beyond the site: the
        # IR validate() backstop names both, never clamps.
        for core, needle in (
                ({"anchor": "west", "width_m": 12},
                 "stair core width must leave room width"),
                ({"anchor": "west", "depth_m": 11},
                 "stair core depth exceeds site depth")):
            data = copy.deepcopy(TWO_STOREY)
            data["stair_core"] = core
            with self.assertRaises(ProgramParseError) as ctx:
                parse_program_json(json.dumps(data))
            self.assertTrue(any(needle in e
                                for e in ctx.exception.errors),
                            ctx.exception.errors)


if __name__ == "__main__":
    unittest.main()
