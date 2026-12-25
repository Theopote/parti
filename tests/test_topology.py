"""Consumer topology audit v0 (increment 25, S0/S1 prep).

The compiled building is a collection of closed box components,
not one manifold solid. These tests pin the measured topology of
the golden corpus (no open edges, orientation-consistent manifold
edges, named non-manifold interface edges, office2's coincident
interface caps) and pin each finding class on synthetic documents,
so S1 implements against counted facts instead of assuming a
manifold.
"""
import copy
import json
import unittest
from pathlib import Path

from parti.golden import GOLDEN_EXAMPLES
from parti.ir import DOCUMENT_SCHEMA_VERSION
from parti.topology import audit_compiled_document

ROOT = Path(__file__).resolve().parent.parent
CORPUS = ROOT / "examples" / "compiled"

# Measured on the golden corpus at increment 25. A change here
# means compiler output moved; update deliberately, with the
# manifest, never to make a red test green by reflex.
EXPECTED = {
    # name: (triangles, edges, non_manifold, max_incidence,
    #        coincident_pairs, components, largest, euler)
    "house": (828, 1196, 46, 4, 0, 30, 120, 92),
    "cafe": (732, 1054, 44, 4, 0, 25, 180, 78),
    "office": (720, 1040, 40, 4, 0, 26, 120, 80),
    "office2": (2196, 3189, 103, 6, 6, 108, 228, 279),  # inc.33 guard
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


def _face(vertices, kind="slab", slot=0, semantic_id="slab:f0"):
    return {"kind": kind, "semantic_id": semantic_id,
            "material_slot": slot, "vertices": vertices}


# Outward-wound tetrahedron: closed, manifold, consistent.
_TETRA_VERTICES = [[0, 0, 0], [100, 0, 0], [0, 100, 0], [0, 0, 100]]
_TETRA_FACES = [[0, 2, 1], [0, 1, 3], [0, 3, 2], [1, 2, 3]]


def _tetra(offset_x=0, semantic_id="slab:f0"):
    vertices = [[x + offset_x, y, z] for x, y, z in _TETRA_VERTICES]
    faces = [_face(list(f), semantic_id=semantic_id)
             for f in _TETRA_FACES]
    return vertices, faces


class TestGoldenCorpusTopology(unittest.TestCase):
    def test_measured_topology_per_example(self):
        for name in GOLDEN_EXAMPLES:
            with self.subTest(example=name):
                audit = audit_compiled_document(_golden(name))
                (triangles, edges, non_manifold, max_incidence,
                 coincident, components, largest,
                 euler) = EXPECTED[name]
                self.assertFalse(audit.refused)
                self.assertEqual(audit.triangle_count, triangles)
                self.assertEqual(audit.edge_count, edges)
                self.assertEqual(audit.open_edge_count, 0)
                self.assertEqual(
                    audit.manifold_edge_count
                    + audit.non_manifold_edge_count, edges)
                self.assertEqual(
                    audit.non_manifold_edge_count, non_manifold)
                self.assertEqual(
                    audit.max_edge_incidence, max_incidence)
                self.assertEqual(
                    audit.orientation_inconsistent_edge_count, 0)
                self.assertEqual(
                    audit.coincident_triangle_pair_count, coincident)
                self.assertEqual(audit.component_count, components)
                self.assertEqual(
                    audit.largest_component_triangles, largest)
                self.assertEqual(audit.euler_characteristic, euler)
                self.assertEqual(audit.unreferenced_vertex_count, 0)

    def test_non_manifold_interfaces_are_named_not_hidden(self):
        for name in GOLDEN_EXAMPLES:
            with self.subTest(example=name):
                audit = audit_compiled_document(_golden(name))
                kinds = [d.kind for d in audit.degradations]
                self.assertIn("topology_non_manifold_edges", kinds)
                self.assertNotIn("topology_open_edges", kinds)
                self.assertNotIn(
                    "topology_orientation_inconsistent", kinds)

    def test_office2_coincident_caps_are_opposite_winding(self):
        audit = audit_compiled_document(_golden("office2"))
        self.assertEqual(audit.coincident_same_winding_count, 0)
        self.assertEqual(audit.coincident_opposite_winding_count, 6)
        coincident = [d for d in audit.degradations
                      if d.kind == "topology_coincident_triangles"]
        self.assertEqual(len(coincident), 6)
        details = " ".join(d.detail for d in coincident)
        # The stacked-floor interface caps, named by provenance.
        self.assertIn("wall:east:f0", details)
        self.assertIn("wall:east:f1", details)

    def test_manifest_records_topology_summary(self):
        manifest = json.loads((CORPUS / "manifest.json").read_text())
        for name in GOLDEN_EXAMPLES:
            with self.subTest(example=name):
                self.assertEqual(
                    manifest["documents"][name]["topology"],
                    audit_compiled_document(_golden(name)).summary())

    def test_audit_is_deterministic(self):
        doc = _golden("office2")
        first = audit_compiled_document(doc)
        second = audit_compiled_document(copy.deepcopy(doc))
        self.assertEqual(first.summary(), second.summary())
        self.assertEqual(
            [(d.kind, d.element_id, d.detail)
             for d in first.degradations],
            [(d.kind, d.element_id, d.detail)
             for d in second.degradations])


class TestSyntheticTopology(unittest.TestCase):
    def test_closed_tetrahedron_is_clean(self):
        vertices, faces = _tetra()
        audit = audit_compiled_document(_synthetic(vertices, faces))
        self.assertFalse(audit.refused)
        self.assertEqual(audit.open_edge_count, 0)
        self.assertEqual(audit.manifold_edge_count, 6)
        self.assertEqual(audit.non_manifold_edge_count, 0)
        self.assertEqual(audit.component_count, 1)
        self.assertEqual(audit.euler_characteristic, 2)
        self.assertEqual(audit.degradations, [])

    def test_single_triangle_has_three_open_edges(self):
        doc = _synthetic(_TETRA_VERTICES[:3], [_face([0, 1, 2])])
        audit = audit_compiled_document(doc)
        self.assertEqual(audit.open_edge_count, 3)
        self.assertEqual(audit.component_count, 1)
        kinds = [d.kind for d in audit.degradations]
        self.assertEqual(kinds, ["topology_open_edges"])

    def test_flipped_neighbour_is_orientation_inconsistent(self):
        vertices, faces = _tetra()
        faces[3] = _face([1, 3, 2])  # same ring, reversed winding
        audit = audit_compiled_document(_synthetic(vertices, faces))
        self.assertEqual(audit.open_edge_count, 0)
        self.assertEqual(
            audit.orientation_inconsistent_edge_count, 3)
        kinds = [d.kind for d in audit.degradations]
        self.assertIn("topology_orientation_inconsistent", kinds)

    def test_same_winding_duplicate_is_named(self):
        vertices, faces = _tetra()
        faces.append(_face([0, 2, 1], semantic_id="slab:dup"))
        audit = audit_compiled_document(_synthetic(vertices, faces))
        self.assertEqual(audit.coincident_triangle_pair_count, 1)
        self.assertEqual(audit.coincident_same_winding_count, 1)
        self.assertEqual(audit.coincident_opposite_winding_count, 0)
        # The duplicate makes its three edges non-manifold too.
        self.assertEqual(audit.non_manifold_edge_count, 3)

    def test_opposite_winding_duplicate_is_named(self):
        vertices, faces = _tetra()
        faces.append(_face([0, 1, 2], semantic_id="slab:cap"))
        audit = audit_compiled_document(_synthetic(vertices, faces))
        self.assertEqual(audit.coincident_triangle_pair_count, 1)
        self.assertEqual(audit.coincident_same_winding_count, 0)
        self.assertEqual(audit.coincident_opposite_winding_count, 1)

    def test_disjoint_components_counted_separately(self):
        v1, f1 = _tetra()
        v2, f2 = _tetra(offset_x=500, semantic_id="slab:f1")
        faces = f1 + [
            _face([j + 4 for j in f["vertices"]],
                  semantic_id=f["semantic_id"]) for f in f2]
        audit = audit_compiled_document(
            _synthetic(v1 + v2, faces))
        self.assertEqual(audit.component_count, 2)
        self.assertEqual(audit.largest_component_triangles, 4)
        self.assertEqual(audit.degradations, [])

    def test_unreferenced_vertex_is_counted_and_named(self):
        vertices, faces = _tetra()
        vertices.append([999, 999, 999])
        audit = audit_compiled_document(_synthetic(vertices, faces))
        self.assertEqual(audit.unreferenced_vertex_count, 1)
        self.assertEqual(audit.referenced_vertex_count, 4)
        kinds = [d.kind for d in audit.degradations]
        self.assertEqual(kinds, ["topology_unreferenced_vertices"])

    def test_refused_document_audits_nothing(self):
        vertices, faces = _tetra()
        doc = _synthetic(vertices, faces)
        doc["frame"] = "somewhere:else"
        audit = audit_compiled_document(doc)
        self.assertTrue(audit.refused)
        self.assertEqual(audit.triangle_count, 0)
        self.assertEqual(audit.edge_count, 0)
        self.assertTrue(audit.degradations)
        self.assertTrue(all(
            d.kind == "invalid_document"
            for d in audit.degradations))


if __name__ == "__main__":
    unittest.main()
