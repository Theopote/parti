"""Style culture genes, first station: Chinese (increment 43).

Genes are design knowledge for the AI architect, distilled from
FormaCraft's Chinese building work. These tests pin: every gene is
sourced and honest about engine capability, mapped fields really
exist on StyleDNA, the doc mirrors the code, the LLM brief never
truncates silently, and preset coverage is read not assumed.
"""
import unittest
from dataclasses import replace
from pathlib import Path

from parti.style import PRESETS
from parti.style_genes import (CHINESE_GENES, GENE_SETS, StyleGene,
                               gene_brief, genes_for_dimension,
                               preset_gene_report, validate_genes)

ROOT = Path(__file__).resolve().parent.parent
DOC = (ROOT / "docs" / "style-genes" / "chinese.md").read_text(
    encoding="utf-8")


class TestChineseGenes(unittest.TestCase):
    def test_genes_validate_clean(self):
        self.assertEqual(validate_genes(CHINESE_GENES), [])
        self.assertEqual(GENE_SETS["chinese"], CHINESE_GENES)

    def test_every_dimension_covered(self):
        for dim in ("spatial", "roof", "structure", "facade",
                    "material", "ornament"):
            self.assertTrue(genes_for_dimension(CHINESE_GENES, dim),
                            dim)
        with self.assertRaises(ValueError):
            genes_for_dimension(CHINESE_GENES, "vibes")

    def test_capability_honesty(self):
        # Gaps stay gaps: corridor and painting/caisson have no
        # engine backend and must say so, with a note.
        by_id = {g.id: g for g in CHINESE_GENES}
        self.assertEqual(by_id["corridor_gallery"].capability, "gap")
        self.assertEqual(by_id["corridor_gallery"].parti_fields, ())
        self.assertEqual(by_id["painting_caisson"].capability, "gap")
        for g in CHINESE_GENES:
            if g.capability != "expressed":
                self.assertTrue(g.gap_note, g.id)
            self.assertTrue(g.sources, g.id)
            self.assertTrue(g.taboos, g.id)
            self.assertTrue(g.variants, g.id)

    def test_validation_rejects_dishonest_genes(self):
        base = CHINESE_GENES[0]
        cases = [
            replace(base, capability="gap", gap_note=""),
            replace(base, parti_fields=("no_such_field",)),
            replace(base, sources=()),
            replace(base, dimension="vibes"),
            replace(base, taboos=()),
        ]
        for bad in cases:
            self.assertTrue(validate_genes((bad,)), bad)
        dup = (base, base)
        self.assertTrue(any("duplicate" in e
                            for e in validate_genes(dup)))

    def test_doc_mirrors_code(self):
        for g in CHINESE_GENES:
            self.assertIn(g.id, DOC)
            self.assertIn(g.name_zh, DOC)
            self.assertIn(g.capability, DOC)
            for src in g.sources:
                # FormaCraft doc paths appear verbatim in the doc's
                # source section or the gene's source line.
                self.assertIn(src.split("docs/")[-1]
                              if "docs/" in src else src, DOC, src)
        # Borrowed-vs-different is stated, not implied.
        self.assertIn("借鉴 FormaCraft", DOC)
        self.assertIn("d0b90f0", DOC)
        self.assertIn("不移植格数", DOC)

    def test_brief_complete_and_honest(self):
        brief = gene_brief(CHINESE_GENES)
        for g in CHINESE_GENES:
            self.assertIn(g.id, brief)
            self.assertIn(g.taboos[0], brief)
        # Gap genes carry their engine boundary into the brief.
        self.assertIn("capability_gap", brief)
        self.assertIn("corridor_gallery", brief)

    def test_brief_budget_names_omissions(self):
        brief = gene_brief(CHINESE_GENES, max_chars=3000)
        self.assertLessEqual(len(brief), 3000)
        self.assertIn("未收录基因", brief)
        # Every omitted gene is named; none silently dropped.
        for g in CHINESE_GENES:
            self.assertIn(g.id, brief)
        with self.assertRaises(ValueError):
            gene_brief(CHINESE_GENES, max_chars=10)
        with self.assertRaises(ValueError):
            gene_brief(CHINESE_GENES, max_chars=0)

    def test_preset_coverage_read_not_assumed(self):
        report = dict((gid, (status, fields)) for gid, status, fields
                      in preset_gene_report(PRESETS["neo_chinese"],
                                            CHINESE_GENES))
        self.assertEqual(report["corridor_gallery"][0], "no_fields")
        self.assertEqual(report["roof_hierarchy"][0], "fields_set")
        self.assertIn("roof", report["roof_hierarchy"][1])
        # A plain preset sets (almost) nothing: coverage must show
        # defaults, not borrow neo_chinese's credit.
        plain = dict((gid, status) for gid, status, _f in
                     preset_gene_report(PRESETS["plain"],
                                        CHINESE_GENES))
        self.assertEqual(plain["roof_curve_eave"], "fields_default")


if __name__ == "__main__":
    unittest.main()
