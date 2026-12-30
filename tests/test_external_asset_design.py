"""WP-9 mapping on the design-from-brief path (increment 159).

Increment 158 gave the UE panel a mapping text box but named
design-from-brief as not wired: ``/v1/design`` rejected the
field and ``DesignBrief`` had nowhere to carry it, so the main
AI-architect path silently used kit starting parameters even
when the user had declared a mapping. Now the brief carries
``external_asset_mapping`` to whichever compile path it takes
(single typology or masterplan), snapshots carry it so rollback
re-derives the same material payload, and both design
endpoints accept it with the same boundary validation as the
compile endpoints (increment 157). Absent still means absent.
"""
import json
import unittest
import urllib.error
import urllib.request
from unittest import mock

from parti.architect_agent import ArchitectSession, DesignBrief
from parti.server import PartiLocalServer
from parti.tectonic_kit import external_asset_mapping_plan


def full_mapping(style_id="neo_chinese"):
    plan = external_asset_mapping_plan((style_id,))
    return {s: f"/Game/PartiExternal/M_{s}"
            for s in plan["required_semantics"]}


def kits_of(result):
    return result.scene.to_dict()["tectonic_kits"]


class TestDesignBriefMapping(unittest.TestCase):
    def test_single_design_mapping_travels(self):
        sess = ArchitectSession("t-single")
        result = sess.design(DesignBrief(
            prompt="a house", preferred_style="neo_chinese",
            use_llm=False, external_asset_mapping=full_mapping()))
        self.assertFalse(result.decision.is_masterplan)
        entry = kits_of(result)["neo_chinese"]
        self.assertEqual(
            entry["external_asset_application"]["status"],
            "all_slots_external_declared_unverified")

    def test_masterplan_design_mapping_travels(self):
        sess = ArchitectSession("t-master")
        result = sess.design(DesignBrief(
            prompt="a courtyard complex", is_masterplan=True,
            preferred_style="neo_chinese", use_llm=False,
            external_asset_mapping=full_mapping()))
        self.assertTrue(result.decision.is_masterplan)
        self.assertTrue(kits_of(result))
        for entry in kits_of(result).values():
            self.assertIn("external_asset_application", entry)

    def test_absent_mapping_unchanged(self):
        sess = ArchitectSession("t-absent")
        result = sess.design(DesignBrief(
            prompt="a house", preferred_style="neo_chinese",
            use_llm=False))
        entry = kits_of(result)["neo_chinese"]
        self.assertNotIn("external_asset_application", entry)

    def test_rollback_carries_mapping(self):
        sess = ArchitectSession("t-rollback")
        sess.design(DesignBrief(
            prompt="a house", preferred_style="neo_chinese",
            use_llm=False, external_asset_mapping=full_mapping()))
        rolled = sess.rollback(1)
        self.assertIsNotNone(rolled)
        entry = kits_of(rolled)["neo_chinese"]
        self.assertEqual(
            entry["external_asset_application"]["status"],
            "all_slots_external_declared_unverified")

    def test_selected_candidate_carries_mapping(self):
        sess = ArchitectSession("t-cand")
        out = sess.design_candidates(
            DesignBrief(prompt="a house",
                        preferred_style="neo_chinese",
                        use_llm=False,
                        external_asset_mapping=full_mapping()),
            count=2, selected_candidate_id="cand_a_brief_faithful",
            selection_reason="test")
        self.assertEqual(out["status"], "selected")
        entry = kits_of(out["result"])["neo_chinese"]
        self.assertIn("external_asset_application", entry)


class TestDesignEndpointMapping(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = PartiLocalServer(host="127.0.0.1", port=0)
        cls.server.start_background()
        cls.base = f"http://127.0.0.1:{cls.server.port}"

    @classmethod
    def tearDownClass(cls):
        cls.server.stop()

    def _post(self, path, body):
        req = urllib.request.Request(
            self.base + path, data=json.dumps(body).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST")
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return r.status, json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as err:
            return err.code, json.loads(err.read().decode("utf-8"))

    def test_design_endpoint_mapping_and_malformed_named(self):
        with mock.patch("parti.architect_agent.llm_configured",
                        return_value=False):
            code, body = self._post("/v1/design", {
                "session_id": "t-http", "prompt": "a house",
                "style_id": "neo_chinese",
                "external_asset_mapping": full_mapping()})
        self.assertEqual(code, 200, body)
        entry = body["scene"]["tectonic_kits"]["neo_chinese"]
        self.assertEqual(
            entry["external_asset_application"]["status"],
            "all_slots_external_declared_unverified")
        for path in ("/v1/design", "/v1/design/candidates"):
            code, body = self._post(path, {
                "prompt": "a house",
                "external_asset_mapping": {"wall": 3}})
            self.assertEqual(code, 422, (path, body))
            self.assertIn("external_asset_mapping", body["detail"])


class TestComparisonMappingReceipt(unittest.TestCase):
    """Increment 160: comparison names the mapping state."""

    def _brief(self, mapping):
        return DesignBrief(prompt="a house",
                           preferred_style="neo_chinese",
                           use_llm=False,
                           external_asset_mapping=mapping)

    def test_unselected_declared_not_applied_named(self):
        sess = ArchitectSession("t-cmp-unselected")
        out = sess.design_candidates(
            self._brief(full_mapping()), count=2)
        receipt = out["comparison"]["external_asset_mapping"]
        self.assertEqual(
            receipt["status"],
            "declared_not_applied_awaiting_selection")
        self.assertEqual(receipt["declared_semantics"],
                         sorted(full_mapping()))
        self.assertIsNone(out["result"])

    def test_selected_applied_and_decision_record_in_step(self):
        sess = ArchitectSession("t-cmp-selected")
        out = sess.design_candidates(
            self._brief(full_mapping()), count=2,
            selected_candidate_id="cand_a_brief_faithful",
            selection_reason="test")
        receipt = out["comparison"]["external_asset_mapping"]
        self.assertEqual(receipt["status"],
                         "declared_applied_on_selection_declared_only")
        recorded = out["result"].decision.candidate_comparison[
            "external_asset_mapping"]
        self.assertEqual(recorded, receipt)

    def test_absent_and_empty_are_distinct(self):
        sess = ArchitectSession("t-cmp-absent")
        out = sess.design_candidates(self._brief(None), count=2)
        self.assertEqual(
            out["comparison"]["external_asset_mapping"]["status"],
            "not_declared")
        sess = ArchitectSession("t-cmp-empty")
        out = sess.design_candidates(self._brief({}), count=2)
        self.assertEqual(
            out["comparison"]["external_asset_mapping"]["status"],
            "declared_empty_not_applied_named")
        out = sess.design_candidates(
            self._brief({}), count=2,
            selected_candidate_id="cand_a_brief_faithful",
            selection_reason="test")
        self.assertEqual(
            out["comparison"]["external_asset_mapping"]["status"],
            "declared_empty_applied_on_selection_declared_only")


class TestCritiqueApplyMapping(unittest.TestCase):
    """Increment 160: /v1/critique/apply carries the mapping."""

    @classmethod
    def setUpClass(cls):
        cls.server = PartiLocalServer(host="127.0.0.1", port=0)
        cls.server.start_background()
        cls.base = f"http://127.0.0.1:{cls.server.port}"

    @classmethod
    def tearDownClass(cls):
        cls.server.stop()

    def _post(self, body):
        req = urllib.request.Request(
            self.base + "/v1/critique/apply",
            data=json.dumps(body).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST")
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return r.status, json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as err:
            return err.code, json.loads(err.read().decode("utf-8"))

    def _apply(self, **extra):
        body = {"confirmed": True, "session_id": "t-critique",
                "action": "switch_style",
                "args": {"style_id": "neo_chinese"},
                "prompt": "a house"}
        body.update(extra)
        return self._post(body)

    def test_mapping_travels_through_critique_apply(self):
        code, body = self._apply(
            external_asset_mapping=full_mapping())
        self.assertEqual(code, 200, body)
        entry = body["scene"]["tectonic_kits"]["neo_chinese"]
        self.assertEqual(
            entry["external_asset_application"]["status"],
            "all_slots_external_declared_unverified")

    def test_absent_unchanged_and_malformed_named(self):
        code, body = self._apply(session_id="t-critique-absent")
        self.assertEqual(code, 200, body)
        entry = body["scene"]["tectonic_kits"]["neo_chinese"]
        self.assertNotIn("external_asset_application", entry)
        code, body = self._apply(
            external_asset_mapping={"wall": 3})
        self.assertEqual(code, 422, body)
        self.assertIn("external_asset_mapping", body["detail"])


if __name__ == "__main__":
    unittest.main()
