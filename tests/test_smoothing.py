"""Reference smoothing-group derivation v0 (increment 31).

Pins the hard-edge contract S1 implements: faces join a group
only across an exact shared edge within the stated angle and one
material slot, non-manifold edges stay hard and named, corner
normals are corner-angle-weighted inside a group, and the
position-averaging shortcut is measured as a hazard instead of
assumed away. The golden corpus is entirely hard-edged — a
consumer that smoothed it would round every corner.
"""
import json
import math
import unittest
from pathlib import Path

from parti.compiled import compile_geometry
from parti.examples import house
from parti.golden import GOLDEN_EXAMPLES
from parti.ir import DOCUMENT_SCHEMA_VERSION
from parti.massing import MassingParams
from parti.smoothing import derive_compiled_document_smoothing
from parti.solver import solve

ROOT = Path(__file__).resolve().parent.parent
CORPUS = ROOT / "examples" / "compiled"

# Measured on the golden corpus at increment 31 (30-degree
# threshold). Every manifold edge meets at exactly 90 degrees,
# so groups are singletons and smoothed split equals flat split;
# position averaging would bend every corner. A change here
# means compiler output moved; update deliberately, with the
# manifest, never by reflex.
EXPECTED = {
    # name: (faces, hard edges, non-manifold, flat split,
    #        hazard corners, hazard max deg)
    "house": (414, 736, 46, 1472, 1656, 90.0),
    "cafe": (366, 644, 44, 1288, 1464, 90.0),
    "office": (360, 640, 40, 1280, 1440, 90.0),
    "office2": (1098, 1994, 100, 4008, 4392, 107.5484),  # inc.33
}


def _golden(name):
    return json.loads((CORPUS / f"{name}.json").read_text())


def _doc(vertices, faces):
    """Minimal valid CompiledGeometry document around synthetic
    faces: (kind, semantic_id, slot, ring) tuples."""
    counts = {}
    for kind, _, _, _ in faces:
        counts[kind] = counts.get(kind, 0) + 1
    return {
        "schema_version": DOCUMENT_SCHEMA_VERSION,
        "frame": "ue_cm:x_east,y_south,z_up",
        "units": "cm",
        "vertices_cm": vertices,
        "faces": [
            {"kind": kind, "semantic_id": sid,
             "material_slot": slot, "vertices": ring}
            for kind, sid, slot, ring in faces],
        "metrics": {
            "vertex_count": len(vertices),
            "face_count": len(faces),
            "element_counts": counts,
            "material_slots_used": sorted({f[2] for f in faces}),
            "bbox_min_cm": [min(v[k] for v in vertices)
                            for k in range(3)],
            "bbox_max_cm": [max(v[k] for v in vertices)
                            for k in range(3)],
        },
        "degradations": [],
        "receipt": {},
    }


class SmoothingCorpusTest(unittest.TestCase):
    def test_golden_corpus_is_entirely_hard_edged(self):
        for name in GOLDEN_EXAMPLES:
            with self.subTest(name=name):
                result = derive_compiled_document_smoothing(
                    _golden(name))
                faces, hard, non_manifold, split, hazard, \
                    hazard_max = EXPECTED[name]
                self.assertFalse(result.refused)
                self.assertEqual(len(result.faces), faces)
                self.assertEqual(result.group_count, faces)
                self.assertEqual(result.multi_face_group_count, 0)
                self.assertEqual(result.smooth_edge_count, 0)
                self.assertEqual(result.hard_edge_count, hard)
                self.assertEqual(
                    result.non_manifold_edge_count, non_manifold)
                self.assertEqual(result.open_edge_count, 0)
                self.assertEqual(
                    result.min_manifold_angle_deg, 90.0)
                self.assertEqual(
                    result.max_corner_deviation_deg, 0.0)
                self.assertEqual(
                    result.flat_split_vertex_count, split)
                self.assertEqual(
                    result.smoothed_split_vertex_count, split)
                self.assertEqual(
                    result.position_average_hazard_corner_count,
                    hazard)
                self.assertAlmostEqual(
                    result.position_average_max_deviation_deg,
                    hazard_max, places=3)
                kinds = [d.kind for d in result.degradations]
                self.assertIn(
                    "smoothing_non_manifold_edges_kept_hard",
                    kinds)
                self.assertIn(
                    "smoothing_position_average_hazard", kinds)

    def test_corner_normals_are_unit(self):
        result = derive_compiled_document_smoothing(
            _golden("house"))
        for face in result.faces:
            for normal in face.corner_normals:
                self.assertAlmostEqual(
                    math.sqrt(sum(c * c for c in normal)), 1.0,
                    places=9)


class SmoothingPolicyTest(unittest.TestCase):
    def test_shallow_meeting_smooths_and_bisects(self):
        # Two quads sharing an edge, normals 20 degrees apart:
        # one group, shared-edge corners bisect at 10 degrees.
        tilt = math.radians(20.0)
        far = [100.0, 100.0 + 100.0 * math.cos(tilt),
               100.0 * math.sin(tilt)]
        doc = _doc(
            [[0, 0, 0], [100, 0, 0], [100, 100, 0], [0, 100, 0],
             [far[0], far[1], far[2]], [0.0, far[1], far[2]]],
            [("slab", "a", 0, [0, 1, 2, 3]),
             ("slab", "b", 0, [3, 2, 4, 5])])
        result = derive_compiled_document_smoothing(doc)
        self.assertFalse(result.refused, result.degradations)
        self.assertEqual(result.group_count, 1)
        self.assertEqual(result.smooth_edge_count, 1)
        self.assertAlmostEqual(
            result.max_corner_deviation_deg, 10.0, places=6)
        self.assertLess(result.smoothed_split_vertex_count,
                        result.flat_split_vertex_count)

    def test_cross_slot_candidate_blocked_and_named(self):
        doc = _doc(
            [[0, 0, 0], [100, 0, 0], [100, 100, 0], [0, 100, 0],
             [100, 200, 0], [0, 200, 0]],
            [("slab", "a", 0, [0, 1, 2, 3]),
             ("roof", "b", 3, [3, 2, 4, 5])])
        result = derive_compiled_document_smoothing(doc)
        self.assertEqual(result.group_count, 2)
        self.assertEqual(result.cross_slot_blocked_count, 1)
        self.assertIn(
            "smoothing_cross_slot_blocked",
            [d.kind for d in result.degradations])

    def test_non_manifold_edge_joins_nothing(self):
        # Three coplanar quads on one shared edge: ambiguous,
        # stays hard even though every pair is within threshold.
        doc = _doc(
            [[0, 0, 0], [100, 0, 0], [100, 100, 0], [0, 100, 0],
             [100, -100, 0], [0, -100, 0],
             [100, 0, 100], [0, 0, 100]],
            [("slab", "a", 0, [0, 1, 2, 3]),
             ("slab", "b", 0, [1, 0, 5, 4]),
             ("slab", "c", 0, [0, 1, 6, 7])])
        result = derive_compiled_document_smoothing(doc)
        self.assertEqual(result.non_manifold_edge_count, 1)
        self.assertEqual(result.smooth_edge_count, 0)
        self.assertEqual(result.group_count, 3)

    def test_gable_ridge_hard_at_default_smooths_when_raised(self):
        program = house()
        doc = compile_geometry(
            program, solve(program),
            massing_params=MassingParams(roof="gable")).to_dict()
        default = derive_compiled_document_smoothing(doc)
        self.assertAlmostEqual(
            default.min_manifold_angle_deg, 60.0, places=4)
        self.assertEqual(default.smooth_edge_count, 0)
        raised = derive_compiled_document_smoothing(
            doc, threshold_deg=65.0)
        self.assertEqual(raised.smooth_edge_count, 1)
        self.assertEqual(raised.multi_face_group_count, 1)
        self.assertAlmostEqual(
            raised.max_corner_deviation_deg, 30.0, places=4)

    def test_refused_document_derives_nothing(self):
        doc = _golden("house")
        doc["frame"] = "somewhere_else"
        result = derive_compiled_document_smoothing(doc)
        self.assertTrue(result.refused)
        self.assertEqual(result.faces, [])
        self.assertTrue(result.degradations)


if __name__ == "__main__":
    unittest.main()
