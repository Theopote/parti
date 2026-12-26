"""WP-2 v0: skyline gradient, view corridors, setback coordination.

Gradient is opt-in (capping program floors is a design decision);
corridor/setback checks only report. No invented code ratio ships
as a default, and a ceremonial axis terminating at the principal
building is never flagged as an obstruction.
"""
import math
import unittest
from dataclasses import replace

from parti.examples import house
from parti.masterplan import (BuildingSlot, MasterplanSpec, TerrainGrid,
                              UrbanAxis, check_setback_coordination,
                              check_skyline_gradient, check_view_corridors,
                              solve_masterplan)


def prog(floors):
    h = house()
    h.site = replace(h.site, max_floors=floors)
    return h


def courtyard(**kw):
    base = dict(name="t", layout="courtyard_complex", site_width_m=80.0,
                site_depth_m=70.0,
                building_programs=[(n, prog(3), "bar", "") for n in "ABCD"])
    base.update(kw)
    return solve_masterplan(MasterplanSpec(**base))


def slot(sid, x, y, w=10.0, d=10.0, eave=9.3, role="secondary"):
    return BuildingSlot(id=sid, name=sid, x_m=x, y_m=y, w_m=w, d_m=d,
                        eave_height_m=eave, role=role)


class TestSkylineGradient(unittest.TestCase):
    def test_gradient_caps_by_role_and_names_each_cap(self):
        mp = courtyard(skyline_gradient=True)
        self.assertEqual([b.role for b in mp.buildings],
                         ["principal", "secondary", "secondary", "tertiary"])
        self.assertEqual([b.max_floors for b in mp.buildings], [3, 2, 2, 1])
        eaves = [b.eave_height_m for b in mp.buildings]
        self.assertGreater(eaves[0], eaves[1] + 1.5)
        self.assertGreater(eaves[1], eaves[3])
        caps = [d for d in mp.degradations if "skyline gradient caps" in d.detail]
        self.assertEqual(len(caps), 3)
        self.assertEqual(mp.metrics.principal_eave_height_m, eaves[0])
        self.assertEqual(mp.metrics.max_eave_height_m, eaves[0])
        self.assertEqual([d for d in mp.degradations
                          if "hierarchy inverted" in d.detail], [])

    def test_gradient_off_by_default_no_caps_no_judgement(self):
        mp = courtyard()
        self.assertEqual([b.max_floors for b in mp.buildings], [3, 3, 3, 3])
        self.assertEqual([d for d in mp.degradations
                          if "skyline" in d.detail], [])

    def test_one_floor_principal_cannot_lead_and_says_so(self):
        mp = solve_masterplan(MasterplanSpec(
            name="t", layout="courtyard_complex", site_width_m=80.0,
            site_depth_m=70.0, skyline_gradient=True,
            building_programs=[(n, prog(1), "bar", "") for n in "ABCD"]))
        inverted = [d for d in mp.degradations
                    if "hierarchy inverted" in d.detail]
        self.assertEqual(len(inverted), 3)

    def test_street_block_gradient_named_not_applied(self):
        mp = solve_masterplan(MasterplanSpec(
            name="t", layout="street_block", site_width_m=60.0,
            site_depth_m=40.0, skyline_gradient=True,
            building_programs=[(n, prog(3), "bar", "") for n in "ABC"]))
        self.assertEqual([b.max_floors for b in mp.buildings], [3, 3, 3])
        self.assertEqual(len([d for d in mp.degradations
                              if "not applied to street_block" in d.detail]), 1)

    def test_hillside_six_metre_terrain_gradient_and_clear_corridor(self):
        # WP-2 acceptance shape: 6 buildings, 6m rise to the north,
        # top row principal, view spine unobstructed.
        terrain = TerrainGrid(
            cell_size_m=10.0,
            heights_m=tuple(tuple(float(r) for _ in range(8))
                            for r in range(7)))
        mp = solve_masterplan(MasterplanSpec(
            name="t", layout="hillside_cluster", site_width_m=70.0,
            site_depth_m=60.0, skyline_gradient=True, terrain=terrain,
            building_programs=[(f"B{i}", prog(3), "bar", "")
                               for i in range(6)]))
        self.assertEqual([b.role for b in mp.buildings].count("principal"), 2)
        self.assertEqual(mp.metrics.corridor_obstruction_count, 0)
        self.assertEqual([d for d in mp.degradations
                          if "hierarchy inverted" in d.detail], [])
        principal = min(b.eave_height_m for b in mp.buildings
                        if b.role == "principal")
        secondary = max(b.eave_height_m for b in mp.buildings
                        if b.role != "principal")
        self.assertGreater(principal, secondary + 1.5)


class TestCorridorAndSetbackChecks(unittest.TestCase):
    def test_corridor_intrusion_depth_and_exemptions(self):
        axis = UrbanAxis("axis_view", "view_corridor", (50.0, 0.0), (50.0, 100.0))
        on_line = slot("a", 45.0, 40.0)          # centreline crosses it
        clipping = slot("b", 52.0, 10.0)         # 2m from centreline
        clear = slot("c", 60.0, 40.0)
        degs = check_view_corridors([on_line, clipping, clear], [axis], 3.0)
        self.assertEqual({d.element_id for d in degs},
                         {"axis_view:a", "axis_view:b"})
        self.assertIn("intrudes 3.00m", degs[0].detail)
        self.assertIn("intrudes 1.00m", degs[1].detail)
        exempt = check_view_corridors([on_line], [axis], 3.0,
                                      exempt_ids=("a",))
        self.assertEqual(exempt, [])

    def test_ceremonial_axis_never_flagged(self):
        axis = UrbanAxis("axis_central", "ceremonial", (50.0, 0.0), (50.0, 100.0))
        self.assertEqual(check_view_corridors([slot("a", 45.0, 40.0)],
                                              [axis], 3.0), [])

    def test_setback_factor_opt_in_and_no_duplicate_spacing(self):
        a, b = slot("a", 0.0, 0.0), slot("b", 16.0, 0.0)  # 6m gap, 9.3m eave
        self.assertEqual(check_setback_coordination([a, b], 4.0, None), [])
        degs = check_setback_coordination([a, b], 4.0, 1.0)
        self.assertEqual(len(degs), 1)
        self.assertIn("required 9.30m", degs[0].detail)
        # Already failing plain spacing: solve_masterplan reports it,
        # this check must not duplicate.
        close = slot("b", 12.0, 0.0)
        self.assertEqual(check_setback_coordination([a, close], 4.0, 1.0), [])

    def test_no_principal_named_not_passed(self):
        degs = check_skyline_gradient([slot("a", 0.0, 0.0)])
        self.assertEqual(len(degs), 1)
        self.assertIn("no principal", degs[0].detail)

    def test_invalid_wp2_params_raise(self):
        for kw in (dict(principal_lead_m=-1.0),
                   dict(corridor_half_width_m=0.0),
                   dict(setback_height_factor=math.nan),
                   dict(setback_height_factor=-0.5)):
            with self.assertRaises(ValueError, msg=str(kw)):
                courtyard(**kw)
        with self.assertRaises(ValueError):
            check_view_corridors([], [], 0.0)
        with self.assertRaises(ValueError):
            check_setback_coordination([], 4.0, -1.0)


if __name__ == "__main__":
    unittest.main()
