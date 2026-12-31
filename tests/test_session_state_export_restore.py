"""Session state export / restore (increment 219).

The state container (increment 218) now has a versioned JSON
document form so locks, snapshots, the design log and carried
proposal/candidate memory survive a backend restart. Restore
is strict -- unknown/missing fields, wrong schema, inconsistent
versions are rejected by name -- and the HTTP restore never
overwrites a live session unless replace_existing is explicit.
"""
import copy
import json
import unittest
import urllib.error
import urllib.request

from parti.architect_agent import (SESSION_STATE_SCHEMA,
                                   ArchitectSession,
                                   ArchitectSessionState, DesignBrief)
from parti.server import NESTED_FIELD_REGISTRY, PartiLocalServer
from parti.site import Setbacks, SiteContext


def _designed_session(session_id="s219"):
    s = ArchitectSession(session_id)
    s.lock("style_id", "style", "neo_chinese")
    s.design(DesignBrief(
        prompt="24x20米两层新中式合院别墅", use_llm=False,
        site_context=SiteContext(
            30, 26, Setbacks(south=3),
            street_edges=("south", "east")),
        external_asset_mapping={"wall_brick": "/Game/X"}))
    return s


class SessionStateExportRestoreTests(unittest.TestCase):
    def test_roundtrip_through_json_restores_working_session(self):
        s = _designed_session()
        doc = json.loads(json.dumps(s.export_state_dict()))
        self.assertEqual(doc["schema"], SESSION_STATE_SCHEMA)
        r = ArchitectSession.from_state_dict(doc)
        self.assertEqual(r.session_id, "s219")
        self.assertEqual(r.version, 1)
        self.assertEqual(r.locks["style_id"].pinned_value,
                         "neo_chinese")
        snap = r.snapshots[0]
        self.assertEqual(snap.decision.style_id, "neo_chinese")
        self.assertEqual(snap.site_context.street_edges,
                         ("south", "east"))
        self.assertEqual(snap.site_context.setbacks.south, 3.0)
        self.assertEqual(snap.external_asset_mapping,
                         {"wall_brick": "/Game/X"})
        self.assertEqual([e["event"] for e in r.design_log],
                         ["lock", "design"])
        # The restored session keeps working: rollback re-derives
        # and the next design continues the version sequence.
        self.assertEqual(r.rollback(1).version, 2)
        self.assertEqual(
            r.design(DesignBrief(prompt="两层别墅",
                                 use_llm=False)).version, 3)

    def test_export_and_restore_are_detached_copies(self):
        s = _designed_session()
        doc = s.export_state_dict()
        doc["locks"]["style_id"]["pinned_value"] = "classical"
        doc["snapshots"][0]["decision"]["style_id"] = "classical"
        self.assertEqual(s.locks["style_id"].pinned_value,
                         "neo_chinese")
        self.assertEqual(s.snapshots[0].decision.style_id,
                         "neo_chinese")
        doc2 = s.export_state_dict()
        r = ArchitectSession.from_state_dict(doc2)
        doc2["design_log"].append({"event": "forged"})
        self.assertNotIn({"event": "forged"}, r.design_log)

    def test_malformed_documents_rejected_by_name(self):
        doc = _designed_session().export_state_dict()

        def mutated(fn):
            bad = copy.deepcopy(doc)
            fn(bad)
            return bad

        cases = [
            (mutated(lambda d: d.update(api_key="sk-forged")),
             "unknown field"),
            (mutated(lambda d: d.pop("locks")), "missing field"),
            (mutated(lambda d: d.update(schema="other/v9")),
             "schema"),
            (mutated(lambda d: d["locks"]["style_id"].update(
                element_id="typology")), "does not match"),
            (mutated(lambda d: d["snapshots"][0]["decision"].update(
                surprise=1)), "unknown field"),
            (mutated(lambda d: d.update(version=0)),
             "exceeds session version"),
            (mutated(lambda d: d.update(evicted_versions=[1])),
             "both live snapshots and evicted"),
            (mutated(lambda d: d["snapshots"].append(
                copy.deepcopy(d["snapshots"][0]))),
             "strictly increasing"),
        ]
        for bad, fragment in cases:
            with self.subTest(fragment=fragment):
                with self.assertRaises(ValueError) as ctx:
                    ArchitectSessionState.from_dict(bad)
                self.assertIn(fragment, str(ctx.exception))

    def test_nested_registry_matches_state_document_fields(self):
        doc = _designed_session().export_state_dict()
        self.assertEqual(
            set(NESTED_FIELD_REGISTRY["session_state"]["fields"]),
            set(doc))

    def test_http_export_restore_conflict_and_replace(self):
        server = PartiLocalServer(port=0)
        server.start_background()
        base = f"http://127.0.0.1:{server.port}"

        def post(route, body):
            req = urllib.request.Request(
                base + route,
                data=json.dumps(body).encode(),
                headers={"Content-Type": "application/json"},
                method="POST")
            try:
                with urllib.request.urlopen(req, timeout=30) as resp:
                    return resp.status, json.loads(resp.read())
            except urllib.error.HTTPError as exc:
                return exc.code, json.loads(exc.read())

        try:
            # Export of an unknown id: named 404, and it must not
            # fabricate the session (the restore below inserts).
            code, payload = post("/v1/session/export",
                                 {"session_id": "ghost"})
            self.assertEqual(code, 404)
            self.assertEqual(payload["session_status"], "unknown")

            doc = _designed_session("ghost").export_state_dict()
            code, payload = post("/v1/session/restore",
                                 {"state": doc})
            self.assertEqual(code, 200, payload)
            self.assertFalse(payload["replaced_existing"])
            self.assertEqual(payload["version"], 1)

            code, payload = post("/v1/session/export",
                                 {"session_id": "ghost"})
            self.assertEqual(code, 200)
            self.assertEqual(payload["state"]["version"], 1)

            # Restoring over the live session without the explicit
            # flag is a named 409; with it, the replace is named.
            code, payload = post("/v1/session/restore",
                                 {"state": doc})
            self.assertEqual(code, 409)
            self.assertEqual(payload["session_status"], "exists")
            code, payload = post(
                "/v1/session/restore",
                {"state": doc, "replace_existing": True})
            self.assertEqual(code, 200, payload)
            self.assertTrue(payload["replaced_existing"])

            # A forged extra field in the document is refused.
            forged = copy.deepcopy(doc)
            forged["api_key"] = "sk-forged"
            code, payload = post("/v1/session/restore",
                                 {"state": forged,
                                  "replace_existing": True})
            self.assertEqual(code, 422)
            self.assertIn("api_key", payload["detail"])
        finally:
            server.stop()


if __name__ == "__main__":
    unittest.main()
