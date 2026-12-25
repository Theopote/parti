"""Golden CompiledGeometry corpus (increment 22, S0/S1 prep).

Committed examples/compiled/*.json are generated from the worked
examples; these tests fail if compiler output moves without the
corpus (and its manifest hashes) moving with it, if a corpus file
is edited/truncated, or if a golden document stops passing the
consumer validation the UE side will run.
"""
import hashlib
import json
import unittest
from pathlib import Path

from parti.compiled import validate_compiled_document
from parti.golden import GOLDEN_EXAMPLES, export_golden
from parti.ir import DOCUMENT_SCHEMA_VERSION

ROOT = Path(__file__).resolve().parent.parent
CORPUS = ROOT / "examples" / "compiled"


class TestGoldenCorpus(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.expected = export_golden()

    def test_committed_files_equal_generator_output(self):
        for name, text in self.expected.items():
            self.assertEqual((CORPUS / name).read_text(encoding="utf-8"), text, name)

    def test_no_stale_files_in_corpus(self):
        on_disk = {p.name for p in CORPUS.glob("*.json")}
        self.assertEqual(on_disk, set(self.expected))

    def test_every_golden_document_validates_clean(self):
        for name in GOLDEN_EXAMPLES:
            doc = json.loads((CORPUS / f"{name}.json").read_text(encoding="utf-8"))
            self.assertEqual(validate_compiled_document(doc), [], name)

    def test_manifest_hashes_and_counts_recount(self):
        manifest = json.loads((CORPUS / "manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["schema_version"],
                         DOCUMENT_SCHEMA_VERSION)
        self.assertEqual(set(manifest["documents"]),
                         set(GOLDEN_EXAMPLES))
        for name, entry in manifest["documents"].items():
            raw = (CORPUS / entry["file"]).read_bytes()
            self.assertEqual(hashlib.sha256(raw).hexdigest(),
                             entry["sha256"], name)
            self.assertEqual(len(raw), entry["bytes"], name)
            doc = json.loads(raw)
            self.assertEqual(len(doc["vertices_cm"]),
                             entry["vertex_count"], name)
            self.assertEqual(len(doc["faces"]),
                             entry["face_count"], name)
            self.assertEqual(doc["metrics"]["element_counts"],
                             entry["element_counts"], name)
            self.assertEqual(len(doc["degradations"]),
                             entry["degradation_count"], name)

    def test_corpus_covers_stair_and_interior_door_kinds(self):
        # The corpus is only useful to the consumer if the hard
        # kinds are actually in it: office2 carries the stair,
        # every example carries interior door leaves.
        manifest = json.loads((CORPUS / "manifest.json").read_text(encoding="utf-8"))
        office2 = manifest["documents"]["office2"]["element_counts"]
        self.assertGreater(office2.get("stair_step", 0), 0)
        self.assertGreater(office2.get("stair_landing", 0), 0)
        for name, entry in manifest["documents"].items():
            self.assertGreater(
                entry["element_counts"].get("interior_door_leaf", 0),
                0, name)


if __name__ == "__main__":
    unittest.main()
