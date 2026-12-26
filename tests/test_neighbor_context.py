"""WP-3 neighbour context (increment 59): bounding-box geometry
receipt, daylight/setback hints named as heuristics, server wiring,
and the UE scan contract (C++ source only — not compiled here)."""
import pathlib
import unittest

from parti.server import handle_masterplan_request
from parti.site import NeighborBuilding, assess_neighbor_context

ROOT = pathlib.Path(__file__).resolve().parent.parent
SOUTH_TOWER = NeighborBuilding("SouthTower", 10, -20, 30, -6, 30)


class TestNeighborAssessment(unittest.TestCase):
    def test_south_tall_neighbor_daylight_hint(self):
        r = assess_neighbor_context(48, 42, [SOUTH_TOWER])
        a = r.assessments[0]
        self.assertEqual(a.compass, "S")
        self.assertAlmostEqual(a.gap_m, 6.0)
        self.assertGreater(a.obstruction_angle_deg, 70)
        self.assertEqual([d.kind for d in r.degradations],
                         ["neighbor_daylight_obstruction_risk"])
        self.assertIn("not a sunlight simulation",
                      r.degradations[0].detail)

    def test_north_tall_neighbor_no_daylight_hint(self):
        north = NeighborBuilding("NorthTower", 10, 48, 30, 62, 30)
        r = assess_neighbor_context(48, 42, [north])
        self.assertEqual(r.assessments[0].compass, "N")
        self.assertEqual(r.degradations, [])
        self.assertIn("no daylight/setback hint",
                      r.assessments[0].hints[0])

    def test_low_south_neighbor_below_angle_threshold(self):
        low = NeighborBuilding("Shed", 10, -16, 30, -10, 3)
        r = assess_neighbor_context(48, 42, [low])
        self.assertEqual(r.degradations, [])

    def test_overlap_named_and_hints_withheld(self):
        on_site = NeighborBuilding("Prop", 5, 5, 15, 15, 4)
        r = assess_neighbor_context(48, 42, [on_site])
        self.assertTrue(r.assessments[0].overlaps_plot)
        self.assertIsNone(r.assessments[0].obstruction_angle_deg)
        self.assertEqual([d.kind for d in r.degradations],
                         ["neighbor_overlaps_plot"])

    def test_beyond_radius_excluded_by_name(self):
        far = NeighborBuilding("Far", 10, -80, 30, -60, 30)
        r = assess_neighbor_context(48, 42, [far, SOUTH_TOWER])
        self.assertEqual(r.excluded_beyond_radius, ["Far"])
        self.assertEqual([a.name for a in r.assessments],
                         ["SouthTower"])

    def test_north_offset_rotates_compass(self):
        # Plot-north rotated 180 deg: the plot-south neighbour is
        # true-north, so no south-sector daylight hint.
        r = assess_neighbor_context(48, 42, [SOUTH_TOWER],
                                    north_offset_deg=180)
        self.assertEqual(r.assessments[0].compass, "N")
        self.assertEqual(r.degradations, [])

    def test_min_gap_only_when_caller_supplies_it(self):
        self.assertEqual(
            [d.kind for d in assess_neighbor_context(
                48, 42, [SOUTH_TOWER]).degradations],
            ["neighbor_daylight_obstruction_risk"])
        r = assess_neighbor_context(48, 42, [SOUTH_TOWER],
                                    min_gap_m=10)
        self.assertIn("neighbor_gap_below_minimum",
                      [d.kind for d in r.degradations])

    def test_empty_scan_is_a_stated_result(self):
        r = assess_neighbor_context(48, 42, [])
        self.assertEqual(r.to_dict()["neighbor_count"], 0)
        self.assertEqual(r.degradations, [])

    def test_invalid_neighbor_rejected(self):
        with self.assertRaises(ValueError):
            NeighborBuilding("Bad", 10, 0, 5, 10, 3)
        with self.assertRaises(ValueError):
            assess_neighbor_context(48, 42, [SOUTH_TOWER, SOUTH_TOWER])


class TestNeighborServerWiring(unittest.TestCase):
    def test_absent_neighbors_claims_nothing(self):
        out = handle_masterplan_request({})
        self.assertIsNone(out["neighbor_context"])
        self.assertEqual(out["degradations"],
                         out["scene"]["degradations"])

    def test_neighbors_receipt_and_degradation_merge(self):
        out = handle_masterplan_request({"neighbors": [
            {"name": "SouthTower", "min_x_m": 10, "min_y_m": -20,
             "max_x_m": 30, "max_y_m": -6, "height_m": 30}]})
        ctx = out["neighbor_context"]
        self.assertEqual(ctx["neighbors"][0]["compass"], "S")
        kinds = [d["kind"] for d in out["degradations"]]
        self.assertIn("neighbor_daylight_obstruction_risk", kinds)
        self.assertEqual(out["degradation_count"],
                         len(out["degradations"]))
        # Scene payload itself is unchanged by neighbour context.
        self.assertNotIn("neighbor_daylight_obstruction_risk",
                         [d["kind"] for d in
                          out["scene"]["degradations"]])

    def test_empty_neighbors_list_is_scanned_none(self):
        out = handle_masterplan_request({"neighbors": []})
        self.assertEqual(out["neighbor_context"]["neighbor_count"], 0)

    def test_neighbor_options_without_list_rejected(self):
        with self.assertRaises(ValueError):
            handle_masterplan_request({"neighbor_radius_m": 20})
        with self.assertRaises(ValueError):
            handle_masterplan_request({"neighbors": [
                {"name": "X", "min_x_m": 0, "min_y_m": -5,
                 "max_x_m": 5, "max_y_m": -1, "height_m": 3,
                 "color": "red"}]})


class TestUeScanContract(unittest.TestCase):
    """Source contract only: this environment cannot compile UE C++,
    so these pin the wire shape, not a build result."""

    def test_sampler_scan_shape(self):
        cpp = (ROOT / "ue-plugin/Parti/Source/PartiCore/Private/"
               "Data/PartiTerrainSampler.cpp").read_text()
        self.assertIn("ScanNeighborBuildingsJson", cpp)
        self.assertIn("TActorIterator<AStaticMeshActor>", cpp)
        self.assertIn("GetActorBounds", cpp)
        for field in ("min_x_m", "max_y_m", "height_m", "base_z_m"):
            self.assertIn(field, cpp)

    def test_actor_wires_scan_into_masterplan(self):
        cpp = (ROOT / "ue-plugin/Parti/Source/PartiCore/Private/"
               "Actors/PartiBuildingActor.cpp").read_text()
        self.assertIn("ScanNeighborBuildingsJson", cpp)
        self.assertIn("30.0f", cpp)


if __name__ == "__main__":
    unittest.main()
