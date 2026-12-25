"""Reference tangent derivation v0 (increment 28, S0/S1 prep).

Pins the tangent frame S1 stores per render vertex: unit tangent
along +u, handedness w measured per triangle (uniformly -1 on the
golden corpus — the left-handed-frame fact a hard-coded w=+1
would mirror), exact raw scale and zero shear on axis-aligned
faces, named anisotropy on a real sloped roof, the full
render-vertex split cost beside the UV-only split, and refusal
of an invalid document.
"""
import copy
import json
import math
import unittest
from pathlib import Path

from parti.compiled import compile_geometry
from parti.consumer import assemble_compiled_document
from parti.examples import house
from parti.golden import GOLDEN_EXAMPLES
from parti.ir import DOCUMENT_SCHEMA_VERSION
from parti.massing import MassingParams
from parti.solver import solve
from parti.tangents import derive_compiled_document_tangents

ROOT = Path(__file__).resolve().parent.parent
CORPUS = ROOT / "examples" / "compiled"

# Measured on the golden corpus at increment 28. A change here
# means compiler output moved; update deliberately, with the
# manifest, never to make a red test green by reflex.
EXPECTED = {
    # name: (triangles, uv_split, full_split)
    "house": (828, 1466, 1472),
    "cafe": (732, 1282, 1288),
    "office": (720, 1274, 1280),
    "office2": (2196, 3994, 4008),  # inc.33 guard
}


def _golden(name):
    return json.loads((CORPUS / f"{name}.json").read_text())


def _triangle(vertices, kind="exterior_wall", slot=1,
              semantic_id="wall:test:f0"):
    """Smallest document that passes consumer validation."""
    faces = [{"kind": kind, "semantic_id": semantic_id,
              "material_slot": slot, "vertices": [0, 1, 2]}]
    return {
        "schema_version": DOCUMENT_SCHEMA_VERSION,
        "frame": "ue_cm:x_east,y_south,z_up",
        "units": "cm",
        "vertices_cm": vertices,
        "faces": faces,
        "metrics": {
            "vertex_count": len(vertices),
            "face_count": len(faces),
            "element_counts": {kind: 1},
            "material_slots_used": [slot],
            "bbox_min_cm": [min(v[k] for v in vertices)
                            for k in range(3)],
            "bbox_max_cm": [max(v[k] for v in vertices)
                            for k in range(3)],
        },
        "degradations": [],
        "receipt": {},
    }


def _cross(a, b):
    return [a[1] * b[2] - a[2] * b[1],
            a[2] * b[0] - a[0] * b[2],
            a[0] * b[1] - a[1] * b[0]]


class TestGoldenCorpusTangents(unittest.TestCase):
    def test_measured_tangents_per_example(self):
        for name in GOLDEN_EXAMPLES:
            with self.subTest(example=name):
                result = derive_compiled_document_tangents(
                    _golden(name))
                triangles, uv_split, full_split = EXPECTED[name]
                self.assertFalse(result.refused)
                self.assertEqual(len(result.triangles), triangles)
                self.assertEqual(result.derived_count, triangles)
                self.assertEqual(result.degenerate_count, 0)
                # The corpus fact S1 must not assume away: w is
                # -1 everywhere in this left-handed frame. A
                # consumer hard-coding +1 mirrors normal maps.
                self.assertEqual(
                    result.positive_handedness_count, 0)
                self.assertEqual(
                    result.negative_handedness_count, triangles)
                # World-metre UVs on axis-aligned faces: raw
                # scale exactly 1, no shear, nothing named — the
                # stored unit frame loses nothing here.
                self.assertEqual(result.anisotropic_count, 0)
                self.assertEqual(result.sheared_count, 0)
                self.assertEqual(result.min_tangent_scale, 1.0)
                self.assertEqual(result.max_tangent_scale, 1.0)
                self.assertEqual(result.min_bitangent_scale, 1.0)
                self.assertEqual(result.max_bitangent_scale, 1.0)
                self.assertEqual(result.max_shear_deg, 0.0)
                self.assertEqual(result.max_normal_dot, 0.0)
                self.assertEqual(result.degradations, [])
                # Tangents arrive nearly free: the UV plane
                # already separates almost every orientation.
                self.assertEqual(result.uv_split_vertex_count,
                                 uv_split)
                self.assertEqual(result.full_split_vertex_count,
                                 full_split)
                self.assertLessEqual(
                    full_split - uv_split, 14)

    def test_reconstructed_frame_identity(self):
        # B = cross(N, T) * w is unit, and cross(T, B) = w * N:
        # with w=-1 the reconstructed frame is left-handed
        # against the normal, exactly as measured.
        doc = _golden("house")
        mesh = assemble_compiled_document(doc)
        result = derive_compiled_document_tangents(doc)
        for tri, tan in zip(mesh.triangles, result.triangles):
            t = tan.tangent
            self.assertAlmostEqual(
                math.sqrt(sum(c * c for c in t)), 1.0, places=9)
            b = [c * tan.handedness
                 for c in _cross(tri.normal, t)]
            self.assertAlmostEqual(
                math.sqrt(sum(c * c for c in b)), 1.0, places=9)
            for got, want in zip(_cross(t, b), tri.normal):
                self.assertAlmostEqual(
                    got, tan.handedness * want, places=9)

    def test_deterministic(self):
        doc = _golden("house")
        self.assertEqual(
            derive_compiled_document_tangents(doc).summary(),
            derive_compiled_document_tangents(
                copy.deepcopy(doc)).summary())


class TestTangentConvention(unittest.TestCase):
    # Same six planes as tests/test_uv.py: the tangent is the
    # screen-right (+u) direction of that table, w=-1 throughout.
    CASES = {
        "+x": ([[0, 0, 0], [0, 100, 0], [0, 0, 100]],
               [0.0, -1.0, 0.0]),
        "-x": ([[0, 0, 0], [0, 0, 100], [0, 100, 0]],
               [0.0, 1.0, 0.0]),
        "+y": ([[0, 0, 0], [0, 0, 100], [100, 0, 0]],
               [1.0, 0.0, 0.0]),
        "-y": ([[0, 0, 0], [100, 0, 0], [0, 0, 100]],
               [-1.0, 0.0, 0.0]),
        "+z": ([[0, 0, 0], [100, 0, 0], [0, 100, 0]],
               [1.0, 0.0, 0.0]),
        "-z": ([[0, 0, 0], [0, 100, 0], [100, 0, 0]],
               [-1.0, 0.0, 0.0]),
    }

    def test_tangent_is_screen_right(self):
        for plane, (vertices, expected) in self.CASES.items():
            with self.subTest(plane=plane):
                result = derive_compiled_document_tangents(
                    _triangle(vertices))
                self.assertFalse(result.refused)
                tri = result.triangles[0]
                self.assertEqual(tri.tangent, expected)
                self.assertEqual(tri.handedness, -1)
                self.assertEqual(tri.tangent_scale, 1.0)
                self.assertEqual(tri.bitangent_scale, 1.0)
                self.assertEqual(tri.shear_deg, 0.0)


class TestAnisotropyAndRefusal(unittest.TestCase):
    def test_gable_roof_anisotropy_named(self):
        program = house()
        doc = compile_geometry(
            program, solve(program),
            massing_params=MassingParams(roof="gable")).to_dict()
        result = derive_compiled_document_tangents(doc)
        self.assertFalse(result.refused)
        # Two sloped facets, two fan triangles each: |dP/du|
        # stays 1 along the eaves, |dP/dv| stretches to
        # 1/cos(30) up the slope, still no shear.
        self.assertEqual(result.anisotropic_count, 4)
        self.assertEqual(result.sheared_count, 0)
        self.assertAlmostEqual(result.max_tangent_scale, 1.0,
                               places=9)
        self.assertAlmostEqual(result.max_bitangent_scale,
                               1.154701, places=6)
        self.assertEqual(result.positive_handedness_count, 0)
        kinds = [d.kind for d in result.degradations]
        self.assertEqual(
            kinds, ["uv_projection_distortion",
                    "tangent_scale_anisotropy"])
        self.assertIn("roof:south",
                      result.degradations[-1].detail)

    def test_invalid_document_refused_whole(self):
        doc = _golden("house")
        doc["frame"] = "ue_cm:x_east,y_north,z_up"
        result = derive_compiled_document_tangents(doc)
        self.assertTrue(result.refused)
        self.assertEqual(result.triangles, [])
        self.assertTrue(result.degradations)


if __name__ == "__main__":
    unittest.main()
