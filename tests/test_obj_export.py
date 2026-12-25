"""Reference OBJ export (increments 24+27, S0/S1 preparation).

The OBJ is the inspectable form of increment 23's reference mesh:
these tests parse the exported text back independently and pin
that counts, areas, groups, winding/normals and the stated
coordinate conversion survive the file boundary — and that a
refused document exports nothing instead of a partial building.
"""
import copy
import json
import math
import unittest
from pathlib import Path

from parti.consumer import assemble_compiled_document
from parti.golden import GOLDEN_EXAMPLES
from parti.ir import DOCUMENT_SCHEMA_VERSION
from parti.compiled import compile_geometry
from parti.examples import house
from parti.massing import MassingParams
from parti.obj_export import OBJ_FRAME, export_compiled_document_obj
from parti.solver import solve
from parti.uv import derive_compiled_document_uvs

ROOT = Path(__file__).resolve().parent.parent
CORPUS = ROOT / "examples" / "compiled"


def _golden(name):
    return json.loads((CORPUS / f"{name}.json").read_text())


def _parse_obj(text):
    """Independent minimal OBJ reader: vertices, normals, faces
    with their group and provenance comment."""
    vertices, normals, faces, uvs = [], [], [], []
    group = None
    provenance = None
    for line in text.splitlines():
        if line.startswith("# face["):
            provenance = line
        elif line.startswith("v "):
            vertices.append([float(x) for x in line.split()[1:]])
        elif line.startswith("vn "):
            normals.append([float(x) for x in line.split()[1:]])
        elif line.startswith("vt "):
            uvs.append([float(x) for x in line.split()[1:]])
        elif line.startswith("g "):
            group = line.split()[1]
        elif line.startswith("f "):
            refs = [r.split("/") for r in line.split()[1:]]
            faces.append({
                "group": group,
                "provenance": provenance,
                "vertices": [int(r[0]) - 1 for r in refs],
                "uvs": [int(r[1]) - 1 for r in refs],
                "normals": [int(r[2]) - 1 for r in refs],
            })
            provenance = None
    return vertices, normals, faces, uvs


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1],
            a[2] * b[0] - a[0] * b[2],
            a[0] * b[1] - a[1] * b[0])


def _synthetic(vertices, faces):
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


class GoldenObjTest(unittest.TestCase):
    def test_counts_area_and_groups_match_assembly(self):
        manifest = json.loads((CORPUS / "manifest.json").read_text())
        for name in GOLDEN_EXAMPLES:
            doc = _golden(name)
            result = export_compiled_document_obj(doc)
            mesh = assemble_compiled_document(doc)
            self.assertFalse(result.refused, name)
            self.assertEqual(result.triangle_count,
                             len(mesh.triangles), name)
            self.assertEqual(
                result.triangle_count,
                manifest["documents"][name]["consumer"]
                ["triangle_count"], name)
            vertices, normals, faces, _uvs = _parse_obj(result.text)
            self.assertEqual(len(vertices), len(doc["vertices_cm"]),
                             name)
            self.assertEqual(len(normals), len(faces), name)
            self.assertEqual(len(faces), result.triangle_count, name)
            # Area recomputed from the OBJ text alone (metres).
            area = 0.0
            for face in faces:
                a, b, c = (vertices[j] for j in face["vertices"])
                ab = [b[k] - a[k] for k in range(3)]
                ac = [c[k] - a[k] for k in range(3)]
                cr = _cross(ab, ac)
                area += math.sqrt(sum(x * x for x in cr)) / 2.0
            self.assertAlmostEqual(area, mesh.total_area_m2,
                                   places=4, msg=name)
            # Groups partition the faces, in slot order, matching
            # the assembly's material-slot draw groups.
            self.assertEqual(result.groups,
                             [g.key for g in mesh.by_material_slot],
                             name)
            for group in mesh.by_material_slot:
                self.assertEqual(
                    sum(1 for f in faces if f["group"] == group.key),
                    group.triangle_count, f"{name}:{group.key}")
            # Every face carries provenance back to its source face.
            self.assertTrue(
                all(f["provenance"] for f in faces), name)

    def test_winding_and_normals_survive_conversion(self):
        # The (x, z, -y) rotation has determinant +1, so each OBJ
        # face's geometric normal must agree with its written vn;
        # a reflection would flip every one of these.
        for name in GOLDEN_EXAMPLES:
            result = export_compiled_document_obj(_golden(name))
            vertices, normals, faces, _uvs = _parse_obj(result.text)
            for face in faces:
                a, b, c = (vertices[j] for j in face["vertices"])
                ab = [b[k] - a[k] for k in range(3)]
                ac = [c[k] - a[k] for k in range(3)]
                cr = _cross(ab, ac)
                length = math.sqrt(sum(x * x for x in cr))
                unit = [x / length for x in cr]
                written = normals[face["normals"][0]]
                dot = sum(unit[k] * written[k] for k in range(3))
                self.assertGreater(dot, 0.999, name)
                self.assertEqual(len(set(face["normals"])), 1, name)

    def test_bbox_maps_to_obj_frame(self):
        doc = _golden("house")
        result = export_compiled_document_obj(doc)
        vertices, _, _, _ = _parse_obj(result.text)
        lo = doc["metrics"]["bbox_min_cm"]
        hi = doc["metrics"]["bbox_max_cm"]
        # obj x = doc x, obj y = doc z, obj z = -doc y (metres).
        expected_min = [lo[0] / 100.0, lo[2] / 100.0, -hi[1] / 100.0]
        expected_max = [hi[0] / 100.0, hi[2] / 100.0, -lo[1] / 100.0]
        for k in range(3):
            self.assertAlmostEqual(
                min(v[k] for v in vertices), expected_min[k],
                places=6)
            self.assertAlmostEqual(
                max(v[k] for v in vertices), expected_max[k],
                places=6)

    def test_header_states_frame_units_and_absences(self):
        result = export_compiled_document_obj(_golden("house"))
        header = "\n".join(result.text.splitlines()[:9])
        self.assertIn("ue_cm:x_east,y_south,z_up", header)
        self.assertIn(OBJ_FRAME, header)
        # Increment 27: UVs ride along, convention stated.
        self.assertIn("751 distinct vt", header)
        self.assertIn("split vertices: 1466", header)
        self.assertIn("world metres", header)
        self.assertIn("v-flip is an open S0 check", header)
        self.assertIn("assembly degradations: 0", header)
        self.assertIn("uv degradations: 0", header)
        self.assertIn("\nvt ", result.text)
        self.assertNotIn("mtllib", result.text)

    def test_export_is_byte_deterministic(self):
        doc = _golden("office2")
        first = export_compiled_document_obj(doc).text
        second = export_compiled_document_obj(
            copy.deepcopy(doc)).text
        self.assertEqual(first, second)
        self.assertNotIn("-0.000000", first)


class RefusalAndDegradationTest(unittest.TestCase):
    def test_invalid_document_exports_nothing(self):
        doc = _golden("house")
        doc["frame"] = "somewhere_else"
        result = export_compiled_document_obj(doc)
        self.assertTrue(result.refused)
        self.assertEqual(result.text, "")
        self.assertEqual(result.triangle_count, 0)
        self.assertTrue(result.degradations)

    def test_coordinate_mapping_on_synthetic(self):
        # One triangle: east 100cm, south 200cm, up 300cm corner.
        doc = _synthetic(
            [[0, 0, 0], [100, 0, 0], [0, 200, 300]],
            [_face([0, 1, 2])])
        result = export_compiled_document_obj(doc)
        self.assertFalse(result.refused, result.degradations)
        vertices, _, faces, _uvs = _parse_obj(result.text)
        self.assertEqual(vertices[1], [1.0, 0.0, 0.0])   # east
        self.assertEqual(vertices[2], [0.0, 3.0, -2.0])  # up, north
        self.assertEqual(faces[0]["vertices"], [0, 1, 2])

    def test_non_planar_degradation_carried_and_counted(self):
        # Warped quad: one corner lifted 50 cm off the plane.
        doc = _synthetic(
            [[0, 0, 0], [100, 0, 0], [100, 100, 50], [0, 100, 0]],
            [_face([0, 1, 2, 3])])
        result = export_compiled_document_obj(doc)
        self.assertFalse(result.refused)
        # Increment 27: the lifted corner also slopes both fan
        # triangles below the UV distortion floor — named too,
        # not absorbed at the file boundary.
        self.assertEqual([d.kind for d in result.degradations],
                         ["consumer_non_planar_face",
                          "uv_projection_distortion"])
        self.assertIn("assembly degradations: 1 "
                      "(consumer_non_planar_face)", result.text)
        self.assertIn("uv degradations: 1 "
                      "(uv_projection_distortion)", result.text)
        self.assertEqual(result.triangle_count, 2)

    def test_unreferenced_vertex_counted_not_renumbered(self):
        doc = _synthetic(
            [[0, 0, 0], [100, 0, 0], [0, 100, 0], [999, 999, 999]],
            [_face([0, 1, 2])])
        result = export_compiled_document_obj(doc)
        self.assertFalse(result.refused, result.degradations)
        self.assertEqual(result.vertex_count, 4)
        self.assertEqual(result.unreferenced_vertex_count, 1)
        self.assertIn("unreferenced: 1", result.text)
        vertices, _, faces, _uvs = _parse_obj(result.text)
        self.assertEqual(len(vertices), 4)
        self.assertEqual(faces[0]["vertices"], [0, 1, 2])


class GoldenObjUVTest(unittest.TestCase):
    # Measured distinct-vt counts at increment 27. A change here
    # means compiler/UV output moved; update deliberately.
    EXPECTED_VT = {"house": 751, "cafe": 631,
                   "office": 653, "office2": 2371}  # inc.33 guard

    def test_uvs_survive_file_boundary(self):
        for name in GOLDEN_EXAMPLES:
            with self.subTest(example=name):
                doc = _golden(name)
                result = export_compiled_document_obj(doc)
                derived = derive_compiled_document_uvs(doc)
                _v, _n, faces, uvs = _parse_obj(result.text)
                self.assertEqual(result.uv_count,
                                 self.EXPECTED_VT[name])
                self.assertEqual(len(uvs), result.uv_count)
                self.assertEqual(result.split_vertex_count,
                                 derived.split_vertex_count)
                self.assertAlmostEqual(result.uv_area_m2,
                                       derived.uv_area_m2,
                                       places=9)
                # Every corner references a written vt; the UV
                # triples in the file are exactly the derived
                # ones (multiset: faces are slot-grouped).
                self.assertTrue(all(
                    0 <= j < len(uvs)
                    for f in faces for j in f["uvs"]))
                from collections import Counter
                in_file = Counter(
                    tuple(tuple(uvs[j]) for j in f["uvs"])
                    for f in faces)
                expected = Counter(
                    tuple(tuple(round(c, 6) for c in uv)
                          for uv in t.uvs)
                    for t in derived.triangles)
                self.assertEqual(in_file, expected)
                # UV area recomputed from the OBJ text alone
                # conserves mesh area (axis-aligned corpus), and
                # signed area stays uniformly negative: no silent
                # v-flip at the file boundary.
                area = 0.0
                for f in faces:
                    (u0, v0), (u1, v1), (u2, v2) = (
                        uvs[j] for j in f["uvs"])
                    signed = ((u1 - u0) * (v2 - v0)
                              - (u2 - u0) * (v1 - v0)) / 2.0
                    self.assertLess(signed, 0.0)
                    area += abs(signed)
                self.assertAlmostEqual(area, result.uv_area_m2,
                                       places=4)
                # World metres, not normalised: values outside
                # 0..1 (incl. negative) are present and intended.
                flat = [c for uv in uvs for c in uv]
                self.assertGreater(max(flat), 1.0)
                self.assertLess(min(flat), 0.0)

    def test_gable_distortion_carried_into_obj(self):
        program = house()
        doc = compile_geometry(
            program, solve(program),
            massing_params=MassingParams(roof="gable")).to_dict()
        result = export_compiled_document_obj(doc)
        self.assertFalse(result.refused)
        self.assertEqual([d.kind for d in result.degradations],
                         ["uv_projection_distortion"])
        self.assertIn("distorted: 4", result.text)
        self.assertIn("uv degradations: 1 "
                      "(uv_projection_distortion)", result.text)
        self.assertLess(result.uv_area_m2,
                        derive_compiled_document_uvs(doc)
                        .mesh_area_m2)


if __name__ == "__main__":
    unittest.main()
