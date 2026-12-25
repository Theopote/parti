"""Reference UV derivation v0 (increment 26, S0/S1 prep).

Pins the world-scale box-projection convention S1 implements:
exact scale and uniformly negative signed UV area on the golden
corpus (all axis-aligned), the screen-right/screen-up table per
projection plane on synthetic triangles, named distortion on a
real sloped roof, and refusal of an invalid document.
"""
import copy
import json
import unittest
from pathlib import Path

from parti.compiled import compile_geometry
from parti.examples import house
from parti.golden import GOLDEN_EXAMPLES
from parti.ir import DOCUMENT_SCHEMA_VERSION
from parti.massing import MassingParams
from parti.solver import solve
from parti.uv import derive_compiled_document_uvs

ROOT = Path(__file__).resolve().parent.parent
CORPUS = ROOT / "examples" / "compiled"

# Measured on the golden corpus at increment 26. A change here
# means compiler output moved; update deliberately, with the
# manifest, never to make a red test green by reflex.
EXPECTED = {
    # name: (triangles, referenced, split, uv_area_m2)
    "house": (828, 460, 1466, 1116.592562),
    "cafe": (732, 400, 1282, 1115.354),
    "office": (720, 400, 1274, 1172.810434),
    "office2": (2196, 1272, 3994, 2010.712405),  # inc.33 guard
}


def _golden(name):
    return json.loads((CORPUS / f"{name}.json").read_text())


def _synthetic(vertices, faces):
    """Smallest document that passes consumer validation."""
    return {
        "schema_version": DOCUMENT_SCHEMA_VERSION,
        "frame": "ue_cm:x_east,y_south,z_up",
        "units": "cm",
        "vertices_cm": vertices,
        "faces": faces,
        "metrics": {
            "vertex_count": len(vertices),
            "face_count": len(faces),
            "element_counts": {
                f["kind"]: sum(1 for x in faces
                               if x["kind"] == f["kind"])
                for f in faces},
            "material_slots_used": sorted(
                {f["material_slot"] for f in faces}),
            "bbox_min_cm": [min(v[k] for v in vertices)
                            for k in range(3)],
            "bbox_max_cm": [max(v[k] for v in vertices)
                            for k in range(3)],
        },
        "degradations": [],
        "receipt": {},
    }


def _triangle(vertices, kind="exterior_wall", slot=1,
              semantic_id="wall:test:f0"):
    return _synthetic(vertices, [{
        "kind": kind, "semantic_id": semantic_id,
        "material_slot": slot, "vertices": [0, 1, 2]}])


class TestGoldenCorpusUVs(unittest.TestCase):
    def test_measured_uvs_per_example(self):
        for name in GOLDEN_EXAMPLES:
            with self.subTest(example=name):
                result = derive_compiled_document_uvs(_golden(name))
                triangles, referenced, split, uv_area = \
                    EXPECTED[name]
                self.assertFalse(result.refused)
                self.assertEqual(len(result.triangles), triangles)
                self.assertEqual(result.referenced_vertex_count,
                                 referenced)
                self.assertEqual(result.split_vertex_count, split)
                self.assertAlmostEqual(result.uv_area_m2, uv_area,
                                       places=6)
                # Corpus is all axis-aligned boxes: exact scale,
                # UV area conserves mesh area, nothing named.
                self.assertEqual(result.exact_scale_triangle_count,
                                 triangles)
                self.assertEqual(result.distorted_triangle_count, 0)
                self.assertEqual(result.degenerate_uv_count, 0)
                self.assertAlmostEqual(result.uv_area_m2,
                                       result.mesh_area_m2,
                                       places=9)
                self.assertEqual(result.degradations, [])
                # Geometric convention in the left-handed frame:
                # authored winding is uniformly clockwise in UV
                # space. Mixed signs would mean mirroring.
                self.assertEqual(result.positive_signed_count, 0)
                self.assertEqual(result.negative_signed_count,
                                 triangles)
                # Closed boxes project evenly over the six planes.
                self.assertEqual(
                    set(result.by_plane.values()),
                    {triangles // 6})
                # Per-corner UVs force vertex splits; slot areas
                # partition the total.
                self.assertGreater(result.split_vertex_count,
                                   result.referenced_vertex_count)
                self.assertAlmostEqual(
                    sum(area for _, area
                        in result.by_material_slot),
                    result.uv_area_m2, places=9)

    def test_deterministic(self):
        doc = _golden("house")
        self.assertEqual(
            derive_compiled_document_uvs(doc).summary(),
            derive_compiled_document_uvs(
                copy.deepcopy(doc)).summary())


class TestProjectionConvention(unittest.TestCase):
    # One 1 m right triangle per plane, wound so the algebraic
    # normal points along the plane; expected UVs are the
    # screen-right/screen-up table in parti/uv.py.
    CASES = {
        "+x": ([[0, 0, 0], [0, 100, 0], [0, 0, 100]],
               [[0.0, 0.0], [-1.0, 0.0], [0.0, 1.0]]),
        "-x": ([[0, 0, 0], [0, 0, 100], [0, 100, 0]],
               [[0.0, 0.0], [0.0, 1.0], [1.0, 0.0]]),
        "+y": ([[0, 0, 0], [0, 0, 100], [100, 0, 0]],
               [[0.0, 0.0], [0.0, 1.0], [1.0, 0.0]]),
        "-y": ([[0, 0, 0], [100, 0, 0], [0, 0, 100]],
               [[0.0, 0.0], [-1.0, 0.0], [0.0, 1.0]]),
        "+z": ([[0, 0, 0], [100, 0, 0], [0, 100, 0]],
               [[0.0, 0.0], [1.0, 0.0], [0.0, -1.0]]),
        "-z": ([[0, 0, 0], [0, 100, 0], [100, 0, 0]],
               [[0.0, 0.0], [0.0, -1.0], [-1.0, 0.0]]),
    }

    def test_screen_right_up_table(self):
        for plane, (vertices, expected) in self.CASES.items():
            with self.subTest(plane=plane):
                result = derive_compiled_document_uvs(
                    _triangle(vertices))
                self.assertFalse(result.refused)
                tri = result.triangles[0]
                self.assertEqual(tri.plane, plane)
                self.assertEqual(tri.uvs, expected)
                self.assertEqual(tri.factor, 1.0)

    def test_world_scale_metres(self):
        # 2 m x 3 m south wall triangle: UV area is half of 6 m2,
        # in metres, not normalised to the face.
        result = derive_compiled_document_uvs(_triangle(
            [[0, 0, 0], [0, 0, 300], [200, 0, 0]]))
        self.assertAlmostEqual(result.uv_area_m2, 3.0, places=9)
        self.assertEqual(result.uv_max, [2.0, 3.0])


class TestDistortionAndRefusal(unittest.TestCase):
    def test_gable_roof_distortion_named(self):
        program = house()
        doc = compile_geometry(
            program, solve(program),
            massing_params=MassingParams(roof="gable")).to_dict()
        result = derive_compiled_document_uvs(doc)
        self.assertFalse(result.refused)
        # Two sloped facets, two fan triangles each, at cos(30).
        self.assertEqual(result.distorted_triangle_count, 4)
        self.assertAlmostEqual(result.worst_factor, 0.866025,
                               places=6)
        self.assertLess(result.uv_area_m2, result.mesh_area_m2)
        kinds = [d.kind for d in result.degradations]
        self.assertEqual(kinds, ["uv_projection_distortion"])
        self.assertIn("roof:south",
                      result.degradations[0].detail)

    def test_invalid_document_refused_whole(self):
        doc = _golden("house")
        doc["frame"] = "ue_cm:x_east,y_north,z_up"
        result = derive_compiled_document_uvs(doc)
        self.assertTrue(result.refused)
        self.assertEqual(result.triangles, [])
        self.assertTrue(result.degradations)


if __name__ == "__main__":
    unittest.main()
