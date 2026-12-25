"""Reference lightmap-UV (UV1) derivation v0 (increment 30).

Pins the packed non-overlapping UV1 S1 implements: one chart per
face, first-fit shelf packing at a stated target density, uniform
density shrink named when the atlas cannot hold the target, door
leaves/glazing excluded by policy with uv1=None, and refusal of an
invalid document. The overlap/bounds assertions are the ones a
per-face normalisation shortcut would fail.
"""
import json
import unittest
from pathlib import Path

from parti.compiled import compile_geometry
from parti.examples import house
from parti.golden import GOLDEN_EXAMPLES
from parti.lightmap import derive_compiled_document_lightmap
from parti.massing import MassingParams
from parti.solver import solve

ROOT = Path(__file__).resolve().parent.parent
CORPUS = ROOT / "examples" / "compiled"

# Measured on the golden corpus at increment 30 (1024 atlas,
# target 32 texels/metre, 2-texel padding). No example reaches
# the target density in one atlas — that shortfall is the
# finding. A change here means compiler output moved; update
# deliberately, with the manifest, never by reflex.
EXPECTED = {
    # name: (charts, achieved t/m, utilization, excluded tris,
    #        uv01 split vertices)
    "house": (318, 27.9016, 0.7754, 192, 1656),
    "cafe": (282, 25.45, 0.6491, 168, 1464),
    "office": (276, 28.1127, 0.8368, 168, 1440),
    "office2": (936, 21.6161, 0.8456, 324, 4392),  # inc.33 guard
}


def _golden(name):
    return json.loads((CORPUS / f"{name}.json").read_text())


class LightmapCorpusTest(unittest.TestCase):
    def test_golden_corpus_measurements(self):
        for name in GOLDEN_EXAMPLES:
            with self.subTest(name=name):
                result = derive_compiled_document_lightmap(
                    _golden(name))
                charts, density, util, excluded, split = \
                    EXPECTED[name]
                self.assertFalse(result.refused)
                self.assertEqual(len(result.charts), charts)
                self.assertAlmostEqual(
                    result.achieved_texels_per_metre, density,
                    places=3)
                self.assertAlmostEqual(
                    result.utilization, util, places=3)
                self.assertEqual(
                    result.excluded_triangle_count, excluded)
                self.assertEqual(
                    result.uv01_split_vertex_count, split)
                # Increment 33: office2's 32 balusters (0.04 m
                # square) put all 192 post faces under one texel
                # in one dimension at the achieved density — a
                # measured cost of the guard, named below, not
                # tuned away. Other examples stay at zero.
                self.assertEqual(
                    result.subtexel_chart_count,
                    192 if name == "office2" else 0)
                kinds = [d.kind for d in result.degradations]
                if name == "office2":
                    self.assertIn(
                        "lightmap_subtexel_charts", kinds)
                self.assertIn(
                    "lightmap_density_below_target", kinds)
                self.assertIn("lightmap_excluded_kinds", kinds)

    def test_charts_never_overlap_and_stay_in_atlas(self):
        for name in GOLDEN_EXAMPLES:
            with self.subTest(name=name):
                result = derive_compiled_document_lightmap(
                    _golden(name))
                rects = [c.rect_texels for c in result.charts]
                for x, y, w, h in rects:
                    self.assertGreaterEqual(x, 0.0)
                    self.assertGreaterEqual(y, 0.0)
                    self.assertLessEqual(x + w, 1024.0 + 1e-6)
                    self.assertLessEqual(y + h, 1024.0 + 1e-6)
                for i, (x1, y1, w1, h1) in enumerate(rects):
                    for x2, y2, w2, h2 in rects[i + 1:]:
                        overlap = (
                            x1 < x2 + w2 and x2 < x1 + w1
                            and y1 < y2 + h2 and y2 < y1 + h1)
                        self.assertFalse(overlap)

    def test_uv1_inside_unit_square_or_none_by_policy(self):
        result = derive_compiled_document_lightmap(
            _golden("house"))
        for tri in result.triangles:
            if tri.kind in ("door_leaf", "interior_door_leaf",
                            "glazing"):
                self.assertIsNone(tri.uv1)
            else:
                for u, v in tri.uv1:
                    self.assertGreaterEqual(u, 0.0)
                    self.assertLessEqual(u, 1.0)
                    self.assertGreaterEqual(v, 0.0)
                    self.assertLessEqual(v, 1.0)

    def test_density_is_uniform_across_charts(self):
        result = derive_compiled_document_lightmap(
            _golden("office"))
        for chart in result.charts:
            self.assertAlmostEqual(
                chart.rect_texels[2] / chart.width_m,
                result.achieved_texels_per_metre, places=6)
            self.assertAlmostEqual(
                chart.rect_texels[3] / chart.height_m,
                result.achieved_texels_per_metre, places=6)


class LightmapPolicyTest(unittest.TestCase):
    def _house_doc(self, roof="flat"):
        program = house()
        return compile_geometry(
            program, solve(program),
            massing_params=MassingParams(roof=roof)).to_dict()

    def test_reachable_target_is_met_without_shrink(self):
        result = derive_compiled_document_lightmap(
            self._house_doc(), target_texels_per_metre=8.0)
        self.assertEqual(result.achieved_texels_per_metre, 8.0)
        kinds = [d.kind for d in result.degradations]
        self.assertNotIn("lightmap_density_below_target", kinds)
        # At 8 t/m the thin wall-decomposition charts fall below
        # one texel and must be named, not inflated.
        self.assertGreater(result.subtexel_chart_count, 0)
        self.assertIn("lightmap_subtexel_charts", kinds)

    def test_larger_atlas_reaches_target(self):
        result = derive_compiled_document_lightmap(
            self._house_doc(), atlas_resolution=2048)
        self.assertEqual(result.achieved_texels_per_metre, 32.0)

    def test_gable_roof_carries_uv0_distortion(self):
        result = derive_compiled_document_lightmap(
            self._house_doc(roof="gable"))
        kinds = [d.kind for d in result.degradations]
        self.assertIn("uv_projection_distortion", kinds)

    def test_refused_document_derives_nothing(self):
        doc = self._house_doc()
        doc["vertices_cm"] = doc["vertices_cm"][:3]
        result = derive_compiled_document_lightmap(doc)
        self.assertTrue(result.refused)
        self.assertEqual(result.charts, [])
        self.assertEqual(result.triangles, [])


if __name__ == "__main__":
    unittest.main()
