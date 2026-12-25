"""Reference collision-proxy derivation v0 (increment 29).

Pins the exact solid-volume decomposition S1 implements: boxes
pairwise disjoint with volumes summing to the union static solid,
doorways open (door leaves excluded by named policy), glazing
blocking, sloped-roof/gable faces excluded by name, an open solid
named instead of extended, and refusal of an invalid document.
The component-AABB shortcut this replaces would seal the openings
— the doorway assertions are the ones that shortcut fails.
"""
import copy
import json
import unittest
from pathlib import Path

from parti.collision import derive_compiled_document_collision
from parti.compiled import compile_geometry
from parti.examples import house
from parti.golden import GOLDEN_EXAMPLES
from parti.massing import MassingParams
from parti.solver import solve

ROOT = Path(__file__).resolve().parent.parent
CORPUS = ROOT / "examples" / "compiled"

# Measured on the golden corpus at increment 29. A change here
# means compiler output moved; update deliberately, with the
# manifest, never to make a red test green by reflex.
EXPECTED = {
    # name: (boxes, volume m3, dynamic leaves)
    "house": (71, 81.592419, 9),
    "cafe": (65, 87.389, 6),
    "office": (61, 90.563736, 8),
    "office2": (228, 150.824722, 14),  # inc.33: +48 guard boxes
}


def _golden(name):
    return json.loads((CORPUS / f"{name}.json").read_text())


def _element_centre(doc, kind):
    """Centre of the first element of a kind, from its faces."""
    semantic_id = next(f["semantic_id"] for f in doc["faces"]
                       if f["kind"] == kind)
    vertices = [[c / 100.0 for c in v]
                for v in doc["vertices_cm"]]
    points = [vertices[v] for f in doc["faces"]
              if f["kind"] == kind
              and f["semantic_id"] == semantic_id
              for v in f["vertices"]]
    return [(min(p[k] for p in points)
             + max(p[k] for p in points)) / 2.0
            for k in range(3)]


def _blocked(result, point):
    return any(box.contains(point) for box in result.boxes)


class TestGoldenCorpusCollision(unittest.TestCase):
    def test_measured_collision_per_example(self):
        for name in GOLDEN_EXAMPLES:
            with self.subTest(example=name):
                result = derive_compiled_document_collision(
                    _golden(name))
                boxes, volume, leaves = EXPECTED[name]
                self.assertFalse(result.refused)
                self.assertEqual(len(result.boxes), boxes)
                self.assertAlmostEqual(
                    result.total_volume_m3, volume, places=6)
                self.assertEqual(result.dynamic_leaf_count, leaves)
                self.assertEqual(result.non_axis_face_count, 0)
                self.assertEqual(
                    result.non_rectangular_face_count, 0)
                self.assertEqual(result.open_row_count, 0)
                # The only finding on the corpus is the stated
                # door-leaf policy, named once.
                self.assertEqual(
                    [d.kind for d in result.degradations],
                    ["collision_dynamic_leaves"])

    def test_boxes_disjoint_positive_and_volume_conserved(self):
        for name in GOLDEN_EXAMPLES:
            with self.subTest(example=name):
                result = derive_compiled_document_collision(
                    _golden(name))
                for box in result.boxes:
                    self.assertTrue(all(
                        box.max_m[k] > box.min_m[k]
                        for k in range(3)))
                for i, a in enumerate(result.boxes):
                    for b in result.boxes[i + 1:]:
                        overlap = all(
                            a.min_m[k] < b.max_m[k]
                            and b.min_m[k] < a.max_m[k]
                            for k in range(3))
                        self.assertFalse(overlap)
                self.assertAlmostEqual(
                    sum(b.volume_m3 for b in result.boxes),
                    result.total_volume_m3, places=9)

    def test_doorways_open_glazing_blocks(self):
        # The assertion a component-AABB derivation fails: the
        # entrance and interior doorway centres (offset off any
        # box boundary plane) are inside no collision box, while
        # a glazing pane centre is blocked — glass stops a
        # visitor, a doorway does not.
        doc = _golden("house")
        result = derive_compiled_document_collision(doc)
        for kind in ("door_leaf", "interior_door_leaf"):
            centre = _element_centre(doc, kind)
            centre[1] += 0.005
            self.assertFalse(_blocked(result, centre), kind)
        centre = _element_centre(doc, "glazing")
        centre[1] -= 0.005
        self.assertTrue(_blocked(result, centre))

    def test_derivation_is_deterministic(self):
        doc = _golden("office2")
        first = derive_compiled_document_collision(doc)
        second = derive_compiled_document_collision(
            copy.deepcopy(doc))
        self.assertEqual(
            [(b.min_m, b.max_m) for b in first.boxes],
            [(b.min_m, b.max_m) for b in second.boxes])
        self.assertEqual(first.summary(), second.summary())


class TestCollisionExclusions(unittest.TestCase):
    def test_gable_roof_faces_named_not_proxied(self):
        program = house()
        doc = compile_geometry(
            program, solve(program),
            massing_params=MassingParams(roof="gable")).to_dict()
        result = derive_compiled_document_collision(doc)
        self.assertFalse(result.refused)
        # Two sloped facets (non-axis) and two gable triangles
        # (axis-aligned but non-rectangular): excluded by name,
        # no collision invented above the eaves, and the flat
        # roof slab volume is gone with them.
        self.assertEqual(result.non_axis_face_count, 2)
        self.assertEqual(result.non_rectangular_face_count, 2)
        self.assertEqual(result.open_row_count, 0)
        kinds = [d.kind for d in result.degradations]
        self.assertIn("collision_non_axis_faces", kinds)
        self.assertIn("collision_non_rectangular_faces", kinds)
        self.assertLess(result.total_volume_m3,
                        EXPECTED["house"][1])
        eaves = max(box.max_m[2] for box in result.boxes)
        self.assertAlmostEqual(eaves, 3.0, places=6)

    def test_open_solid_named_not_extended(self):
        doc = _golden("house")
        vertices = doc["vertices_cm"]
        for index, face in enumerate(doc["faces"]):
            points = [vertices[v] for v in face["vertices"]]
            if (face["kind"] == "exterior_wall"
                    and max(p[0] for p in points)
                    - min(p[0] for p in points) < 1e-9):
                del doc["faces"][index]
                break
        doc["metrics"]["face_count"] -= 1
        doc["metrics"]["element_counts"]["exterior_wall"] -= 1
        result = derive_compiled_document_collision(doc)
        self.assertFalse(result.refused)
        self.assertGreater(result.open_row_count, 0)
        self.assertIn("collision_open_solid",
                      [d.kind for d in result.degradations])
        # The unterminated intervals contribute nothing: volume
        # drops instead of a guessed extent filling the gap.
        self.assertLess(result.total_volume_m3,
                        EXPECTED["house"][1])

    def test_refused_document_derives_nothing(self):
        doc = _golden("house")
        doc["frame"] = "somewhere_else"
        result = derive_compiled_document_collision(doc)
        self.assertTrue(result.refused)
        self.assertEqual(result.boxes, [])
        self.assertEqual(result.total_volume_m3, 0.0)
        self.assertTrue(result.degradations)


if __name__ == "__main__":
    unittest.main()
