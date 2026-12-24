"""Roof geometry contract (increment 10, seventeenth concept).

The external RoofBuilder .cpp is not adopted as code; these tests
pin the Python contract it must implement: 举折 slope height and
its monotonicity bound, height-limit ridge planning as a confirmed
proposal (never a silent clamp, no floor/headroom exceptions),
near-rectangle substitution reporting, boundary normalisation and
offset validity. See docs/ue-compiler-evaluation.md.
"""
import math
import unittest
from pathlib import Path

from parti.geometry import (normalize_polygon, offset_polygon,
                            plan_roof_frame, plan_roof_ridge,
                            roof_curve_deflection, roof_slope_z)

ROOT = Path(__file__).resolve().parent.parent
HEADER = (ROOT / "ue-skeleton" / "Source" / "PartiCore" / "Public"
          / "Compiler" / "PartiRoofBuilder.h")


def kinds(degradations):
    return [d.kind for d in degradations]


class TestSlopeCurve(unittest.TestCase):
    def test_endpoints_and_midpoint(self):
        self.assertAlmostEqual(roof_slope_z(0.0, 2.0, 0.18), 2.0)
        self.assertAlmostEqual(roof_slope_z(1.0, 2.0, 0.18), 0.0)
        # Z(0.5) = H/2 - kH = 1.0 - 0.36
        self.assertAlmostEqual(roof_slope_z(0.5, 2.0, 0.18), 0.64)

    def test_matches_deflection_contract(self):
        # t from ridge vs t from eave: same curve, mirrored.
        for t in (0.1, 0.3, 0.5, 0.8):
            straight = 2.0 * (1.0 - t)
            self.assertAlmostEqual(
                roof_slope_z(t, 2.0, 0.18),
                straight + roof_curve_deflection(1.0 - t, 0.18, 2.0))

    def test_monotonic_at_bound(self):
        zs = [roof_slope_z(t / 20, 3.0, 0.24) for t in range(21)]
        self.assertTrue(all(a >= b for a, b in zip(zs, zs[1:])))

    def test_concavity_above_bound_rejected_not_clamped(self):
        # StyleDNA allows k up to 0.5 as a wish; the builder must
        # surface 反宇飞翘 as a gap, not silently use 0.24.
        with self.assertRaises(ValueError):
            roof_slope_z(0.5, 2.0, 0.4)


class TestRidgePlanning(unittest.TestCase):
    def test_no_limit_no_degradation(self):
        plan = plan_roof_ridge(10.0, 30.0)
        self.assertAlmostEqual(plan.desired_rise_m,
                               5.0 * math.tan(math.radians(30)))
        self.assertEqual(plan.applied_rise_m, plan.desired_rise_m)
        self.assertEqual(plan.degradations, [])

    def test_limit_conflict_is_proposal_not_clamp(self):
        plan = plan_roof_ridge(10.0, 30.0, base_elevation_m=9.0,
                               max_total_height_m=11.0)
        self.assertEqual(plan.applied_rise_m, plan.desired_rise_m)
        self.assertEqual(kinds(plan.degradations),
                         ["style_conflict_unresolved"])

    def test_confirmed_clamp_records_amount(self):
        plan = plan_roof_ridge(10.0, 30.0, base_elevation_m=9.0,
                               max_total_height_m=11.0,
                               confirm_clamp=True)
        self.assertAlmostEqual(plan.applied_rise_m, 2.0)
        self.assertLess(plan.effective_pitch_deg, 30.0)
        self.assertEqual(kinds(plan.degradations),
                         ["style_compromise_applied"])

    def test_small_headroom_still_enforced(self):
        # External builder skipped clamping under 30 cm headroom and
        # floored rise at 40 cm — both breach the limit silently.
        plan = plan_roof_ridge(10.0, 30.0, base_elevation_m=10.9,
                               max_total_height_m=11.0,
                               confirm_clamp=True)
        self.assertAlmostEqual(plan.applied_rise_m, 0.1)

    def test_base_already_over_limit_named(self):
        plan = plan_roof_ridge(10.0, 30.0, base_elevation_m=12.0,
                               max_total_height_m=11.0,
                               confirm_clamp=True)
        self.assertEqual(kinds(plan.degradations),
                         ["height_limit_exceeded"])

    def test_pitch_out_of_range_rejected_not_clamped(self):
        with self.assertRaises(ValueError):
            plan_roof_ridge(10.0, 3.0)
        with self.assertRaises(ValueError):
            plan_roof_ridge(10.0, 75.0)


class TestRoofFrame(unittest.TestCase):
    def test_exact_rectangle_quiet(self):
        plan = plan_roof_frame([(0, 0), (10, 0), (10, 8), (0, 8)])
        self.assertTrue(plan.is_near_rectangle)
        self.assertEqual((plan.length_m, plan.width_m), (10.0, 8.0))
        self.assertEqual(plan.degradations, [])

    def test_near_rectangle_substitution_named(self):
        plan = plan_roof_frame([(0, 0), (10, 0), (9.6, 8), (0, 8)])
        self.assertTrue(plan.is_near_rectangle)
        self.assertEqual(kinds(plan.degradations),
                         ["roof_shape_substituted"])

    def test_l_shape_fallback_named(self):
        plan = plan_roof_frame([(0, 0), (10, 0), (10, 4), (4, 4),
                                (4, 8), (0, 8)])
        self.assertFalse(plan.is_near_rectangle)
        self.assertEqual(kinds(plan.degradations),
                         ["roof_form_fallback"])


class TestBoundaryAndOffset(unittest.TestCase):
    def test_normalise_names_every_change(self):
        pts, degs = normalize_polygon(
            [(0, 0), (0, 8), (10, 8), (10, 0), (0, 0)])
        self.assertEqual(len(pts), 4)
        self.assertEqual(kinds(degs), ["roof_boundary_normalised"] * 2)

    def test_invalid_boundary_named_not_silent(self):
        pts, degs = normalize_polygon([(0, 0), (1, 1)])
        self.assertEqual(pts, [])
        self.assertEqual(kinds(degs), ["roof_boundary_invalid"])

    def test_inward_offset_parapet_ring(self):
        pts, degs = offset_polygon(
            [(0, 0), (10, 0), (10, 8), (0, 8)], -0.28)
        self.assertEqual(degs, [])
        self.assertAlmostEqual(pts[0][0], 0.28)
        self.assertAlmostEqual(pts[2][1], 7.72)

    def test_offset_collapse_detected(self):
        _pts, degs = offset_polygon(
            [(0, 0), (1, 0), (1, 8), (0, 8)], -0.6)
        self.assertIn("roof_offset_invalid", kinds(degs))

    def test_outward_offset_eave(self):
        pts, degs = offset_polygon(
            [(0, 0), (10, 0), (10, 8), (0, 8)], 1.8)
        self.assertEqual(degs, [])
        self.assertAlmostEqual(pts[0][0], -1.8)
        self.assertAlmostEqual(pts[2][1], 9.8)


class TestRoofHeaderDraft(unittest.TestCase):
    def test_header_is_unverified_declaration_with_receipt(self):
        text = HEADER.read_text()
        self.assertIn("UNVERIFIED", text)
        self.assertNotIn("Tectonic", text)
        for field in ("FPartiRoofReceipt", "Degradations",
                      "DesiredRiseCm", "AppliedRiseCm",
                      "bConfirmHeightClamp", "FormUsed",
                      "MatID_RoofSurface", "MatID_Trim"):
            self.assertIn(field, text)


if __name__ == "__main__":
    unittest.main()
