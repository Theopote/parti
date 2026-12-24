"""Massing layer v0: derivation geometry, efficiency, degradations."""
import math
import unittest

from parti.examples import house, office_two_floor
from parti.ir import (BuildingPlan, FloorPlan, PlacedRoom, Program,
                      RoomProgram, RoomUse, Site)
from parti.massing import MassingParams, apply_massing, derive_massing
from parti.solver import solve


def _program(w=12.0, d=10.0, max_floors=1, floor_height=3.0):
    return Program(
        building_type="house",
        site=Site(width_m=w, depth_m=d, max_floors=max_floors,
                  floor_height_m=floor_height),
        rooms=[RoomProgram("living", RoomUse.LIVING, 100)])


def _tiled_plan(program, floors=(0,)):
    """Living room + corridor strip tiling the whole footprint."""
    site = program.site
    rooms = []
    for f in floors:
        rooms.append(PlacedRoom("living", RoomUse.LIVING, 0, 1.2,
                                site.width_m, site.depth_m - 1.2, floor=f))
        rooms.append(PlacedRoom("corridor", RoomUse.CORRIDOR, 0, 0,
                                site.width_m, 1.2, floor=f))
    return FloorPlan(rooms=rooms, site=site)


class FlatRoofGeometry(unittest.TestCase):
    def test_house_sized_box(self):
        program = _program()
        result = derive_massing(program, _tiled_plan(program))
        m = result.metrics
        self.assertEqual(result.degradations, [])
        self.assertEqual((m.footprint_w_m, m.footprint_d_m), (12.0, 10.0))
        self.assertEqual(m.floors, 1)
        self.assertEqual(m.eaves_height_m, 3.0)
        self.assertEqual(m.ridge_height_m, 3.0)
        self.assertEqual(m.gross_floor_area_m2, 120.0)
        self.assertEqual(m.volume_m3, 360.0)
        self.assertEqual(m.wall_area_m2, {"south": 36.0, "north": 36.0,
                                          "east": 30.0, "west": 30.0})
        self.assertEqual(m.roof_area_m2, 120.0)
        self.assertEqual(m.envelope_area_m2, 252.0)
        self.assertAlmostEqual(m.form_factor, 252.0 / 360.0)
        self.assertEqual(m.site_coverage, 1.0)
        self.assertEqual(result.massing.roof, "flat")
        self.assertEqual(result.massing.floors, 1)

    def test_efficiency_counts_circulation_separately(self):
        program = _program()
        m = derive_massing(program, _tiled_plan(program)).metrics
        self.assertAlmostEqual(m.circulation_area_m2, 14.4)
        self.assertAlmostEqual(m.net_program_area_m2, 105.6)
        self.assertAlmostEqual(m.unassigned_area_m2, 0.0)
        self.assertAlmostEqual(m.efficiency, 105.6 / 120.0)

    def test_two_floors_stack(self):
        program = _program(max_floors=2)
        m = derive_massing(program, _tiled_plan(program, (0, 1))).metrics
        self.assertEqual(m.floors, 2)
        self.assertEqual(m.eaves_height_m, 6.0)
        self.assertEqual(m.gross_floor_area_m2, 240.0)
        self.assertEqual(m.volume_m3, 720.0)


class PitchedRoofGeometry(unittest.TestCase):
    def test_gable_ridge_along_longer_axis(self):
        program = _program()  # 12 x 10, ridge east-west, span 10
        params = MassingParams(roof="gable", roof_pitch_deg=30.0)
        m = derive_massing(program, _tiled_plan(program), params).metrics
        rise = 5.0 * math.tan(math.radians(30.0))
        self.assertAlmostEqual(m.ridge_height_m, 3.0 + rise)
        slope = 5.0 / math.cos(math.radians(30.0))
        self.assertAlmostEqual(m.roof_area_m2, 2.0 * slope * 12.0)
        # Gable triangles land on east/west walls, not south/north.
        self.assertAlmostEqual(m.wall_area_m2["east"],
                               30.0 + 0.5 * 10.0 * rise)
        self.assertEqual(m.wall_area_m2["south"], 36.0)
        self.assertAlmostEqual(m.volume_m3,
                               360.0 + 0.5 * 10.0 * rise * 12.0)

    def test_gable_on_deep_footprint_turns_ridge(self):
        program = _program(w=8.0, d=14.0)
        params = MassingParams(roof="gable", roof_pitch_deg=45.0)
        m = derive_massing(program, _tiled_plan(program), params).metrics
        self.assertAlmostEqual(m.ridge_height_m, 3.0 + 4.0)
        self.assertGreater(m.wall_area_m2["south"], 8.0 * 3.0)
        self.assertEqual(m.wall_area_m2["east"], 14.0 * 3.0)

    def test_hip_area_is_projection_over_cos_pitch(self):
        program = _program()
        params = MassingParams(roof="hip", roof_pitch_deg=30.0)
        m = derive_massing(program, _tiled_plan(program), params).metrics
        self.assertAlmostEqual(
            m.roof_area_m2, 120.0 / math.cos(math.radians(30.0)))
        self.assertAlmostEqual(m.ridge_height_m,
                               3.0 + 5.0 * math.tan(math.radians(30.0)))
        self.assertGreater(m.volume_m3, 360.0)
        # No gable triangles on a hip.
        self.assertEqual(m.wall_area_m2["east"], 30.0)

    def test_pitched_roof_beats_flat_on_envelope_not_volume(self):
        program = _program()
        flat = derive_massing(program, _tiled_plan(program)).metrics
        gable = derive_massing(
            program, _tiled_plan(program),
            MassingParams(roof="gable")).metrics
        self.assertGreater(gable.envelope_area_m2, flat.envelope_area_m2)
        self.assertGreater(gable.volume_m3, flat.volume_m3)


class DegradationsSpeak(unittest.TestCase):
    def test_unassigned_area_named_not_absorbed(self):
        program = _program()
        plan = FloorPlan(rooms=[PlacedRoom(
            "living", RoomUse.LIVING, 0, 0, 12.0, 8.0)],
            site=program.site)
        result = derive_massing(program, plan)
        kinds = [d.kind for d in result.degradations]
        self.assertEqual(kinds, ["unassigned_area"])
        self.assertIn("24.0 m2", result.degradations[0].detail)
        self.assertAlmostEqual(result.metrics.unassigned_area_m2, 24.0)
        self.assertAlmostEqual(result.metrics.efficiency, 96.0 / 120.0)

    def test_room_beyond_footprint_named(self):
        program = _program()
        plan = FloorPlan(rooms=[PlacedRoom(
            "living", RoomUse.LIVING, 0, 0, 13.0, 10.0)],
            site=program.site)
        kinds = [d.kind for d in
                 derive_massing(program, plan).degradations]
        self.assertIn("footprint_overflow", kinds)

    def test_empty_intermediate_floor_still_stacks(self):
        program = _program(max_floors=3)
        result = derive_massing(program, _tiled_plan(program, (0, 2)))
        self.assertEqual(result.metrics.floors, 3)
        self.assertIn("empty_floor",
                      [d.kind for d in result.degradations])

    def test_floor_overflow_named(self):
        program = _program(max_floors=1)
        result = derive_massing(program, _tiled_plan(program, (0, 1)))
        self.assertIn("floor_overflow",
                      [d.kind for d in result.degradations])

    def test_opt_in_limits_report_and_stay_silent_when_unset(self):
        program = _program()
        plan = _tiled_plan(program)
        self.assertEqual(derive_massing(program, plan).degradations, [])
        params = MassingParams(max_height_m=2.5, max_coverage=0.6,
                               min_efficiency=0.95)
        kinds = [d.kind for d in
                 derive_massing(program, plan, params).degradations]
        self.assertEqual(kinds, ["height_limit_exceeded",
                                 "coverage_exceeded",
                                 "efficiency_below_target"])

    def test_limits_met_no_degradation(self):
        program = _program()
        params = MassingParams(max_height_m=3.0, max_coverage=1.0,
                               min_efficiency=0.8)
        self.assertEqual(
            derive_massing(program, _tiled_plan(program),
                           params).degradations, [])


class ParamsAndDocument(unittest.TestCase):
    def test_bad_params_rejected(self):
        for kwargs in ({"roof": "mansard"},
                       {"roof": "gable", "roof_pitch_deg": 2.0},
                       {"roof": "hip", "roof_pitch_deg": 75.0},
                       {"max_height_m": 0},
                       {"max_coverage": 1.5},
                       {"min_efficiency": 0}):
            with self.assertRaises(ValueError, msg=str(kwargs)):
                MassingParams(**kwargs)

    def test_flat_ignores_pitch(self):
        MassingParams(roof="flat", roof_pitch_deg=45.0)  # no raise

    def test_apply_massing_fills_ir_layer(self):
        program = _program()
        doc = BuildingPlan(program=program, plan=_tiled_plan(program))
        self.assertIsNone(doc.massing)
        result = apply_massing(doc, MassingParams(roof="gable"))
        self.assertIs(doc.massing, result.massing)
        self.assertEqual(doc.massing.roof, "gable")
        self.assertEqual(doc.massing.footprint_w_m, 12.0)

    def test_unsolved_document_rejected(self):
        doc = BuildingPlan(program=_program())
        with self.assertRaises(ValueError):
            derive_massing(doc)
        with self.assertRaises(ValueError):
            derive_massing(_program())


class SolvedExamples(unittest.TestCase):
    def test_house_and_two_floor_office_derive_clean(self):
        for program, floors, gfa in ((house(), 1, 120.0),
                                     (office_two_floor(), 2, 280.0)):
            plan = solve(program)
            result = derive_massing(program, plan)
            self.assertEqual(result.degradations, [],
                             f"{program.building_type}: "
                             f"{result.degradations}")
            self.assertEqual(result.metrics.floors, floors)
            self.assertEqual(result.metrics.gross_floor_area_m2, gfa)
            self.assertAlmostEqual(result.metrics.unassigned_area_m2,
                                   0.0, places=6)
            self.assertGreater(result.metrics.efficiency, 0.5)
            self.assertLessEqual(result.metrics.efficiency, 1.0)


if __name__ == "__main__":
    unittest.main()
