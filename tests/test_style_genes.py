"""Style culture genes: Chinese (43), Kyoto machiya (46),
classical (47), ando_concrete (48),
mediterranean_villa (49),
nordic_timber (50),
high_tech (51),
islamic_courtyard (69, WP-8),
gothic_stone (70, WP-8),
southeast_asian_tropical (71, WP-8),
art_deco_tower (72, WP-8),
brutalist_monolith (73, WP-8).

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
from parti.style_genes import (ANDO_CONCRETE_GENES,
                               MEDITERRANEAN_VILLA_GENES,
                               NORDIC_TIMBER_GENES,
                               HIGH_TECH_GENES,
                               ISLAMIC_COURTYARD_GENES,
                               GOTHIC_STONE_GENES,
                               SOUTHEAST_ASIAN_TROPICAL_GENES,
                               ART_DECO_TOWER_GENES,
                               BRUTALIST_MONOLITH_GENES,
                               CHINESE_GENES, CLASSICAL_GENES,
                               GENE_SETS,
                               KYOTO_MACHIYA_GENES, STYLE_GENE_SETS,
                               StyleGene, gene_brief,
                               gene_brief_for_style,
                               genes_for_dimension, genes_for_style,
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
        # Increment 77: corridor gallery is partial now (declared
        # gallery_depth_m emits a ground gallery); painting/
        # caisson stays a gap with no backend.
        by_id = {g.id: g for g in CHINESE_GENES}
        self.assertEqual(by_id["corridor_gallery"].capability,
                         "partial")
        self.assertEqual(by_id["corridor_gallery"].parti_fields,
                         ("gallery_depth_m",))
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
        self.assertEqual(report["corridor_gallery"][0], "fields_set")
        self.assertEqual(report["roof_hierarchy"][0], "fields_set")
        self.assertIn("roof", report["roof_hierarchy"][1])
        # A plain preset sets (almost) nothing: coverage must show
        # defaults, not borrow neo_chinese's credit.
        plain = dict((gid, status) for gid, status, _f in
                     preset_gene_report(PRESETS["plain"],
                                        CHINESE_GENES))
        self.assertEqual(plain["roof_curve_eave"], "fields_default")


KYOTO_DOC = (ROOT / "docs" / "style-genes" /
             "kyoto-machiya.md").read_text(encoding="utf-8")


class TestKyotoMachiyaGenes(unittest.TestCase):
    """Second station (increment 46) + gene_brief wired into the
    LLM prompt: genes are knowledge the AI architect consults,
    recorded in the decision, never borrowed across styles."""

    def test_genes_validate_and_cover_dimensions(self):
        self.assertEqual(validate_genes(KYOTO_MACHIYA_GENES), [])
        self.assertEqual(GENE_SETS["kyoto_machiya"],
                         KYOTO_MACHIYA_GENES)
        self.assertEqual(len(KYOTO_MACHIYA_GENES), 12)
        for dim in ("spatial", "roof", "structure", "facade",
                    "material", "ornament"):
            self.assertTrue(
                genes_for_dimension(KYOTO_MACHIYA_GENES, dim), dim)

    def test_capability_honesty(self):
        by_id = {g.id: g for g in KYOTO_MACHIYA_GENES}
        for gid in ("tori_niwa", "tsuboniwa", "shoji_fusuma"):
            self.assertEqual(by_id[gid].capability, "gap", gid)
            self.assertEqual(by_id[gid].parti_fields, (), gid)
        counts = {}
        for g in KYOTO_MACHIYA_GENES:
            counts[g.capability] = counts.get(g.capability, 0) + 1
            self.assertTrue(g.sources and g.taboos and g.variants,
                            g.id)
        self.assertEqual(counts,
                         {"expressed": 1, "partial": 8, "gap": 3})

    def test_doc_mirrors_code(self):
        for g in KYOTO_MACHIYA_GENES:
            self.assertIn(g.id, KYOTO_DOC)
            self.assertIn(g.name_zh, KYOTO_DOC)
            self.assertIn(g.capability, KYOTO_DOC)
        self.assertIn("gene_brief", KYOTO_DOC)
        self.assertIn("capability_gap", KYOTO_DOC)

    def test_preset_coverage_read_not_assumed(self):
        report = dict((gid, status) for gid, status, _f in
                      preset_gene_report(PRESETS["kyoto_machiya"],
                                         KYOTO_MACHIYA_GENES))
        self.assertEqual(report["koshi_lattice"], "fields_set")
        self.assertEqual(report["tsuboniwa"], "no_fields")
        plain = dict((gid, status) for gid, status, _f in
                     preset_gene_report(PRESETS["plain"],
                                        KYOTO_MACHIYA_GENES))
        self.assertEqual(plain["koshi_lattice"], "fields_default")

    def test_style_mapping_never_borrows(self):
        self.assertEqual(genes_for_style("neo_chinese"),
                         CHINESE_GENES)
        self.assertEqual(genes_for_style("kyoto_machiya"),
                         KYOTO_MACHIYA_GENES)
        # Styles without a gene set get None, not another style's.
        for style_id in ("plain",
                         "no_such_style"):
            self.assertIsNone(genes_for_style(style_id), style_id)
            self.assertIsNone(gene_brief_for_style(style_id),
                              style_id)
        brief, count, name = gene_brief_for_style("kyoto_machiya")
        self.assertEqual((count, name), (12, "kyoto_machiya"))
        for g in KYOTO_MACHIYA_GENES:
            self.assertIn(g.id, brief)
        # inc.73: brutalist_monolith joins (WP-8 complete).
        self.assertEqual(set(STYLE_GENE_SETS),
                         {"neo_chinese", "kyoto_machiya",
                          "classical", "ando_concrete",
                          "mediterranean_villa",
                          "nordic_timber", "high_tech",
                          "islamic_courtyard", "gothic_stone",
                          "southeast_asian_tropical",
                          "art_deco_tower",
                          "brutalist_monolith"})

    def test_brief_injected_into_llm_messages(self):
        from parti.llm import build_messages
        brief, _count, _name = gene_brief_for_style("kyoto_machiya")
        msgs = build_messages("京都町家茶室", style_context=brief)
        self.assertIn("tsuboniwa", msgs[0]["content"])
        self.assertIn("capability_gaps", msgs[0]["content"])
        self.assertEqual(msgs[1]["content"], "京都町家茶室")
        # No context: prompt unchanged, no gene text leaks in.
        plain = build_messages("京都町家茶室")
        self.assertNotIn("tsuboniwa", plain[0]["content"])
        # Empty context refused by name, not silently dropped.
        with self.assertRaises(ValueError):
            build_messages("x", style_context="  ")

    def test_session_records_genes_consulted(self):
        from unittest import mock
        import parti.architect_agent as agent
        from parti.architect_agent import (ArchitectSession,
                                          DesignBrief)
        from parti.examples import house
        from parti.ir import Program, Site
        base = house()
        llm_prog = Program(
            building_type=base.building_type, rooms=list(base.rooms),
            site=Site(width_m=14.0, depth_m=12.0, max_floors=1),
            corridor_width_m=base.corridor_width_m,
            stair_core=base.stair_core)
        captured = {}

        def fake_translate(prompt, style_context=None,
                           site_strategy_context=None,
                           iteration_context=None,
                 parti_decision_context=None):  # inc.169
            captured["style_context"] = style_context
            # Increment 91: no site_context in this brief, so no
            # site-strategy brief may be sent (None, not invented).
            captured["site_strategy_context"] = (
                site_strategy_context)
            # Increment 92: first design in the session, so no
            # iteration context may be sent either.
            captured["iteration_context"] = iteration_context
            return llm_prog, []

        s = ArchitectSession("genes")
        with mock.patch.object(agent, "translate_description",
                               fake_translate):
            r = s.design(DesignBrief(
                prompt="京都町家住宅", use_llm=True,
                site_width_m=14.0, site_depth_m=12.0, max_floors=1))
        # Increment 89 changed this assertion's meaning: the
        # prompt now carries the intent-retrieved subset, not the
        # whole set. For the generic prompt 京都町家住宅 koshi is
        # withheld -- but named as withheld in the brief and on
        # the decision record, never dropped silently. (An intent
        # naming 格子/隐私 pulls koshi in; see
        # tests/test_gene_retrieval.py.)
        self.assertIn("未入选", captured["style_context"])
        self.assertIsNone(captured["iteration_context"])
        self.assertIn("koshi_lattice",
                      r.decision.gene_selection["not_selected_ids"])
        self.assertTrue(any("style genes: kyoto_machiya" in a
                            and "intent-retrieved subset" in a
                            for a in r.decision.assumptions))
        # Style without genes: named, and no context sent.
        captured.clear()
        with mock.patch.object(agent, "translate_description",
                               fake_translate):
            r2 = s.design(DesignBrief(
                prompt="普通住宅", use_llm=True,
                preferred_style="plain",
                site_width_m=14.0, site_depth_m=12.0, max_floors=1))
        self.assertIsNone(captured["style_context"])
        self.assertIsNone(captured["site_strategy_context"])
        self.assertTrue(any("no gene set yet" in a
                            for a in r2.decision.assumptions))


CLASSICAL_DOC = (ROOT / "docs" / "style-genes" /
                 "classical.md").read_text(encoding="utf-8")


class TestClassicalGenes(unittest.TestCase):
    """Third station (increment 47): classical genes, with the
    preset's unsupported_traits mirrored as named gap genes."""

    def test_genes_validate_and_cover_dimensions(self):
        self.assertEqual(validate_genes(CLASSICAL_GENES), [])
        self.assertEqual(GENE_SETS["classical"], CLASSICAL_GENES)
        self.assertEqual(len(CLASSICAL_GENES), 12)
        for dim in ("spatial", "roof", "structure", "facade",
                    "material", "ornament"):
            self.assertTrue(
                genes_for_dimension(CLASSICAL_GENES, dim), dim)

    def test_capability_honesty(self):
        by_id = {g.id: g for g in CLASSICAL_GENES}
        for gid in ("harmonic_room_ratios", "column_orders",
                    "pediment_portico", "rusticated_base"):
            self.assertEqual(by_id[gid].capability, "gap", gid)
            self.assertTrue(by_id[gid].gap_note, gid)
        counts = {}
        for g in CLASSICAL_GENES:
            counts[g.capability] = counts.get(g.capability, 0) + 1
            self.assertTrue(g.sources and g.taboos and g.variants,
                            g.id)
        self.assertEqual(counts,
                         {"expressed": 1, "partial": 7, "gap": 4})
        # The preset's unsupported traits are exactly named gaps,
        # not free-floating strings.
        traits = PRESETS["classical"].unsupported_traits
        self.assertEqual(set(traits),
                         {"column orders", "rusticated base"})
        for trait, gid in (("column orders", "column_orders"),
                           ("rusticated base", "rusticated_base")):
            self.assertIn(trait, by_id[gid].gap_note)

    def test_doc_mirrors_code(self):
        for g in CLASSICAL_GENES:
            self.assertIn(g.id, CLASSICAL_DOC)
            self.assertIn(g.name_zh, CLASSICAL_DOC)
            self.assertIn(g.capability, CLASSICAL_DOC)
        # Treatise-vs-archaeology distinction is stated, not implied.
        self.assertIn("5.5D", CLASSICAL_DOC)
        self.assertIn("capability_gap", CLASSICAL_DOC)

    def test_preset_coverage_and_brief(self):
        report = dict((gid, status) for gid, status, _f in
                      preset_gene_report(PRESETS["classical"],
                                         CLASSICAL_GENES))
        self.assertEqual(report["tripartite_piano_nobile"],
                         "fields_set")
        self.assertEqual(report["harmonic_room_ratios"], "no_fields")
        plain = dict((gid, status) for gid, status, _f in
                     preset_gene_report(PRESETS["plain"],
                                        CLASSICAL_GENES))
        self.assertEqual(plain["tripartite_piano_nobile"],
                         "fields_default")
        self.assertEqual(genes_for_style("classical"),
                         CLASSICAL_GENES)
        brief, count, name = gene_brief_for_style("classical")
        self.assertEqual((count, name), (12, "classical"))
        for g in CLASSICAL_GENES:
            self.assertIn(g.id, brief)


ANDO_DOC = (ROOT / "docs" / "style-genes" /
            "ando-concrete.md").read_text(encoding="utf-8")


class TestAndoConcreteGenes(unittest.TestCase):
    """Fourth station (increment 48): exposed-concrete genes,
    with the preset's unsupported_traits mirrored as named gaps
    and the comfort/thermal costs stated, not romanticised."""

    def test_genes_validate_and_cover_dimensions(self):
        self.assertEqual(validate_genes(ANDO_CONCRETE_GENES), [])
        self.assertEqual(GENE_SETS["ando_concrete"],
                         ANDO_CONCRETE_GENES)
        self.assertEqual(len(ANDO_CONCRETE_GENES), 12)
        for dim in ("spatial", "roof", "structure", "facade",
                    "material", "ornament"):
            self.assertTrue(
                genes_for_dimension(ANDO_CONCRETE_GENES, dim), dim)

    def test_capability_honesty(self):
        by_id = {g.id: g for g in ANDO_CONCRETE_GENES}
        for gid in ("sequence_compression_release",
                    "formwork_tiehole_grid", "frameless_glass",
                    "geometric_motif_voids", "nature_water_sky"):
            self.assertEqual(by_id[gid].capability, "gap", gid)
            self.assertTrue(by_id[gid].gap_note, gid)
        counts = {}
        for g in ANDO_CONCRETE_GENES:
            counts[g.capability] = counts.get(g.capability, 0) + 1
            self.assertTrue(g.sources and g.taboos and g.variants,
                            g.id)
        self.assertEqual(counts,
                         {"expressed": 1, "partial": 6, "gap": 5})
        traits = PRESETS["ando_concrete"].unsupported_traits
        self.assertEqual(set(traits),
                         {"formwork tie-hole grid",
                          "frameless glass detail",
                          "geometric motif voids"})
        for trait, gid in (
                ("formwork tie-hole grid", "formwork_tiehole_grid"),
                ("frameless glass detail", "frameless_glass"),
                ("geometric motif voids", "geometric_motif_voids")):
            self.assertIn(trait, by_id[gid].gap_note)
        # Costs are named in the genes, not left as praise.
        self.assertIn("不便", by_id["enclosed_courtyard_void"]
                      .principle + "".join(
                          by_id["enclosed_courtyard_void"].taboos))
        self.assertIn("热工", "".join(
            by_id["wall_as_structure"].guidance))

    def test_doc_mirrors_code(self):
        for g in ANDO_CONCRETE_GENES:
            self.assertIn(g.id, ANDO_DOC)
            self.assertIn(g.name_zh, ANDO_DOC)
            self.assertIn(g.capability, ANDO_DOC)
        self.assertIn("1.8", ANDO_DOC)
        self.assertIn("capability_gap", ANDO_DOC)
        self.assertIn("不代表其背书", ANDO_DOC)

    def test_preset_coverage_and_brief(self):
        report = dict((gid, status) for gid, status, _f in
                      preset_gene_report(
                          PRESETS["ando_concrete"],
                          ANDO_CONCRETE_GENES))
        self.assertEqual(report["formwork_tiehole_grid"],
                         "fields_set")
        self.assertEqual(report["sequence_compression_release"],
                         "no_fields")
        plain = dict((gid, status) for gid, status, _f in
                     preset_gene_report(PRESETS["plain"],
                                        ANDO_CONCRETE_GENES))
        self.assertEqual(plain["formwork_tiehole_grid"],
                         "fields_default")
        self.assertEqual(genes_for_style("ando_concrete"),
                         ANDO_CONCRETE_GENES)
        brief, count, name = gene_brief_for_style("ando_concrete")
        self.assertEqual((count, name), (12, "ando_concrete"))
        for g in ANDO_CONCRETE_GENES:
            self.assertIn(g.id, brief)


MED_DOC = (ROOT / "docs" / "style-genes" /
           "mediterranean-villa.md").read_text(encoding="utf-8")


class TestMediterraneanVillaGenes(unittest.TestCase):
    """Fifth station (increment 49): Mediterranean/Tuscan genes.
    The basin is not one style, thermal mass buys time rather
    than making cold, and the preset's one unsupported trait is
    mirrored as a named gap beside four newly named ones."""

    def test_genes_validate_and_cover_dimensions(self):
        self.assertEqual(validate_genes(MEDITERRANEAN_VILLA_GENES),
                         [])
        self.assertEqual(GENE_SETS["mediterranean_villa"],
                         MEDITERRANEAN_VILLA_GENES)
        self.assertEqual(len(MEDITERRANEAN_VILLA_GENES), 12)
        for dim in ("spatial", "roof", "structure", "facade",
                    "material", "ornament"):
            self.assertTrue(genes_for_dimension(
                MEDITERRANEAN_VILLA_GENES, dim), dim)

    def test_capability_honesty(self):
        by_id = {g.id: g for g in MEDITERRANEAN_VILLA_GENES}
        # Increment 68: loggia_threshold gap -> partial (recessed
        # loggia geometry landed); the rest stay gaps.
        self.assertEqual(by_id["loggia_threshold"].capability,
                         "partial")
        self.assertTrue(by_id["loggia_threshold"].gap_note)
        for gid in ("juliet_balconies_iron",
                    "external_stair_dovecote", "pergola_vine_shade"):
            self.assertEqual(by_id[gid].capability, "gap", gid)
            self.assertTrue(by_id[gid].gap_note, gid)
        counts = {}
        for g in MEDITERRANEAN_VILLA_GENES:
            counts[g.capability] = counts.get(g.capability, 0) + 1
            self.assertTrue(g.sources and g.taboos and g.variants,
                            g.id)
        self.assertEqual(counts,
                         {"expressed": 1, "partial": 8, "gap": 3})
        traits = PRESETS["mediterranean_villa"].unsupported_traits
        self.assertEqual(set(traits),
                         {"wrought iron juliet balconies"})
        self.assertIn("wrought iron juliet balconies",
                      by_id["juliet_balconies_iron"].gap_note)
        # Thermal mass is stated with its limit, not as praise.
        self.assertIn("不制冷只买时间",
                      by_id["thick_masonry_thermal_mass"].principle)
        self.assertIn("假百叶", "".join(
            by_id["small_deep_openings"].taboos))

    def test_doc_mirrors_code(self):
        for g in MEDITERRANEAN_VILLA_GENES:
            self.assertIn(g.id, MED_DOC)
            self.assertIn(g.name_zh, MED_DOC)
            self.assertIn(g.capability, MED_DOC)
        self.assertIn("capability_gap", MED_DOC)
        self.assertIn("海盆不是一种风格", MED_DOC)

    def test_preset_coverage_and_brief(self):
        report = dict((gid, status) for gid, status, _f in
                      preset_gene_report(
                          PRESETS["mediterranean_villa"],
                          MEDITERRANEAN_VILLA_GENES))
        self.assertEqual(report["small_deep_openings"],
                         "fields_set")
        self.assertEqual(report["juliet_balconies_iron"],
                         "fields_set")
        plain = dict((gid, status) for gid, status, _f in
                     preset_gene_report(PRESETS["plain"],
                                        MEDITERRANEAN_VILLA_GENES))
        self.assertEqual(plain["small_deep_openings"],
                         "fields_default")
        self.assertEqual(genes_for_style("mediterranean_villa"),
                         MEDITERRANEAN_VILLA_GENES)
        brief, count, name = gene_brief_for_style(
            "mediterranean_villa")
        self.assertEqual((count, name), (12, "mediterranean_villa"))
        for g in MEDITERRANEAN_VILLA_GENES:
            self.assertIn(g.id, brief)


NORDIC_DOC = (ROOT / "docs" / "style-genes" /
              "nordic-timber.md").read_text(encoding="utf-8")


class TestNordicTimberGenes(unittest.TestCase):
    """Sixth station (increment 50): Nordic timber genes.
    The North is not one style (and not an Alpine chalet), the
    preset's one unsupported trait is mirrored as a named gap
    beside four newly named ones, and two preset holes (no
    orientation WWR, zero plinth) are named, not hidden."""

    def test_genes_validate_and_cover_dimensions(self):
        self.assertEqual(validate_genes(NORDIC_TIMBER_GENES), [])
        self.assertEqual(GENE_SETS["nordic_timber"],
                         NORDIC_TIMBER_GENES)
        self.assertEqual(len(NORDIC_TIMBER_GENES), 12)
        for dim in ("spatial", "roof", "structure", "facade",
                    "material", "ornament"):
            self.assertTrue(genes_for_dimension(
                NORDIC_TIMBER_GENES, dim), dim)

    def test_capability_honesty(self):
        by_id = {g.id: g for g in NORDIC_TIMBER_GENES}
        for gid in ("tun_farmstead_cluster",
                    "entry_airlock_sauna", "turf_birchbark_roof",
                    "laft_log_walls", "vertical_board_rhythm"):
            self.assertEqual(by_id[gid].capability, "gap", gid)
            self.assertTrue(by_id[gid].gap_note, gid)
        counts = {}
        for g in NORDIC_TIMBER_GENES:
            counts[g.capability] = counts.get(g.capability, 0) + 1
            self.assertTrue(g.sources and g.taboos and g.variants,
                            g.id)
        self.assertEqual(counts,
                         {"expressed": 1, "partial": 6, "gap": 5})
        traits = PRESETS["nordic_timber"].unsupported_traits
        self.assertEqual(set(traits), {"vertical board rhythm"})
        self.assertIn("vertical board rhythm",
                      by_id["vertical_board_rhythm"].gap_note)
        # Turf roof states its load; Falu red its industrial
        # origin; neither is sold as rustic magic.
        self.assertIn("250kg/m²",
                      by_id["turf_birchbark_roof"].principle)
        self.assertIn("副产品",
                      by_id["falu_red_weathering_wood"].principle)
        self.assertIn("chalet", "".join(
            by_id["steep_snow_gable"].taboos))

    def test_preset_holes_filled_increment52(self):
        # Station 6 named two holes; increment 52 fills them
        # with magnitude values. Capability stays partial:
        # no daylight simulation, no plinth geometry.
        dna = PRESETS["nordic_timber"]
        self.assertEqual(dna.wwr_map(),
                         {"east": 0.28, "north": 0.15,
                          "south": 0.42, "west": 0.30})
        self.assertAlmostEqual(
            sum(dna.wwr_map().values()) / 4, 0.2875)
        self.assertEqual(dna.base_plinth_height_m, 0.45)
        by_id = {g.id: g for g in NORDIC_TIMBER_GENES}
        for gid in ("low_sun_south_light",
                    "raised_stone_plinth"):
            self.assertIn("增量 52", by_id[gid].gap_note)
            self.assertEqual(by_id[gid].capability, "partial")

    def test_doc_mirrors_code(self):
        for g in NORDIC_TIMBER_GENES:
            self.assertIn(g.id, NORDIC_DOC)
            self.assertIn(g.name_zh, NORDIC_DOC)
            self.assertIn(g.capability, NORDIC_DOC)
        self.assertIn("capability_gap", NORDIC_DOC)
        self.assertIn("「北欧」不是一种风格", NORDIC_DOC)

    def test_preset_coverage_and_brief(self):
        report = dict((gid, status) for gid, status, _f in
                      preset_gene_report(PRESETS["nordic_timber"],
                                         NORDIC_TIMBER_GENES))
        self.assertEqual(report["small_paned_deep_windows"],
                         "fields_set")
        self.assertEqual(report["entry_airlock_sauna"],
                         "no_fields")
        self.assertEqual(report["tun_farmstead_cluster"],
                         "fields_default")
        plain = dict((gid, status) for gid, status, _f in
                     preset_gene_report(PRESETS["plain"],
                                        NORDIC_TIMBER_GENES))
        self.assertEqual(plain["small_paned_deep_windows"],
                         "fields_default")
        self.assertEqual(genes_for_style("nordic_timber"),
                         NORDIC_TIMBER_GENES)
        brief, count, name = gene_brief_for_style("nordic_timber")
        self.assertEqual((count, name), (12, "nordic_timber"))
        for g in NORDIC_TIMBER_GENES:
            self.assertIn(g.id, brief)


HIGH_TECH_DOC = (ROOT / "docs" / "style-genes" /
                 "high-tech.md").read_text(encoding="utf-8")


class TestHighTechGenes(unittest.TestCase):
    """Seventh station (increment 51): high-tech genes, the
    last preset station. The preset's three unsupported traits
    are mirrored as named gaps beside two newly named ones
    (diagrid shell, environmental skin), and three preset
    holes (no orientation WWR, no shading, no panel module)
    are named, not hidden. Maintenance/energy costs are
    stated, not romanticised."""

    def test_genes_validate_and_cover_dimensions(self):
        self.assertEqual(validate_genes(HIGH_TECH_GENES), [])
        self.assertEqual(GENE_SETS["high_tech"], HIGH_TECH_GENES)
        self.assertEqual(len(HIGH_TECH_GENES), 12)
        for dim in ("spatial", "roof", "structure", "facade",
                    "material", "ornament"):
            self.assertTrue(genes_for_dimension(
                HIGH_TECH_GENES, dim), dim)
        # Every non-plain preset now has a gene set; plain
        # still borrows nothing.
        self.assertEqual(set(STYLE_GENE_SETS),
                         set(PRESETS) - {"plain"})
        self.assertIsNone(genes_for_style("plain"))

    def test_capability_honesty(self):
        by_id = {g.id: g for g in HIGH_TECH_GENES}
        # Increment 74: exposed_trusses_tie_rods gap -> partial
        # (south/north diagonal struts emitted; trusses, tie rods
        # and nodes still unbuilt, named in its gap_note).
        self.assertEqual(
            by_id["exposed_trusses_tie_rods"].capability, "partial")
        self.assertTrue(
            by_id["exposed_trusses_tie_rods"].gap_note)
        for gid in ("diagrid_perimeter_shell",
                    "services_as_facade", "environmental_skin",
                    "movement_signage_ornament"):
            self.assertEqual(by_id[gid].capability, "gap", gid)
            self.assertTrue(by_id[gid].gap_note, gid)
        counts = {}
        for g in HIGH_TECH_GENES:
            counts[g.capability] = counts.get(g.capability, 0) + 1
            self.assertTrue(g.sources and g.taboos and g.variants,
                            g.id)
        self.assertEqual(counts,
                         {"expressed": 1, "partial": 7, "gap": 4})
        traits = PRESETS["high_tech"].unsupported_traits
        self.assertEqual(set(traits),
                         {"exposed trusses / tie rods",
                          "services as facade composition",
                          "signage mount points"})
        for trait, gid in (
                ("exposed trusses / tie rods",
                 "exposed_trusses_tie_rods"),
                ("services as facade composition",
                 "services_as_facade"),
                ("signage mount points",
                 "movement_signage_ornament")):
            self.assertIn(trait, by_id[gid].gap_note)
        # Newly named gaps say the preset never declared them.
        for gid in ("diagrid_perimeter_shell",
                    "environmental_skin"):
            self.assertIn("新照出", by_id[gid].gap_note)
        # Costs stated: renovation energy target with its
        # source口径; increment 74 diagonal struts are emitted
        # but guidance still forbids claiming trusses/load.
        self.assertIn("40%",
                      by_id["environmental_skin"].principle)
        self.assertIn("不得宣称", "".join(
            by_id["exposed_trusses_tie_rods"].guidance))

    def test_preset_holes_filled_increment52(self):
        # Station 7 named three holes; increment 52 fills
        # them. Mean WWR stays 0.55; environmental skin
        # stays gap (no double skin / simulation).
        dna = PRESETS["high_tech"]
        self.assertEqual(dna.window_ratio_target, 0.55)
        self.assertEqual(dna.wwr_map(),
                         {"east": 0.55, "north": 0.65,
                          "south": 0.60, "west": 0.40})
        self.assertAlmostEqual(
            sum(dna.wwr_map().values()) / 4, 0.55)
        self.assertEqual(dna.shading_type, "horizontal_fins")
        self.assertEqual(dna.shading_depth_m, 0.45)
        self.assertEqual(dna.panel_joint_module_m, 1.5)
        self.assertIn(dna.panel_joint_module_m,
                      dna.window_widths_m)
        by_id = {g.id: g for g in HIGH_TECH_GENES}
        self.assertIn("增量 52",
                      by_id["environmental_skin"].gap_note)
        self.assertEqual(by_id["environmental_skin"].capability,
                         "gap")
        self.assertIn("增量 52",
                      by_id["industrial_kit_of_parts"].gap_note)

    def test_doc_mirrors_code(self):
        for g in HIGH_TECH_GENES:
            self.assertIn(g.id, HIGH_TECH_DOC)
            self.assertIn(g.name_zh, HIGH_TECH_DOC)
            self.assertIn(g.capability, HIGH_TECH_DOC)
        self.assertIn("capability_gap", HIGH_TECH_DOC)
        self.assertIn("「高技派」不是一种风格", HIGH_TECH_DOC)

    def test_preset_coverage_and_brief(self):
        report = dict((gid, status) for gid, status, _f in
                      preset_gene_report(PRESETS["high_tech"],
                                         HIGH_TECH_GENES))
        self.assertEqual(report["large_glazed_openings"],
                         "fields_set")
        plain = dict((gid, status) for gid, status, _f in
                     preset_gene_report(PRESETS["plain"],
                                        HIGH_TECH_GENES))
        self.assertEqual(plain["large_glazed_openings"],
                         "fields_default")
        self.assertEqual(genes_for_style("high_tech"),
                         HIGH_TECH_GENES)
        brief, count, name = gene_brief_for_style("high_tech")
        self.assertEqual((count, name), (12, "high_tech"))
        for g in HIGH_TECH_GENES:
            self.assertIn(g.id, brief)

ISL_DOC = (ROOT / "docs" / "style-genes" /
           "islamic-courtyard.md").read_text(encoding="utf-8")


class TestIslamicCourtyardGenes(unittest.TestCase):
    """Eighth station (increment 69, WP-8 first new tradition):
    preset + 12 genes reusing landed pointed-arch/loggia
    geometry; dome/pishtaq/girih/muqarnas stay named gaps and
    mashrabiya is declared, not faked."""

    def test_genes_validate_and_cover_dimensions(self):
        self.assertEqual(validate_genes(ISLAMIC_COURTYARD_GENES),
                         [])
        self.assertEqual(GENE_SETS["islamic_courtyard"],
                         ISLAMIC_COURTYARD_GENES)
        self.assertEqual(len(ISLAMIC_COURTYARD_GENES), 12)
        for dim in ("spatial", "roof", "structure", "facade",
                    "material", "ornament"):
            self.assertTrue(genes_for_dimension(
                ISLAMIC_COURTYARD_GENES, dim), dim)
        self.assertEqual(set(STYLE_GENE_SETS),
                         set(PRESETS) - {"plain"})

    def test_capability_honesty_wp8_bar(self):
        by_id = {g.id: g for g in ISLAMIC_COURTYARD_GENES}
        counts = {}
        for g in ISLAMIC_COURTYARD_GENES:
            counts[g.capability] = counts.get(g.capability, 0) + 1
            self.assertTrue(g.sources and g.taboos and g.variants,
                            g.id)
            if g.capability != "expressed":
                self.assertTrue(g.gap_note, g.id)
        self.assertEqual(counts,
                         {"expressed": 1, "partial": 8, "gap": 3})
        # WP-8 acceptance: expressed+partial >= 75%.
        self.assertGreaterEqual(
            (counts["expressed"] + counts["partial"]) / 12, 0.75)
        traits = PRESETS["islamic_courtyard"].unsupported_traits
        self.assertEqual(set(traits),
                         {"dome on squinches",
                          "pishtaq portal frame",
                          "girih geometric tilework",
                          "muqarnas vaulting"})
        for trait, gid in (
                ("dome on squinches", "dome_on_squinches"),
                ("pishtaq portal frame", "pishtaq_portal"),
                ("girih geometric tilework",
                 "girih_muqarnas_ornament"),
                ("muqarnas vaulting", "girih_muqarnas_ornament")):
            self.assertIn(trait, by_id[gid].gap_note)
        # Mashrabiya: flat slat grid since increment 75; the
        # projecting bay and density gradient stay named gaps.
        self.assertIn("凸窗体量",
                      by_id["mashrabiya_screen"].gap_note)
        self.assertIn("不制冷只买时间",
                      by_id["thick_masonry_thermal_mass"].principle)

    def test_preset_reuses_landed_geometry(self):
        dna = PRESETS["islamic_courtyard"]
        self.assertEqual(dna.validate(), [])
        self.assertEqual(dna.opening_shape, "pointed_arch")
        self.assertGreater(dna.arch_rise_ratio, 1.0)
        self.assertEqual(dna.loggia_depth_m, 2.4)
        self.assertEqual(dna.roof, "flat")
        self.assertAlmostEqual(
            sum(dna.wwr_map().values()) / 4,
            dna.window_ratio_target)
        report = dict((gid, status) for gid, status, _f in
                      preset_gene_report(
                          dna, ISLAMIC_COURTYARD_GENES))
        for gid in ("dome_on_squinches", "pishtaq_portal",
                    "girih_muqarnas_ornament"):
            self.assertEqual(report[gid], "no_fields", gid)
        self.assertEqual(report["iwan_threshold"], "fields_set")
        brief, count, name = gene_brief_for_style(
            "islamic_courtyard")
        self.assertEqual((count, name), (12, "islamic_courtyard"))
        for g in ISLAMIC_COURTYARD_GENES:
            self.assertIn(g.id, brief)

    def test_doc_mirrors_code(self):
        for g in ISLAMIC_COURTYARD_GENES:
            self.assertIn(g.id, ISL_DOC)
            self.assertIn(g.name_zh, ISL_DOC)
            self.assertIn(g.capability, ISL_DOC)
        self.assertIn("capability_gap", ISL_DOC)

    def test_compile_emits_arch_loggia_names_gaps(self):
        from parti.form_grammar import FormNode, FormRecipe
        from parti.hybrid_compiler import \
            compile_form_recipe_hybrid
        recipe = FormRecipe(
            name="islamic_probe", style_id="islamic_courtyard",
            nodes=[FormNode(id="main", op="base_mass", role="main",
                            x_m=0.0, y_m=0.0, z_m=0.0, w_m=15.0,
                            d_m=10.0, h_m=9.9, floors=3)])
        scene = compile_form_recipe_hybrid(recipe)
        ids = [f.semantic_id for sh in scene.shells
               for f in sh.faces]
        self.assertTrue(any("loggia_floor" in i for i in ids))
        self.assertTrue(any(
            i.kit_tag == "window_pointed_arch"
            for i in scene.instances))
        details = " ".join(d.detail for d in scene.degradations)
        for phrase in ("dome on squinches", "pishtaq portal",
                       "girih geometric", "muqarnas",
                       "perforated_screen"):
            self.assertIn(phrase, details)


GOT_DOC = (ROOT / "docs" / "style-genes" /
           "gothic-stone.md").read_text(encoding="utf-8")


class TestGothicStoneGenes(unittest.TestCase):
    """Ninth station (increment 70, WP-8 second tradition):
    preset + 12 genes reusing pointed-arch/rhythm/steep-roof
    geometry; flying buttress, rib vault and spire stay named
    gaps, tracery is declared by density, not faked."""

    def test_genes_validate_and_cover_dimensions(self):
        self.assertEqual(validate_genes(GOTHIC_STONE_GENES), [])
        self.assertEqual(GENE_SETS["gothic_stone"],
                         GOTHIC_STONE_GENES)
        self.assertEqual(len(GOTHIC_STONE_GENES), 12)
        for dim in ("spatial", "roof", "structure", "facade",
                    "material", "ornament"):
            self.assertTrue(genes_for_dimension(
                GOTHIC_STONE_GENES, dim), dim)
        self.assertEqual(set(STYLE_GENE_SETS),
                         set(PRESETS) - {"plain"})

    def test_capability_honesty_wp8_bar(self):
        by_id = {g.id: g for g in GOTHIC_STONE_GENES}
        counts = {}
        for g in GOTHIC_STONE_GENES:
            counts[g.capability] = counts.get(g.capability, 0) + 1
            self.assertTrue(g.sources and g.taboos and g.variants,
                            g.id)
            if g.capability != "expressed":
                self.assertTrue(g.gap_note, g.id)
        self.assertEqual(counts,
                         {"expressed": 2, "partial": 7, "gap": 3})
        self.assertGreaterEqual(
            (counts["expressed"] + counts["partial"]) / 12, 0.75)
        traits = PRESETS["gothic_stone"].unsupported_traits
        self.assertEqual(set(traits),
                         {"flying buttresses",
                          "ribbed stone vault",
                          "spire and pinnacles"})
        for trait, gid in (
                ("flying buttresses", "flying_buttress"),
                ("ribbed stone vault", "ribbed_vault_bay"),
                ("spire and pinnacles", "spire_and_pinnacles")):
            self.assertIn(trait, by_id[gid].gap_note)
            self.assertEqual(by_id[gid].parti_fields, ())
        # Tracery: density declared, no stone-bar geometry.
        self.assertIn("无窗棂", by_id["tracery_and_rose_window"]
                      .gap_note)
        self.assertIn("不被结构叙事吞掉", GOT_DOC)

    def test_preset_reuses_landed_geometry(self):
        dna = PRESETS["gothic_stone"]
        self.assertEqual(dna.validate(), [])
        self.assertEqual(dna.opening_shape, "pointed_arch")
        self.assertGreater(dna.arch_rise_ratio, 1.0)
        self.assertEqual(dna.roof, "gable")
        self.assertGreaterEqual(dna.roof_pitch_deg, 50.0)
        self.assertEqual(dna.rhythm_pattern, "A-B-A-B-A")
        self.assertAlmostEqual(
            sum(dna.wwr_map().values()) / 4,
            dna.window_ratio_target)
        report = dict((gid, status) for gid, status, _f in
                      preset_gene_report(dna, GOTHIC_STONE_GENES))
        for gid in ("flying_buttress", "ribbed_vault_bay",
                    "spire_and_pinnacles"):
            self.assertEqual(report[gid], "no_fields", gid)
        self.assertEqual(report["bay_system_rhythm"],
                         "fields_set")
        brief, count, name = gene_brief_for_style("gothic_stone")
        self.assertEqual((count, name), (12, "gothic_stone"))
        for g in GOTHIC_STONE_GENES:
            self.assertIn(g.id, brief)

    def test_doc_mirrors_code(self):
        for g in GOTHIC_STONE_GENES:
            self.assertIn(g.id, GOT_DOC)
            self.assertIn(g.name_zh, GOT_DOC)
            self.assertIn(g.capability, GOT_DOC)
        self.assertIn("capability_gap", GOT_DOC)

    def test_compile_emits_arch_names_gaps(self):
        from parti.form_grammar import FormNode, FormRecipe
        from parti.hybrid_compiler import \
            compile_form_recipe_hybrid
        recipe = FormRecipe(
            name="gothic_probe", style_id="gothic_stone",
            nodes=[FormNode(id="main", op="base_mass", role="main",
                            x_m=0.0, y_m=0.0, z_m=0.0, w_m=18.0,
                            d_m=11.0, h_m=9.9, floors=3)])
        scene = compile_form_recipe_hybrid(recipe)
        self.assertTrue(any(
            i.kit_tag == "window_pointed_arch"
            for i in scene.instances))
        details = " ".join(d.detail for d in scene.degradations)
        for phrase in ("flying buttresses", "ribbed stone vault",
                       "spire and pinnacles"):
            self.assertIn(phrase, details)


SEA_DOC = (ROOT / "docs" / "style-genes" /
           "southeast-asian-tropical.md").read_text(
               encoding="utf-8")


class TestSoutheastAsianTropicalGenes(unittest.TestCase):
    """Tenth station (increment 71, WP-8 third tradition):
    preset + 12 genes reusing deep-eave/steep-hip/louver/raised-
    floor parameters; solid plinth never sold as open stilts,
    kerawang lattice, tiered roof and finials stay named gaps."""

    def test_genes_validate_and_cover_dimensions(self):
        self.assertEqual(
            validate_genes(SOUTHEAST_ASIAN_TROPICAL_GENES), [])
        self.assertEqual(
            GENE_SETS["southeast_asian_tropical"],
            SOUTHEAST_ASIAN_TROPICAL_GENES)
        self.assertEqual(len(SOUTHEAST_ASIAN_TROPICAL_GENES), 12)
        for dim in ("spatial", "roof", "structure", "facade",
                    "material", "ornament"):
            self.assertTrue(genes_for_dimension(
                SOUTHEAST_ASIAN_TROPICAL_GENES, dim), dim)
        self.assertEqual(set(STYLE_GENE_SETS),
                         set(PRESETS) - {"plain"})

    def test_capability_honesty_wp8_bar(self):
        by_id = {g.id: g
                 for g in SOUTHEAST_ASIAN_TROPICAL_GENES}
        counts = {}
        for g in SOUTHEAST_ASIAN_TROPICAL_GENES:
            counts[g.capability] = counts.get(g.capability, 0) + 1
            self.assertTrue(g.sources and g.taboos and g.variants,
                            g.id)
            if g.capability != "expressed":
                self.assertTrue(g.gap_note, g.id)
        self.assertEqual(counts,
                         {"expressed": 2, "partial": 7, "gap": 3})
        self.assertGreaterEqual(
            (counts["expressed"] + counts["partial"]) / 12, 0.75)
        traits = PRESETS["southeast_asian_tropical"] \
            .unsupported_traits
        self.assertEqual(set(traits),
                         {"multi-tier stacked roof layers",
                          "kerawang ventilation lattice",
                          "carved gable finials"})
        for trait, gid in (
                ("multi-tier stacked roof layers",
                 "tiered_roof_layers"),
                ("kerawang ventilation lattice",
                 "kerawang_ventilation_lattice"),
                ("carved gable finials",
                 "carved_gable_finials")):
            self.assertIn(trait, by_id[gid].gap_note)
            self.assertEqual(by_id[gid].parti_fields, ())
        # Solid plinth is not open stilts; named, not faked.
        self.assertIn("实心盒体",
                      by_id["stilt_raised_living"].gap_note)
        self.assertIn("通风格栅具名 gap",
                      by_id["kerawang_ventilation_lattice"]
                      .gap_note)
        self.assertIn("不被度假村叙事吞掉", SEA_DOC)

    def test_preset_reuses_landed_parameters(self):
        dna = PRESETS["southeast_asian_tropical"]
        self.assertEqual(dna.validate(), [])
        self.assertEqual(dna.roof, "hip")
        self.assertGreaterEqual(dna.roof_pitch_deg, 40.0)
        self.assertGreaterEqual(dna.eave_depth_m, 1.5)
        self.assertGreaterEqual(dna.base_plinth_height_m, 1.5)
        self.assertEqual(dna.shading_type,
                         "vertical_timber_louvers")
        self.assertLess(dna.wwr_map()["west"],
                        dna.wwr_map()["south"])
        self.assertAlmostEqual(
            sum(dna.wwr_map().values()) / 4,
            dna.window_ratio_target)
        report = dict((gid, status) for gid, status, _f in
                      preset_gene_report(
                          dna, SOUTHEAST_ASIAN_TROPICAL_GENES))
        for gid in ("tiered_roof_layers",
                    "kerawang_ventilation_lattice",
                    "carved_gable_finials"):
            self.assertEqual(report[gid], "no_fields", gid)
        self.assertEqual(report["deep_eave_rain_shade"],
                         "fields_set")
        brief, count, name = gene_brief_for_style(
            "southeast_asian_tropical")
        self.assertEqual((count, name),
                         (12, "southeast_asian_tropical"))
        for g in SOUTHEAST_ASIAN_TROPICAL_GENES:
            self.assertIn(g.id, brief)

    def test_doc_mirrors_code(self):
        for g in SOUTHEAST_ASIAN_TROPICAL_GENES:
            self.assertIn(g.id, SEA_DOC)
            self.assertIn(g.name_zh, SEA_DOC)
            self.assertIn(g.capability, SEA_DOC)
        self.assertIn("capability_gap", SEA_DOC)

    def test_compile_names_gaps(self):
        from parti.form_grammar import FormNode, FormRecipe
        from parti.hybrid_compiler import \
            compile_form_recipe_hybrid
        recipe = FormRecipe(
            name="sea_probe",
            style_id="southeast_asian_tropical",
            nodes=[FormNode(id="main", op="base_mass",
                            role="main", x_m=0.0, y_m=0.0,
                            z_m=0.0, w_m=14.0, d_m=9.0,
                            h_m=6.6, floors=2)])
        scene = compile_form_recipe_hybrid(recipe)
        details = " ".join(d.detail for d in scene.degradations)
        # Increment 75: shading louvers are emitted slats; the
        # kerawang carved lattice stays a named gap.
        for phrase in ("multi-tier stacked roof layers",
                       "kerawang ventilation lattice",
                       "carved gable finials",
                       "lattice screen (vertical_timber_louvers) "
                       "emitted"):
            self.assertIn(phrase, details)


DECO_DOC = (ROOT / "docs" / "style-genes" /
            "art-deco-tower.md").read_text(encoding="utf-8")


class TestArtDecoTowerGenes(unittest.TestCase):
    """Eleventh station (increment 72, WP-8 fourth tradition):
    preset + 12 genes reusing tripartite/vertical-emphasis/
    rhythm-bay/narrow-window parameters; per-floor setback
    massing is not preset-driven and stays named, sunburst
    bands, stepped crown and grille/relief stay named gaps."""

    def test_genes_validate_and_cover_dimensions(self):
        self.assertEqual(validate_genes(ART_DECO_TOWER_GENES), [])
        self.assertEqual(GENE_SETS["art_deco_tower"],
                         ART_DECO_TOWER_GENES)
        self.assertEqual(len(ART_DECO_TOWER_GENES), 12)
        for dim in ("spatial", "roof", "structure", "facade",
                    "material", "ornament"):
            self.assertTrue(genes_for_dimension(
                ART_DECO_TOWER_GENES, dim), dim)
        self.assertEqual(set(STYLE_GENE_SETS),
                         set(PRESETS) - {"plain"})

    def test_capability_honesty_wp8_bar(self):
        by_id = {g.id: g for g in ART_DECO_TOWER_GENES}
        counts = {}
        for g in ART_DECO_TOWER_GENES:
            counts[g.capability] = counts.get(g.capability, 0) + 1
            self.assertTrue(g.sources and g.taboos and g.variants,
                            g.id)
            if g.capability != "expressed":
                self.assertTrue(g.gap_note, g.id)
        self.assertEqual(counts,
                         {"expressed": 2, "partial": 7, "gap": 3})
        self.assertGreaterEqual(
            (counts["expressed"] + counts["partial"]) / 12, 0.75)
        traits = PRESETS["art_deco_tower"].unsupported_traits
        self.assertEqual(
            set(traits),
            {"sunburst and chevron ornament bands",
             "stepped crown and spire silhouette",
             "metal grille lobby and relief sculpture"})
        for trait, gid in (
                ("sunburst and chevron ornament bands",
                 "sunburst_chevron_bands"),
                ("stepped crown and spire silhouette",
                 "stepped_crown_silhouette"),
                ("metal grille lobby and relief sculpture",
                 "metal_grille_relief_sculpture")):
            self.assertIn(trait, by_id[gid].gap_note)
            self.assertEqual(by_id[gid].parti_fields, ())
        # Setback massing is not preset-driven; named, not faked.
        self.assertIn("逐层收分退台未由预设驱动",
                      by_id["zoning_setback_envelope"].gap_note)
        self.assertIn("不与竖向塔楼", DECO_DOC)

    def test_preset_reuses_landed_parameters(self):
        dna = PRESETS["art_deco_tower"]
        self.assertEqual(dna.validate(), [])
        self.assertEqual(dna.composition, "tripartite")
        self.assertAlmostEqual(sum(dna.tripartite_ratio), 1.0)
        self.assertGreaterEqual(dna.emphasis, 0.8)
        self.assertEqual(dna.roof, "flat")
        self.assertLessEqual(max(dna.window_widths_m), 1.2)
        self.assertGreaterEqual(dna.window_height_m, 2.0)
        self.assertGreaterEqual(dna.wall_reveal_depth_m, 0.3)
        self.assertAlmostEqual(
            sum(dna.wwr_map().values()) / 4,
            dna.window_ratio_target)
        report = dict((gid, status) for gid, status, _f in
                      preset_gene_report(dna, ART_DECO_TOWER_GENES))
        for gid in ("stepped_crown_silhouette",
                    "sunburst_chevron_bands",
                    "metal_grille_relief_sculpture"):
            self.assertEqual(report[gid], "no_fields", gid)
        self.assertEqual(report["tripartite_tower_order"],
                         "fields_set")
        self.assertEqual(report["vertical_pier_rhythm"],
                         "fields_set")
        brief, count, name = gene_brief_for_style("art_deco_tower")
        self.assertEqual((count, name), (12, "art_deco_tower"))
        for g in ART_DECO_TOWER_GENES:
            self.assertIn(g.id, brief)

    def test_doc_mirrors_code_and_keywords_hit(self):
        for g in ART_DECO_TOWER_GENES:
            self.assertIn(g.id, DECO_DOC)
            self.assertIn(g.name_zh, DECO_DOC)
            self.assertIn(g.capability, DECO_DOC)
        self.assertIn("capability_gap", DECO_DOC)
        from parti.architect_agent import (_STYLE_KEYWORDS,
                                           _match_first_opt)
        for text in ("装饰艺术退台塔楼", "art deco tower",
                     "克莱斯勒式塔楼", "迈阿密流线型酒店"):
            self.assertEqual(
                _match_first_opt(text.lower(), _STYLE_KEYWORDS),
                "art_deco_tower", text)
        # Neighbouring styles still win their own briefs.
        self.assertEqual(
            _match_first_opt("地中海拱券别墅", _STYLE_KEYWORDS),
            "mediterranean_villa")

    def test_compile_names_gaps(self):
        from parti.form_grammar import FormNode, FormRecipe
        from parti.hybrid_compiler import \
            compile_form_recipe_hybrid
        recipe = FormRecipe(
            name="deco_probe",
            style_id="art_deco_tower",
            nodes=[FormNode(id="main", op="base_mass",
                            role="main", x_m=0.0, y_m=0.0,
                            z_m=0.0, w_m=18.0, d_m=14.0,
                            h_m=30.0, floors=10)])
        scene = compile_form_recipe_hybrid(recipe)
        details = " ".join(d.detail for d in scene.degradations)
        for phrase in ("sunburst and chevron ornament bands",
                       "stepped crown and spire silhouette",
                       "metal grille lobby and relief sculpture",
                       "stepped_portal"):
            self.assertIn(phrase, details)


BRUT_DOC = (ROOT / "docs" / "style-genes" /
            "brutalist-monolith.md").read_text(encoding="utf-8")


class TestBrutalistMonolithGenes(unittest.TestCase):
    """Twelfth station (increment 73, WP-8 fifth and last
    tradition): preset + 12 genes reusing grid composition/
    horizontal emphasis/repeated bays/deep-recessed openings;
    external service cores, board-formed texture and
    megastructure cantilever stay named gaps. Distinct from
    ando_concrete: collective megastructure, not minimalist
    contemplation."""

    def test_genes_validate_and_cover_dimensions(self):
        self.assertEqual(validate_genes(BRUTALIST_MONOLITH_GENES),
                         [])
        self.assertEqual(GENE_SETS["brutalist_monolith"],
                         BRUTALIST_MONOLITH_GENES)
        self.assertEqual(len(BRUTALIST_MONOLITH_GENES), 12)
        for dim in ("spatial", "roof", "structure", "facade",
                    "material", "ornament"):
            self.assertTrue(genes_for_dimension(
                BRUTALIST_MONOLITH_GENES, dim), dim)
        # WP-8 complete: every styled preset has genes.
        self.assertEqual(set(STYLE_GENE_SETS),
                         set(PRESETS) - {"plain"})
        self.assertEqual(len(PRESETS), 13)

    def test_capability_honesty_wp8_bar(self):
        by_id = {g.id: g for g in BRUTALIST_MONOLITH_GENES}
        counts = {}
        for g in BRUTALIST_MONOLITH_GENES:
            counts[g.capability] = counts.get(g.capability, 0) + 1
            self.assertTrue(g.sources and g.taboos and g.variants,
                            g.id)
            if g.capability != "expressed":
                self.assertTrue(g.gap_note, g.id)
        self.assertEqual(counts,
                         {"expressed": 2, "partial": 7, "gap": 3})
        self.assertGreaterEqual(
            (counts["expressed"] + counts["partial"]) / 12, 0.75)
        traits = PRESETS["brutalist_monolith"].unsupported_traits
        self.assertEqual(
            set(traits),
            {"external sculptural service cores and streets "
             "in the sky",
             "board-formed formwork texture and tie holes",
             "megastructure cantilever and transfer structure"})
        for trait, gid in (
                ("external sculptural service cores and streets "
                 "in the sky",
                 "streets_in_the_sky_service_cores"),
                ("board-formed formwork texture and tie holes",
                 "board_formed_texture"),
                ("megastructure cantilever and transfer structure",
                 "cantilever_transfer_megastructure")):
            self.assertIn(trait, by_id[gid].gap_note)
            self.assertEqual(by_id[gid].parti_fields, ())
        # Scale must report street/daylight, not oppression.
        self.assertIn("不以压迫感为美", BRUT_DOC)

    def test_preset_distinct_from_ando(self):
        dna = PRESETS["brutalist_monolith"]
        ando = PRESETS["ando_concrete"]
        self.assertEqual(dna.validate(), [])
        self.assertEqual(dna.composition, "grid")
        self.assertLessEqual(dna.emphasis, -0.5)
        self.assertGreater(ando.emphasis, dna.emphasis)
        self.assertEqual(dna.roof, "flat")
        self.assertGreaterEqual(dna.wall_reveal_depth_m, 0.6)
        self.assertGreater(dna.wall_reveal_depth_m,
                           ando.wall_reveal_depth_m)
        self.assertAlmostEqual(dna.window_ratio_target, 0.22)
        self.assertAlmostEqual(
            sum(dna.wwr_map().values()) / 4,
            dna.window_ratio_target)
        self.assertGreaterEqual(dna.relief_depth_m, 0.5)
        self.assertEqual(dna.ornament_density, 0.0)
        self.assertGreaterEqual(dna.weathering_rain_streak, 0.7)
        self.assertEqual(dna.materials.wall,
                         "board_formed_concrete")
        self.assertNotEqual(dna.materials.wall, ando.materials.wall)
        # Cantilever stays undeclared: named gap, not faked.
        self.assertEqual(dna.cantilever_strategy, "none")
        report = dict((gid, status) for gid, status, _f in
                      preset_gene_report(
                          dna, BRUTALIST_MONOLITH_GENES))
        for gid in ("streets_in_the_sky_service_cores",
                    "board_formed_texture",
                    "cantilever_transfer_megastructure"):
            self.assertEqual(report[gid], "no_fields", gid)
        self.assertEqual(report["repeated_unit_megastructure"],
                         "fields_set")
        self.assertEqual(report["deep_recessed_openings"],
                         "fields_set")
        brief, count, name = gene_brief_for_style(
            "brutalist_monolith")
        self.assertEqual((count, name), (12, "brutalist_monolith"))
        for g in BRUTALIST_MONOLITH_GENES:
            self.assertIn(g.id, brief)

    def test_doc_mirrors_code_and_keywords_hit(self):
        for g in BRUTALIST_MONOLITH_GENES:
            self.assertIn(g.id, BRUT_DOC)
            self.assertIn(g.name_zh, BRUT_DOC)
            self.assertIn(g.capability, BRUT_DOC)
        self.assertIn("capability_gap", BRUT_DOC)
        from parti.architect_agent import (_STYLE_KEYWORDS,
                                           _match_first_opt)
        for text in ("粗野主义巨构社会住宅", "brutalist monolith",
                     "马赛公寓式住宅", "巴比肯式巨构",
                     "robin hood gardens 空中街道"):
            self.assertEqual(
                _match_first_opt(text.lower(), _STYLE_KEYWORDS),
                "brutalist_monolith", text)
        # inc.73: 粗野/brutalist moved off ando; ando keeps its
        # own briefs (清水混凝土/安藤/极简).
        for text in ("安藤清水混凝土美术馆", "极简混凝土住宅"):
            self.assertEqual(
                _match_first_opt(text.lower(), _STYLE_KEYWORDS),
                "ando_concrete", text)

    def test_compile_names_gaps(self):
        from parti.form_grammar import FormNode, FormRecipe
        from parti.hybrid_compiler import \
            compile_form_recipe_hybrid
        recipe = FormRecipe(
            name="brut_probe",
            style_id="brutalist_monolith",
            nodes=[FormNode(id="main", op="base_mass",
                            role="main", x_m=0.0, y_m=0.0,
                            z_m=0.0, w_m=60.0, d_m=16.0,
                            h_m=30.0, floors=10)])
        scene = compile_form_recipe_hybrid(recipe)
        details = " ".join(d.detail for d in scene.degradations)
        for phrase in ("external sculptural service cores and "
                       "streets in the sky",
                       "board-formed formwork texture and "
                       "tie holes",
                       "megastructure cantilever and transfer "
                       "structure",
                       "relief_depth_m"):
            self.assertIn(phrase, details)


if __name__ == "__main__":
    unittest.main()
