"""WP-12 v0: GeoJSON/OBJ external import contract (increment 81).

Pins the honesty rules: degrees are not metres (origin required),
OBJ units/axes are declared never guessed, neighbour heights are
never invented, and everything dropped is named.
"""
import unittest

from parti.external_import import import_external, import_geojson, \
    import_obj
from parti.server import handle_external_import_request

ORIGIN = [103.8500, 1.2900]  # Singapore-ish; 0.001 deg ~ 111 m


def _rect(lon, lat, w, h):
    return [[lon, lat], [lon + w, lat], [lon + w, lat + h],
            [lon, lat + h], [lon, lat]]


def _feature(role, name, ring, **props):
    return {"type": "Feature",
            "properties": {"role": role, "name": name, **props},
            "geometry": {"type": "Polygon", "coordinates": [ring]}}


def _doc(*features):
    return {"type": "FeatureCollection", "features": list(features)}


class TestGeoJsonImport(unittest.TestCase):
    def test_plot_and_neighbor_translated_to_plot_frame(self):
        doc = _doc(
            _feature("plot", "site",
                     _rect(103.8500, 1.2900, 0.0009, 0.0006)),
            _feature("neighbor", "south_block",
                     _rect(103.8501, 1.2895, 0.0004, 0.0003),
                     height_m=18.0))
        receipt = import_geojson(doc, origin_lon_lat=ORIGIN)
        self.assertAlmostEqual(receipt.plot_polygon_m[0][0], 0.0,
                               places=2)
        self.assertAlmostEqual(receipt.plot_polygon_m[0][1], 0.0,
                               places=2)
        # ~100 m x ~67 m plot.
        self.assertAlmostEqual(receipt.plot_area_m2, 100 * 67,
                               delta=200)
        self.assertEqual(len(receipt.neighbors), 1)
        n = receipt.neighbors[0]
        self.assertEqual(n.name, "south_block")
        self.assertEqual(n.height_m, 18.0)
        self.assertLess(n.max_y_m, 0)  # south, relative position kept
        self.assertIn("south_block", receipt.neighbor_footprints_m)
        self.assertIn("equirectangular",
                      receipt.coordinate_statement)
        self.assertIn("translated", receipt.coordinate_statement)

    def test_requires_origin_and_rejects_metres_as_degrees(self):
        doc = _doc(_feature("plot", "site",
                            _rect(103.85, 1.29, 0.001, 0.001)))
        with self.assertRaisesRegex(ValueError,
                                    "origin_lon_lat is required"):
            import_geojson(doc)
        metres = _doc(_feature("plot", "site",
                               [[0, 0], [120, 0], [120, 80],
                                [0, 80], [0, 0]]))
        with self.assertRaisesRegex(ValueError, "already metres"):
            import_geojson(metres, origin_lon_lat=ORIGIN)

    def test_height_never_invented_levels_need_floor_height(self):
        doc = _doc(
            _feature("plot", "site",
                     _rect(103.85, 1.29, 0.001, 0.001)),
            _feature("neighbor", "no_height",
                     _rect(103.852, 1.29, 0.0004, 0.0004)),
            _feature("neighbor", "levels_only",
                     _rect(103.85, 1.292, 0.0004, 0.0004),
                     **{"building:levels": 6}))
        receipt = import_geojson(doc, origin_lon_lat=ORIGIN)
        self.assertEqual(receipt.neighbors, [])
        self.assertEqual(len(receipt.skipped), 2)
        self.assertTrue(any("not invented" in s
                            for s in receipt.skipped))
        derived = import_geojson(doc, origin_lon_lat=ORIGIN,
                                 floor_height_m=3.2)
        self.assertEqual([n.name for n in derived.neighbors],
                         ["levels_only"])
        self.assertAlmostEqual(derived.neighbors[0].height_m, 19.2)
        self.assertTrue(any("derived height" in d.detail
                            for d in derived.degradations))

    def test_rotated_footprint_hole_and_unknown_role_named(self):
        diamond = [[103.8520, 1.2905], [103.8525, 1.2910],
                   [103.8520, 1.2915], [103.8515, 1.2910],
                   [103.8520, 1.2905]]
        holed = {"type": "Feature",
                 "properties": {"role": "neighbor",
                                "name": "courtyard",
                                "height_m": 12.0},
                 "geometry": {"type": "Polygon", "coordinates": [
                     _rect(103.85, 1.292, 0.0008, 0.0008),
                     _rect(103.8502, 1.2922, 0.0004, 0.0004)]}}
        doc = _doc(
            _feature("plot", "site",
                     _rect(103.85, 1.29, 0.001, 0.001)),
            _feature("neighbor", "diamond", diamond, height_m=30.0),
            holed,
            _feature("road", "main_street",
                     _rect(103.85, 1.289, 0.002, 0.0002)))
        receipt = import_geojson(doc, origin_lon_lat=ORIGIN)
        details = " | ".join(d.detail for d in receipt.degradations)
        self.assertIn("bounding box", details)
        self.assertIn("inner ring", details)
        self.assertIn("not 'plot' or 'neighbor'", details)
        self.assertEqual({n.name for n in receipt.neighbors},
                         {"diamond", "courtyard"})

    def test_multiple_plots_refused_bare_geometry_named(self):
        doc = _doc(
            _feature("plot", "a", _rect(103.85, 1.29, 0.001, 0.001)),
            _feature("plot", "b",
                     _rect(103.852, 1.29, 0.001, 0.001)))
        with self.assertRaisesRegex(ValueError, "multiple plot"):
            import_geojson(doc, origin_lon_lat=ORIGIN)
        bare = {"type": "Polygon",
                "coordinates": [_rect(103.85, 1.29, 0.001, 0.001)]}
        receipt = import_geojson(bare, origin_lon_lat=ORIGIN)
        self.assertGreater(receipt.plot_area_m2, 0)
        self.assertTrue(any("assumed to be the plot" in d.detail
                            for d in receipt.degradations))


OBJ_BOX = """
# SketchUp-style export, centimetres, z-up
mtllib context.mtl
o tower_a
usemtl brick_red
v 0 0 0
v 2000 0 0
v 2000 1500 0
v 0 1500 0
v 0 0 3000
v 2000 0 3000
v 2000 1500 3000
v 0 1500 3000
vt 0 0
vn 0 0 1
f 1 2 3 4
f 5 8 7 6
f 1/1/1 5/1/1 6/1/1 2/1/1
o flat_sign
v 5000 0 1000
v 6000 0 1000
v 6000 0 2000
f -3 -2 -1
"""


class TestObjImport(unittest.TestCase):
    def test_groups_units_frame_and_named_drops(self):
        receipt = import_obj(OBJ_BOX, unit="cm",
                             source_frame="z_up_y_north")
        self.assertEqual([n.name for n in receipt.neighbors],
                         ["tower_a"])
        n = receipt.neighbors[0]
        self.assertAlmostEqual(n.max_x_m - n.min_x_m, 20.0)
        self.assertAlmostEqual(n.max_y_m - n.min_y_m, 15.0)
        self.assertAlmostEqual(n.height_m, 30.0)
        details = " | ".join(d.detail for d in receipt.degradations)
        self.assertIn("brick_red", details)
        self.assertIn("not mapped", details)
        self.assertIn("vt", details)
        self.assertTrue(any("flat_sign" in s
                            for s in receipt.skipped))

    def test_declarations_required_and_y_up_conversion(self):
        with self.assertRaisesRegex(ValueError,
                                    "unit must be declared"):
            import_obj(OBJ_BOX, source_frame="z_up_y_north")
        with self.assertRaisesRegex(ValueError, "source_frame must"):
            import_obj(OBJ_BOX, unit="m")
        text = ("o block\n"
                "v 0 0 0\nv 10 0 0\nv 10 0 -8\nv 0 0 -8\n"
                "v 0 12 0\nv 10 12 0\nv 10 12 -8\nv 0 12 -8\n"
                "f 1 2 3 4\nf 5 6 7 8\n")
        receipt = import_obj(text, unit="m",
                             source_frame="y_up_z_south")
        n = receipt.neighbors[0]
        self.assertAlmostEqual(n.height_m, 12.0)
        self.assertAlmostEqual(n.min_y_m, 0.0)
        self.assertAlmostEqual(n.max_y_m, 8.0)
        with self.assertRaisesRegex(ValueError, "no faces"):
            import_obj("v 0 0 0\nv 1 0 0\n", unit="m",
                       source_frame="z_up_y_north")


class TestServerRoute(unittest.TestCase):
    def test_route_and_gltf_named_unsupported(self):
        doc = _doc(_feature("plot", "site",
                            _rect(103.85, 1.29, 0.001, 0.001)))
        out = handle_external_import_request(
            {"format": "geojson", "geojson": doc,
             "origin_lon_lat": ORIGIN})
        self.assertEqual(out["status"], "ok")
        self.assertTrue(out["import"]["stats"]["plot_imported"])
        with self.assertRaisesRegex(ValueError, "unknown field"):
            handle_external_import_request(
                {"format": "geojson", "geojson": doc,
                 "origin_lon_lat": ORIGIN, "bogus": 1})
        with self.assertRaisesRegex(ValueError, "capability gap"):
            handle_external_import_request({"format": "gltf"})
        with self.assertRaisesRegex(ValueError, "capability gap"):
            import_external("ifc", b"")


if __name__ == "__main__":
    unittest.main()
