"""WP-12 drawing pack v0: SVG site plan + elevations (inc. 83).

Pins orientation (north elevation mirrored, plan north up),
painter order, kit colours, and the named-not-faked rules:
instances are markers, sweeps are paths, no red line is
invented without a masterplan, broken input is refused whole.
"""
import unittest
import xml.etree.ElementTree as ET

from parti.drawing_svg import export_drawing_pack
from parti.server import handle_drawing_pack_request
from parti.tectonic_kit import kit_for_style_id


def _scene(**overrides):
    # 10 m (x east) x 8 m (y: 0 south edge to -8 north) x 3 m box,
    # plus a small marker face on the south-east corner so mirror
    # behaviour is observable.
    scene = {
        "scene_name": "tiny <&> house",
        "frame": "ue_cm:x_east,y_south,z_up",
        "shells": [{
            "id": "b1:shell", "building_id": "b1",
            "style_id": "plain",
            "vertices_cm": [
                [0, 0, 0], [1000, 0, 0], [1000, -800, 0],
                [0, -800, 0], [0, 0, 300], [1000, 0, 300],
                [1000, -800, 300], [0, -800, 300],
                [900, 0, 100], [1000, 0, 100],
                [1000, 0, 200], [900, 0, 200]],
            "faces": [
                {"kind": "exterior_wall", "semantic_id": "w:south",
                 "material_slot": 1, "vertices": [0, 1, 5, 4]},
                {"kind": "exterior_wall", "semantic_id": "w:north",
                 "material_slot": 1, "vertices": [3, 2, 6, 7]},
                {"kind": "exterior_wall", "semantic_id": "w:east",
                 "material_slot": 1, "vertices": [1, 2, 6, 5]},
                {"kind": "roof", "semantic_id": "r:top",
                 "material_slot": 3, "vertices": [4, 5, 6, 7]},
                {"kind": "exterior_wall",
                 "semantic_id": "w:se_marker",
                 "material_slot": 2, "vertices": [8, 9, 10, 11]},
                {"kind": "exterior_wall", "semantic_id": "w:bad",
                 "material_slot": 1, "vertices": [0, 1]},
            ],
        }],
        "sweeps": [{
            "id": "b1:cornice", "building_id": "b1",
            "kind": "cornice", "semantic_id": "w:south",
            "material_slot": 4,
            "path_cm": [[0, 0, 300], [1000, 0, 300]],
            "profile_2d_cm": [[0, 0], [10, 0], [10, -10]],
            "closed_path": False}],
        "instances": [{
            "id": "b1:win", "building_id": "b1",
            "semantic_role": "window_assembly",
            "kit_tag": "window_standard", "style_id": "plain",
            "material_slot": 2, "location_cm": [500, 0, 100],
            "rotation_deg": [0, 0, 0],
            "target_bounds_cm": [120, 20, 150],
            "semantic_id": "w:south:opening_0"}],
        "degradations": [{"kind": "capability_gap",
                          "element_id": "x", "detail": "y"}],
    }
    scene.update(overrides)
    return scene


def _masterplan(**overrides):
    mp = {
        "name": "court", "layout": "courtyard_complex",
        "site_width_m": 48.0, "site_depth_m": 42.0,
        "buildings": [
            {"id": "hall", "name": "Main <Hall>", "x_m": 10.0,
             "y_m": 34.0, "w_m": 28.0, "d_m": 6.0,
             "rotation_deg": 0.0, "style_id": "neo_chinese",
             "max_floors": 2, "eave_height_m": 6.6},
            {"id": "gate", "name": "Gate", "x_m": 14.0,
             "y_m": 2.0, "w_m": 20.0, "d_m": 6.0,
             "rotation_deg": 15.0, "style_id": "neo_chinese",
             "max_floors": 1, "eave_height_m": 0.0},
            {"id": "stray", "name": "Stray", "x_m": 44.0,
             "y_m": 20.0, "w_m": 10.0, "d_m": 6.0,
             "rotation_deg": 0.0, "style_id": "martian_baroque",
             "max_floors": 1, "eave_height_m": 3.3},
        ],
        "public_spaces": [
            {"id": "central_plaza", "kind": "plaza",
             "x_m": 14.0, "y_m": 12.0, "w_m": 20.0, "d_m": 18.0},
            {"id": "odd", "kind": "helipad", "x_m": 2.0,
             "y_m": 36.0, "w_m": 6.0, "d_m": 4.0},
        ],
        "axes": [{"id": "axis_central", "role": "ceremonial",
                  "start_m": [24.0, 0.0], "end_m": [24.0, 42.0]}],
        "metrics": {"coverage_ratio": 0.25, "far": 0.31},
        "degradations": [],
    }
    mp.update(overrides)
    return mp


def _sheet(pack, name):
    return next(s for s in pack.sheets if s["name"] == name)


class DrawingPackTests(unittest.TestCase):
    def test_pack_shape_and_xml_valid(self):
        pack = export_drawing_pack(_scene())
        self.assertEqual(
            [s["name"] for s in pack.sheets],
            ["roof_plan", "elevation_south", "elevation_north",
             "elevation_east", "elevation_west"])
        for sheet in pack.sheets:
            ET.fromstring(sheet["svg_text"])  # parseable XML
            self.assertEqual(
                sheet["svg_bytes"],
                len(sheet["svg_text"].encode("utf-8")))
        self.assertEqual(len(pack.scene_degradations), 1)

    def test_elevation_dimensions_and_datum(self):
        pack = export_drawing_pack(_scene())
        south = _sheet(pack, "elevation_south")
        east = _sheet(pack, "elevation_east")
        self.assertEqual(south["width_m"], 10.0)
        self.assertEqual(east["width_m"], 8.0)
        self.assertEqual(south["top_elevation_m"], 3.0)
        self.assertIn("±0.00", south["svg_text"])
        self.assertIn("+3.00", south["svg_text"])
        self.assertIn("10.00 m", south["svg_text"])

    def test_north_elevation_is_mirrored(self):
        # SE marker face sits at x 9..10 m: right side of the
        # south elevation, left side of the north elevation.
        pack = export_drawing_pack(_scene())

        def marker_min_x(sheet):
            for line in sheet["svg_text"].splitlines():
                if 'data-semantic-id="w:se_marker"' in line:
                    pts = line.split('points="')[1].split('"')[0]
                    return min(float(p.split(",")[0])
                               for p in pts.split())
            return None

        south_x = marker_min_x(_sheet(pack, "elevation_south"))
        north_x = marker_min_x(_sheet(pack, "elevation_north"))
        self.assertIsNotNone(south_x)
        self.assertIsNotNone(north_x)
        self.assertGreater(south_x, 800)
        self.assertLess(north_x, 300)

    def test_painter_order_far_before_near(self):
        pack = export_drawing_pack(_scene())
        svg = _sheet(pack, "elevation_south")["svg_text"]
        self.assertLess(svg.index('data-semantic-id="w:north"'),
                        svg.index('data-semantic-id="w:south"'))

    def test_kit_colours_and_legend(self):
        pack = export_drawing_pack(_scene())
        south = _sheet(pack, "elevation_south")
        kit = kit_for_style_id("plain")
        wall = next(b for b in kit.bindings if b.slot == 1)
        self.assertIn(wall.params.base_color_srgb,
                      south["svg_text"])
        legend = {(e["style_id"], e["slot"]): e
                  for e in south["legend"]}
        self.assertEqual(legend[("plain", 1)]["semantic"],
                         wall.semantic)
        self.assertIn("drawing convention", south["svg_text"])

    def test_named_not_faked(self):
        pack = export_drawing_pack(_scene())
        ids = [d.element_id for d in pack.degradations]
        for expected in ("drawing_pack:occlusion",
                         "drawing_pack:malformed_faces",
                         "drawing_pack:sweep:cornice",
                         "drawing_pack:instance:window_assembly",
                         "drawing_pack:site_plan"):
            self.assertIn(expected, ids)
        south = _sheet(pack, "elevation_south")["svg_text"]
        self.assertIn('class="instance window_assembly"', south)
        self.assertIn('class="sweep cornice"', south)
        self.assertIn("not exact hidden-line removal", south)
        # roof plan instead of an invented red line
        roof = _sheet(pack, "roof_plan")["svg_text"]
        self.assertNotIn("red-line", roof)
        self.assertIn("not invented from a bounding box", roof)

    def test_edge_on_faces_counted(self):
        pack = export_drawing_pack(_scene())
        south = _sheet(pack, "elevation_south")
        # east wall + roof are edge-on from the south
        self.assertGreaterEqual(south["edge_on_face_count"], 2)
        self.assertEqual(south["instance_marker_count"], 1)

    def test_labels_escaped(self):
        pack = export_drawing_pack(_scene(),
                                   masterplan=_masterplan())
        site = _sheet(pack, "site_plan")["svg_text"]
        self.assertIn("Main &lt;Hall&gt;", site)
        self.assertNotIn("Main <Hall>", site)
        ET.fromstring(site)

    def test_site_plan_contents_and_gaps(self):
        pack = export_drawing_pack(_scene(),
                                   masterplan=_masterplan())
        site = _sheet(pack, "site_plan")
        svg = site["svg_text"]
        self.assertIn('class="red-line"', svg)
        self.assertIn("site red line 48.00 x 42.00 m", svg)
        self.assertIn("central_plaza plaza 360.0 m²", svg)
        self.assertIn("axis_central (ceremonial)", svg)
        self.assertIn("2F eave +6.60 m", svg)
        self.assertIn("coverage 0.25", svg)
        details = " ".join(d.detail for d in pack.degradations)
        self.assertIn("extends beyond", details)       # stray
        self.assertIn("rotation_deg=15", details)      # gate
        self.assertIn("no eave_height_m", details)     # gate
        self.assertIn("helipad", details)              # public
        self.assertIn("martian_baroque", details)      # style
        self.assertEqual(site["building_count"], 3)

    def test_broken_input_refused_whole(self):
        bad = _scene()
        bad["shells"][0]["faces"][0]["material_slot"] = 9
        with self.assertRaises(ValueError):
            export_drawing_pack(bad)
        with self.assertRaises(ValueError):
            export_drawing_pack(_scene(frame="m:x,y,z"))
        with self.assertRaises(ValueError):
            export_drawing_pack(_scene(shells=[]))
        with self.assertRaises(ValueError):
            export_drawing_pack(
                _scene(), masterplan=_masterplan(site_width_m=0))
        mp = _masterplan()
        mp["buildings"][0]["w_m"] = -1
        with self.assertRaises(ValueError):
            export_drawing_pack(_scene(), masterplan=mp)

    def test_server_form_and_masterplan_selections(self):
        result = handle_drawing_pack_request(
            {"preset": "cantilever_view_villa"})
        names = [s["name"]
                 for s in result["drawing_pack"]["sheets"]]
        self.assertEqual(names[0], "roof_plan")
        self.assertEqual(len(names), 5)
        result = handle_drawing_pack_request({"masterplan": {}})
        names = [s["name"]
                 for s in result["drawing_pack"]["sheets"]]
        self.assertEqual(names[0], "site_plan")
        site = result["drawing_pack"]["sheets"][0]["svg_text"]
        self.assertIn("Main Hall", site)
        self.assertIn('class="red-line"', site)

    def test_server_mixed_selection_rejected(self):
        with self.assertRaises(ValueError):
            handle_drawing_pack_request(
                {"preset": "cantilever_view_villa",
                 "masterplan": {}})
        with self.assertRaises(ValueError):
            handle_drawing_pack_request({"masterplan": [1]})
        with self.assertRaises(ValueError):
            handle_drawing_pack_request({"bogus": 1})


if __name__ == "__main__":
    unittest.main()
