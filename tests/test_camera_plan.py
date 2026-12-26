"""WP-10 v0 four-view camera plan (increment 79)."""
import json
import unittest

from parti.camera_plan import (
    VIEW_NAMES, check_proposal_evidence, plan_form_cameras,
    validate_capture_manifest,
)
from parti.server import handle_camera_plan_request
from parti.site import NeighborBuilding
from parti.typology import CourtyardVoid, MassingVolume


def _volumes():
    return [MassingVolume(id="main", role="main", x_m=10.0, y_m=10.0,
                          w_m=24.0, d_m=16.0, floors=4,
                          floor_height_m=3.0)]


class TestCameraPlan(unittest.TestCase):
    def test_four_named_views_geometry(self):
        plan = plan_form_cameras(
            _volumes(),
            courtyard=CourtyardVoid(
                id="court", kind="interior_courtyard", x_m=18.0,
                y_m=15.0, w_m=8.0, d_m=6.0))
        self.assertEqual([v.name for v in plan.views], list(VIEW_NAMES))
        by = {v.name: v for v in plan.views}
        south = by["south_eye"]
        self.assertEqual(south.position_m[2], 1.65)
        self.assertLess(south.position_m[1], 10.0)
        court = by["courtyard_up"]
        self.assertTrue(18.0 <= court.position_m[0] <= 26.0)
        self.assertGreater(court.look_at_m[2], court.position_m[2])
        aerial = by["northwest_aerial"]
        self.assertLess(aerial.position_m[0], 22.0)
        self.assertGreater(aerial.position_m[1], 18.0)
        self.assertGreater(aerial.position_m[2], 12.0)
        street = by["street"]
        self.assertEqual(street.position_m[2], 1.65)
        self.assertLess(street.position_m[1], 10.0)
        self.assertTrue(all(v.clear for v in plan.views))
        json.dumps(plan.to_dict())

    def test_no_courtyard_fallback_is_named(self):
        plan = plan_form_cameras(_volumes())
        gaps = [d for d in plan.degradations
                if d.element_id == "camera_courtyard_up"]
        self.assertEqual(len(gaps), 1)
        view = {v.name: v for v in plan.views}["courtyard_up"]
        self.assertIn("fallback", view.purpose)
        self.assertTrue(view.adjustments)

    def test_occlusion_avoidance_rotates_and_names_it(self):
        # A neighbour slab directly south blocks the standard
        # south_eye ray; a rotated candidate must clear it and the
        # move must be recorded, not silent.
        blocker = NeighborBuilding(
            name="south_slab", min_x_m=24.0, min_y_m=-6.0,
            max_x_m=28.0, max_y_m=0.0, height_m=20.0)
        plan = plan_form_cameras(_volumes(), neighbors=[blocker])
        south = {v.name: v for v in plan.views}["south_eye"]
        self.assertTrue(south.clear, south.occluded_by)
        self.assertTrue(any("occlusion_avoidance" in a
                            and "south_slab" in a
                            for a in south.adjustments))

    def test_fully_blocked_view_is_named_not_moved(self):
        wall = NeighborBuilding(
            name="ring_wall", min_x_m=-60.0, min_y_m=-60.0,
            max_x_m=100.0, max_y_m=100.0, height_m=60.0)
        plan = plan_form_cameras(_volumes(), neighbors=[wall])
        south = {v.name: v for v in plan.views}["south_eye"]
        self.assertFalse(south.clear)
        self.assertIn("ring_wall", south.occluded_by)
        self.assertTrue(any(d.kind == "camera_occluded"
                            for d in plan.degradations))

    def test_capture_manifest_and_proposal_evidence(self):
        plan = plan_form_cameras(_volumes())
        good = [{"view": n, "image_ref": f"{n}.png",
                 "width_px": 1920, "height_px": 1080}
                for n in VIEW_NAMES]
        self.assertEqual(validate_capture_manifest(plan, good), [])
        bad = good[:3] + [{"view": "south_eye", "image_ref": ""},
                          {"view": "drone", "image_ref": "x.png"}]
        details = " ".join(d.detail for d in
                           validate_capture_manifest(plan, bad))
        self.assertIn("street", details)       # missing capture
        self.assertIn("duplicate", details)
        self.assertIn("drone", details)        # unknown view
        self.assertEqual(check_proposal_evidence(
            good, [{"id": "p1", "view": "south_eye"}]), [])
        gaps = check_proposal_evidence(
            good[:1], [{"id": "p2", "view": "street"}])
        self.assertEqual(len(gaps), 1)
        self.assertIn("p2", gaps[0].detail)

    def test_server_handler_scanned_vs_unscanned(self):
        body = {"volumes": [{"id": "main", "x_m": 10, "y_m": 10,
                             "w_m": 24, "d_m": 16, "floors": 4}]}
        unscanned = handle_camera_plan_request(body)
        self.assertIs(unscanned["neighbors_scanned"], False)
        self.assertTrue(any(d["element_id"] == "camera_neighbors"
                            for d in unscanned["degradations"]))
        scanned = handle_camera_plan_request({**body, "neighbors": []})
        self.assertIs(scanned["neighbors_scanned"], True)
        self.assertFalse(any(d["element_id"] == "camera_neighbors"
                             for d in scanned["degradations"]))
        self.assertEqual([v["name"] for v in scanned["views"]],
                         list(VIEW_NAMES))
        with self.assertRaises(ValueError):
            handle_camera_plan_request({**body, "bogus": 1})
        with self.assertRaises(ValueError):
            plan_form_cameras([], street_edge="south")
        with self.assertRaises(ValueError):
            plan_form_cameras(_volumes(), street_edge="up")


if __name__ == "__main__":
    unittest.main()
