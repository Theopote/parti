"""Reference consumer mesh assembly (increment 23, S0/S1 prep).

The UE PartiCore side must build the same mesh from a compiled
document that this Python reference builds: same fan triangulation,
same slot/kind groups, same areas. These tests pin that expected
output on the golden corpus and pin the named refusals/degradations
for documents that break the compiler's promises.
"""
import copy
import json
import math
import unittest
from pathlib import Path

from parti.consumer import assemble_compiled_document
from parti.golden import GOLDEN_EXAMPLES
from parti.ir import DOCUMENT_SCHEMA_VERSION

ROOT = Path(__file__).resolve().parent.parent
CORPUS = ROOT / "examples" / "compiled"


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


def _face(vertices, kind="slab", slot=0, semantic_id="slab:f0"):
    return {"kind": kind, "semantic_id": semantic_id,
            "material_slot": slot, "vertices": vertices}


def _polygon_area_m2(points):
    nx = ny = nz = 0.0
    for a, b in zip(points, points[1:] + points[:1]):
        nx += (a[1] - b[1]) * (a[2] + b[2])
        ny += (a[2] - b[2]) * (a[0] + b[0])
        nz += (a[0] - b[0]) * (a[1] + b[1])
    return math.sqrt(nx * nx + ny * ny + nz * nz) / 2.0 / 10000.0


class TestGoldenCorpusAssembly(unittest.TestCase):
    def test_every_golden_document_assembles_clean(self):
        for name in GOLDEN_EXAMPLES:
            with self.subTest(example=name):
                doc = _golden(name)
                mesh = assemble_compiled_document(doc)
                self.assertFalse(mesh.refused)
                self.assertEqual(mesh.degradations, [])
                self.assertEqual(
                    len(mesh.triangles),
                    sum(len(f["vertices"]) - 2
                        for f in doc["faces"]))

    def test_triangle_area_conserves_polygon_area(self):
        # Independent Newell area over the source polygons; fan
        # triangulation of planar faces must neither gain nor
        # lose surface.
        for name in GOLDEN_EXAMPLES:
            with self.subTest(example=name):
                doc = _golden(name)
                expected = sum(
                    _polygon_area_m2(
                        [doc["vertices_cm"][j]
                         for j in f["vertices"]])
                    for f in doc["faces"])
                mesh = assemble_compiled_document(doc)
                self.assertAlmostEqual(
                    mesh.total_area_m2, expected, places=6)

    def test_groups_partition_the_mesh(self):
        for name in GOLDEN_EXAMPLES:
            with self.subTest(example=name):
                mesh = assemble_compiled_document(_golden(name))
                for groups in (mesh.by_material_slot, mesh.by_kind):
                    self.assertEqual(
                        sum(g.triangle_count for g in groups),
                        len(mesh.triangles))
                    self.assertAlmostEqual(
                        sum(g.area_m2 for g in groups),
                        mesh.total_area_m2, places=9)
                    for group in groups:
                        self.assertEqual(
                            group.semantic_ids,
                            sorted(set(group.semantic_ids)))

    def test_provenance_and_unit_normals_survive_triangulation(self):
        doc = _golden("house")
        mesh = assemble_compiled_document(doc)
        for tri in mesh.triangles:
            face = doc["faces"][tri.face_index]
            self.assertEqual(tri.kind, face["kind"])
            self.assertEqual(tri.semantic_id, face["semantic_id"])
            self.assertEqual(
                tri.material_slot, face["material_slot"])
            self.assertEqual(tri.vertices[0], face["vertices"][0])
            self.assertAlmostEqual(
                math.sqrt(sum(c * c for c in tri.normal)), 1.0,
                places=9)

    def test_bbox_recounts_and_summary_is_json(self):
        doc = _golden("office2")
        mesh = assemble_compiled_document(doc)
        self.assertEqual(
            mesh.bbox_min_cm, doc["metrics"]["bbox_min_cm"])
        self.assertEqual(
            mesh.bbox_max_cm, doc["metrics"]["bbox_max_cm"])
        summary = json.loads(json.dumps(mesh.summary()))
        self.assertEqual(summary["triangle_count"],
                         len(mesh.triangles))
        self.assertEqual(summary["assembly_degradation_count"], 0)

    def test_manifest_records_the_assembly_summary(self):
        # The golden manifest is the S1 expected-output record:
        # the UE consumer must reproduce these numbers from the
        # same document bytes.
        manifest = json.loads((CORPUS / "manifest.json").read_text())
        for name, entry in manifest["documents"].items():
            with self.subTest(example=name):
                mesh = assemble_compiled_document(_golden(name))
                self.assertEqual(entry["consumer"], mesh.summary())

    def test_assembly_is_deterministic(self):
        doc = _golden("cafe")
        first = assemble_compiled_document(copy.deepcopy(doc))
        second = assemble_compiled_document(copy.deepcopy(doc))
        self.assertEqual(first.summary(), second.summary())
        self.assertEqual(
            [t.vertices for t in first.triangles],
            [t.vertices for t in second.triangles])


class TestNamedDefects(unittest.TestCase):
    def test_invalid_document_refused_whole_no_partial_mesh(self):
        doc = _golden("house")
        doc["frame"] = "ue_cm:x_east,y_north,z_up"
        mesh = assemble_compiled_document(doc)
        self.assertTrue(mesh.refused)
        self.assertEqual(mesh.triangles, [])
        self.assertEqual(mesh.by_material_slot, [])
        self.assertIn("compiled_document:frame",
                      [d.element_id for d in mesh.degradations])

    def test_non_planar_face_named_and_still_triangulated(self):
        doc = _synthetic(
            [[0, 0, 0], [100, 0, 0], [100, 100, 50], [0, 100, 0]],
            [_face([0, 1, 2, 3])])
        mesh = assemble_compiled_document(doc)
        self.assertFalse(mesh.refused)
        self.assertEqual(len(mesh.triangles), 2)
        self.assertEqual([d.kind for d in mesh.degradations],
                         ["consumer_non_planar_face"])
        self.assertIn("deviate", mesh.degradations[0].detail)

    def test_degenerate_fan_triangle_named_and_skipped(self):
        doc = _synthetic(
            [[0, 0, 0], [50, 0, 0], [100, 0, 0],
             [100, 100, 0], [0, 100, 0]],
            [_face([0, 1, 2, 3, 4])])
        mesh = assemble_compiled_document(doc)
        self.assertEqual([d.kind for d in mesh.degradations],
                         ["consumer_degenerate_triangle"])
        # Remaining fan triangles still cover the 1 m x 1 m quad.
        self.assertEqual(len(mesh.triangles), 2)
        self.assertAlmostEqual(mesh.total_area_m2, 1.0, places=9)

    def test_winding_disagreement_named(self):
        # Concave ring whose fan from vertex 0 produces a triangle
        # facing against the face normal.
        doc = _synthetic(
            [[0, 0, 0], [100, 100, 0], [0, 100, 0], [30, 50, 0]],
            [_face([0, 1, 2, 3])])
        mesh = assemble_compiled_document(doc)
        self.assertIn("consumer_winding_disagreement",
                      [d.kind for d in mesh.degradations])

    def test_slot_groups_carry_names_and_semantic_ids(self):
        doc = _synthetic(
            [[0, 0, 0], [100, 0, 0], [100, 100, 0], [0, 100, 0],
             [0, 0, 100], [100, 0, 100], [100, 100, 100],
             [0, 100, 100]],
            [_face([0, 1, 2, 3], kind="slab", slot=0,
                   semantic_id="slab:f0"),
             _face([4, 5, 6, 7], kind="glazing", slot=2,
                   semantic_id="win:south:0")])
        mesh = assemble_compiled_document(doc)
        self.assertEqual(mesh.degradations, [])
        self.assertEqual(
            [(g.key, g.triangle_count, g.semantic_ids)
             for g in mesh.by_material_slot],
            [("slab", 2, ["slab:f0"]),
             ("glass", 2, ["win:south:0"])])
        self.assertEqual(
            [g.key for g in mesh.by_kind], ["glazing", "slab"])


if __name__ == "__main__":
    unittest.main()
