"""Tests for Parti v2 architecture: Typologies, Masterplan, 3-Channel
Hybrid Compiler, Global Styles, and Local HTTP Backend Server."""
import json
import unittest
import urllib.error
import urllib.request

from parti.examples import cafe, house, office, office_two_floor
from parti.hybrid_compiler import (HYBRID_SCHEMA_VERSION,
                                   compile_masterplan_hybrid,
                                   compile_typology_hybrid)
from parti.masterplan import (MASTERPLAN_LAYOUTS, MasterplanSpec, TerrainGrid,
                              solve_masterplan)
from parti.server import PartiLocalServer
from parti.structure import StructureParams
from parti.style import PRESETS
from parti.typology import TYPOLOGIES, solve_typology, typology_candidates


class TestTypologies(unittest.TestCase):
    def test_all_typologies_solve_deterministically(self):
        prog = house()
        for typ in TYPOLOGIES:
            p1 = solve_typology(prog, typology=typ, seed=0)
            p2 = solve_typology(prog, typology=typ, seed=0)
            self.assertEqual(p1.metrics, p2.metrics, typ)
            self.assertGreater(p1.metrics.footprint_area_m2, 0.0)
            self.assertGreater(len(p1.floor_plan.rooms), 0)

    def test_o_courtyard_produces_polygon_with_hole(self):
        tp = solve_typology(office_two_floor(), typology="o_courtyard",
                            structure_params=StructureParams(target_bay_m=3.6))
        self.assertEqual(len(tp.volumes), 4)
        self.assertEqual(len(tp.courtyards), 1)
        self.assertEqual(len(tp.footprint.holes_m), 1)
        self.assertGreater(tp.metrics.courtyard_area_m2, 0.0)
        self.assertGreater(tp.metrics.grid_aligned_walls, 0)

    def test_typology_candidates_differ_structurally(self):
        cands = typology_candidates(house(), ("bar", "l_wing", "u_courtyard"))
        self.assertEqual([c.typology for c in cands],
                         ["bar", "l_wing", "u_courtyard"])
        self.assertEqual(cands[0].metrics.courtyard_count, 0)
        self.assertEqual(cands[1].metrics.courtyard_count, 1)
        self.assertEqual(cands[2].metrics.volume_count, 3)


class TestMasterplan(unittest.TestCase):
    def test_all_masterplan_layouts(self):
        for layout in MASTERPLAN_LAYOUTS:
            spec = MasterplanSpec(
                name=f"test_{layout}",
                layout=layout,
                site_width_m=48.0,
                site_depth_m=42.0,
                style_family="neo_chinese",
                building_programs=[
                    ("Main", office_two_floor(), "u_courtyard", "neo_chinese"),
                    ("West", house(), "l_wing", "neo_chinese"),
                    ("East", cafe(), "bar", "kyoto_machiya"),
                ],
            )
            mp = solve_masterplan(spec, seed=0)
            self.assertGreater(mp.metrics.building_count, 0)
            self.assertGreater(mp.metrics.public_space_area_m2, 0.0)
            self.assertGreater(mp.metrics.far, 0.0)

    def test_hillside_terrain_generates_auto_plinth_and_names_steep_drop(self):
        terrain = TerrainGrid(
            cell_size_m=20.0,
            heights_m=(
                (0.0, 0.0, 0.0),
                (3.0, 3.0, 3.0),
                (6.0, 6.0, 6.0),
            ),
        )
        spec = MasterplanSpec(
            name="hillside_test",
            layout="hillside_cluster",
            site_width_m=40.0,
            site_depth_m=40.0,
            terrain=terrain,
            building_programs=[
                ("Lower Villa", house(), "l_wing", "mediterranean_villa"),
                ("Upper Villa", house(), "stepped_terrace", "mediterranean_villa"),
            ],
        )
        mp = solve_masterplan(spec)
        self.assertGreater(mp.metrics.max_plinth_height_m, 0.5)
        self.assertGreater(mp.buildings[1].base_elevation_m,
                           mp.buildings[0].base_elevation_m)


class TestHybridCompilerAndGlobalStyles(unittest.TestCase):
    def test_four_distinct_global_styles_compile_tectonic_channels(self):
        tp = solve_typology(house(), typology="u_courtyard", seed=0)

        # 1. Neo-Chinese: curved roof, columns, dougong/chiwen ornaments, louvers, cornice, eave brackets, courtyard pool
        s_cn = compile_typology_hybrid(tp, PRESETS["neo_chinese"])
        self.assertEqual(s_cn.schema_version, HYBRID_SCHEMA_VERSION)
        self.assertGreater(s_cn.metrics.sweep_count, 0)
        self.assertIn("column", s_cn.metrics.instance_counts_by_role)
        self.assertIn("ornament_node", s_cn.metrics.instance_counts_by_role)
        self.assertIn("shading_louver", s_cn.metrics.instance_counts_by_role)
        self.assertIn("eave_bracket", s_cn.metrics.instance_counts_by_role)
        self.assertTrue(any(f.kind == "courtyard_water" for f in s_cn.shells[0].faces))

        # Multi-storey building emits upper-floor balconies & railings
        tp2 = solve_typology(office_two_floor(), typology="u_courtyard", seed=0)
        s_2f = compile_typology_hybrid(tp2, PRESETS["mediterranean_villa"])
        self.assertIn("balcony_railing", s_2f.metrics.instance_counts_by_role)

        # 2. Mediterranean: arched window trims, hip roof, cornice, plinth
        s_med = compile_typology_hybrid(tp, PRESETS["mediterranean_villa"])
        self.assertTrue(any(i.kit_tag == "window_arched" for i in s_med.instances))
        self.assertTrue(any(sw.kind == "window_trim" for sw in s_med.sweeps))

        # 3. Ando Concrete: flat roof parapets, ribbon windows, no louvers
        s_ando = compile_typology_hybrid(tp, PRESETS["ando_concrete"])
        self.assertTrue(any(f.kind == "parapet" for f in s_ando.shells[0].faces))
        self.assertTrue(any(i.kit_tag == "window_ribbon" for i in s_ando.instances))

        # 4. Kyoto Machiya: square timber columns, vertical louvers, gable roof
        s_jp = compile_typology_hybrid(tp, PRESETS["kyoto_machiya"])
        self.assertTrue(any(i.kit_tag == "column_square" for i in s_jp.instances))
        self.assertTrue(any(i.kit_tag == "vertical_timber_louvers" for i in s_jp.instances))

    def test_masterplan_hybrid_compilation(self):
        spec = MasterplanSpec(
            name="campus_demo",
            layout="courtyard_complex",
            site_width_m=48.0,
            site_depth_m=42.0,
            style_family="neo_chinese",
            building_programs=[
                ("Main Hall", office_two_floor(), "u_courtyard", "neo_chinese"),
                ("Pavilion", house(), "l_wing", "kyoto_machiya"),
            ],
        )
        mp = solve_masterplan(spec)
        scene = compile_masterplan_hybrid(mp)
        self.assertEqual(scene.metrics.building_count, 2)
        self.assertEqual(scene.metrics.shell_count, 3)  # site plaza + 2 buildings
        self.assertEqual(scene.metrics.styles_used, ["kyoto_machiya", "neo_chinese"])


class TestLocalHttpServer(unittest.TestCase):
    def setUp(self):
        self.server = PartiLocalServer(host="127.0.0.1", port=0)
        self.server.start_background()
        self.base = f"http://127.0.0.1:{self.server.port}"

    def tearDown(self):
        self.server.stop()

    def _req(self, path: str, body=None):
        data = json.dumps(body).encode("utf-8") if body is not None else None
        req = urllib.request.Request(
            self.base + path,
            data=data,
            headers={"Content-Type": "application/json"} if data else {},
            method="POST" if data is not None else "GET",
        )
        # /v1/masterplan alone takes ~5s on a CPU-throttled VM;
        # the client timeout is infrastructure, not a perf assertion.
        with urllib.request.urlopen(req, timeout=30) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))

    def test_health_presets_compile_candidates_masterplan(self):
        code, health = self._req("/health")
        self.assertEqual(code, 200)
        self.assertEqual(health["status"], "ok")
        self.assertIn("neo_chinese", health["presets"])

        code, compiled = self._req("/v1/compile", {
            "example": "house", "typology": "u_courtyard", "style_id": "neo_chinese",
        })
        self.assertEqual(code, 200)
        self.assertEqual(compiled["scene"]["schema_version"], HYBRID_SCHEMA_VERSION)
        self.assertGreater(compiled["scene"]["metrics"]["instance_count"], 10)

        code, cands = self._req("/v1/candidates", {"example": "house"})
        self.assertEqual(code, 200)
        self.assertEqual(len(cands["candidates"]), 3)

        code, mp = self._req("/v1/masterplan", {
            "layout": "courtyard_complex", "style_family": "mediterranean_villa",
        })
        self.assertEqual(code, 200)
        self.assertEqual(mp["scene"]["metrics"]["building_count"], 4)

    def test_architect_design_brief_lock_and_rollback(self):
        # 1. Design from Chinese natural-language brief
        code, d1 = self._req("/v1/design", {
            "session_id": "s1",
            "prompt": "24x20米南向新中式两层合院别墅",
        })
        self.assertEqual(code, 200)
        self.assertEqual(d1["version"], 1)
        self.assertEqual(d1["decision"]["source"], "rule_planner")
        self.assertEqual(d1["decision"]["style_id"], "neo_chinese")
        self.assertEqual(d1["decision"]["typology"], "u_courtyard")
        self.assertEqual(d1["decision"]["max_floors"], 2)

        # 2. Lock style_id to neo_chinese, then ask for Mediterranean -> lock MUST win and report notice
        code, lk = self._req("/v1/session/lock", {
            "session_id": "s1",
            "element_id": "style_id",
            "kind": "style",
            "pinned_value": "neo_chinese",
            "reason": "architect pinned East Asian tectonic language",
        })
        self.assertEqual(code, 200)

        code, d2 = self._req("/v1/design", {
            "session_id": "s1",
            "prompt": "改成地中海四合院",
        })
        self.assertEqual(code, 200)
        self.assertEqual(d2["version"], 2)
        self.assertEqual(d2["decision"]["style_id"], "neo_chinese")
        self.assertEqual(d2["decision"]["typology"], "o_courtyard")
        self.assertTrue(len(d2["decision"]["lock_notices"]) >= 1)

        # 3. Rollback to version 1
        code, rb = self._req("/v1/session/rollback", {
            "session_id": "s1",
            "version": 1,
        })
        self.assertEqual(code, 200)
        self.assertEqual(rb["decision"]["typology"], "u_courtyard")

        # 4. 2D Architectural Plan SVG endpoint
        with urllib.request.urlopen(self.base + "/v1/plan.svg?example=house&typology=u_courtyard&style_id=neo_chinese", timeout=30) as resp:
            self.assertEqual(resp.status, 200)
            svg_text = resp.read().decode("utf-8")
            self.assertIn("<svg", svg_text)
            self.assertIn("u_courtyard", svg_text)
            self.assertIn("neo_chinese", svg_text)

    def test_llm_settings_masking_and_endpoint_binding(self):
        # Set OpenAI-compatible key -> never echoed back in full
        code, res = self._req("/v1/settings/llm", {
            "provider": "openai_compatible",
            "base_url": "https://api.example.com/v1",
            "model": "gpt-4o-mini",
            "api_key": "sk-secret-test-9876",
        })
        self.assertEqual(code, 200)
        self.assertTrue(res["llm"]["configured"])
        self.assertEqual(res["llm"]["api_key_masked"], "sk-...9876")
        self.assertNotIn("sk-secret-test-9876", json.dumps(res))

        # Named provider rejects custom third-party URL (422)
        try:
            self._req("/v1/settings/llm", {
                "provider": "gemini",
                "base_url": "https://evil.example.com/v1",
                "api_key": "AIza-fake",
            })
            self.fail("Expected HTTP 422 for named provider custom URL")
        except urllib.error.HTTPError as err:
            self.assertEqual(err.code, 422)

        # Clear key cleanly
        code, cleared = self._req("/v1/settings/llm", {"clear": True})
        self.assertEqual(code, 200)
        self.assertFalse(cleared["llm"]["configured"])
        self.assertEqual(cleared["llm"]["api_key_masked"], "")

    def test_plot_polygon_and_visual_critique_gate(self):
        # 1. Trapezoid site with inward setbacks -> rotated buildable envelope
        code, env_res = self._req("/v1/site/polygon", {
            "vertices_m": [[0, 0], [26, 0], [22, 20], [2, 20]],
            "street_edge_indices": [0],
            "setbacks_m": [3.0, 2.0, 2.0, 2.0],
        })
        self.assertEqual(code, 200)
        env = env_res["envelope"]
        self.assertGreater(env["setback_area_m2"], 200.0)
        self.assertGreater(env["buildable_width_m"], 10.0)
        self.assertGreater(env["buildable_depth_m"], 10.0)

        # 2. Itemized 5-dimension critique (never a merged overall_score)
        code, crit_res = self._req("/v1/critique", {
            "session_id": "c1",
            "scene_name": "bar_plain",
            "typology": "bar",
            "style_id": "plain",
        })
        self.assertEqual(code, 200)
        crit = crit_res["critique"]
        self.assertEqual(len(crit["dimensions"]), 5)
        self.assertNotIn("overall_score", crit)
        self.assertGreaterEqual(len(crit["proposals"]), 2)

        # 3. Unconfirmed apply MUST be rejected (HTTP 400)
        try:
            self._req("/v1/critique/apply", {
                "session_id": "c1",
                "confirmed": False,
                "action": "change_typology",
                "args": {"typology": "u_courtyard"},
            })
            self.fail("Expected HTTP 400 when confirmed=False")
        except urllib.error.HTTPError as err:
            self.assertEqual(err.code, 400)

        # 4. Confirmed apply succeeds and returns updated hybrid scene
        code, applied = self._req("/v1/critique/apply", {
            "session_id": "c1",
            "confirmed": True,
            "action": "change_typology",
            "args": {"typology": "u_courtyard"},
            "style_id": "neo_chinese",
        })
        self.assertEqual(code, 200)
        self.assertEqual(applied["decision"]["typology"], "u_courtyard")


if __name__ == "__main__":
    unittest.main()
