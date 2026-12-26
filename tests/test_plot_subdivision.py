"""WP-1 plot subdivision: street + plaza + parcels (increment 55).

Acceptance (docs/execution-roadmap.md WP-1): a 120m x 80m irregular
polygon deterministically yields 1 main street + 1 central plaza +
4-8 parcels with setbacks and street frontage, non-overlapping, total
area conserved. Pieces are exact clips of the plot, so conservation is
checked to the square centimetre, and every topology shortfall must be
a named Degradation rather than a silent fix-up.
"""
import math
import unittest

from parti.plot_polygon import (
    PlotPolygon,
    SubdivisionParams,
    solve_plot_subdivision,
)

IRREGULAR_120x80 = PlotPolygon(
    vertices_m=((0, 0), (120, 0), (112, 80), (8, 80)),
    street_edge_indices=(0,))


def _point_in_poly(x, y, poly):
    inside = False
    for i in range(len(poly)):
        x1, y1 = poly[i]
        x2, y2 = poly[(i + 1) % len(poly)]
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            inside = not inside
    return inside


class TestSubdivisionAcceptance(unittest.TestCase):
    def test_wp1_acceptance_shape(self):
        r = solve_plot_subdivision(IRREGULAR_120x80)
        self.assertEqual(r.street.kind, "street")
        self.assertEqual(len(r.street.polygons_m), 2)  # flanks the plaza
        self.assertEqual(r.plaza.kind, "plaza")
        self.assertEqual(len(r.plaza.polygons_m), 1)
        self.assertTrue(4 <= len(r.parcels) <= 8)
        self.assertEqual(r.degradations, [])

    def test_area_conserved_exactly(self):
        r = solve_plot_subdivision(IRREGULAR_120x80)
        total = r.public_area_m2 + r.parcel_area_m2
        self.assertAlmostEqual(total, r.plot_area_m2, places=2)
        self.assertAlmostEqual(r.residual_area_m2, 0.0, places=2)
        parcel_sum = sum(p.area_m2 for p in r.parcels)
        self.assertAlmostEqual(parcel_sum, r.parcel_area_m2, places=2)

    def test_pieces_do_not_overlap(self):
        # Sampled double-coverage check: no sample point may lie inside
        # two different pieces (boundaries excluded by offset sampling).
        r = solve_plot_subdivision(IRREGULAR_120x80)
        pieces = [p.polygon_m for p in r.parcels] \
            + r.street.polygons_m + r.plaza.polygons_m
        for ix in range(60):
            for iy in range(40):
                x, y = 1.37 + ix * 1.97, 1.13 + iy * 1.93
                hits = sum(1 for poly in pieces
                           if _point_in_poly(x, y, poly))
                self.assertLessEqual(hits, 1, f"overlap at {(x, y)}")

    def test_parcels_carry_frontage_facing_and_setback(self):
        r = solve_plot_subdivision(IRREGULAR_120x80)
        for p in r.parcels:
            self.assertIn(p.frontage_kind, ("street", "plaza"))
            self.assertGreaterEqual(p.frontage_length_m, 8.0)
            self.assertEqual(p.setback_m, 3.0)
            self.assertGreater(p.buildable_area_m2, 0.0)
            self.assertLess(p.buildable_area_m2, p.area_m2)
            self.assertTrue(p.buildable_polygon_m)
        centre = [p for p in r.parcels if p.position == "centre"]
        self.assertTrue(all(p.frontage_kind == "plaza" for p in centre))
        left = [p for p in r.parcels if p.side == "left"]
        right = [p for p in r.parcels if p.side == "right"]
        # Street runs east; left parcels face south, right face north.
        self.assertTrue(all(p.facing_deg == -90.0 for p in left))
        self.assertTrue(all(p.facing_deg == 90.0 for p in right))

    def test_deterministic(self):
        a = solve_plot_subdivision(IRREGULAR_120x80).to_dict()
        b = solve_plot_subdivision(IRREGULAR_120x80).to_dict()
        self.assertEqual(a, b)

    def test_rotated_lot_keeps_frame(self):
        c, s = math.cos(math.radians(30)), math.sin(math.radians(30))
        rot = tuple((x * c - y * s, x * s + y * c)
                    for x, y in ((0, 0), (120, 0), (120, 80), (0, 80)))
        r = solve_plot_subdivision(
            PlotPolygon(vertices_m=rot, street_edge_indices=(0,)))
        self.assertAlmostEqual(r.dominant_angle_deg, 30.0, places=2)
        self.assertAlmostEqual(r.plot_area_m2, 9600.0, places=1)
        self.assertAlmostEqual(r.residual_area_m2, 0.0, places=2)
        self.assertEqual(len(r.parcels), 6)
        self.assertTrue(all(p.facing_deg == -60.0
                            for p in r.parcels if p.side == "left"))

    def test_clockwise_input_same_result(self):
        cw = PlotPolygon(
            vertices_m=tuple(reversed(IRREGULAR_120x80.vertices_m)),
            street_edge_indices=(3,))  # same physical south edge, reversed
        r = solve_plot_subdivision(cw)
        self.assertAlmostEqual(r.plot_area_m2, 8960.0, places=1)
        self.assertAlmostEqual(r.residual_area_m2, 0.0, places=2)
        self.assertEqual(len(r.parcels), 6)


class TestSubdivisionHonesty(unittest.TestCase):
    def test_concave_lot_names_empty_cell(self):
        ell = PlotPolygon(
            vertices_m=((0, 0), (120, 0), (120, 40), (60, 40),
                        (60, 80), (0, 80)),
            street_edge_indices=(0,))
        r = solve_plot_subdivision(ell)
        self.assertAlmostEqual(r.residual_area_m2, 0.0, places=2)
        ids = [d.element_id for d in r.degradations]
        self.assertIn("parcel_left_end", ids)  # cell outside the L
        self.assertEqual(len(r.parcels), 5)

    def test_plot_level_setbacks_named_not_applied(self):
        plot = PlotPolygon(vertices_m=IRREGULAR_120x80.vertices_m,
                           street_edge_indices=(0,),
                           setbacks_m=(5.0, 5.0, 5.0, 5.0))
        r = solve_plot_subdivision(plot)
        ids = [d.element_id for d in r.degradations]
        self.assertIn("subdivision:plot_setbacks", ids)

    def test_setback_collapse_named(self):
        r = solve_plot_subdivision(
            IRREGULAR_120x80,
            SubdivisionParams(parcel_setback_m=20.0))
        kinds = {(d.kind, d.element_id) for d in r.degradations}
        self.assertTrue(any(k == "site_overflow" for k, _ in kinds))
        collapsed = [p for p in r.parcels if p.buildable_area_m2 == 0.0]
        self.assertTrue(collapsed)
        self.assertTrue(all(p.buildable_polygon_m == [] for p in collapsed))

    def test_small_parcel_named_not_merged(self):
        r = solve_plot_subdivision(
            IRREGULAR_120x80,
            SubdivisionParams(min_parcel_area_m2=2000.0))
        self.assertEqual(len(r.parcels), 6)  # kept, not merged away
        self.assertTrue(any(d.kind == "area_shortfall"
                            for d in r.degradations))

    def test_impossible_params_raise_with_numbers(self):
        with self.assertRaises(ValueError):
            solve_plot_subdivision(
                IRREGULAR_120x80,
                SubdivisionParams(plaza_depth_m=12.0))  # == street width
        with self.assertRaises(ValueError):
            solve_plot_subdivision(
                IRREGULAR_120x80,
                SubdivisionParams(street_width_m=-1.0))
        small = PlotPolygon(vertices_m=((0, 0), (40, 0), (40, 30), (0, 30)),
                            street_edge_indices=(0,))
        with self.assertRaises(ValueError) as ctx:
            solve_plot_subdivision(small)
        self.assertIn("30.0m", str(ctx.exception))

    def test_invalid_plot_raises(self):
        bowtie = PlotPolygon(
            vertices_m=((0, 0), (120, 80), (120, 0), (0, 80)),
            street_edge_indices=(0,))
        with self.assertRaises(ValueError):
            solve_plot_subdivision(bowtie)
        with self.assertRaises(ValueError):
            solve_plot_subdivision(PlotPolygon(
                vertices_m=IRREGULAR_120x80.vertices_m,
                street_edge_indices=(9,)))


if __name__ == "__main__":
    unittest.main()
