"""Increment 40: HTTP boundary + plan SVG honesty.

Bad requests are named and rejected (422 JSON), never silently coerced,
defaulted, or answered with a dropped connection; the presentation SVG
names the plan's degradations instead of looking cleaner than the plan.
"""
import json
import unittest
import urllib.error
import urllib.request

from parti.examples import house
from parti.ir import Degradation
from parti.plan_svg import render_typology_svg
from parti.architect_agent import DesignBrief, plan_from_brief
from parti.server import (POST_CONTEXT_ROUTES, PartiLocalServer,
                          _design_brief_from_request,
                          _session_id, handle_candidates_request,
                          handle_compile_request, handle_masterplan_request)
from parti.typology import solve_typology


class TestPureHandlerValidation(unittest.TestCase):
    def test_unknown_field_named_not_ignored(self):
        with self.assertRaisesRegex(ValueError, "site_widt_m"):
            handle_compile_request({"example": "house", "site_widt_m": 30})

    def test_seed_not_silently_coerced(self):
        for bad in (1.9, True, "3", None):
            with self.assertRaisesRegex(ValueError, "seed"):
                handle_compile_request({"seed": bad})

    def test_site_overrides_not_silently_coerced(self):
        for body in ({"site_width_m": "12"}, {"site_width_m": True},
                     {"site_depth_m": -1}, {"floor_height_m": 0},
                     {"max_floors": 2.9}, {"max_floors": 0}):
            with self.assertRaises(ValueError, msg=str(body)):
                handle_compile_request(body)

    def test_empty_typologies_not_defaulted(self):
        with self.assertRaisesRegex(ValueError, "typologies"):
            handle_candidates_request({"typologies": []})
        with self.assertRaisesRegex(ValueError, "typologies"):
            handle_candidates_request({"typologies": "bar"})

    def test_masterplan_empty_buildings_not_defaulted(self):
        with self.assertRaisesRegex(ValueError, "buildings"):
            handle_masterplan_request({"buildings": []})
        with self.assertRaisesRegex(ValueError, r"buildings\[0\]"):
            handle_masterplan_request({"buildings": [42]})

    def test_masterplan_malformed_terrain_not_flat(self):
        for body in ({"terrain": "flat"},
                     {"terrain": {"heights_m": []}},
                     {"terrain": {"heights_m": [["x", 1], [1, 1]]}},
                     {"terrain": {"heights_m": [[0, 0], [0, 0]],
                                  "cell_size_m": "10"}}):
            with self.assertRaises(ValueError, msg=str(body)):
                handle_masterplan_request(body)


    def test_design_brief_present_fields_not_coerced(self):
        # Increment 244: falsy prompt read as empty, the truthy
        # string "false" planned a masterplan, non-string
        # preferences passed through unnamed as types.
        for body, field in (
                ({"prompt": None}, "prompt"),
                ({"prompt": False}, "prompt"),
                ({"prompt": 0}, "prompt"),
                ({"is_masterplan": "false"}, "is_masterplan"),
                ({"is_masterplan": 1}, "is_masterplan"),
                ({"style_id": 123}, "style_id"),
                ({"preferred_style": None}, "preferred_style"),
                ({"typology": ""}, "typology"),
                ({"masterplan_layout": None}, "masterplan_layout")):
            with self.assertRaisesRegex(ValueError, field,
                                        msg=str(body)):
                _design_brief_from_request(body)
        brief = _design_brief_from_request({})
        self.assertEqual(brief.prompt, "")
        self.assertIsNone(brief.is_masterplan)
        brief = _design_brief_from_request(
            {"prompt": "house", "is_masterplan": False,
             "style_id": "neo_chinese"})
        self.assertFalse(brief.is_masterplan)
        self.assertEqual(brief.preferred_style, "neo_chinese")

    def test_design_alias_conflict_named_not_dropped(self):
        # Increment 244: style_id silently won over a conflicting
        # preferred_style (same for typology).
        for body in (
                {"style_id": "neo_chinese",
                 "preferred_style": "kyoto_machiya"},
                {"typology": "bar",
                 "preferred_typology": "l_wing"}):
            with self.assertRaisesRegex(ValueError, "conflicting"):
                _design_brief_from_request(body)
        brief = _design_brief_from_request(
            {"style_id": "neo_chinese",
             "preferred_style": "neo_chinese"})
        self.assertEqual(brief.preferred_style, "neo_chinese")

    def test_session_id_present_null_not_default_session(self):
        # Increment 244: present-null/empty merged the caller
        # into the default/unnamed session; absent still does.
        self.assertEqual(_session_id({}), "default")
        self.assertEqual(_session_id({"session_id": "s1"}), "s1")
        for bad in (None, "", 123):
            with self.assertRaisesRegex(ValueError, "session_id"):
                _session_id({"session_id": bad})

    def test_brief_type_backstop_for_direct_callers(self):
        for brief in (DesignBrief(prompt=None),
                      DesignBrief(prompt="house",
                                  is_masterplan="false"),
                      DesignBrief(prompt="house",
                                  preferred_style=123)):
            with self.assertRaises(ValueError):
                plan_from_brief(brief)


    def test_site_polygon_present_null_not_defaulted(self):
        # Increment 246: street/setbacks present-null read as
        # omission (default edge 0 / no setbacks) and [] was
        # documented as "no street edge" while the solver
        # oriented on edge 0 silently. Absent still defaults;
        # stated empty setbacks still mean none.
        handler = POST_CONTEXT_ROUTES["/v1/site/polygon"]
        verts = [[0, 0], [40, 0], [40, 30], [0, 30]]
        for body in ({"vertices_m": verts,
                      "street_edge_indices": None},
                     {"vertices_m": verts,
                      "street_edge_indices": []},
                     {"vertices_m": verts, "setbacks_m": None}):
            with self.assertRaises(ValueError, msg=str(body)):
                handler(body, None, "/v1/site/polygon")
        code, payload = handler(
            {"vertices_m": verts, "setbacks_m": []},
            None, "/v1/site/polygon")
        self.assertEqual(code, 200)
        self.assertEqual(
            payload["envelope"]["dominant_angle_deg"], 0.0)

    def test_masterplan_plot_polygon_present_null_named(self):
        # Increment 246: the nested copy read plot_polygon
        # null as absent (default rectangle substituted),
        # crashed TypeError on street null, and ignored a
        # third vertex coordinate; both entries now share
        # one present-strict parser.
        big = [[0, 0], [140, 0], [140, 100], [0, 100]]
        for poly in (None,
                     {"vertices_m": big,
                      "street_edge_indices": None},
                     {"vertices_m": big, "setbacks_m": None},
                     {"vertices_m": [[0, 0, 9]] + big[1:]}):
            with self.assertRaisesRegex(
                    ValueError, "plot_polygon", msg=str(poly)):
                handle_masterplan_request(
                    {"layout": "subdivision",
                     "plot_polygon": poly})
        out = handle_masterplan_request(
            {"layout": "subdivision",
             "plot_polygon": {"vertices_m": big,
                              "street_edge_indices": [0, 1]}})
        self.assertTrue(any(
            str(d.get("element_id", "")).endswith(
                "additional_street_edges")
            for d in out["degradations"]))


class TestPlanSvgHonesty(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.plan = solve_typology(house(), typology="bar")

    def test_missing_floor_named_not_empty_sheet(self):
        with self.assertRaisesRegex(ValueError, "available floors"):
            render_typology_svg(self.plan, floor=99)
        with self.assertRaisesRegex(ValueError, "available floors"):
            render_typology_svg(self.plan, floor=-1)
        with self.assertRaisesRegex(ValueError, "floor"):
            render_typology_svg(self.plan, floor=True)

    def test_bad_scale_named_not_broken_svg(self):
        for bad in (0, -1, float("nan"), float("inf"), "42"):
            with self.assertRaisesRegex(ValueError, "scale_px_per_m"):
                render_typology_svg(self.plan, scale_px_per_m=bad)

    def test_degradations_named_on_drawing(self):
        clean = render_typology_svg(self.plan)
        self.assertIn("Degradations: 0", clean)
        self.plan.degradations.append(
            Degradation("area_shortfall", "living", "test"))
        self.plan.degradations.append(
            Degradation("area_shortfall", "kitchen", "test"))
        try:
            svg = render_typology_svg(self.plan)
        finally:
            self.plan.degradations.clear()
        self.assertIn("Degradations: 2", svg)
        self.assertIn("area_shortfall×2", svg)
        self.assertIn("not shown spatially", svg)


class TestHttpReceipts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = PartiLocalServer(host="127.0.0.1", port=0)
        cls.server.start_background()
        cls.base = f"http://127.0.0.1:{cls.server.port}"

    @classmethod
    def tearDownClass(cls):
        cls.server.stop()

    def _get(self, path):
        try:
            with urllib.request.urlopen(self.base + path, timeout=30) as r:
                return r.status, r.read().decode("utf-8")
        except urllib.error.HTTPError as err:
            return err.code, err.read().decode("utf-8")

    def _post(self, path, body):
        req = urllib.request.Request(
            self.base + path, data=json.dumps(body).encode("utf-8"),
            headers={"Content-Type": "application/json"}, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return r.status, json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as err:
            return err.code, json.loads(err.read().decode("utf-8"))

    def test_plan_svg_bad_params_are_json_422_not_dropped(self):
        for path in ("/v1/plan.svg?floor=99",
                     "/v1/plan.svg?floor=abc",
                     "/v1/plan.svg?style_id=nope",
                     "/v1/plan.svg?example=nope",
                     "/v1/plan.svg?florr=1"):
            code, text = self._get(path)
            self.assertEqual(code, 422, path)
            self.assertEqual(json.loads(text)["status"], "rejected", path)

    def test_missing_and_unknown_fields_are_422(self):
        code, body = self._post("/v1/session/lock", {"kind": "style"})
        self.assertEqual(code, 422)
        self.assertIn("element_id", body["detail"])
        code, body = self._post("/v1/session/rollback", {"version": 1.5})
        self.assertEqual(code, 422)
        self.assertIn("version", body["detail"])
        code, body = self._post("/v1/design", {"prompt": "x", "promt": "y"})
        self.assertEqual(code, 422)
        self.assertIn("promt", body["detail"])

    def test_confirmation_gate_is_exact(self):
        for confirmed in ("false", "yes", 1):
            code, _ = self._post("/v1/critique/apply", {
                "confirmed": confirmed, "action": "adjust_seed", "args": {}})
            self.assertEqual(code, 400, repr(confirmed))
        code, body = self._post("/v1/critique/apply", {
            "confirmed": True, "action": "demolish", "args": {}})
        self.assertEqual(code, 422)
        self.assertIn("demolish", body["detail"])

    def test_clear_must_be_boolean(self):
        code, body = self._post("/v1/settings/llm", {"clear": "false"})
        self.assertEqual(code, 422)
        self.assertIn("clear", body["detail"])

    def test_settings_present_falsy_not_defaulted(self):
        # Increment 245: provider/base_url/model null/false/0
        # silently became defaults; api_key null read as not
        # supplied (keep-old-key) instead of a stated value.
        for payload, field in (
                ({"provider": None}, "provider"),
                ({"provider": False}, "provider"),
                ({"provider": ""}, "provider"),
                ({"base_url": 0}, "base_url"),
                ({"model": None}, "model"),
                ({"api_key": None}, "api_key"),
                ({"api_key": 123}, "api_key")):
            code, body = self._post("/v1/settings/llm", payload)
            self.assertEqual(code, 422, payload)
            self.assertIn(field, body["detail"], payload)
        # Absent still defaults; stated empty base_url/model/
        # api_key is the panel's clearing form and still works.
        code, _ = self._post("/v1/settings/llm", {
            "provider": "openai_compatible", "base_url": "",
            "model": "", "api_key": ""})
        self.assertEqual(code, 200)
        code, _ = self._post("/v1/settings/llm", {"clear": True})
        self.assertEqual(code, 200)

    def test_critique_present_falsy_not_defaulted(self):
        # Increment 245: scene/typology/style null/false/0/""
        # became defaults; captures/semantic_tags/degradations
        # null read as absent/empty.
        for payload, field in (
                ({"scene_name": None}, "scene_name"),
                ({"typology": False}, "typology"),
                ({"style_id": ""}, "style_id"),
                ({"captures": None}, "captures"),
                ({"captures": [{"semantic_tags": None}]},
                 "semantic_tags"),
                ({"captures": [{"view_name": None}]},
                 "view_name"),
                ({"degradations": None}, "degradations")):
            code, body = self._post("/v1/critique", payload)
            self.assertEqual(code, 422, payload)
            self.assertIn(field, body["detail"], payload)
        # Absent still defaults; malformed degradation entries
        # stay a named critique note, not a boundary rejection
        # (open nested field by design).
        code, body = self._post("/v1/critique", {
            "degradations": ["junk", {"detail": "no kind"}]})
        self.assertEqual(code, 200, body)
        self.assertIn("malformed", json.dumps(body))

    def test_critique_apply_present_falsy_not_coerced(self):
        # Increment 245: action/prompt null/false/0 read as "",
        # args null as {}, typology/style_id untyped into the
        # brief (null/"" as no preference).
        base = {"confirmed": True, "action": "adjust_seed",
                "args": {}}
        for extra, field in (
                ({"action": None}, "action"),
                ({"action": 0}, "action"),
                ({"prompt": False}, "prompt"),
                ({"args": None}, "args"),
                ({"typology": None}, "typology"),
                ({"style_id": 123}, "style_id"),
                ({"action": "change_typology",
                  "args": {"typology": ""}}, "args.typology"),
                ({"action": "switch_style",
                  "args": {"style_id": None}}, "args.style_id")):
            code, body = self._post(
                "/v1/critique/apply", {**base, **extra})
            self.assertEqual(code, 422, extra)
            self.assertIn(field, body["detail"], extra)
        # Absent args/prompt/preferences still apply cleanly.
        code, body = self._post("/v1/critique/apply", {
            "confirmed": True, "action": "adjust_seed",
            "session_id": "inc245-apply"})
        self.assertEqual(code, 200, body)


if __name__ == "__main__":
    unittest.main()
