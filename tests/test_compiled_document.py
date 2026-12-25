"""CompiledGeometry consumer validation (increment 21, S0/S1 prep).

The UE PartiCore side receives the compiled document as JSON and
must reject defects by name, never clamp/drop/default silently.
validate_compiled_document is that contract in Python first: the
four worked examples pass clean after a JSON round-trip, and each
mutation below is named at its exact location.
"""
import copy
import json
import unittest

from parti.compiled import compile_geometry, validate_compiled_document
from parti.examples import cafe, house, office, office_two_floor
from parti.solver import solve


def _doc(example):
    program = example()
    compiled = compile_geometry(program, solve(program))
    return json.loads(json.dumps(compiled.to_dict()))


class TestWorkedExamplesPass(unittest.TestCase):
    def test_all_examples_validate_clean_after_json_round_trip(self):
        for example in (house, cafe, office, office_two_floor):
            with self.subTest(example=example.__name__):
                self.assertEqual(
                    validate_compiled_document(_doc(example)), [])

    def test_direct_dict_without_json_also_passes(self):
        program = house()
        doc = compile_geometry(program, solve(program)).to_dict()
        self.assertEqual(validate_compiled_document(doc), [])


class TestDefectsNamed(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = _doc(house)

    def findings(self, mutate):
        doc = copy.deepcopy(self.doc)
        mutate(doc)
        return validate_compiled_document(doc)

    def assertNamed(self, mutate, element_id):
        findings = self.findings(mutate)
        self.assertIn(element_id, [f.element_id for f in findings])
        self.assertTrue(all(f.kind == "invalid_document"
                            for f in findings))

    def test_not_an_object(self):
        findings = validate_compiled_document([1, 2])
        self.assertEqual([f.element_id for f in findings],
                         ["compiled_document"])

    def test_wrong_schema_version(self):
        self.assertNamed(lambda d: d.update(schema_version="99"),
                         "compiled_document:schema_version")

    def test_wrong_frame_would_mirror_silently(self):
        self.assertNamed(lambda d: d.update(frame="m:x_east,y_north"),
                         "compiled_document:frame")

    def test_wrong_units(self):
        self.assertNamed(lambda d: d.update(units="m"),
                         "compiled_document:units")

    def test_duplicate_vertex_named(self):
        def mutate(d):
            d["vertices_cm"].append(list(d["vertices_cm"][0]))
            d["metrics"]["vertex_count"] += 1
            d["metrics"]["bbox_min_cm"] = [
                min(v[k] for v in d["vertices_cm"]) for k in range(3)]
            d["metrics"]["bbox_max_cm"] = [
                max(v[k] for v in d["vertices_cm"]) for k in range(3)]
        findings = self.findings(mutate)
        self.assertEqual(len(findings), 1)
        self.assertIn("duplicates", findings[0].detail)

    def test_non_finite_vertex_named(self):
        self.assertNamed(
            lambda d: d["vertices_cm"].__setitem__(
                0, [float("inf"), 0, 0]),
            "compiled_document:vertex[0]")

    def test_index_out_of_range_named(self):
        self.assertNamed(
            lambda d: d["faces"][0].update(vertices=[0, 1, 99999]),
            "compiled_document:face[0]")

    def test_repeated_index_named(self):
        self.assertNamed(
            lambda d: d["faces"][0].update(vertices=[0, 1, 1]),
            "compiled_document:face[0]")

    def test_unknown_kind_named_not_dropped(self):
        self.assertNamed(
            lambda d: d["faces"][0].update(kind="curtain_wall"),
            "compiled_document:face[0]")

    def test_unknown_material_slot_named(self):
        self.assertNamed(
            lambda d: d["faces"][0].update(material_slot=99),
            "compiled_document:face[0]")

    def test_empty_semantic_id_named(self):
        self.assertNamed(
            lambda d: d["faces"][0].update(semantic_id=""),
            "compiled_document:face[0]")

    def test_degenerate_face_named(self):
        def mutate(d):
            d["vertices_cm"] += [[0, 0, 0], [100, 0, 0], [200, 0, 0]]
            n = len(d["vertices_cm"])
            d["faces"].append({
                "kind": "slab", "semantic_id": "test:degenerate",
                "material_slot": 0, "vertices": [n - 3, n - 2, n - 1]})
            d["metrics"]["vertex_count"] = n
            d["metrics"]["face_count"] += 1
            d["metrics"]["element_counts"]["slab"] += 1
        findings = self.findings(mutate)
        self.assertTrue(any("degenerate" in f.detail
                            for f in findings))

    def test_metrics_lie_named_by_field(self):
        self.assertNamed(
            lambda d: d["metrics"].update(face_count=1),
            "compiled_document:metrics.face_count")
        self.assertNamed(
            lambda d: d["metrics"].update(
                bbox_max_cm=[0, 0, 0]),
            "compiled_document:metrics.bbox_max_cm")

    def test_missing_receipt_and_degradations_named(self):
        self.assertNamed(lambda d: d.update(receipt=None),
                         "compiled_document:receipt")
        self.assertNamed(lambda d: d.pop("degradations"),
                         "compiled_document:degradations")


if __name__ == "__main__":
    unittest.main()
