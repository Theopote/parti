"""Arbitrary plot polygon: orientation remap, concave setbacks, loud input.

Regression context (2026-12-25): clockwise input pinned each setback to
the wrong physical edge, and half-plane clipping silently amputated
concave wings (L-lot setback area 64 m2 instead of 224 m2, zero
degradations). M2 exit criterion 1 requires arbitrary convex/concave
parcels, so both are pinned here.
"""
import math
import unittest

from parti.plot_polygon import (PlotPolygon, solve_plot_polygon,
                               solve_plot_subdivision)

CCW_RECT = ((0, 0), (20, 0), (20, 10), (0, 10))   # edges: S, E, N, W
CW_RECT = ((0, 0), (0, 10), (20, 10), (20, 0))    # edges: W, N, E, S
L_LOT = ((0, 0), (20, 0), (20, 10), (10, 10), (10, 20), (0, 20))


def kinds(result):
    return [d.kind for d in result.degradations]


def point_set(result):
    return sorted(tuple(p) for p in result.setback_polygon_m)


class OrientationRemapTests(unittest.TestCase):
    def test_ccw_south_setback(self):
        r = solve_plot_polygon(PlotPolygon(CCW_RECT, (0,), (5, 0, 0, 0)))
        self.assertEqual(r.setback_area_m2, 100.0)
        self.assertEqual(point_set(r),
                         [(0.0, 5.0), (0.0, 10.0), (20.0, 5.0), (20.0, 10.0)])
        self.assertEqual(r.dominant_angle_deg, 0.0)

    def test_cw_west_setback_stays_on_west(self):
        # CW edge 0 is the west edge; before the fix the 5 m setback was
        # applied to the east edge (polygon clipped to x <= 15).
        r = solve_plot_polygon(PlotPolygon(CW_RECT, (3,), (5, 0, 0, 0)))
        self.assertEqual(r.setback_area_m2, 150.0)
        self.assertEqual(point_set(r),
                         [(5.0, 0.0), (5.0, 10.0), (20.0, 0.0), (20.0, 10.0)])

    def test_cw_and_ccw_same_physical_lot_agree(self):
        # Physical setbacks S=3, E=1, N=2, W=4 in each traversal order.
        ccw = solve_plot_polygon(PlotPolygon(CCW_RECT, (0,), (3, 1, 2, 4)))
        cw = solve_plot_polygon(PlotPolygon(CW_RECT, (3,), (4, 2, 1, 3)))
        self.assertEqual(point_set(ccw), point_set(cw))
        self.assertEqual(ccw.setback_area_m2, cw.setback_area_m2)
        self.assertEqual(ccw.dominant_angle_deg, cw.dominant_angle_deg)
        self.assertEqual(ccw.buildable_width_m, cw.buildable_width_m)
        self.assertEqual(ccw.buildable_depth_m, cw.buildable_depth_m)


class ConcaveSetbackTests(unittest.TestCase):
    def test_l_lot_uniform_setback_keeps_both_wings(self):
        r = solve_plot_polygon(
            PlotPolygon(L_LOT, (0,), (1, 1, 1, 1, 1, 1)))
        self.assertEqual(r.plot_area_m2, 300.0)
        # Miter offset: (1,1)(19,1)(19,9)(9,9)(9,19)(1,19) = 224 m2.
        self.assertEqual(r.setback_area_m2, 224.0)
        self.assertIn((19.0, 9.0), point_set(r))
        self.assertIn((9.0, 19.0), point_set(r))
        self.assertNotIn("plot:concave_setback",
                         [d.element_id for d in r.degradations])
        # Inscribed rectangle covers one wing; the rest is named.
        self.assertGreater(r.buildable_width_m * r.buildable_depth_m, 100.0)
        self.assertLessEqual(r.utilization_ratio, 1.0)
        self.assertIn("capability_gap", kinds(r))

    def test_l_lot_zero_setback_is_identity(self):
        r = solve_plot_polygon(PlotPolygon(L_LOT, (0,), ()))
        self.assertEqual(r.setback_area_m2, 300.0)

    def test_l_lot_deep_setback_falls_back_loudly(self):
        r = solve_plot_polygon(
            PlotPolygon(L_LOT, (0,), (6, 6, 6, 6, 6, 6)))
        element_ids = [d.element_id for d in r.degradations]
        self.assertIn("plot:concave_setback", element_ids)
        self.assertIn("site_overflow", kinds(r))
        self.assertEqual(r.setback_area_m2, 0.0)

    def test_cw_l_lot_matches_ccw(self):
        cw_l = tuple(reversed(L_LOT))
        # Reversed traversal: edge j of cw_l is physical edge (5 - j) of
        # L_LOT reversed; uniform setbacks make the mapping trivial, the
        # street edge (south, L_LOT edge 0) is cw_l edge 5.
        r_ccw = solve_plot_polygon(
            PlotPolygon(L_LOT, (0,), (1, 1, 1, 1, 1, 1)))
        r_cw = solve_plot_polygon(
            PlotPolygon(cw_l, (5,), (1, 1, 1, 1, 1, 1)))
        self.assertEqual(point_set(r_ccw), point_set(r_cw))
        self.assertEqual(r_ccw.setback_area_m2, r_cw.setback_area_m2)


class InscribedRectangleTests(unittest.TestCase):
    def test_trapezoid_rectangle_does_not_overhang(self):
        r = solve_plot_polygon(PlotPolygon(
            ((0, 0), (26, 0), (22, 20), (2, 20)), (0,), (3, 2, 2, 2)))
        self.assertGreater(r.setback_area_m2, 200.0)
        self.assertGreater(r.buildable_width_m, 10.0)
        self.assertGreater(r.buildable_depth_m, 10.0)
        self.assertLessEqual(r.utilization_ratio, 1.0)
        # Street edge is +X, so the rectangle is axis-aligned here: all
        # four corners must lie inside the setback polygon.
        ox, oy = r.buildable_origin_m
        w, d = r.buildable_width_m, r.buildable_depth_m
        poly = [tuple(p) for p in r.setback_polygon_m]

        def inside(x, y):
            c = False
            for i in range(len(poly)):
                x1, y1 = poly[i]
                x2, y2 = poly[(i + 1) % len(poly)]
                if ((y1 > y) != (y2 > y)) and \
                        x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
                    c = not c
            return c

        for cx, cy in ((ox, oy), (ox + w, oy), (ox + w, oy + d), (ox, oy + d)):
            # Corners may sit exactly on the boundary; nudge inward.
            nx = cx + (0.01 if cx == ox else -0.01)
            ny = cy + (0.01 if cy == oy else -0.01)
            self.assertTrue(inside(nx, ny), f"corner {(cx, cy)} overhangs")


class LoudInputTests(unittest.TestCase):
    def test_self_intersecting_boundary_rejected(self):
        with self.assertRaises(ValueError):
            solve_plot_polygon(PlotPolygon(((0, 0), (20, 10), (20, 0), (0, 8))))

    def test_non_finite_vertex_rejected(self):
        with self.assertRaises(ValueError):
            solve_plot_polygon(
                PlotPolygon(((0, 0), (math.nan, 0), (20, 10), (0, 10))))

    def test_duplicate_consecutive_vertex_rejected(self):
        with self.assertRaises(ValueError):
            solve_plot_polygon(
                PlotPolygon(((0, 0), (20, 0), (20, 0), (20, 10), (0, 10))))

    def test_surplus_setbacks_rejected(self):
        with self.assertRaises(ValueError):
            solve_plot_polygon(PlotPolygon(CCW_RECT, (0,), (1, 1, 1, 1, 99)))

    def test_street_index_out_of_range_rejected(self):
        with self.assertRaises(ValueError):
            solve_plot_polygon(PlotPolygon(CCW_RECT, (99,), ()))

    def test_negative_setback_rejected(self):
        with self.assertRaises(ValueError):
            solve_plot_polygon(PlotPolygon(CCW_RECT, (0,), (-1, 0, 0, 0)))

    def test_empty_or_duplicate_street_edges_rejected(self):
        # Increment 246: [] used to read as default edge 0 in
        # both solvers (``or [0]``), so a stated "no street
        # edge" silently oriented on edge 0; duplicates named
        # one physical edge twice with no meaning.
        for street in ((), (1, 1)):
            with self.assertRaisesRegex(
                    ValueError, "street_edge_indices"):
                solve_plot_polygon(
                    PlotPolygon(CCW_RECT, street, ()))
            with self.assertRaisesRegex(
                    ValueError, "street_edge_indices"):
                solve_plot_subdivision(PlotPolygon(
                    ((0, 0), (140, 0), (140, 100), (0, 100)),
                    street, ()))

    def test_additional_street_edges_named_not_ignored(self):
        # Only the primary edge orients the frame; a corner
        # lot's second frontage must be named, not dropped.
        r = solve_plot_polygon(PlotPolygon(CCW_RECT, (1, 2), ()))
        self.assertEqual(r.dominant_angle_deg, 90.0)
        gaps = [d for d in r.degradations
                if d.element_id
                == "plot:additional_street_edges"]
        self.assertEqual(len(gaps), 1)
        self.assertIn("[2]", gaps[0].detail)
        single = solve_plot_polygon(
            PlotPolygon(CCW_RECT, (1,), ()))
        self.assertNotIn(
            "plot:additional_street_edges",
            [d.element_id for d in single.degradations])

    def test_north_offset_named_not_ignored(self):
        r = solve_plot_polygon(
            PlotPolygon(CCW_RECT, (0,), (), north_offset_deg=15.0))
        self.assertIn("plot:north_offset",
                      [d.element_id for d in r.degradations])
        r0 = solve_plot_polygon(PlotPolygon(CCW_RECT, (0,), ()))
        self.assertEqual(r0.degradations, [])


if __name__ == "__main__":
    unittest.main()
