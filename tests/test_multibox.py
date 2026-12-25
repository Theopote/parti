"""Multi-box massing v0: podium/tower, cantilever, atrium, receipts."""
import unittest

from parti.multibox import (BoxSpec, MultiBoxParams, VoidSpec,
                            centered_atrium_void, evaluate_multibox,
                            podium_tower_boxes)


def kinds(result):
    return [d.kind for d in result.degradations]


class SingleBoxEquivalence(unittest.TestCase):
    def test_one_box_matches_massing_v0_numbers(self):
        # 12 x 10, one 3 m floor: massing v0 envelope 252, volume 360.
        result = evaluate_multibox([BoxSpec("main", 0, 0, 12, 10)])
        m = result.metrics
        self.assertEqual(result.degradations, [])
        self.assertEqual(m.volume_m3, 360.0)
        self.assertEqual(m.envelope_area_m2, 252.0)
        self.assertEqual(m.wall_area_m2, 132.0)
        self.assertEqual(m.roof_area_m2, 120.0)
        self.assertEqual(m.terrace_area_m2, 0.0)
        self.assertEqual(m.soffit_area_m2, 0.0)
        self.assertEqual(m.gross_floor_area_m2, 120.0)
        self.assertEqual(m.volume_vs_bbox, 1.0)
        self.assertEqual(m.envelope_vs_bbox, 1.0)
        self.assertEqual(m.boxes[0].support_ratio, 1.0)


class PodiumTower(unittest.TestCase):
    def test_setback_terrace_measured(self):
        boxes = podium_tower_boxes(20, 16, podium_floors=1,
                                   total_floors=3, inset_m=2.0)
        result = evaluate_multibox(boxes)
        m = result.metrics
        self.assertEqual(result.degradations, [])
        # Podium 320 + tower 16x12=192 twice.
        self.assertEqual(m.floor_plate_area_m2,
                         {0: 320.0, 1: 192.0, 2: 192.0})
        self.assertEqual(m.gross_floor_area_m2, 704.0)
        self.assertEqual(m.volume_m3, 704.0 * 3.0)
        self.assertEqual(m.terrace_area_m2, 320.0 - 192.0)
        self.assertEqual(m.roof_area_m2, 192.0)
        self.assertEqual(m.ground_footprint_area_m2, 320.0)
        self.assertEqual(m.projection_area_m2, 320.0)
        self.assertEqual(m.height_m, 9.0)
        tower = m.boxes[1]
        self.assertEqual(tower.support_ratio, 1.0)
        self.assertEqual(tower.unsupported_area_m2, 0.0)
        # Setback sheds volume faster than envelope.
        self.assertLess(m.volume_vs_bbox, 1.0)
        self.assertGreater(m.envelope_vs_bbox, m.volume_vs_bbox)

    def test_one_sided_setback(self):
        boxes = podium_tower_boxes(
            20, 16, podium_floors=2, total_floors=4,
            insets_m={"south": 3.0})
        m = evaluate_multibox(boxes).metrics
        self.assertEqual(m.terrace_area_m2, 20.0 * 3.0)
        self.assertEqual(boxes[1].y_m, 3.0)
        self.assertEqual(boxes[1].d_m, 13.0)

    def test_helper_refuses_fake_moves(self):
        with self.assertRaises(ValueError):
            podium_tower_boxes(20, 16, 2, 2)          # no tower tier
        with self.assertRaises(ValueError):
            podium_tower_boxes(20, 16, 1, 3, inset_m=-1.0)  # cantilever
        with self.assertRaises(ValueError):
            podium_tower_boxes(20, 16, 1, 3, inset_m=9.0)   # consumed
        with self.assertRaises(ValueError):
            podium_tower_boxes(20, 16, 1, 3, insets_m={"up": 1.0})


class Cantilever(unittest.TestCase):
    def _stack(self):
        return [BoxSpec("base", 0, 0, 12, 10, floors=2),
                # Shifted 3 m south past the base edge on floor 2.
                BoxSpec("upper", 0, -3, 12, 10, base_floor=2)]

    def test_unsupported_area_and_soffit(self):
        result = evaluate_multibox(self._stack())
        m = result.metrics
        upper = m.boxes[1]
        self.assertAlmostEqual(upper.support_ratio, 84.0 / 120.0)
        self.assertEqual(upper.unsupported_area_m2, 36.0)
        self.assertEqual(m.soffit_area_m2, 36.0)
        # Terrace where the base top is left exposed to the north.
        self.assertEqual(m.terrace_area_m2, 36.0)
        self.assertEqual(m.projection_area_m2, 12.0 * 13.0)
        # A stated cantilever within no set limit is not a defect.
        self.assertEqual(result.degradations, [])

    def test_limits_speak_when_set(self):
        params = MultiBoxParams(footprint_limit_m=(12.0, 10.0),
                                min_support_ratio=0.8)
        result = evaluate_multibox(self._stack(), params=params)
        self.assertIn("footprint_overflow", kinds(result))
        self.assertIn("support_below_minimum", kinds(result))

    def test_floating_box_named_not_sold_as_cantilever(self):
        result = evaluate_multibox(
            [BoxSpec("base", 0, 0, 10, 10),
             BoxSpec("sky", 20, 0, 6, 6, base_floor=2)])
        self.assertIn("floating_box", kinds(result))
        self.assertIn("disconnected_mass", kinds(result))
        self.assertEqual(result.metrics.boxes[1].support_ratio, 0.0)


class Atrium(unittest.TestCase):
    def test_open_atrium_carves_and_counts_walls(self):
        boxes = [BoxSpec("main", 0, 0, 20, 16, floors=3)]
        void = centered_atrium_void("atrium", 20, 16, 8, 6,
                                    base_floor=1, floors=2)
        result = evaluate_multibox(boxes, voids=[void])
        m = result.metrics
        self.assertEqual(result.degradations, [])
        self.assertEqual(m.voids[0].removed_volume_m3, 48.0 * 2 * 3.0)
        self.assertTrue(m.voids[0].open_to_sky)
        self.assertEqual(m.floor_plate_area_m2,
                         {0: 320.0, 1: 272.0, 2: 272.0})
        self.assertEqual(m.atrium_floor_area_m2, 48.0)
        # Atrium walls: perimeter 28 m x 6 m of void height.
        self.assertEqual(m.wall_area_m2,
                         2 * (20 + 16) * 9.0 + 28.0 * 6.0)
        self.assertEqual(m.roof_area_m2, 272.0)

    def test_enclosed_void_and_useless_void_named(self):
        boxes = [BoxSpec("main", 0, 0, 20, 16, floors=3)]
        roofed = centered_atrium_void("well", 20, 16, 8, 6,
                                      base_floor=1, floors=1)
        result = evaluate_multibox(boxes, voids=[roofed])
        self.assertIn("enclosed_void", kinds(result))
        self.assertFalse(result.metrics.voids[0].open_to_sky)

        outside = VoidSpec("nowhere", 40, 40, 4, 4)
        result = evaluate_multibox(boxes, voids=[outside])
        self.assertIn("void_no_effect", kinds(result))

    def test_void_carving_everything_is_empty_not_a_building(self):
        result = evaluate_multibox(
            [BoxSpec("main", 0, 0, 10, 10)],
            voids=[VoidSpec("all", 0, 0, 10, 10)])
        self.assertIn("empty_massing", kinds(result))
        self.assertEqual(result.metrics.volume_m3, 0.0)
        self.assertEqual(result.metrics.form_factor, 0.0)


class OverlapAndValidation(unittest.TestCase):
    def test_overlap_named_but_union_not_double_counted(self):
        result = evaluate_multibox(
            [BoxSpec("a", 0, 0, 10, 10), BoxSpec("b", 5, 0, 10, 10)])
        self.assertIn("box_overlap", kinds(result))
        self.assertEqual(result.metrics.volume_m3, 15.0 * 10 * 3.0)
        self.assertEqual(result.metrics.ground_footprint_area_m2, 150.0)

    def test_l_shaped_union(self):
        result = evaluate_multibox(
            [BoxSpec("a", 0, 0, 10, 6), BoxSpec("b", 0, 6, 6, 6)])
        self.assertEqual(result.degradations, [])
        self.assertEqual(result.metrics.ground_footprint_area_m2, 96.0)

    def test_bad_specs_refused(self):
        with self.assertRaises(ValueError):
            evaluate_multibox([])
        with self.assertRaises(ValueError):
            BoxSpec("x", 0, 0, 0, 5)
        with self.assertRaises(ValueError):
            BoxSpec("x", 0, 0, 5, 5, floors=0)
        with self.assertRaises(ValueError):
            evaluate_multibox([BoxSpec("x", 0, 0, 5, 5),
                               BoxSpec("x", 6, 0, 5, 5)])
        with self.assertRaises(ValueError):
            MultiBoxParams(min_support_ratio=1.5)
        with self.assertRaises(ValueError):
            centered_atrium_void("a", 10, 10, 12, 4)


if __name__ == "__main__":
    unittest.main()
