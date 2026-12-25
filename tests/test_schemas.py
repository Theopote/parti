"""Schema/preset drift guard + protocol version (increment 13).

Committed schemas/*.json and presets/*.json are generated from
Python sources; these tests fail if either side moves without the
other, which is the whole point of the export.
"""
import json
import unittest
from pathlib import Path

from parti.backend import Backend
from parti.ir import DOCUMENT_SCHEMA_VERSION
from parti.schemas import SCHEMA_VERSION, export_schemas
from parti.style import PRESETS, parse_style_dna
from parti.tools import PROTOCOL_VERSION, _dna_to_dict, envelope

ROOT = Path(__file__).resolve().parent.parent


class TestSchemaDrift(unittest.TestCase):
    def test_committed_schemas_equal_generator_output(self):
        for name, schema in export_schemas().items():
            on_disk = json.loads((ROOT / "schemas" / name)
                                 .read_text(encoding="utf-8"))
            self.assertEqual(on_disk, schema, name)

    def test_every_schema_carries_version(self):
        for name, schema in export_schemas().items():
            self.assertEqual(schema["schema_version"],
                             SCHEMA_VERSION, name)
        self.assertEqual(SCHEMA_VERSION, DOCUMENT_SCHEMA_VERSION)

    def test_style_schema_fields_match_preset_documents(self):
        schema = export_schemas()["style-dna.schema.json"]
        fields = set(schema["properties"]) - {"schema_version"}
        for dna in PRESETS.values():
            self.assertEqual(set(_dna_to_dict(dna)), fields, dna.id)

    def test_envelope_schema_matches_envelope_output(self):
        schema = export_schemas()["ws-envelope.schema.json"]
        env = envelope("EVENT", "critique_views_ready", {},
                       msg_id="m1", timestamp="t")
        self.assertEqual(set(env), set(schema["properties"]))
        self.assertEqual(env["protocol_version"], PROTOCOL_VERSION)
        self.assertEqual(
            schema["properties"]["protocol_version"]["const"],
            PROTOCOL_VERSION)


class TestPresetExport(unittest.TestCase):
    def test_committed_presets_round_trip(self):
        for preset_id, dna in PRESETS.items():
            doc = json.loads((ROOT / "presets"
                              / f"{preset_id}.json").read_text(encoding="utf-8"))
            self.assertEqual(doc["schema_version"], SCHEMA_VERSION)
            self.assertEqual(parse_style_dna(doc), dna, preset_id)

    def test_unknown_schema_version_rejected_by_name(self):
        doc = {"schema_version": "99", "id": "x", "name": "X"}
        with self.assertRaises(ValueError) as ctx:
            parse_style_dna(doc)
        self.assertIn("schema_version", str(ctx.exception))


class TestProtocolVersion(unittest.TestCase):
    def test_backend_rejects_unknown_protocol_version(self):
        resp = Backend().handle({
            "msg_id": "1", "action": "init_session",
            "protocol_version": "99",
            "payload": {"session_id": "s"}})
        self.assertEqual(resp["payload"]["status"], "rejected")
        self.assertIn("protocol_version", resp["payload"]["detail"])
        self.assertEqual(resp["protocol_version"], PROTOCOL_VERSION)


class TestEngineeringFiles(unittest.TestCase):
    def test_pyproject_zero_dependencies(self):
        text = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
        self.assertIn("dependencies = []", text)
        self.assertIn('parti = "parti.__main__:main"', text)

    def test_env_example_names_only(self):
        for line in (ROOT / ".env.example").read_text(encoding="utf-8").splitlines():
            if line.startswith("PARTI_"):
                self.assertTrue(line.endswith("="), line)

    def test_gitignore_covers_secrets_and_ue_artefacts(self):
        text = (ROOT / ".gitignore").read_text(encoding="utf-8")
        for needle in (".env", "Binaries/", "Intermediate/",
                       "Saved/", "__pycache__/"):
            self.assertIn(needle, text)


if __name__ == "__main__":
    unittest.main()
