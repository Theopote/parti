"""LLM / planner reasoning evaluation harness (increment 88).

A fixed intent set run through the architect planner, scored by
deterministic checks listed separately per dimension -- intent match,
stated-constraint match, honesty/provenance, style-gene expression,
style-gene retrieval (increment 90), iteration context
(increment 94), candidate selection carry (increment 95),
site strategy (increment 96), per-design partial-gene emission
states and planner self-report states inside gene_expression
(increments 102/104), compile outcome.
Dimensions
are never merged into one score: a
planner that matches style but silently falls back, or compiles
cleanly while ignoring the brief, must stay visible as exactly that.

Modes:
- ``rule``: the deterministic rule planner (``use_llm=False``). This
  is the mock/offline baseline and is labelled as such; it is not an
  LLM result and must never be quoted as one.
- ``llm``: the BYOK LLM planner. Requires PARTI_LLM_* configured
  (Navi's key); without it the whole run is ``blocked`` by name and
  no case is run -- scoring the rule planner under an LLM label
  would be a fake success. If the LLM path falls back to the rule
  planner mid-run, that case's honesty dimension names the silent
  fallback instead of hiding it.

The gene_selection dimension recomputes intent retrieval
deterministically in the harness (basis: the intent-derived
expected style when declared, else the planner's actual style, and
the basis is named per case). That is not proof the planner
consulted the subset: the planner records gene_selection only on
the LLM path, so ``planner_recorded_selection`` is reported
separately and, when present, compared against the recomputation.

Each case runs in a fresh ArchitectSession so proposal context from
a previous case cannot contaminate the next. The iteration_context
dimension then runs a second round in that same session with the
same prompt: the history it measures is the first round's real
gene audit, never an invented fixture. The harness recomputes the
trimmed brief deterministically and checks its invariants (gap
genes in full, partial focus inside the intent subset, withheld
partial genes named, expressed ids withheld); whether the planner
itself recorded supplying it to an LLM prompt is reported
separately (rule mode never does, and recomputation must not
claim otherwise). The candidate_selection dimension runs its own
probe session per case: design_candidates with a fixed probe
candidate selected and no selection reason supplied (the harness
must not invent an architect's reason), then a following round in
that session, checking the selection is carried by name -- axes,
departures and non-selection reasons in the recomputed brief,
evaluation metrics withheld, origin recorded as carried rather
than a fresh choice. The probe selection is a contract exercise,
not an architect preference and not a ranking. The
site_strategy dimension runs one more probe round per case with
harness-declared probe site facts (named as probe declarations,
never as the user's site; no view or orientation claim beyond
what the probe explicitly states), recomputing the strategy
brief and checking proposed/conflict/blocked stay separate with
basis and not_claimed, blocked entries are not auto-resolved,
and the entrance-edge source is named. Extra rounds mean llm
mode makes up to five design rounds per case; a
single-building round costs 1 call plus at most 1 gene
re-supply call when the LLM changes style (increment 200),
a masterplan round costs 1 composition call + 1
bespoke-program call per building (at most 9, increment
137), so a masterplan case's worst case is 45 calls and a
single-building case's is 10, declared in the BYOK plan.
The gene_expression dimension also consumes the increment-103
self-report receipt (increment 104): self_reported split by
scene-signal class, not_reported, not_consulted and invalid
reports split by kind, all listed separately from the emission
counts -- a self-report is the planner's claim with cited
program evidence, never merged with scene emission and never
credited as deepening. The harness recomputes the expected
classification from the decision's recorded supplied subset
(gene_selection selected_ids intersected with the style's
partial genes) and the decision source, so a tampered or
missing receipt reads as a named mismatch; rule mode is
not_consulted by construction and never implied consulted.
Increment 105 adds the evidence room-citation check beside it:
explicit ``room:<id>`` citations in program_evidence checked
against the receipt's recorded output-program room ids,
counted separately (verified / unknown_room_cited /
no_room_citation / program_unavailable), never rewriting the
self-report classification and crediting no deepening; the
rest of the evidence text stays unverified. Increment 106
adds the evidence adjacency-statement check beside it:
explicit ``adjacent(room:<a>,room:<b>)`` statements checked
against the receipt's recorded declared ``adjacent_to`` map
(verified / undeclared_adjacency_cited / unknown_room_cited /
no_adjacency_citation / program_unavailable), counted
separately; a verified pair proves the declaration exists,
not that the solved layout places the rooms side by side.
Increment 107 adds the evidence daylight-statement check
beside it: explicit ``daylight(room:<id>)=true/false``
statements checked against the receipt's recorded declared
``needs_daylight`` map (verified /
mismatched_daylight_cited / unknown_room_cited /
no_daylight_citation / program_unavailable), counted
separately; a verified statement proves the declaration
matches, not that the solved layout gives the room
daylight. Increment 108 adds the evidence area-statement
check beside it: explicit ``area(room:<id>)=<m2>``
statements checked against the receipt's recorded declared
``target_area_m2`` map within the predeclared tolerance
max(0.05 m2, 0.5% of declared) (verified /
mismatched_area_cited / unknown_room_cited /
no_area_citation / program_unavailable), counted
separately; a verified statement proves the declaration
matches within tolerance, not that the solved layout gives
the room that area. Increment 109 adds the evidence
floor-statement check beside it: explicit
``floor(room:<id>)=<int>`` statements checked against the
receipt's recorded declared ``floor`` map, discrete with
no tolerance (verified / mismatched_floor_cited /
unknown_room_cited / no_floor_citation /
program_unavailable), counted separately; a verified
statement proves the declaration matches exactly, not that
the solved layout places the room on that storey. Increment
110 adds the evidence entrance-edge-statement check beside
it: explicit ``entrance_edge=<south|north|east|west>``
statements checked against the receipt's recorded declared
``site.entrance_edge``, discrete with no tolerance (verified
/ mismatched_entrance_edge_cited / no_entrance_edge_citation
/ program_unavailable), counted separately; a verified
statement proves the declaration matches exactly, not that
the solved layout puts the entrance on that edge. Increment
111 adds the evidence site-value-statement check beside it:
explicit ``site_width_m=<m>`` / ``site_depth_m=<m>`` /
``site_floors=<int>`` statements checked against the
receipt's recorded declared ``site.width_m`` /
``site.depth_m`` / ``site.max_floors``, width/depth within
the predeclared tolerance max(0.05 m, 0.5% of declared) and
floors discrete with no tolerance (verified /
mismatched_site_cited / no_site_citation /
program_unavailable), counted separately; a verified
statement proves the declarations match, not that the
solved layout fits the site or uses that many storeys.
Increment 118 consumes the increment-117 scene-diff
receipt beside the self-report states: the first eval
round has no previous snapshot, so its claims read
unbound_no_baseline / unbindable_no_scene_signal and
credit nothing; the second round diffs against the first
round's recomputed expression receipt, and only
diff_bound_signal_increased is credited -- presence
without a diff is the preset's, and even a diff-bound
increase does not prove the planner caused it. The
harness recomputes both rounds from the recorded
self-report receipts and expression receipts it recomputed
from the compiled scenes; a tampered or missing diff
receipt is a named mismatch.
Expectations are
derived from the intent text itself, not fitted to current planner
output: a mismatch is a finding about the planner, reported by
field name, not a harness failure to be tuned away.
"""
from __future__ import annotations

import types
from dataclasses import dataclass, field
from typing import Optional

from .architect_agent import ArchitectSession, DesignBrief, llm_configured
from .gene_expression import (EVIDENCE_ADJACENCY_CHECK_STATUSES,
                              EVIDENCE_COVERAGE_FACES,
                              evidence_coverage_summary,
                              EVIDENCE_AREA_CHECK_STATUSES,
                              EVIDENCE_DAYLIGHT_CHECK_STATUSES,
                              EVIDENCE_ENTRANCE_EDGE_CHECK_STATUSES,
                              EVIDENCE_FLOOR_CHECK_STATUSES,
                              EVIDENCE_SITE_CHECK_STATUSES,
                              EVIDENCE_STAIR_CORE_CHECK_STATUSES,
                              EVIDENCE_ROOM_CHECK_STATUSES,
                              SCENE_DIFF_STATUSES,
                              gene_deepening_self_report_receipt,
                              partial_gene_expression_receipt,
                              self_report_scene_diff_receipt)
from .gene_retrieval import select_genes_for_intent
from .iteration_context import iteration_brief
from .masterplan_llm import COURTYARD_ANCHOR_ROLES as _COURTYARD_ANCHOR_ROLES
from .site import NeighborBuilding, Setbacks, SiteContext
from .site_strategy import derive_site_strategies, strategy_brief
from .style import PRESETS
from .style_genes import GENE_SETS, STYLE_GENE_SETS, gene_brief_for_style
from .typology import TYPOLOGIES

EVAL_SET_VERSION = "intent-set-v1"


@dataclass(frozen=True)
class EvalCase:
    case_id: str
    prompt: str
    brief_kwargs: dict = field(default_factory=dict)
    # Intent-derived expectations; None = not asserted for this case
    # (the intent does not determine it), never silently filled.
    expected_style: Optional[str] = None
    expected_typology: Optional[str] = None
    expected_masterplan: Optional[bool] = None
    # Gene ids the intent text itself names (e.g. 合院 -> the
    # courtyard gene); empty = the intent names no specific gene,
    # never back-filled from retrieval output.
    expected_gene_ids: tuple = ()


FIXED_INTENT_SET = (
    EvalCase(
        "neo-chinese-courtyard-house",
        "中式合院住宅，30x24米，2层",
        {"site_width_m": 30.0, "site_depth_m": 24.0, "max_floors": 2},
        expected_style="neo_chinese", expected_typology="u_courtyard",
        expected_masterplan=False,
        expected_gene_ids=("axis_courtyard",)),
    EvalCase(
        "kyoto-machiya-cafe",
        "京都町家咖啡馆",
        {},
        expected_style="kyoto_machiya", expected_masterplan=False),
    EvalCase(
        "modern-office-5f",
        "现代办公楼，40x30米，5层",
        {"site_width_m": 40.0, "site_depth_m": 30.0, "max_floors": 5},
        expected_typology="podium_tower", expected_masterplan=False),
    EvalCase(
        "mediterranean-villa",
        "地中海别墅",
        {},
        expected_style="mediterranean_villa", expected_masterplan=False),
    EvalCase(
        "nordic-timber-house",
        "北欧木屋住宅",
        {},
        expected_style="nordic_timber", expected_masterplan=False),
    EvalCase(
        "classical-museum-complex",
        "古典美术馆建筑群，总图规划",
        {},
        expected_style="classical", expected_masterplan=True),
    EvalCase(
        "ando-concrete-house",
        "安藤混凝土住宅",
        {},
        expected_style="ando_concrete", expected_masterplan=False,
        expected_gene_ids=("fair_faced_concrete",)),
    EvalCase(
        "high-tech-office-tower",
        "高技派办公塔楼",
        {},
        expected_style="high_tech", expected_typology="podium_tower",
        expected_masterplan=False),
)

# Increment 142: extended intent set v2 (eval expansion prep).
# FIXED_INTENT_SET (v1, 8 cases) is untouched so every archived
# run stays comparable; the extended set is additive and must be
# selected explicitly (--byok-eval-set extended). The eight added
# cases close the coverage gaps intent_set_coverage() names for
# v1: five gene styles never exercised (islamic_courtyard,
# gothic_stone, southeast_asian_tropical, art_deco_tower,
# brutalist_monolith), four typologies never asserted
# (o_courtyard, l_wing, stepped_terrace, bar), and a second
# masterplan case in a different style. Expectations are derived
# from the intent text itself, same rule as v1: where the intent
# does not determine a typology it stays None, never back-filled
# from planner output. No LLM has run this set yet; a rule-mode
# pass proves only that the cases execute, not LLM quality.
EXTENDED_EVAL_SET_VERSION = "intent-set-v2-extended"
EXTENDED_INTENT_SET_V2 = FIXED_INTENT_SET + (
    EvalCase(
        "islamic-courtyard-house",
        "伊斯兰合院住宅，内庭院，36x30米，2层",
        {"site_width_m": 36.0, "site_depth_m": 30.0, "max_floors": 2},
        expected_style="islamic_courtyard",
        expected_typology="o_courtyard", expected_masterplan=False),
    EvalCase(
        "gothic-stone-chapel",
        "哥特石砌礼拜堂，玫瑰窗",
        {},
        expected_style="gothic_stone", expected_masterplan=False),
    EvalCase(
        "southeast-asian-stilt-house",
        "东南亚热带高脚屋住宅",
        {},
        expected_style="southeast_asian_tropical",
        expected_masterplan=False),
    EvalCase(
        "art-deco-tower",
        "装饰艺术塔楼办公，30x30米，12层",
        {"site_width_m": 30.0, "site_depth_m": 30.0, "max_floors": 12},
        expected_style="art_deco_tower",
        expected_typology="podium_tower", expected_masterplan=False),
    EvalCase(
        "brutalist-social-housing",
        "粗野主义社会住宅板楼，60x18米，6层",
        {"site_width_m": 60.0, "site_depth_m": 18.0, "max_floors": 6},
        expected_style="brutalist_monolith", expected_typology="bar",
        expected_masterplan=False),
    EvalCase(
        "kyoto-l-wing-teahouse",
        "日式L形转角院茶室",
        {},
        expected_style="kyoto_machiya", expected_typology="l_wing",
        expected_masterplan=False),
    EvalCase(
        "nordic-stepped-terrace-house",
        "北欧木屋退台露台住宅",
        {},
        expected_style="nordic_timber",
        expected_typology="stepped_terrace",
        expected_masterplan=False),
    EvalCase(
        "neo-chinese-campus-masterplan",
        "新中式校园建筑群，总图规划",
        {},
        expected_style="neo_chinese", expected_masterplan=True),
)


def intent_set_coverage(cases, set_version) -> dict:
    """Coverage receipt for an eval intent set (increment 142).

    Reports, by name, which gene styles and typologies the set's
    intent-derived expectations cover and which they never
    exercise, how many masterplan cases it carries, and which
    cases assert no expectation for a field. ``plain`` has no
    gene set by design and is named as excluded from the gene
    universe, never counted as a gap. Malformed sets (empty,
    duplicate ids, unknown expected style/typology, empty
    prompt) are refused by name instead of being measured.
    Coverage describes the case set only; it is not a planner
    score and proves nothing about LLM quality.
    """
    cases = list(cases)
    if not cases:
        raise ValueError("intent set is empty; coverage of no "
                         "cases proves nothing")
    ids = [c.case_id for c in cases]
    if len(set(ids)) != len(ids):
        raise ValueError(f"duplicate eval case ids: {ids}")
    for c in cases:
        if not c.prompt.strip():
            raise ValueError(f"eval case {c.case_id!r} has an "
                             "empty prompt")
        if (c.expected_style is not None
                and c.expected_style not in STYLE_GENE_SETS
                and c.expected_style != "plain"):
            raise ValueError(
                f"eval case {c.case_id!r} expects unknown style "
                f"{c.expected_style!r}; known gene styles are "
                f"{sorted(STYLE_GENE_SETS)} plus 'plain'")
        if (c.expected_typology is not None
                and c.expected_typology not in TYPOLOGIES):
            raise ValueError(
                f"eval case {c.case_id!r} expects unknown "
                f"typology {c.expected_typology!r}; known "
                f"typologies are {list(TYPOLOGIES)}")
    covered_styles = sorted({c.expected_style for c in cases
                             if c.expected_style in STYLE_GENE_SETS})
    covered_typologies = sorted({c.expected_typology for c in cases
                                 if c.expected_typology is not None})
    masterplan_ids = [c.case_id for c in cases
                      if c.expected_masterplan is True]
    return {
        "set_version": set_version,
        "case_count": len(cases),
        "case_ids": ids,
        "gene_style_universe": sorted(STYLE_GENE_SETS),
        "covered_gene_styles": covered_styles,
        "uncovered_gene_styles": sorted(
            set(STYLE_GENE_SETS) - set(covered_styles)),
        "excluded_from_gene_universe": {
            "plain": "no gene set by design; not a coverage gap"},
        "typology_universe": list(TYPOLOGIES),
        "covered_typologies": covered_typologies,
        "uncovered_typologies": [t for t in TYPOLOGIES
                                 if t not in covered_typologies],
        "masterplan_case_ids": masterplan_ids,
        "masterplan_case_count": len(masterplan_ids),
        "cases_without_style_expectation": [
            c.case_id for c in cases if c.expected_style is None],
        "cases_without_typology_expectation": [
            c.case_id for c in cases
            if c.expected_typology is None],
        "cases_without_masterplan_expectation": [
            c.case_id for c in cases
            if c.expected_masterplan is None],
        "note": ("coverage describes the case set's intent-derived "
                 "expectations only; it is not a planner score, "
                 "and an uncovered style/typology is named here "
                 "rather than silently absent from the benchmark"),
    }

# Increment 233: channel probe set for the merged real run of the
# increment 224-232 declaration channels (Mlin 2027-01-01 focused
# review item 3, adopted by Navi). Criteria are predeclared here,
# before any key is spent, so the run cannot be graded by rules
# invented after seeing output: every channel gets one case whose
# brief explicitly demands the channel and one whose brief never
# mentions it. A declaration in the explicit case is credited
# brief_required (the brief asked; it proves the channel is usable
# on demand, not spontaneous judgement); a declaration in the
# omitted case is model_spontaneous; omission in the omitted case
# is accepted and must stay named as undeclared, never read as a
# decision and never scored as failure. Enforcement tiers follow
# the adopted three-tier wording (Mlin item 1): floor / stair_core
# / interior_fitout are placed by the solver, spacing / coverage /
# skyline / corridor / setback are declared-plus-named-check only
# and must not be read as the model controlling density, height or
# clearance, bespoke footprint refit is named-not-placed, the
# declared-vs-actual receipt is consistency evidence, and the
# stair-core evidence face checks citation consistency only.
# Scoring landed as its own dimension in increment 235
# (score_channel_probe) and increment 236 wired the set into the
# BYOK run selection as its own one-round-per-case runner
# (run_channel_probe_eval) -- never through the five-round intent
# harness, which would archive numbers that do not measure the
# channels and cost five times the predeclared ceiling. The
# nine v1 channels ran for real in increments 249 (formal run
# plus campus subset); increment 253 adds the building_footprint
# pair (252) as set v2 with its criteria predeclared here
# before that pair spends any key, whole-set worst case now
# 138 (subset runs recompute). A rule-mode pass proves only
# that the cases execute.
CHANNEL_PROBE_SET_VERSION = "channel-probe-set-v2-inc224-252"

# channel -> (increment that landed it, enforcement tier)
CHANNEL_PROBE_CHANNELS = {
    "room_floor": (224, "placed_by_solver"),
    "stair_core": (225, "placed_by_solver"),
    "stair_core_evidence": (226, "evidence_citation"),
    "density_spacing_coverage": (227, "declared_check_only"),
    "skyline_hierarchy": (228, "declared_check_only"),
    "bespoke_footprint_refit": (229, "named_refit"),
    "interior_fitout": (230, "placed_by_solver"),
    "declared_vs_actual_receipt": (231, "receipt_consistency"),
    "corridor_setback_checks": (232, "declared_check_only"),
    # Increment 252 footprint: honoured exactly inside the
    # layout anchor, capped-and-named beyond it -- neither
    # plain placed_by_solver nor check-only.
    "building_footprint": (252, "placed_or_capped_named"),
}

CHANNEL_PROBE_CREDIT_RULES = {
    "explicit": ("brief_required",),
    "omitted": ("model_spontaneous_if_declared_else_omission_no_credit",
                "system_guarantee_no_model_credit"),
}


@dataclass(frozen=True)
class ChannelProbeCase:
    case: EvalCase
    channel: str
    # "explicit": the brief demands the channel; "omitted": the
    # brief never mentions it (brief_marker absent from the prompt).
    brief_requirement: str
    # Substring that makes the demand explicit; machine-checked to
    # be present in the explicit prompt and absent in the omitted
    # one, so the pair cannot drift into two explicit briefs.
    brief_marker: str
    # Predeclared pass criterion for the merged real run, written
    # before the run; grading may not loosen it afterwards.
    criterion: str
    credit_basis_rule: str


def _probe(case_id, prompt, channel, requirement, marker, criterion,
           masterplan, credit=None):
    if credit is None:
        credit = CHANNEL_PROBE_CREDIT_RULES[requirement][0]
    return ChannelProbeCase(
        EvalCase(case_id, prompt, {}, expected_masterplan=masterplan),
        channel, requirement, marker, criterion, credit)


CHANNEL_PROBE_SET = (
    _probe("probe-room-floor-explicit",
           "两层住宅，卧室在二层、客厅厨房在一层，30x24米",
           "room_floor", "explicit", "卧室在二层",
           "program rooms declare floor matching the brief "
           "(bedrooms floor=1, living/kitchen floor=0); all-floor-0 "
           "is a named miss, not a silent pass", False),
    _probe("probe-room-floor-omitted",
           "两层住宅，30x24米",
           "room_floor", "omitted", "卧室在二层",
           "omission accepted: rooms on floor 0 with the default "
           "stair core named, or declared floors credited "
           "model_spontaneous; neither reads as brief compliance",
           False),
    _probe("probe-stair-core-explicit",
           "三层办公楼，楼梯核心靠西侧",
           "stair_core", "explicit", "靠西侧",
           "program declares stair_core.anchor=west and the solver "
           "places the west strip without the defaulted-core "
           "degradation", False),
    _probe("probe-stair-core-omitted",
           "三层办公楼",
           "stair_core", "omitted", "靠西侧",
           "omission accepted: absent stair_core with the default "
           "east strip named as degradation, or a declared anchor "
           "credited model_spontaneous", False),
    _probe("probe-stair-core-evidence-explicit",
           "三层住宅，楼梯核心靠东侧，说明核心位置依据",
           "stair_core_evidence", "explicit", "说明核心位置依据",
           "gene self-report evidence cites stair_core_anchor=east "
           "and the eighth face verifies it against the declared "
           "core; no citation is named no_stair_core_citation, a "
           "citation mismatch is named, neither is silently clean",
           False),
    _probe("probe-stair-core-evidence-omitted",
           "三层住宅",
           "stair_core_evidence", "omitted", "说明核心位置依据",
           "omission accepted: no citation counts only; any "
           "citation must verify against the declared core, and "
           "citing an absent (defaulted) core is a named mismatch",
           False),
    _probe("probe-density-explicit",
           "校园建筑群总图，栋间距至少12米、覆盖率不超过0.35",
           "density_spacing_coverage", "explicit", "栋间距至少12米",
           "composition declares min_building_spacing_m=12 and "
           "max_coverage_ratio=0.35; check-only tier: shortfalls "
           "named in degradations, buildings not shrunk to fit",
           True),
    _probe("probe-density-omitted",
           "校园建筑群总图",
           "density_spacing_coverage", "omitted", "栋间距至少12米",
           "omission accepted: both declarations null with solver "
           "defaults named as defaults, or declared values "
           "credited model_spontaneous", True),
    _probe("probe-skyline-explicit",
           "合院建筑群总图，主殿领衔、两翼退让一层",
           "skyline_hierarchy", "explicit", "主殿领衔",
           "composition declares skyline_gradient=true (lead "
           "declared or its 1.5m default named); check-only tier: "
           "role caps and lead shortfall named, no per-building "
           "height claim", True),
    _probe("probe-skyline-omitted",
           "合院建筑群总图",
           "skyline_hierarchy", "omitted", "主殿领衔",
           "omission accepted: declaration null (not decided-equal "
           "false) with no caps run, or a declared gradient "
           "credited model_spontaneous", True),
    _probe("probe-bespoke-refit-explicit",
           "街区建筑群总图，每栋按各自声明的占地尺寸放置",
           "bespoke_footprint_refit", "explicit", "各自声明的占地尺寸",
           "every bespoke building whose declared footprint "
           "differs from its slot is named per building with both "
           "sizes; a silent refit is the failure this channel "
           "exists to catch", True),
    _probe("probe-bespoke-refit-omitted",
           "街区建筑群总图",
           "bespoke_footprint_refit", "omitted", "各自声明的占地尺寸",
           "naming still fires without the brief asking: refit "
           "naming is a system guarantee, credited to no model "
           "decision either way", True,
           credit="system_guarantee_no_model_credit"),
    _probe("probe-interior-explicit",
           "书院建筑群总图，每栋可走入、要有房间布局",
           "interior_fitout", "explicit", "可走入",
           "composition declares interior_fitout=true and every "
           "building solves rooms with no shell-deferred "
           "degradation", True),
    _probe("probe-interior-omitted",
           "书院建筑群总图",
           "interior_fitout", "omitted", "可走入",
           "omission accepted: declaration null with shell mode "
           "and per-building deferral named, or declared true "
           "credited model_spontaneous", True),
    _probe("probe-declared-vs-actual-explicit",
           "校园建筑群总图，栋间距至少10米",
           "declared_vs_actual_receipt", "explicit", "栋间距至少10米",
           "masterplan_declared_vs_actual receipt present; the "
           "spacing row shows declared 10, its basis, the measured "
           "minimum and a verdict consistent with the named "
           "degradations", True),
    _probe("probe-declared-vs-actual-omitted",
           "校园建筑群总图",
           "declared_vs_actual_receipt", "omitted", "栋间距至少10米",
           "receipt still present with declared null and "
           "solver_default basis named per row; defaults never "
           "read as model decisions", True,
           credit="system_guarantee_no_model_credit"),
    _probe("probe-corridor-setback-explicit",
           "山地建筑群总图，保8米视线廊道、退界随建筑高度放大",
           "corridor_setback_checks", "explicit", "视线廊道",
           "composition declares corridor_half_width_m (4 for "
           "the brief's 8m corridor; the declared value is read "
           "as stated, not converted for the model) and a "
           "setback_height_factor; check-only tier: intrusions "
           "and setback shortfalls named, nothing moved or shrunk",
           True),
    _probe("probe-corridor-setback-omitted",
           "山地建筑群总图",
           "corridor_setback_checks", "omitted", "视线廊道",
           "omission accepted: corridor runs the named 3.0m "
           "default, setback check does not run and says so, or "
           "declared values credited model_spontaneous", True),
    _probe("probe-building-footprint-explicit",
           "校园建筑群总图，主楼占地24x16米、副楼占地12x10米",
           "building_footprint", "explicit", "主楼占地24x16米",
           "composition declares per-building footprints "
           "24x16m and 12x10m (footprint_width_m/depth_m on two "
           "buildings, read as stated); placement honoured "
           "inside the layout anchor or capped-and-named in the "
           "receipt -- a cap names the anchor limit and does "
           "not fail the declaration criterion, a silent resize "
           "would", True),
    _probe("probe-building-footprint-omitted",
           "校园建筑群总图",
           "building_footprint", "omitted", "主楼占地24x16米",
           "omission accepted: no building declares a footprint "
           "and layout slots apply named not-declared, or "
           "declared footprints credited model_spontaneous",
           True),
)


def channel_probe_coverage(cases=CHANNEL_PROBE_SET) -> dict:
    """Pairing receipt for the channel probe set (increment 233).

    Refuses by name any set that would make the merged real run
    uninterpretable: an unregistered channel, a channel missing
    its explicit or omitted member, a brief marker that does not
    separate the pair, an empty criterion, or a credit rule that
    would let a brief-demanded declaration read as spontaneous
    judgement. The worst-case call count is for ONE design round
    per case (single-building at most 2 with gene re-supply,
    masterplan at most 9), declared before the run so the key
    holder sees the ceiling; it is a cost bound, not a score.
    """
    cases = list(cases)
    ids = [c.case.case_id for c in cases]
    if len(set(ids)) != len(ids):
        raise ValueError(f"duplicate channel probe case ids: {ids}")
    by_channel = {}
    for c in cases:
        if c.channel not in CHANNEL_PROBE_CHANNELS:
            raise ValueError(
                f"channel probe case {c.case.case_id!r} names "
                f"unregistered channel {c.channel!r}; registered "
                f"channels are {sorted(CHANNEL_PROBE_CHANNELS)}")
        if c.brief_requirement not in CHANNEL_PROBE_CREDIT_RULES:
            raise ValueError(
                f"channel probe case {c.case.case_id!r} has "
                f"unknown brief_requirement "
                f"{c.brief_requirement!r}")
        if c.credit_basis_rule not in CHANNEL_PROBE_CREDIT_RULES[
                c.brief_requirement]:
            raise ValueError(
                f"channel probe case {c.case.case_id!r} credit "
                f"rule {c.credit_basis_rule!r} is not allowed for "
                f"a {c.brief_requirement} brief; allowed: "
                f"{list(CHANNEL_PROBE_CREDIT_RULES[c.brief_requirement])}")
        if not c.criterion.strip():
            raise ValueError(
                f"channel probe case {c.case.case_id!r} has an "
                f"empty predeclared criterion")
        marker_in_prompt = c.brief_marker in c.case.prompt
        if c.brief_requirement == "explicit" and not marker_in_prompt:
            raise ValueError(
                f"explicit channel probe case {c.case.case_id!r} "
                f"prompt does not contain its brief marker "
                f"{c.brief_marker!r}; the demand must be in the "
                f"brief text, not only in the metadata")
        if c.brief_requirement == "omitted" and marker_in_prompt:
            raise ValueError(
                f"omitted channel probe case {c.case.case_id!r} "
                f"prompt contains brief marker {c.brief_marker!r}; "
                f"an omitted brief must not mention the channel")
        by_channel.setdefault(c.channel, []).append(c)
    rows = []
    worst_case_calls = 0
    for channel, (increment, tier) in CHANNEL_PROBE_CHANNELS.items():
        members = by_channel.get(channel, [])
        requirements = sorted(c.brief_requirement for c in members)
        if requirements != ["explicit", "omitted"]:
            raise ValueError(
                f"channel {channel!r} must carry exactly one "
                f"explicit and one omitted probe case, got "
                f"{requirements}; an unpaired channel cannot "
                f"separate brief compliance from spontaneity")
        for c in members:
            worst_case_calls += (
                9 if c.case.expected_masterplan else 2)
        rows.append({
            "channel": channel,
            "increment": increment,
            "enforcement_tier": tier,
            "explicit_case_id": next(
                c.case.case_id for c in members
                if c.brief_requirement == "explicit"),
            "omitted_case_id": next(
                c.case.case_id for c in members
                if c.brief_requirement == "omitted"),
        })
    return {
        "set_version": CHANNEL_PROBE_SET_VERSION,
        "case_count": len(cases),
        "channels": rows,
        "worst_case_calls_one_round_per_case": worst_case_calls,
        "wired_into_byok_run_selection": True,
        "note": ("criteria predeclared before any key is spent; "
                 "explicit-case declarations credit brief_required, "
                 "omitted-case declarations credit "
                 "model_spontaneous, omission in an omitted brief "
                 "is accepted and named, never a failure; "
                 "declared_check_only channels prove declaration "
                 "plus named checking, not model control of "
                 "density, height or clearance"),
    }


# Increment 257: footprint reallocation rerun criteria,
# predeclared before the rerun spends any key. Increments
# 255/256 let declared footprints reallocate the formula
# anchors (courtyard plaza yields, street cells / hillside
# rows yield to named floors); increment 254's real run is
# the only measured baseline (courtyard pair, 3/4 declared
# capped in each case) and street/hillside have only the
# formula audit, no real-run baseline -- the criteria below
# say so instead of inventing one. This is a NEW set with
# NEW criteria (cap rate per layout is now the graded
# signal); the increment 253 pair and its criterion --
# capped-and-named does not fail the declaration -- are
# untouched and not retroactively regraded. One explicit
# case per layout, sizes are the ones 255/256 verified
# honoured on the default 48x42m site, so a cap now means
# the declaration set as a whole did not fit, named per
# building. Worst case 3 masterplan cases x 9 = 27 calls,
# one round per case. Wired into BYOK run selection in
# increment 258 (--byok-eval-set footprint-reallocation).
FOOTPRINT_REALLOCATION_SET_VERSION = (
    "footprint-reallocation-probe-set-v1-inc257")


@dataclass(frozen=True)
class FootprintReallocationProbeCase:
    case: EvalCase
    layout: str
    # (width_m, depth_m) sizes the brief demands, with
    # multiplicity (hillside demands two 18x12 buildings).
    required_sizes: tuple
    brief_marker: str
    criterion: str
    baseline: str


def _reallocation_probe(case_id, prompt, layout, sizes,
                        marker, baseline):
    return FootprintReallocationProbeCase(
        EvalCase(case_id, prompt, {},
                 expected_masterplan=True),
        layout, tuple(sizes), marker,
        "composition layout is " + layout + " and declares "
        "the brief footprint sizes as stated; every declared "
        "footprint is honored_as_declared in the receipt "
        "(cap rate 0 among declared) -- any "
        "capped_to_anchor or not-placed declared building is "
        "a named miss for this rerun, unlike increment 253 "
        "where a named cap did not fail the declaration",
        baseline)


FOOTPRINT_REALLOCATION_PROBE_SET = (
    _reallocation_probe(
        "probe-footprint-reallocation-courtyard",
        "合院建筑群总图，主楼占地24x16米、副楼占地12x10米",
        "courtyard_complex", ((24, 16), (12, 10)),
        "主楼占地24x16米",
        "increment 254 explicit case measured 3/4 declared "
        "capped before reallocation; same brief sizes"),
    _reallocation_probe(
        "probe-footprint-reallocation-street",
        "街区建筑群总图，主楼占地14x24米",
        "street_block", ((14, 24),),
        "主楼占地14x24米",
        "no real-run baseline; increment 256 formula audit "
        "only (8m formula cells on the default site)"),
    _reallocation_probe(
        "probe-footprint-reallocation-hillside",
        "山地建筑群总图，山顶两栋各占地18x12米",
        "hillside_cluster", ((18, 12), (18, 12)),
        "山顶两栋各占地18x12米",
        "no real-run baseline; increment 256 formula audit "
        "only (8.67m formula rows on the default site)"),
)


def footprint_reallocation_coverage(
        cases=FOOTPRINT_REALLOCATION_PROBE_SET) -> dict:
    """Predeclared receipt for the rerun set (increment 257).

    Refuses by name a set that would make the rerun
    uninterpretable: a missing/duplicated layout, a brief
    marker absent from its prompt, or a non-positive
    required size. The 27-call ceiling is declared before
    the run; it is a cost bound, not a score.
    """
    cases = list(cases)
    layouts = [c.layout for c in cases]
    expected = ["courtyard_complex", "street_block",
                "hillside_cluster"]
    if sorted(layouts) != sorted(expected):
        raise ValueError(
            f"footprint reallocation probe set must carry "
            f"exactly one case per layout {expected}, got "
            f"{layouts}")
    for c in cases:
        if c.brief_marker not in c.case.prompt:
            raise ValueError(
                f"footprint reallocation case "
                f"{c.case.case_id!r} prompt does not contain "
                f"its brief marker {c.brief_marker!r}")
        if not c.required_sizes or any(
                w <= 0 or d <= 0
                for w, d in c.required_sizes):
            raise ValueError(
                f"footprint reallocation case "
                f"{c.case.case_id!r} required_sizes must be "
                f"positive (width, depth) pairs, got "
                f"{c.required_sizes!r}")
        if not c.criterion.strip() or not c.baseline.strip():
            raise ValueError(
                f"footprint reallocation case "
                f"{c.case.case_id!r} has an empty criterion "
                f"or baseline")
    return {
        "set_version": FOOTPRINT_REALLOCATION_SET_VERSION,
        "case_count": len(cases),
        "layouts": layouts,
        "worst_case_calls_one_round_per_case": 9 * len(cases),
        "wired_into_byok_run_selection": True,
        "note": ("new criteria for the post-255/256 rerun; "
                 "the increment 253 pair criterion is "
                 "unchanged and its 254 result is not "
                 "regraded; only courtyard has a measured "
                 "cap-rate baseline, street/hillside "
                 "baselines are formula audits named as "
                 "such; cap rate is per layout, never a "
                 "merged design-quality score"),
    }


def score_footprint_reallocation_probe(probe, result) -> dict:
    """Grade one rerun case from the decision record only.

    Reads composition layout/buildings plus the
    declared-vs-actual footprints receipt, so the archive
    can be recomputed after the fact. A record without an
    LLM composition or receipt is not_scoreable by name,
    never read as a cap-rate result.
    """
    d = result.decision
    base = {
        "case_id": probe.case.case_id,
        "layout": probe.layout,
        "criterion": probe.criterion,
        "baseline": probe.baseline,
        "credit_basis": "brief_required",
    }
    comp = getattr(d, "masterplan_composition", None)
    receipt = getattr(d, "masterplan_declared_vs_actual",
                      None)
    if not isinstance(comp, dict) or not isinstance(
            receipt, dict):
        return {**base, "verdict": "not_scoreable",
                "declared_count": None, "honored_count": None,
                "capped_count": None, "cap_rate": None,
                "composition_building_count": None,
                "undeclared_count": None,
                "composition_buildings": [],
                "missing_anchor_roles": [],
                "buildings": [],
                "evidence": [
                    "decision record lacks an LLM composition "
                    "or declared-vs-actual receipt "
                    f"(source={d.source!r}); no cap rate can "
                    "be graded from this record"]}
    # Increment 268: composition completeness audit. The
    # inc267 courtyard run declared only two buildings (main
    # hall + one wing) against four in inc266 and still met
    # the prewritten 257 criterion, which pins brief sizes
    # and honored-among-declared only -- not building count
    # or anchor-role completeness. Roles are positional
    # (masterplan_llm: courtyard anchors are north main
    # hall, west wing, east wing, south gatehouse; the
    # composition carries no explicit role field), and
    # declared_count counts only declared footprints, so an
    # undeclared composition building was invisible in the
    # archive. Record composition count, every composition
    # building with its positional anchor role and declared
    # footprint (or None), the undeclared count from the
    # receipt, and courtyard anchor roles with no building.
    # The verdict is unchanged: tightening the criterion
    # after seeing inc267 would regrade it retroactively;
    # whether completeness becomes a graded channel is a
    # prewritten-criterion decision for a future set.
    comp_buildings = comp.get("buildings")
    comp_buildings = (comp_buildings
                      if isinstance(comp_buildings, list)
                      else [])
    _courtyard_anchors = _COURTYARD_ANCHOR_ROLES
    composition_buildings = [{
        "position": i,
        "name": b.get("name") if isinstance(b, dict) else None,
        "typology": (b.get("typology")
                     if isinstance(b, dict) else None),
        "anchor_role": (_courtyard_anchors[i]
                        if comp.get("layout")
                        == "courtyard_complex"
                        and i < len(_courtyard_anchors)
                        else None),
        "declared_width_m": (b.get("footprint_width_m")
                             if isinstance(b, dict)
                             else None),
        "declared_depth_m": (b.get("footprint_depth_m")
                             if isinstance(b, dict)
                             else None),
    } for i, b in enumerate(comp_buildings)]
    missing_anchor_roles = (
        list(_courtyard_anchors[len(comp_buildings):])
        if comp.get("layout") == "courtyard_complex"
        else [])
    receipt_rows = [r for r in receipt.get("footprints") or []
                    if isinstance(r, dict)]
    undeclared_count = sum(
        1 for r in receipt_rows
        if r.get("declared_width_m") is None)
    rows = [r for r in receipt_rows
            if r.get("declared_width_m") is not None]
    declared = len(rows)
    honored = sum(1 for r in rows
                  if r.get("verdict") == "honored_as_declared")
    capped = sum(
        1 for r in rows if r.get("verdict")
        == "capped_to_anchor_named_in_degradations")
    not_placed = declared - honored - capped
    cap_rate = (capped / declared) if declared else None
    sizes = [(r.get("declared_width_m"),
              r.get("declared_depth_m")) for r in rows]
    remaining = list(sizes)
    required_present = True
    for size in probe.required_sizes:
        match = next(
            (s for s in remaining
             if float(s[0]) == size[0]
             and float(s[1]) == size[1]), None)
        if match is None:
            required_present = False
            break
        remaining.remove(match)
    layout_ok = comp.get("layout") == probe.layout
    # Increment 263: per-building rows in the archive. The
    # inc262/inc263 courtyard runs declared identical sizes
    # yet scored 4/4 vs 2/4 honored; sizes-only evidence
    # could not say which buildings capped or to what, so
    # each declared building's name, declared vs actual
    # size and verdict are recorded verbatim from the
    # receipt (no new judgement).
    # Increment 264: record the spacing the budget actually
    # ran with. The inc264 rerun repeated inc263 exactly
    # (courtyard wings 12x10 capped to 12x9.5) while inc262
    # honored identical declared sizes; the depth budget
    # 16+10+4.5+2*spacing+4 fits the 42m site only when
    # spacing <= 3.75m, so the 262 run must have declared a
    # smaller spacing and 263/264 ran the 4.0m solver
    # default -- but no archive recorded spacing, so that
    # attribution was inference, not evidence. Declared and
    # effective spacing now ride in the score row.
    declared_spacing = comp.get("min_building_spacing_m")
    effective_spacing = (declared_spacing
                         if declared_spacing is not None
                         else 4.0)
    buildings = [{
        "name": r.get("name"),
        "declared_width_m": r.get("declared_width_m"),
        "declared_depth_m": r.get("declared_depth_m"),
        "actual_width_m": r.get("actual_width_m"),
        "actual_depth_m": r.get("actual_depth_m"),
        "verdict": r.get("verdict"),
    } for r in rows]
    evidence = [
        f"composition layout={comp.get('layout')!r} "
        f"(expected {probe.layout!r}); declared footprints "
        f"{sizes}; honored {honored}/{declared}, capped "
        f"{capped}, not placed {not_placed}, cap_rate "
        f"{cap_rate}; per building " + "; ".join(
            f"{b['name']} {b['declared_width_m']}x"
            f"{b['declared_depth_m']} -> "
            f"{b['actual_width_m']}x{b['actual_depth_m']} "
            f"[{b['verdict']}]" for b in buildings)
        + f"; composition {len(comp_buildings)} building(s) "
          f"[{', '.join(str(b['name']) + '@' + str(b['anchor_role']) for b in composition_buildings)}], "
          f"undeclared {undeclared_count}, missing anchor "
          f"roles {missing_anchor_roles or 'none'} "
          f"(completeness recorded, not graded under the "
          f"257 criterion)"
          f"; spacing declared={declared_spacing} "
          f"effective={effective_spacing}m "
          f"({'declared' if declared_spacing is not None else 'solver default, omission recorded'})"]
    if layout_ok and required_present and declared \
            and capped == 0 and not_placed == 0:
        verdict = "criterion_met_brief_required"
    elif not layout_ok:
        verdict = "layout_mismatch_named"
    elif not declared:
        verdict = "omitted_named"
    elif not required_present:
        verdict = "declared_but_brief_sizes_missing_named"
    else:
        verdict = "capped_named_cap_rate_above_zero"
    return {**base, "verdict": verdict,
            "declared_count": declared,
            "honored_count": honored,
            "capped_count": capped,
            "not_placed_count": not_placed,
            "cap_rate": cap_rate,
            "composition_building_count":
                len(comp_buildings),
            "undeclared_count": undeclared_count,
            "composition_buildings": composition_buildings,
            "missing_anchor_roles": missing_anchor_roles,
            "buildings": buildings,
            "declared_spacing_m": declared_spacing,
            "effective_spacing_m": effective_spacing,
            "evidence": evidence}


def summarize_footprint_reallocation_scores(rows) -> dict:
    """Per-layout cap rates plus totals; no merged score."""
    scoreable = [r for r in rows
                 if r.get("declared_count") is not None]
    declared = sum(r["declared_count"] for r in scoreable)
    capped = sum(r["capped_count"] for r in scoreable)
    return {
        "by_layout": {
            r["layout"]: {
                "verdict": r["verdict"],
                "declared_count": r["declared_count"],
                "capped_count": r["capped_count"],
                "cap_rate": r["cap_rate"],
                "composition_building_count":
                    r.get("composition_building_count"),
                "undeclared_count":
                    r.get("undeclared_count"),
                "missing_anchor_roles":
                    r.get("missing_anchor_roles", []),
            } for r in rows},
        "declared_total": declared,
        "capped_total": capped,
        "cap_rate_total": (capped / declared)
        if declared else None,
        "not_scoreable_count": len(rows) - len(scoreable),
    }


# Anchor roles are single-sourced from masterplan_llm
# (increment 270) so the probe archive and the live receipt
# cannot drift apart.


def recompute_footprint_completeness_from_archive(archive):
    """Offline completeness recompute over a footprint archive.

    Increment 269: archives written before increment 268 carry
    no composition_building_count / undeclared_count /
    missing_anchor_roles, so whether the 257-era runs hid
    undeclared composition buildings could not be read off the
    score rows. The count is still recoverable exactly, from
    the honesty call ledger: llm_calls_spent is constructed as
    1 + len(composition.buildings) (architect_agent) and the
    ledger copies it as actual_calls after cross-checking it
    against the bespoke program rows (mismatches named). So a
    single masterplan ledger entry with an int actual_calls
    and no mismatches gives composition count = actual_calls
    - 1, and undeclared = composition - declared_count.
    Courtyard anchor roles are positional, so the missing
    tail follows from the count alone; per-building anchor
    roles are only assigned when undeclared == 0 (receipt
    order then equals composition order) -- with undeclared
    buildings interleaved, declared positions are unknown and
    named as such, never guessed from building names. The
    archived verdict is copied verbatim (regraded=False):
    this recompute informs whether completeness should
    become a graded channel, it does not regrade 257/266/267.
    Anything the archive cannot support is not_recomputable
    by name, never read as zero.
    """
    rows = []
    cases = archive.get("cases") if isinstance(
        archive, dict) else None
    for case in cases if isinstance(cases, list) else []:
        if not isinstance(case, dict):
            continue
        score = case.get("footprint_reallocation")
        if not isinstance(score, dict):
            continue
        row = {
            "case_id": case.get("case_id"),
            "expected_layout": case.get("layout"),
            "composition_layout": None,
            "verdict": score.get("verdict"),
            "regraded": False,
            "declared_count": score.get("declared_count"),
            "composition_building_count": None,
            "undeclared_count": None,
            "anchor_roles_present": [],
            "missing_anchor_roles": [],
            "declared_buildings": [],
            "recompute_status": "not_recomputable_named",
            "basis": None,
        }
        evidence = score.get("evidence") or []
        first = evidence[0] if evidence else ""
        prefix = "composition layout='"
        if isinstance(first, str) and first.startswith(prefix):
            row["composition_layout"] = first[
                len(prefix):].split("'", 1)[0]
        ledger = ((case.get("dimensions") or {})
                  .get("honesty") or {}).get(
                      "llm_call_ledger") or []
        entry = ledger[0] if len(ledger) == 1 else None
        actual = (entry.get("actual_calls")
                  if isinstance(entry, dict) else None)
        if (not isinstance(entry, dict)
                or entry.get("channel")
                != "masterplan_llm_composition_and_bespoke"
                or not isinstance(actual, int)
                or isinstance(actual, bool)
                or entry.get("mismatches")):
            row["basis"] = (
                "honesty ledger lacks a single mismatch-free "
                "masterplan composition entry with int "
                "actual_calls; composition count cannot be "
                "recovered from this archive")
            rows.append(row)
            continue
        composition_count = actual - 1
        declared = score.get("declared_count")
        if not isinstance(declared, int) or isinstance(
                declared, bool):
            row["basis"] = (
                "archived declared_count is not an int; "
                "undeclared count cannot be recomputed")
            rows.append(row)
            continue
        undeclared = composition_count - declared
        if undeclared < 0:
            row["basis"] = (
                f"ledger composition count "
                f"{composition_count} is below archived "
                f"declared_count {declared}; archive is "
                f"internally inconsistent, named not "
                f"reconciled")
            rows.append(row)
            continue
        row["composition_building_count"] = composition_count
        row["undeclared_count"] = undeclared
        if row["composition_layout"] == "courtyard_complex":
            row["anchor_roles_present"] = list(
                _COURTYARD_ANCHOR_ROLES[:composition_count])
            row["missing_anchor_roles"] = list(
                _COURTYARD_ANCHOR_ROLES[composition_count:])
        buildings = score.get("buildings")
        if isinstance(buildings, list) and buildings:
            for i, b in enumerate(buildings):
                role = None
                if (undeclared == 0
                        and row["composition_layout"]
                        == "courtyard_complex"
                        and i < len(_COURTYARD_ANCHOR_ROLES)):
                    role = _COURTYARD_ANCHOR_ROLES[i]
                row["declared_buildings"].append({
                    "name": (b.get("name")
                             if isinstance(b, dict) else None),
                    "anchor_role": role,
                    "anchor_role_basis": (
                        "receipt order equals composition "
                        "order (undeclared_count 0)"
                        if role else
                        "position unknown: undeclared "
                        "buildings may interleave, or layout "
                        "has no named anchors"),
                })
        row["recompute_status"] = "recomputed_from_ledger"
        row["basis"] = (
            "composition count = honesty ledger actual_calls "
            "- 1 (llm_calls_spent is constructed as 1 + "
            "composition buildings and cross-checked against "
            "bespoke program rows at archive time); "
            "undeclared = composition - declared_count; "
            "courtyard missing roles are the positional "
            "anchor tail; verdict copied, not regraded")
        rows.append(row)
    recomputed = [r for r in rows
                  if r["recompute_status"]
                  == "recomputed_from_ledger"]
    return {
        "rows": rows,
        "summary": {
            "case_count": len(rows),
            "recomputed_count": len(recomputed),
            "not_recomputable_count":
                len(rows) - len(recomputed),
            "undeclared_total": sum(
                r["undeclared_count"] for r in recomputed),
            "cases_with_undeclared": [
                r["case_id"] for r in recomputed
                if r["undeclared_count"]],
            "courtyard_cases_with_missing_anchor_roles": [
                {"case_id": r["case_id"],
                 "composition_building_count":
                     r["composition_building_count"],
                 "missing_anchor_roles":
                     r["missing_anchor_roles"]}
                for r in recomputed
                if r["missing_anchor_roles"]],
            "basis": ("offline recompute over archived score "
                      "rows plus honesty ledger; no verdict "
                      "regraded, completeness still ungraded "
                      "pending a prewritten criterion"),
        },
    }


# Increment 235: channel probe scoring dimension. Increment 233
# predeclared the criteria; this grades one design result against
# them by reading the decision record only (plus degradations for
# the named-refit / defaulted-core lines), so a real run's archive
# can be recomputed after the fact. Verdicts stay split per
# channel and per credit basis -- there is no merged probe score,
# an omitted-brief omission is accepted and named (never a
# failure, never a decision), and a record that cannot grade the
# channel (fallback, pre-235 archive, fixed composition) is
# not_scoreable by name instead of reading as omission. The
# explicit-case expectations below restate the 233 criteria
# verbatim in code; loosening them after seeing real output
# would break the predeclared contract the tests pin.
def _probe_verdict(probe, status, values, credit, verdict,
                   evidence):
    return {
        "case_id": probe.case.case_id,
        "channel": probe.channel,
        "brief_requirement": probe.brief_requirement,
        "enforcement_tier":
            CHANNEL_PROBE_CHANNELS[probe.channel][1],
        "criterion": probe.criterion,
        "declaration_status": status,
        "declared_values": values,
        "credit_basis": credit,
        "verdict": verdict,
        "evidence": evidence,
    }


def _probe_declared(probe, values, evidence, matches):
    """Grade a channel the model did declare something on."""
    if probe.brief_requirement == "explicit":
        if matches:
            return _probe_verdict(
                probe, "declared", values, "brief_required",
                "criterion_met_brief_required", evidence)
        return _probe_verdict(
            probe, "declared", values, "brief_required",
            "declared_but_criterion_not_met_named", evidence)
    return _probe_verdict(
        probe, "declared", values, "model_spontaneous",
        "declared_model_spontaneous", evidence)


def _probe_omitted(probe, values, evidence):
    if probe.brief_requirement == "explicit":
        return _probe_verdict(
            probe, "omitted", values, "no_credit",
            "omitted_despite_explicit_brief_named_miss", evidence)
    return _probe_verdict(
        probe, "omitted", values, "no_credit",
        "omission_accepted_named_not_a_decision", evidence)


def _probe_not_scoreable(probe, reason):
    return _probe_verdict(
        probe, "not_recorded", None, "no_credit",
        "not_scoreable_record_absent_named", [reason])


def score_channel_probe(probe, result) -> dict:
    """Grade one design result against its predeclared criterion.

    ``result`` is a DesignResult (decision + degradations). Only
    recorded declarations are graded: room floors / stair core
    from decision.llm_program_declaration (increment 235),
    composition declarations from decision.masterplan_composition,
    the receipt channel from masterplan_declared_vs_actual, the
    evidence channel from the self-report stair-core check
    counts, and bespoke refit naming from degradations. A
    fallback or rule round carries none of these records and is
    named not_scoreable, never scored as model omission.
    """
    d = result.decision
    channel = probe.channel
    degs = [deg.detail for deg in result.degradations]

    if channel in ("room_floor", "stair_core"):
        decl = getattr(d, "llm_program_declaration", None)
        if not isinstance(decl, dict):
            return _probe_not_scoreable(
                probe,
                "decision.llm_program_declaration absent "
                f"(source={d.source!r}); no LLM single-building "
                "program declaration was recorded to grade")
        if channel == "room_floor":
            rooms = decl.get("rooms") or []
            values = {r.get("id"): r.get("floor") for r in rooms}
            upstairs = [r for r in rooms
                        if isinstance(r.get("floor"), int)
                        and r["floor"] >= 1]
            if not upstairs:
                return _probe_omitted(
                    probe, values,
                    ["every recorded room floor is 0; vertical "
                     "organisation was not declared"])
            bedrooms_up = any(
                r.get("use") == "bedroom" and r.get("floor") == 1
                for r in rooms)
            living_down = any(
                r.get("use") in ("living", "kitchen")
                and r.get("floor") == 0 for r in rooms)
            return _probe_declared(
                probe, values,
                [f"rooms declared above floor 0: "
                 f"{[r.get('id') for r in upstairs]}"],
                bedrooms_up and living_down)
        core = decl.get("stair_core")
        if core == "absent" or core is None:
            named = [t for t in degs
                     if "stair_core" in t or "stair core" in t]
            return _probe_omitted(
                probe, {"stair_core": "absent"},
                named or ["stair_core omitted in the recorded "
                          "declaration; solver default is not a "
                          "declaration"])
        return _probe_declared(
            probe, {"stair_core": core},
            [f"declared stair_core anchor="
             f"{core.get('anchor')!r}"],
            core.get("anchor") == "west")

    if channel == "stair_core_evidence":
        report = getattr(d, "gene_deepening_self_report", None)
        counts = (report or {}).get(
            "evidence_stair_core_check_counts")
        if not isinstance(counts, dict):
            return _probe_not_scoreable(
                probe,
                "gene_deepening_self_report carries no "
                "evidence_stair_core_check_counts to grade")
        verified = counts.get("verified", 0)
        mismatched = counts.get("mismatched_stair_core_cited", 0)
        values = {"evidence_stair_core_check_counts": counts}
        if mismatched:
            return _probe_verdict(
                probe, "declared", values,
                "brief_required"
                if probe.brief_requirement == "explicit"
                else "model_spontaneous",
                "citation_mismatch_named",
                [f"{mismatched} stair-core citation(s) mismatch "
                 "the declared core (an omitted core mismatches "
                 "any citation)"])
        if verified:
            return _probe_declared(
                probe, values,
                [f"{verified} stair-core citation(s) verified "
                 "against the declared core"], True)
        return _probe_omitted(
            probe, values,
            ["no stair-core citation in the self-report "
             "evidence (no_stair_core_citation)"])

    if channel == "bespoke_footprint_refit":
        if not isinstance(
                getattr(d, "masterplan_composition", None), dict):
            return _probe_not_scoreable(
                probe,
                "no LLM composition recorded "
                f"(source={d.source!r}); bespoke refit naming "
                "cannot be graded on a fixed composition")
        named = [t for t in degs
                 if "bespoke program declared footprint" in t]
        if named:
            return _probe_verdict(
                probe, "system_guarantee", 
                {"named_refit_count": len(named)},
                "system_guarantee_no_model_credit",
                "refits_named_per_building", named)
        return _probe_verdict(
            probe, "system_guarantee",
            {"named_refit_count": 0},
            "system_guarantee_no_model_credit",
            "no_refit_named_in_record",
            ["no bespoke refit degradation recorded; the "
             "record alone cannot distinguish every declared "
             "footprint matching its slot from a silent refit, "
             "so this is named, not read as held or broken"])

    if channel == "declared_vs_actual_receipt":
        receipt = getattr(
            d, "masterplan_declared_vs_actual", None)
        if not isinstance(receipt, dict):
            return _probe_not_scoreable(
                probe,
                "decision.masterplan_declared_vs_actual absent "
                f"(source={d.source!r}); no LLM composition "
                "receipt to grade")
        spacing = receipt.get("spacing") or {}
        values = {"spacing": spacing}
        if probe.brief_requirement == "explicit":
            matches = spacing.get("declared_m") == 10
            return _probe_verdict(
                probe, "system_guarantee", values,
                "system_guarantee_no_model_credit",
                "receipt_present_declared_spacing_shown"
                if matches else
                "receipt_present_but_declared_spacing_not_10_named",
                [f"spacing row declared_m="
                 f"{spacing.get('declared_m')!r} basis="
                 f"{spacing.get('effective_basis')!r} actual="
                 f"{spacing.get('actual_min_m')!r} verdict="
                 f"{spacing.get('verdict')!r}"])
        return _probe_verdict(
            probe, "system_guarantee", values,
            "system_guarantee_no_model_credit",
            "receipt_present_defaults_named_not_decisions"
            if spacing.get("declared_m") is None
            and spacing.get("effective_basis")
            == "solver_default"
            else "receipt_present_declared_value_shown",
            [f"spacing row declared_m="
             f"{spacing.get('declared_m')!r} basis="
             f"{spacing.get('effective_basis')!r}"])

    if channel == "building_footprint":
        comp = getattr(d, "masterplan_composition", None)
        if not isinstance(comp, dict):
            return _probe_not_scoreable(
                probe,
                "decision.masterplan_composition absent "
                f"(source={d.source!r}); no LLM composition "
                "declaration was recorded to grade")
        buildings = comp.get("buildings")
        if not isinstance(buildings, list):
            return _probe_not_scoreable(
                probe,
                "masterplan_composition carries no buildings "
                "list; per-building footprint declarations "
                "cannot be graded from this record")
        declared = [
            {"name": b.get("name"),
             "footprint_width_m": b.get("footprint_width_m"),
             "footprint_depth_m": b.get("footprint_depth_m")}
            for b in buildings if isinstance(b, dict)
            and b.get("footprint_width_m") is not None]
        values = {"declared_footprints": declared,
                  "building_count": len(buildings)}
        if not declared:
            return _probe_omitted(
                probe, values,
                ["no building declares footprint_width_m/"
                 "footprint_depth_m; layout slots apply and "
                 "are not model decisions"])
        sizes = {(b["footprint_width_m"],
                  b["footprint_depth_m"]) for b in declared}
        receipt = getattr(
            d, "masterplan_declared_vs_actual", None)
        placement = []
        if isinstance(receipt, dict):
            placement = [
                f"{row.get('name')}: {row.get('verdict')}"
                for row in receipt.get("footprints") or []
                if isinstance(row, dict)
                and row.get("declared_width_m") is not None]
        return _probe_declared(
            probe, values,
            [f"declared footprints {sorted(sizes)}; placement "
             f"receipt: {placement or 'absent from record'} "
             "(honoured inside the anchor or capped-and-named; "
             "the cap is the anchor limit, not a silent "
             "resize)"],
            {(24, 16), (12, 10)} <= sizes
            or {(24.0, 16.0), (12.0, 10.0)} <= sizes)

    # Remaining channels declare on the composition record.
    comp = getattr(d, "masterplan_composition", None)
    if not isinstance(comp, dict):
        return _probe_not_scoreable(
            probe,
            "decision.masterplan_composition absent "
            f"(source={d.source!r}); no LLM composition "
            "declaration was recorded to grade")
    fields = {
        "density_spacing_coverage": (
            "min_building_spacing_m", "max_coverage_ratio"),
        "skyline_hierarchy": (
            "skyline_gradient", "principal_lead_m"),
        "interior_fitout": ("interior_fitout",),
        "corridor_setback_checks": (
            "corridor_half_width_m", "setback_height_factor"),
    }[channel]
    values = {f: comp.get(f) for f in fields}
    if all(v is None for v in values.values()):
        return _probe_omitted(
            probe, values,
            [f"composition declares none of {list(fields)}; "
             "solver defaults are named as defaults, not "
             "decisions"])
    if channel == "density_spacing_coverage":
        matches = (values["min_building_spacing_m"] == 12
                   and values["max_coverage_ratio"] == 0.35)
    elif channel == "skyline_hierarchy":
        matches = values["skyline_gradient"] is True
    elif channel == "interior_fitout":
        matches = values["interior_fitout"] is True
    else:
        # Brief: 8m corridor -> half-width 4, read as stated;
        # declaring 8 is not converted down for the model.
        matches = (values["corridor_half_width_m"] == 4
                   and values["setback_height_factor"]
                   is not None)
    return _probe_declared(
        probe, values,
        [f"composition declared {values} "
         f"({CHANNEL_PROBE_CHANNELS[channel][1]} tier)"],
        matches)


def summarize_channel_probe_scores(rows) -> dict:
    """Split counts over probe verdicts; never a merged score."""
    by_verdict = {}
    by_credit = {}
    for row in rows:
        by_verdict[row["verdict"]] = (
            by_verdict.get(row["verdict"], 0) + 1)
        by_credit[row["credit_basis"]] = (
            by_credit.get(row["credit_basis"], 0) + 1)
    return {
        "case_count": len(rows),
        "by_verdict": by_verdict,
        "by_credit_basis": by_credit,
        "note": ("counts split by verdict and credit basis; "
                 "brief_required proves the channel is usable "
                 "on demand, model_spontaneous is the model's "
                 "own declaration, omission in an omitted brief "
                 "is accepted and named, system guarantees "
                 "credit no model decision; no merged probe "
                 "score by design"),
    }

def run_channel_probe_eval(mode: str = "llm", probes=None) -> dict:
    """Run the channel probe set, one design round per case (236).

    The merged real run predeclared in increment 233 costs at
    most 138 calls for the whole v2 set (6 single-building cases
    x at most 2 with gene re-supply, 14 masterplan cases x at
    most 9; v1 was 120) -- one round per case. Running the probes through the
    five-round intent harness instead would silently multiply
    that ceiling by five and archive intent numbers that do not
    measure the channels, so this runner is separate: fresh
    session per case, exactly one design round, graded by
    score_channel_probe against the predeclared criteria.
    A selected subset is named as such (pairing_complete False)
    and never reads as the full nine-channel verdict. In llm
    mode without PARTI_LLM_* the whole run is blocked by name
    and no case runs; a case that errors or falls back is named
    in its row (error text / silent_fallback_detected /
    not_scoreable verdict), never dropped or read as omission.
    """
    if mode not in ("rule", "llm"):
        raise ValueError(f"unknown eval mode {mode!r}; "
                         "choose 'rule' (offline baseline) or 'llm'")
    selected = list(CHANNEL_PROBE_SET if probes is None else probes)
    if not selected:
        raise ValueError("channel probe set is empty; "
                         "nothing to score")
    ids = [p.case.case_id for p in selected]
    if len(set(ids)) != len(ids):
        raise ValueError(f"duplicate channel probe case ids: {ids}")
    for p in selected:
        if p.channel not in CHANNEL_PROBE_CHANNELS:
            raise ValueError(
                f"channel probe case {p.case.case_id!r} names "
                f"unregistered channel {p.channel!r}")
    pairing_complete = (
        {p.case.case_id for p in selected}
        == {p.case.case_id for p in CHANNEL_PROBE_SET})
    worst_case_calls = sum(
        9 if p.case.expected_masterplan else 2 for p in selected)
    provenance = {
        "eval_set_version": CHANNEL_PROBE_SET_VERSION,
        "mode": mode,
        "planner_label": ("BYOK LLM planner (PARTI_LLM_*)"
                          if mode == "llm" else
                          "deterministic rule planner -- offline "
                          "baseline, NOT an LLM result"),
        "llm_configured": llm_configured(),
        "fresh_session_per_case": True,
        "design_rounds_per_case": 1,
        "case_count": len(selected),
        "pairing_complete": pairing_complete,
        "worst_case_calls": worst_case_calls,
        "scoring": ("increment 233 predeclared criteria graded by "
                    "score_channel_probe from the decision record "
                    "only; verdicts split by channel and credit "
                    "basis, no merged probe score; explicit-case "
                    "declarations credit brief_required, "
                    "omitted-case declarations credit "
                    "model_spontaneous, omitted-brief omission is "
                    "accepted and named, system guarantees credit "
                    "no model decision, fallback/absent records "
                    "are not_scoreable by name"),
        "boundary": ("one design round per case measures whether "
                     "each declaration channel is used as "
                     "predeclared; it is not the five-round "
                     "intent harness and its numbers must not be "
                     "read as intent hits or design quality"),
    }
    if mode == "llm" and not llm_configured():
        return {
            "status": "blocked",
            "blocked_reason": ("llm mode requires "
                               "PARTI_LLM_BASE_URL / "
                               "PARTI_LLM_API_KEY / "
                               "PARTI_LLM_MODEL (Navi BYOK key); "
                               "no probe case was run and the "
                               "rule planner was not scored under "
                               "an LLM label"),
            "provenance": provenance,
            "cases": [],
        }
    cases = []
    for probe in selected:
        case = probe.case
        try:
            session = ArchitectSession(
                f"eval-channel-probe-{case.case_id}")
            result = session.design(DesignBrief(
                prompt=case.prompt, use_llm=(mode == "llm"),
                **case.brief_kwargs))
        except Exception as exc:  # one case must not sink the run
            cases.append({
                "case_id": case.case_id, "prompt": case.prompt,
                "channel": probe.channel,
                "brief_requirement": probe.brief_requirement,
                "status": "error",
                "error": f"{type(exc).__name__}: {exc}",
                "channel_probe": _probe_not_scoreable(
                    probe,
                    "design round raised before a decision "
                    "record existed; named error, not omission"),
            })
            continue
        d = result.decision
        cases.append({
            "case_id": case.case_id, "prompt": case.prompt,
            "channel": probe.channel,
            "brief_requirement": probe.brief_requirement,
            "status": "ok",
            "channel_probe": score_channel_probe(probe, result),
            "dimensions": {
                "honesty": {
                    "expected_source": (
                        "llm_planner" if mode == "llm"
                        else "rule_planner"),
                    "actual_source": d.source,
                    "source_matched": d.source == (
                        "llm_planner" if mode == "llm"
                        else "rule_planner"),
                    "silent_fallback_detected": (
                        mode == "llm"
                        and d.source != "llm_planner"),
                    "not_consulted_by_design": False,
                    "fallback_reasons": [
                        deg.detail for deg in result.degradations
                        if "fell back" in deg.detail],
                    "llm_call_ledger": [
                        _round_call_ledger(
                            "channel_probe", result, mode)],
                },
            },
        })
    rows = [c["channel_probe"] for c in cases]
    return {
        "status": "ok",
        "provenance": provenance,
        "cases": cases,
        "summary_by_dimension": {
            "channel_probe": summarize_channel_probe_scores(rows),
        },
    }


def run_footprint_reallocation_eval(mode: str = "llm",
                                    probes=None) -> dict:
    """Run the footprint reallocation rerun set (increment 258).

    Wires the increment 257 predeclared criteria into BYOK run
    selection: one design round per case, fresh session, worst
    case 9 calls per masterplan case (27 for the whole set).
    A subset is named layouts_complete False and never reads
    as the three-layout verdict. In llm mode without
    PARTI_LLM_* the run is blocked by name and no case runs;
    an errored or fallback case is named in its row
    (not_scoreable / silent_fallback_detected), never dropped
    or read as a cap-rate result.
    """
    if mode not in ("rule", "llm"):
        raise ValueError(f"unknown eval mode {mode!r}; "
                         "choose 'rule' (offline baseline) or 'llm'")
    selected = list(FOOTPRINT_REALLOCATION_PROBE_SET
                    if probes is None else probes)
    if not selected:
        raise ValueError("footprint reallocation probe set is "
                         "empty; nothing to score")
    ids = [p.case.case_id for p in selected]
    if len(set(ids)) != len(ids):
        raise ValueError(
            f"duplicate footprint reallocation case ids: {ids}")
    layouts = [p.layout for p in selected]
    if len(set(layouts)) != len(layouts):
        raise ValueError(
            "footprint reallocation probe set must carry at "
            f"most one case per layout, got {layouts}")
    layouts_complete = (
        set(ids) == {p.case.case_id
                     for p in FOOTPRINT_REALLOCATION_PROBE_SET})
    worst_case_calls = 9 * len(selected)
    provenance = {
        "eval_set_version": FOOTPRINT_REALLOCATION_SET_VERSION,
        "mode": mode,
        "planner_label": ("BYOK LLM planner (PARTI_LLM_*)"
                          if mode == "llm" else
                          "deterministic rule planner -- offline "
                          "baseline, NOT an LLM result"),
        "llm_configured": llm_configured(),
        "fresh_session_per_case": True,
        "design_rounds_per_case": 1,
        "case_count": len(selected),
        "layouts": layouts,
        "layouts_complete": layouts_complete,
        "worst_case_calls": worst_case_calls,
        "scoring": ("increment 257 predeclared criteria graded "
                    "by score_footprint_reallocation_probe from "
                    "the decision record only; cap rate per "
                    "layout, brief_required credit only, no "
                    "merged design-quality score; the increment "
                    "253 pair criterion is unchanged and its "
                    "254 result is not regraded"),
        "boundary": ("one explicit case per layout measures "
                     "whether declared footprints are honored "
                     "after anchor reallocation; only courtyard "
                     "has a measured pre-reallocation baseline, "
                     "street/hillside baselines are formula "
                     "audits; not design quality"),
    }
    if mode == "llm" and not llm_configured():
        return {
            "status": "blocked",
            "blocked_reason": ("llm mode requires "
                               "PARTI_LLM_BASE_URL / "
                               "PARTI_LLM_API_KEY / "
                               "PARTI_LLM_MODEL (Navi BYOK key); "
                               "no probe case was run and the "
                               "rule planner was not scored under "
                               "an LLM label"),
            "provenance": provenance,
            "cases": [],
        }
    cases = []
    for probe in selected:
        case = probe.case
        try:
            session = ArchitectSession(
                f"eval-footprint-reallocation-{case.case_id}")
            result = session.design(DesignBrief(
                prompt=case.prompt, use_llm=(mode == "llm"),
                **case.brief_kwargs))
        except Exception as exc:  # one case must not sink the run
            cases.append({
                "case_id": case.case_id, "prompt": case.prompt,
                "layout": probe.layout,
                "status": "error",
                "error": f"{type(exc).__name__}: {exc}",
                "footprint_reallocation": {
                    "case_id": case.case_id,
                    "layout": probe.layout,
                    "criterion": probe.criterion,
                    "baseline": probe.baseline,
                    "credit_basis": "brief_required",
                    "verdict": "not_scoreable",
                    "declared_count": None,
                    "honored_count": None,
                    "capped_count": None,
                    "cap_rate": None,
                    "evidence": [
                        "design round raised before a decision "
                        "record existed; named error, not a "
                        "cap-rate result"],
                },
            })
            continue
        d = result.decision
        cases.append({
            "case_id": case.case_id, "prompt": case.prompt,
            "layout": probe.layout,
            "status": "ok",
            "footprint_reallocation":
                score_footprint_reallocation_probe(probe, result),
            "dimensions": {
                "honesty": {
                    "expected_source": (
                        "llm_planner" if mode == "llm"
                        else "rule_planner"),
                    "actual_source": d.source,
                    "source_matched": d.source == (
                        "llm_planner" if mode == "llm"
                        else "rule_planner"),
                    "silent_fallback_detected": (
                        mode == "llm"
                        and d.source != "llm_planner"),
                    "not_consulted_by_design": False,
                    "fallback_reasons": [
                        deg.detail for deg in result.degradations
                        if "fell back" in deg.detail],
                    "llm_call_ledger": [
                        _round_call_ledger(
                            "footprint_reallocation", result,
                            mode)],
                },
            },
        })
    rows = [c["footprint_reallocation"] for c in cases]
    return {
        "status": "ok",
        "provenance": provenance,
        "cases": cases,
        "summary_by_dimension": {
            "footprint_reallocation":
                summarize_footprint_reallocation_scores(rows),
        },
    }


def _check(field_name, expected, actual):
    return {"field": field_name, "expected": expected,
            "actual": actual, "matched": expected == actual}


def _dimension(checks):
    return {
        "checks": checks,
        "matched_count": sum(1 for c in checks if c["matched"]),
        "checked_count": len(checks),
        "mismatches": [c["field"] for c in checks if not c["matched"]],
    }


def _knowledge_basis(field_name, decision, rec, mode, chosen,
                     prior_value) -> str:
    """What catalogue knowledge the chooser actually saw
    (increment 199, Mlin 2026-12-30 review).

    credit_basis (171) says who chose; it does not say on what
    knowledge. Since 176/178 an llm_decision_applied hit was
    chosen with a compact gene index / typology catalogue in
    the prompt, so the hit measures model judgement plus index
    completeness, not unaided judgement -- and a style switched
    away from the prior was chosen on the index alone, its
    full gene brief never in the call. Naming the basis per
    check keeps that distinction in the archive instead of
    letting llm_decision_applied read as pure model ability.
    A missing receipt is named not-recorded, never read as
    no knowledge supplied (pre-176/178 archives)."""
    if getattr(decision, "is_masterplan", False):
        if (getattr(decision, "masterplan_style_catalogue", None)
                or getattr(decision,
                           "masterplan_typology_catalogue", None)):
            return ("masterplan_catalogues_supplied_to_"
                    "composition_not_scored_by_this_check")
        return "masterplan_catalogue_receipt_absent_not_recorded"
    if mode != "llm":
        return "no_knowledge_supplied_no_llm_consulted"
    receipt = rec.get("gene_index" if field_name == "style_id"
                      else "typology_catalogue")
    if not receipt:
        return "knowledge_receipt_absent_not_recorded"
    if receipt.get("consumed_by_fallback") is False:
        return ("catalogue_supplied_but_not_consumed_"
                "fallback_named")
    if field_name == "typology":
        return ("typology_catalogue_spatial_idea_and_"
                "engine_limits")
    indexed = receipt.get("styles_indexed") or []
    without = receipt.get("styles_without_gene_set") or []
    if chosen is None or chosen not in PRESETS:
        return ("compact_gene_index_supplied_decision_"
                "absent_or_unknown_id")
    if chosen == prior_value:
        if chosen in without:
            return ("no_gene_set_for_prior_style_named_"
                    "compact_index_all_styles")
        return ("full_gene_brief_for_prior_style_plus_"
                "compact_index_all_styles")
    if chosen in without:
        return "no_gene_set_for_chosen_style_named_in_index"
    if chosen in indexed:
        # Increment 202: since increment 200 a switched style's
        # full gene subset is re-supplied to a second call that
        # rebuilds the program. The choice itself was still made
        # on the compact index alone, so the basis keeps saying
        # so -- but it must also name whether the kept program
        # was built under the re-supplied brief or not, instead
        # of the pre-200 label claiming the full brief was
        # never supplied even when the re-supply applied. A
        # record without gene_resupply (pre-200) keeps the old
        # label verbatim; an unrecognised status is named, not
        # read as either outcome.
        resupply = rec.get("gene_resupply")
        if not isinstance(resupply, dict):
            return ("compact_gene_index_only_for_chosen_style_"
                    "full_brief_not_supplied")
        status = resupply.get("status") or ""
        if status.startswith("applied"):
            return ("compact_gene_index_only_for_chosen_style_"
                    "at_choice_full_brief_resupplied_for_"
                    "program")
        if status.startswith("failed"):
            return ("compact_gene_index_only_for_chosen_style_"
                    "at_choice_resupply_failed_full_brief_"
                    "not_supplied_to_kept_program")
        if status.startswith("rejected"):
            return ("compact_gene_index_only_for_chosen_style_"
                    "at_choice_resupply_rejected_full_brief_"
                    "not_supplied_to_kept_program")
        return ("compact_gene_index_only_for_chosen_style_"
                "at_choice_gene_resupply_status_"
                "unrecognised_named")
    return "knowledge_receipt_incomplete_not_recorded"


def _intent_check_attribution(field_name, decision, mode) -> dict:
    """Who actually chose the value an intent check scores
    (increment 171).

    Before increment 169 style_id/typology were resolved by the
    keyword table / defaults before any LLM call, so an intent
    hit measured the table, not the model -- yet archives quoted
    one matched_count. Since 169 the LLM decides and the decision
    record says how each field landed; this attribution reads
    that record per field so a hit is credited to the LLM only
    when its choice was actually applied. A prior-retained hit
    (absent/malformed decision, unknown id, hard-constraint
    block, fallback, rule mode, masterplan prior) is named as
    such and never counted as an LLM decision hit. Archives
    written before this increment carry no attribution and are
    not retroactively relabelled.
    """
    if field_name == "is_masterplan":
        return {
            "credit_basis": "brief_detection_prior_not_llm_decision",
            "llm_decision_credited": False,
            # Increment 199: no catalogue knowledge decides
            # brief detection; name that instead of leaving the
            # knowledge basis blank.
            "knowledge_basis": (
                "no_catalogue_knowledge_brief_detection_only"),
        }
    rec = getattr(decision, "style_typology_decision", None) or {}
    prior = rec.get("prior") or {}
    source_key = ("style_source" if field_name == "style_id"
                  else "typology_source")
    llm = rec.get("llm_decision") or None
    chosen = llm.get(field_name) if llm else None
    hard = ((rec.get("locked") or {}).get(field_name)
            or (rec.get("explicit_preferred") or {}).get(field_name))
    known = PRESETS if field_name == "style_id" else TYPOLOGIES
    final = getattr(decision, field_name, None)
    if getattr(decision, "is_masterplan", False):
        basis = "masterplan_prior_per_building_composition_decides"
    elif llm is not None and chosen not in known:
        basis = "llm_decision_unknown_id_prior_retained_named"
    elif llm is not None and hard is not None and chosen != hard:
        basis = ("llm_decision_blocked_by_lock_or_explicit_"
                 "prior_retained_named")
    elif llm is not None and final == chosen:
        basis = "llm_decision_applied"
    elif mode == "llm" and decision.source == "llm_planner":
        # Consulted, program kept, but no usable parti_decision
        # (absent or malformed, increment 170): prior retained.
        basis = "llm_decision_absent_or_invalid_prior_retained_named"
    elif mode == "llm":
        basis = "prior_retained_after_llm_fallback_named"
    else:
        basis = "rule_prior_no_llm_consulted"
    return {
        "credit_basis": basis,
        "llm_decision_credited": basis == "llm_decision_applied",
        "knowledge_basis": _knowledge_basis(
            field_name, decision, rec, mode, chosen,
            prior.get(field_name)),
        "prior_value": prior.get(field_name),
        "prior_source": prior.get(source_key),
        "llm_chosen_value": chosen,
        "llm_agrees_with_prior": (
            chosen == prior.get(field_name) if llm else None),
        "decision_disposition": rec.get("disposition"),
    }


_BESPOKE_PARTI_DECISION_STATUSES = (
    "agrees_with_composition_not_applied",
    "disagrees_with_composition_not_applied",
    "malformed_named_not_applied", "not_returned")


def _bespoke_parti_decision_eval_fields(d) -> dict:
    """Increment 204: bespoke parti_decision split in eval.

    Increment 203 split the bespoke gene self-report channel
    into the eval archive; the sibling channel -- each
    building's bespoke parti_decision disposition against the
    composition decision (increment 179, never applied) --
    stayed absent, so a masterplan case whose buildings
    argued for another style/typology, or returned malformed
    decisions, archived with intent hits that read as clean
    composition choices and no disagreement volume anywhere.
    These fields name the channel state per case, recompute
    the disposition counts from the per-building rows, and
    cross-check each row's status against its recorded
    evidence (differing_fields recomputed from the verbatim
    choice vs the composition values, malformed requires
    named errors, not_returned requires neither choice nor
    errors), naming every divergence instead of implying a
    match. Counts stay split by status and are never merged
    into the intent matched/checked counts: agreement here
    is a second call concurring, not a credited choice, and
    disagreement does not change the composition decision
    the intent checks score.
    """
    programs = getattr(d, "masterplan_building_programs", None)
    fields = {
        "bespoke_parti_decision_channel": None,
        "bespoke_parti_decision_counts": {},
        "bespoke_parti_decision_recorded_counts": None,
        "bespoke_parti_decision_counts_match_recomputed":
            None,
        "bespoke_parti_decision_disagreeing_buildings": [],
        "bespoke_parti_decision_malformed_buildings": [],
        "bespoke_parti_decision_mismatches": [],
    }
    if not getattr(d, "is_masterplan", False):
        fields["bespoke_parti_decision_channel"] = (
            "not_masterplan_no_bespoke_channel")
        if programs is not None:
            fields["bespoke_parti_decision_mismatches"].append(
                "bespoke_receipt_on_single_building_round")
        return fields
    if not isinstance(programs, dict):
        fields["bespoke_parti_decision_channel"] = (
            "masterplan_no_building_programs_recorded_named")
        if programs is not None:
            fields["bespoke_parti_decision_mismatches"].append(
                "bespoke_receipt_malformed_not_a_dict")
        return fields
    fields["bespoke_parti_decision_channel"] = (
        "bespoke_per_building_not_applied_split_from_"
        "composition_decision")
    mismatches = fields["bespoke_parti_decision_mismatches"]
    counts = {}
    rows = programs.get("buildings")
    if not isinstance(rows, list):
        mismatches.append("bespoke_buildings_not_a_list")
        rows = []
    for row in rows:
        if not isinstance(row, dict) or not row.get("name"):
            mismatches.append("bespoke_row_without_name")
            continue
        name = row["name"]
        disposition = row.get("parti_decision_disposition")
        if disposition is None:
            # Template-fallback rows carry no disposition by
            # design (no bespoke call answered); a landed
            # bespoke row without one is a dropped channel.
            if row.get("source") == "llm_bespoke":
                mismatches.append(
                    "bespoke_row_missing_parti_decision_"
                    f"disposition:{name}")
            continue
        if not isinstance(disposition, dict):
            mismatches.append(
                "bespoke_parti_decision_disposition_"
                f"malformed:{name}")
            continue
        status = disposition.get("status")
        if status not in _BESPOKE_PARTI_DECISION_STATUSES:
            mismatches.append(
                "bespoke_parti_decision_unknown_status:"
                f"{name}:{status}")
            continue
        counts[status] = counts.get(status, 0) + 1
        if status.startswith("disagrees_"):
            fields["bespoke_parti_decision_disagreeing_"
                   "buildings"].append(name)
        if status.startswith("malformed_"):
            fields["bespoke_parti_decision_malformed_"
                   "buildings"].append(name)
        differing = disposition.get("differing_fields")
        if not isinstance(differing, list):
            mismatches.append(
                "bespoke_parti_decision_differing_fields_"
                f"not_a_list:{name}")
            differing = []
        choice = row.get("parti_decision_not_applied")
        errors = row.get("parti_decision_errors")
        if status in ("agrees_with_composition_not_applied",
                      "disagrees_with_composition_"
                      "not_applied"):
            if not isinstance(choice, dict):
                mismatches.append(
                    "bespoke_parti_decision_choice_missing:"
                    f"{name}")
            else:
                recomputed = [
                    {"field": field,
                     "composition_value": comp,
                     "bespoke_value": choice.get(field)}
                    for field, comp in (
                        ("style_id", disposition.get(
                            "composition_style_id")),
                        ("typology", disposition.get(
                            "composition_typology")))
                    if comp != choice.get(field)]
                if recomputed != differing:
                    mismatches.append(
                        "bespoke_parti_decision_differing_"
                        f"fields_mismatch:{name}")
            if bool(differing) != status.startswith(
                    "disagrees_"):
                mismatches.append(
                    "bespoke_parti_decision_status_"
                    f"differing_fields_inconsistent:{name}")
        elif status == "malformed_named_not_applied":
            if differing:
                mismatches.append(
                    "bespoke_parti_decision_status_"
                    f"differing_fields_inconsistent:{name}")
            if not errors:
                mismatches.append(
                    "bespoke_parti_decision_malformed_"
                    f"without_named_errors:{name}")
        else:  # not_returned: instructed omission
            if differing:
                mismatches.append(
                    "bespoke_parti_decision_status_"
                    f"differing_fields_inconsistent:{name}")
            if choice is not None or errors:
                mismatches.append(
                    "bespoke_parti_decision_not_returned_"
                    f"with_choice_or_errors:{name}")
    recorded = programs.get(
        "parti_decision_disposition_counts")
    fields["bespoke_parti_decision_counts"] = counts
    fields["bespoke_parti_decision_recorded_counts"] = (
        recorded)
    fields["bespoke_parti_decision_counts_match_"
           "recomputed"] = (recorded == counts)
    if recorded != counts:
        mismatches.append(
            "bespoke_parti_decision_counts_mismatch")
    return fields


_MASTERPLAN_COMPOSITION_CHANNELS = (
    "not_masterplan_no_composition_channel",
    "llm_composition_recorded_split_from_intent_counts",
    "masterplan_no_llm_composition_recorded_named",
    "masterplan_composition_malformed_named")


def _masterplan_composition_eval_fields(d) -> dict:
    """Increment 215: composition provenance split in eval.

    Audit (queue candidate: decision-record fields vs the
    trace/eval reading surfaces): the deliberation trace has
    carried composition source/layout/buildings/llm_calls
    since increment 201, and increments 203/204 split the
    per-building bespoke channels into this archive -- but
    the composition itself never entered eval. A masterplan
    case archived its is_masterplan intent hit and bespoke
    dispositions with no record of whether an LLM
    composition actually ran or the fixed composition fell
    back, which layout was chosen, how many buildings it
    composed, or how many BYOK calls the round spent; a
    fixed-fallback round and an LLM-composition round read
    identically in the archive. These fields name the
    channel per case, carry layout/rationale/building rows
    split by style/typology/template, recompute
    llm_calls_spent as 1 + buildings against the recorded
    receipt, and cross-check composition building names
    against the per-building program rows and the decision
    layout, naming every divergence. Counts stay beside --
    never merged into -- the intent matched/checked counts:
    composing more buildings is not an intent hit, and the
    call count is cost bookkeeping, not a quality grade.
    """
    composition = getattr(d, "masterplan_composition", None)
    programs = getattr(d, "masterplan_building_programs", None)
    fields = {
        "masterplan_composition_channel": None,
        "masterplan_composition_layout": None,
        "masterplan_decision_layout": None,
        "masterplan_composition_rationale": None,
        "masterplan_composition_building_names": [],
        "masterplan_composition_building_count": 0,
        "masterplan_composition_counts_by_style": {},
        "masterplan_composition_counts_by_typology": {},
        "masterplan_composition_counts_by_program_template":
            {},
        "masterplan_llm_calls_spent_recorded": None,
        "masterplan_llm_calls_spent_recomputed": None,
        "masterplan_llm_calls_spent_match_recomputed": None,
        "masterplan_composition_mismatches": [],
    }
    mismatches = fields["masterplan_composition_mismatches"]
    if not getattr(d, "is_masterplan", False):
        fields["masterplan_composition_channel"] = (
            "not_masterplan_no_composition_channel")
        if composition is not None:
            mismatches.append(
                "composition_receipt_on_single_building_round")
        return fields
    fields["masterplan_decision_layout"] = getattr(
        d, "masterplan_layout", None)
    if composition is None:
        fields["masterplan_composition_channel"] = (
            "masterplan_no_llm_composition_recorded_named")
        if programs is not None:
            mismatches.append(
                "building_programs_without_composition")
        return fields
    if not isinstance(composition, dict):
        fields["masterplan_composition_channel"] = (
            "masterplan_composition_malformed_named")
        mismatches.append(
            "masterplan_composition_malformed_not_a_dict")
        return fields
    fields["masterplan_composition_channel"] = (
        "llm_composition_recorded_split_from_intent_counts")
    layout = composition.get("layout")
    if not isinstance(layout, str) or not layout:
        mismatches.append(
            "masterplan_composition_layout_absent_named")
    else:
        fields["masterplan_composition_layout"] = layout
        if layout != fields["masterplan_decision_layout"]:
            mismatches.append(
                "masterplan_composition_layout_mismatch:"
                f"composition={layout}:decision="
                f"{fields['masterplan_decision_layout']}")
    rationale = composition.get("rationale")
    if not isinstance(rationale, str):
        mismatches.append(
            "masterplan_composition_rationale_absent_named")
    else:
        fields["masterplan_composition_rationale"] = rationale
    rows = composition.get("buildings")
    if not isinstance(rows, list) or not rows:
        mismatches.append(
            "masterplan_composition_buildings_absent_or_empty")
        rows = []
    names = []
    for row in rows:
        if not isinstance(row, dict) or not row.get("name"):
            mismatches.append(
                "masterplan_composition_row_without_name")
            continue
        name = row["name"]
        if name in names:
            mismatches.append(
                "masterplan_composition_duplicate_building:"
                f"{name}")
        names.append(name)
        for key, field in (
                ("style_id",
                 "masterplan_composition_counts_by_style"),
                ("typology",
                 "masterplan_composition_counts_by_typology"),
                ("program_template",
                 "masterplan_composition_counts_by_"
                 "program_template")):
            value = row.get(key)
            if not isinstance(value, str) or not value:
                mismatches.append(
                    "masterplan_composition_row_without_"
                    f"{key}:{name}")
            else:
                counts = fields[field]
                counts[value] = counts.get(value, 0) + 1
    fields["masterplan_composition_building_names"] = names
    fields["masterplan_composition_building_count"] = len(names)
    fields["masterplan_llm_calls_spent_recomputed"] = (
        1 + len(names))
    if not isinstance(programs, dict):
        mismatches.append(
            "building_programs_absent_with_composition"
            if programs is None else
            "building_programs_malformed_not_a_dict")
        return fields
    recorded_calls = programs.get("llm_calls_spent")
    fields["masterplan_llm_calls_spent_recorded"] = (
        recorded_calls)
    fields["masterplan_llm_calls_spent_match_recomputed"] = (
        recorded_calls
        == fields["masterplan_llm_calls_spent_recomputed"])
    if not fields["masterplan_llm_calls_spent_match_recomputed"]:
        mismatches.append(
            "masterplan_llm_calls_spent_mismatch:"
            f"recorded={recorded_calls}:recomputed="
            f"{fields['masterplan_llm_calls_spent_recomputed']}")
    program_rows = programs.get("buildings")
    if not isinstance(program_rows, list):
        mismatches.append("building_programs_buildings_not_a_list")
    else:
        program_names = [
            row.get("name") for row in program_rows
            if isinstance(row, dict)]
        if program_names != names:
            mismatches.append(
                "building_program_names_mismatch:"
                f"programs={program_names}:composition={names}")
    return fields


def _intent_dimension(checks, decision, mode) -> dict:
    for check in checks:
        check.update(_intent_check_attribution(
            check["field"], decision, mode))
    dim = _dimension(checks)
    matched_by, checked_by = {}, {}
    matched_kb, checked_kb = {}, {}
    for check in checks:
        basis = check["credit_basis"]
        checked_by[basis] = checked_by.get(basis, 0) + 1
        kb = check["knowledge_basis"]
        checked_kb[kb] = checked_kb.get(kb, 0) + 1
        if check["matched"]:
            matched_by[basis] = matched_by.get(basis, 0) + 1
            matched_kb[kb] = matched_kb.get(kb, 0) + 1
    dim["matched_by_credit_basis"] = matched_by
    dim["checked_by_credit_basis"] = checked_by
    # Increment 199: hits also split by the catalogue
    # knowledge supplied to the chooser (see _knowledge_basis).
    dim["matched_by_knowledge_basis"] = matched_kb
    dim["checked_by_knowledge_basis"] = checked_kb
    dim["llm_decision_applied_matched_count"] = matched_by.get(
        "llm_decision_applied", 0)
    dim["llm_decision_applied_checked_count"] = checked_by.get(
        "llm_decision_applied", 0)
    # Increment 204: bespoke parti_decision dispositions
    # beside (never merged into) the intent counts.
    dim.update(_bespoke_parti_decision_eval_fields(decision))
    # Increment 215: composition provenance beside (never
    # merged into) the intent counts.
    dim.update(_masterplan_composition_eval_fields(decision))
    dim["attribution_note"] = (
        "matched_count mixes credit bases; only "
        "llm_decision_applied hits evidence the model choosing "
        "style/typology (increment 169+). Prior/default/keyword, "
        "blocked, absent/invalid, fallback, rule-mode and "
        "masterplan-prior hits are listed separately and are "
        "not LLM decision hits. Archives before increment 171 "
        "have no attribution and keep their original basis "
        "(pre-169 style/typology hits measured the keyword "
        "table/defaults, not the model). Increment 199: each "
        "check also names knowledge_basis -- an "
        "llm_decision_applied hit chosen on the compact gene "
        "index / typology catalogue measures model judgement "
        "plus index completeness, and a style switched from "
        "the prior was chosen index-only, its full gene brief "
        "not in the call; do not quote such hits as unaided "
        "model judgement")
    return dim


def _gene_selection_dimension(case: EvalCase, decision) -> dict:
    basis_style = (case.expected_style if case.expected_style
                   is not None else decision.style_id)
    basis = ("expected_style_from_intent"
             if case.expected_style is not None
             else "actual_style_no_expectation_declared")
    recorded = decision.gene_selection
    selection = select_genes_for_intent(basis_style, case.prompt)
    if selection is None:
        checks = [_check(f"gene:{gid}", True, False)
                  for gid in case.expected_gene_ids]
        dim = _dimension(checks)
        dim.update({
            "available": False,
            "style_basis": basis,
            "basis_style_id": basis_style,
            "planner_style_id": decision.style_id,
            "reason": (f"style {basis_style!r} has no gene set; "
                       "nothing borrowed from another style"),
            "planner_recorded_selection": bool(recorded),
            "recorded_consumed_by_fallback": (
                recorded.get("consumed_by_fallback")
                if recorded else None),
            "conflict_disposition_counts": {
                "addressed_by_name": 0,
                "unresolved_not_addressed": 0,
                "not_consulted": 0},
            "conflict_disposition_basis": (
                (decision.conflict_disposition or {}).get("basis")),
        })
        return dim
    selected_ids = [g.id for g in selection.selected]
    checks = [_check(f"gene:{gid}", True, gid in selected_ids)
              for gid in case.expected_gene_ids]
    dim = _dimension(checks)
    reason_counts = {}
    for m in selection.matches:
        reason_counts[m.reason] = reason_counts.get(m.reason, 0) + 1
    conflict_kinds = {}
    for c in selection.conflicts:
        conflict_kinds[c.kind] = conflict_kinds.get(c.kind, 0) + 1
    # Increment 98: disposition of each recomputed proposal from
    # the decision's receipt; a proposal the receipt does not
    # enumerate counts not_consulted, never implied addressed.
    # Rule mode therefore reports every proposal not_consulted;
    # llm mode splits addressed_by_name (proposal_id named in
    # capability_gaps) from unresolved_not_addressed.
    recorded_disp = decision.conflict_disposition or {}
    disp_by_id = {pr["proposal_id"]: pr["disposition"]
                  for pr in recorded_disp.get("proposals", [])}
    disp_counts = {"addressed_by_name": 0,
                   "unresolved_not_addressed": 0,
                   "not_consulted": 0}
    for c in selection.conflicts:
        disp_counts[disp_by_id.get(c.proposal_id,
                                   "not_consulted")] += 1
    full = gene_brief_for_style(basis_style)
    dim.update({
        "available": True,
        "style_basis": basis,
        "basis_style_id": basis_style,
        "planner_style_id": decision.style_id,
        "gene_set": selection.gene_set,
        "selected_ids": selected_ids,
        "selected_count": len(selected_ids),
        "not_selected_count": len(selection.not_selected_ids),
        "selection_reason_counts": reason_counts,
        "intent_match_count": reason_counts.get("intent_match", 0),
        # Program-expanded hits counted separately: a case can
        # have zero direct intent matches yet recover its use
        # signal through the declared lexicon (kyoto cafe).
        "program_match_count": reason_counts.get(
            "program_match", 0),
        "program_expansions": [dict(e)
                               for e in selection.expansions],
        "coverage_fallback_count": reason_counts.get(
            "coverage_fallback", 0),
        "conflict_proposal_count": len(selection.conflicts),
        "conflict_proposals_by_kind": conflict_kinds,
        "unresolved_conflict_count": sum(
            1 for c in selection.conflicts
            if c.status == "unresolved_requires_choice"),
        "auto_arbitrated_count": sum(
            1 for c in selection.conflicts if c.auto_arbitrated),
        "conflict_disposition_counts": disp_counts,
        "conflict_disposition_basis": recorded_disp.get("basis"),
        "conflict_proposal_ids": [c.proposal_id
                                  for c in selection.conflicts],
        "brief_chars": len(selection.brief),
        "full_set_brief_chars": len(full[0]) if full else None,
        "selection_source": "harness_recomputed_for_eval",
        "planner_recorded_selection": bool(recorded),
        "recorded_matches_recomputed": (
            recorded.get("selected_ids") == selected_ids
            if recorded else None),
        "recorded_consumed_by_fallback": (
            recorded.get("consumed_by_fallback")
            if recorded else None),
        "note": ("harness recomputation measures retrieval for the "
                 "intent; planner_recorded_selection says whether "
                 "the planner itself recorded consulting it "
                 "(LLM path only)"),
    })
    return dim



def _iteration_context_dimension(case: EvalCase, first, second) -> dict:
    """Second round in the same session, same prompt (increment 94).

    History is the first round's real audit carried by the session;
    nothing is fixture-injected. The trimmed brief is recomputed
    from the second decision's proposal_context exactly as the LLM
    path builds it (intent subset from the gene_selection basis),
    and its invariants are checked by name.
    """
    d2 = second.decision
    ctx = d2.proposal_context
    recorded = d2.iteration_context_prompt
    checks = [
        _check("first_round_no_proposal_context", True,
               first.decision.proposal_context is None),
        _check("second_round_has_proposal_context", True,
               ctx is not None),
    ]
    if ctx is None:
        dim = _dimension(checks)
        dim.update({
            "available": False,
            "reason": ("second round carried no proposal_context; "
                       "no iteration history exists to measure "
                       "and none was invented"),
            "planner_recorded_iteration_context": bool(recorded),
        })
        return dim
    # Mirror the LLM path exactly: it trims by the planner's own
    # recorded selection for its actual style (increment 92), not
    # by the intent-expected style -- trimming partial genes of
    # one style by another style's subset would manufacture an
    # empty focus. Expected-style retrieval is measured in the
    # gene_selection dimension instead.
    selection = select_genes_for_intent(d2.style_id, case.prompt)
    selected_ids = ([g.id for g in selection.selected]
                    if selection is not None else None)
    brief, receipt = iteration_brief(
        ctx, d2.candidate_comparison,
        current_style_id=d2.style_id,
        selected_gene_ids=selected_ids,
        candidate_source=d2.candidate_comparison_source)
    pc = receipt["proposal_context"]
    focus, withheld = pc["partial_focus_ids"], pc["partial_withheld_ids"]
    checks += [
        _check("gap_genes_all_in_brief", True,
               all(g in brief for g in pc["gap_ids"])),
        _check("partial_focus_within_selected", True,
               selected_ids is None
               or all(g in selected_ids for g in focus)),
        _check("partial_withheld_named", True,
               all(g in brief for g in withheld)
               if pc["applied"] else pc["applied"] is False),
        _check("expressed_ids_withheld_from_brief", True,
               not any(g in brief
                       for g in pc["expressed_ids_withheld_from_prompt"])),
        _check("receipt_chars_match_brief", len(brief),
               receipt["chars"]),
    ]
    dim = _dimension(checks)
    dim.update({
        "available": True,
        "second_round_prompt": "same prompt, same session",
        "history_source": ("first round gene audit carried by "
                           "the session; no fixture injected"),
        "sources": receipt["sources"],
        "applied": pc["applied"],
        "trim_basis": pc["trim_basis"],
        "partial_focus_count": len(focus),
        "partial_focus_ids": focus,
        "partial_withheld_count": len(withheld),
        "partial_withheld_ids": withheld,
        "gap_count": len(pc["gap_ids"]),
        "expressed_count": pc["expressed_count"],
        "brief_chars": len(brief),
        "selection_source": "harness_recomputed_for_eval",
        "style_basis": "actual_style_mirrors_llm_path",
        "planner_style_id": d2.style_id,
        "expected_style_id": case.expected_style,
        "planner_recorded_iteration_context": bool(recorded),
        "recorded_matches_recomputed": (
            recorded.get("chars") == receipt["chars"]
            and recorded.get("sources") == receipt["sources"]
            if recorded else None),
        "recorded_consumed_by_fallback": (
            recorded.get("consumed_by_fallback")
            if recorded else None),
        "second_round_source": d2.source,
        # Increment 100: partial-focus disposition from the
        # second decision's receipt. Naming in capability_gaps
        # is the not-deepened signal here; unnamed is
        # deepened-or-ignored indistinguishable (static gene
        # capability), never credited as deepened. In rule
        # mode the receipt enumerates the previous audit's
        # partial genes untrimmed as not_consulted, so its
        # total can exceed the recomputed trimmed
        # partial_focus_count -- the basis says which.
        "partial_focus_disposition_counts": (
            (d2.partial_focus_disposition or {}).get(
                "counts", {})),
        "partial_focus_disposition_basis": (
            (d2.partial_focus_disposition or {}).get("basis")),
        "note": ("recomputation measures the trimming contract; "
                 "planner_recorded_iteration_context says whether "
                 "the planner itself supplied it to an LLM prompt "
                 "(LLM path only; rule mode never records it)"),
    })
    return dim


PROBE_CANDIDATE_ID = "cand_b_spatial_alternative"


def _candidate_selection_dimension(case: EvalCase, mode: str,
                                   ledger_sink=None) -> dict:
    """Real selection flow in its own probe session (increment 95).

    design_candidates with the fixed probe candidate selected and
    no selection reason (harness invents no architect reason),
    then a following round in the same session. Before increment
    95 the selection stopped at the selected round and the
    following round carried no comparison at all.
    """
    brief = DesignBrief(prompt=case.prompt, use_llm=(mode == "llm"),
                        **case.brief_kwargs)
    session = ArchitectSession(f"eval-{case.case_id}-candidate-probe")
    out = session.design_candidates(
        brief, count=3, selected_candidate_id=PROBE_CANDIDATE_ID)
    selected = out["result"]
    comp = selected.decision.candidate_comparison
    second = session.design(DesignBrief(
        prompt=case.prompt, use_llm=(mode == "llm"),
        **case.brief_kwargs))
    if ledger_sink is not None:
        ledger_sink.append(_round_call_ledger(
            "candidate_probe_selected", selected, mode))
        ledger_sink.append(_round_call_ledger(
            "candidate_probe_following", second, mode))
    d2 = second.decision
    comp2 = d2.candidate_comparison
    source = d2.candidate_comparison_source
    recorded = d2.iteration_context_prompt
    checks = [
        _check("probe_selection_status", "selected", out["status"]),
        _check("selected_id_is_probe", PROBE_CANDIDATE_ID,
               comp.get("selected_candidate_id") if comp else None),
        _check("selection_reason_not_invented", True,
               comp is not None
               and comp.get("selection_reason") is None
               and comp.get("selection_reason_source")
               == "not_provided"),
        _check("selected_round_origin_named",
               "selected_this_round",
               (selected.decision.candidate_comparison_source
                or {}).get("origin")),
        _check("following_round_carries_selection",
               PROBE_CANDIDATE_ID,
               comp2.get("selected_candidate_id") if comp2 else None),
        _check("carried_origin_named", True,
               source is not None
               and source.get("origin") == "carried_from_session"
               and source.get("source_version") == selected.version),
    ]
    if comp2 is None:
        dim = _dimension(checks)
        dim.update({
            "available": False,
            "reason": ("following round carried no "
                       "candidate_comparison; the selection did "
                       "not survive into the next round"),
            "probe_candidate_id": PROBE_CANDIDATE_ID,
            "planner_recorded_candidate_context": bool(
                recorded and "candidate_comparison"
                in recorded.get("sources", [])),
        })
        return dim
    selection = select_genes_for_intent(d2.style_id, case.prompt)
    selected_ids = ([g.id for g in selection.selected]
                    if selection is not None else None)
    brief_text, receipt = iteration_brief(
        d2.proposal_context, comp2,
        current_style_id=d2.style_id,
        selected_gene_ids=selected_ids,
        candidate_source=source)
    chosen = next(c for c in comp2["candidates"]
                  if c["candidate_id"] == PROBE_CANDIDATE_ID)
    reasons = comp2.get("non_selection_reasons") or {}
    non_selected = [c["candidate_id"] for c in comp2["candidates"]
                    if c["candidate_id"] != PROBE_CANDIDATE_ID]
    checks += [
        _check("selected_strategy_and_axes_in_brief", True,
               chosen["strategy"] in brief_text
               and all(repr(v) in brief_text
                       for v in chosen["axes"].values()
                       if v is not None)),
        _check("departures_in_brief", True,
               all(dep in brief_text
                   for dep in chosen["departures_from_brief"])),
        _check("non_selected_reasons_in_brief", True,
               all(cid in brief_text
                   and reasons.get(cid) in brief_text
                   for cid in non_selected)),
        _check("evaluation_metrics_withheld", True,
               receipt["candidate_comparison"][
                   "evaluation_metrics_withheld_from_prompt"]
               and str(chosen["evaluation"]["metrics"])
               not in brief_text),
        _check("brief_sources_include_candidate", True,
               "candidate_comparison" in receipt["sources"]),
        _check("receipt_chars_match_brief", len(brief_text),
               receipt["chars"]),
    ]
    dim = _dimension(checks)
    dim.update({
        "available": True,
        "probe_candidate_id": PROBE_CANDIDATE_ID,
        "probe_selection_basis": (
            "fixed harness probe to exercise the selection-carry "
            "contract; not an architect preference, not a "
            "ranking, and no selection reason was supplied or "
            "invented"),
        "selection_reason": comp2.get("selection_reason"),
        "selection_reason_source": comp2.get(
            "selection_reason_source"),
        "candidate_count": len(comp2["candidates"]),
        "non_selected_ids": non_selected,
        "non_selected_reason_count": len(reasons),
        "departures_count": len(chosen["departures_from_brief"]),
        "origin": source.get("origin") if source else None,
        "source_version": (source.get("source_version")
                           if source else None),
        "brief_chars": len(brief_text),
        "selection_source": "harness_recomputed_for_eval",
        "planner_recorded_candidate_context": bool(
            recorded and "candidate_comparison"
            in recorded.get("sources", [])),
        "recorded_matches_recomputed": (
            recorded.get("chars") == receipt["chars"]
            and recorded.get("sources") == receipt["sources"]
            if recorded else None),
        "recorded_consumed_by_fallback": (
            recorded.get("consumed_by_fallback")
            if recorded else None),
        "second_round_source": d2.source,
        "note": ("recomputation measures the carry + trimming "
                 "contract; planner_recorded_candidate_context "
                 "says whether the planner itself supplied it "
                 "to an LLM prompt (LLM path only; rule mode "
                 "never records it)"),
    })
    return dim


def _site_strategy_dimension(case: EvalCase, mode: str,
                             ledger_sink=None) -> dict:
    """Probe site round in its own session (increment 96).

    The site facts are harness-declared probe declarations, named
    as such in the receipt: a 20x16 plot, south street, a stated
    S view/preference, a tall south neighbour, and a 1.2 m terrain
    drop with no high edge stated -- chosen so proposed, conflict
    and blocked entries all occur and the separation contract is
    actually exercised. They are not the user's site, and no
    landscape or orientation claim is made beyond the stated
    probe facts. The brief is recomputed deterministically exactly
    as the LLM path builds it (increment 91).
    """
    ctx = SiteContext(
        20, 16,
        setbacks=Setbacks(south=4, north=1, east=1, west=1),
        street_edges=("south",),
        preferred_main_orientation="S", max_coverage=0.5)
    neighbors = [NeighborBuilding(
        "ProbeSouthTower", 5, -20, 15, -6, 30)]
    probe_kwargs = {
        "site_context": ctx, "site_neighbors": neighbors,
        "entrance_edge": "south", "view_compass": "S",
        "terrain_drop_m": 1.2, "terrain_high_edge": None}
    kwargs = dict(case.brief_kwargs)
    if case.expected_masterplan is not True:
        # Align the decision site with the probe plot; a
        # masterplan case keeps its own site size (the probe
        # plot is too small to subdivide) and the plot/decision
        # mismatch is named in assumptions, never rescaled.
        kwargs.update({"site_width_m": 20.0,
                       "site_depth_m": 16.0})
    session = ArchitectSession(f"eval-{case.case_id}-site-probe")
    result = session.design(DesignBrief(
        prompt=case.prompt, use_llm=(mode == "llm"),
        **kwargs, **probe_kwargs))
    if ledger_sink is not None:
        ledger_sink.append(_round_call_ledger(
            "site_probe", result, mode))
    d = result.decision
    recomputed = derive_site_strategies(ctx, neighbors=neighbors,
                                        entrance_edge="south",
                                        view_compass="S",
                                        terrain_drop_m=1.2)
    brief_text = strategy_brief(recomputed)
    by_status = {st: [e for e in recomputed.strategies
                      if e.status == st]
                 for st in ("proposed", "conflict", "blocked")}
    # Parse the brief's status sections: each entry id must sit
    # under its own status header, in proposed/conflict/blocked
    # order -- separation in the data is not enough if the prompt
    # rendering mixes them.
    sections, current = {}, None
    for line in brief_text.splitlines():
        for st in by_status:
            if line == f"{st.upper()} ({len(by_status[st])}):":
                current = st
                sections[st] = []
        if current and line.startswith("- ["):
            sections[current].append(
                line.split("]", 1)[0][3:])
    final = {e["id"]: e["status"] for e in
             (d.site_strategies or {}).get("strategies", [])}
    recorded = d.site_strategy_prompt
    _disp_by_id = {
        row["strategy_id"]: row["disposition"]
        for row in (d.site_strategy_disposition or {}).get(
            "entries", [])}
    _site_disp_counts = {"addressed_by_name": 0,
                         "unresolved_not_addressed": 0,
                         "not_consulted": 0}
    for _st in ("conflict", "blocked"):
        for _e in by_status[_st]:
            _site_disp_counts[_disp_by_id.get(
                _e.id, "not_consulted")] += 1
    checks = [
        _check("all_statuses_present", True,
               all(by_status[st] for st in by_status)),
        _check("brief_sections_separate_by_status", True,
               list(sections) == ["proposed", "conflict",
                                  "blocked"]
               and all(sections[st]
                       == [e.id for e in by_status[st]]
                       for st in by_status)),
        _check("basis_and_not_claimed_in_brief", True,
               all(e.basis and e.not_claimed
                   and all(b["detail"] in brief_text
                           for b in e.basis)
                   and all(n in brief_text
                           for n in e.not_claimed)
                   for e in recomputed.strategies)),
        _check("blocked_not_auto_resolved", True,
               all(final.get(e.id) == "blocked"
                   for e in by_status["blocked"])
               and "instead of inventing the fact" in brief_text),
        _check("conflict_instruction_named", True,
               "capability_gaps" in brief_text
               and "naming that strategy id" in brief_text),
        _check("entrance_source_named", True,
               any("entrance edge 'south'" in a
                   for a in d.assumptions)
               and (recorded is None
                    or recorded.get("entrance_source")
                    == "caller-stated")),
        _check("final_receipt_matches_recomputed_ids", True,
               set(final) == {e.id
                              for e in recomputed.strategies}),
    ]
    dim = _dimension(checks)
    dim.update({
        "available": True,
        "probe_facts_basis": (
            "harness-declared probe site facts (20x16 plot, "
            "south street, stated S view/preference, tall south "
            "probe neighbour, 1.2 m terrain drop with high edge "
            "unstated) chosen to exercise proposed/conflict/"
            "blocked separation; not the user's site, and no "
            "landscape or orientation claim beyond the stated "
            "probe facts"),
        "strategy_ids_by_status": {
            st: [e.id for e in by_status[st]] for st in by_status},
        "proposed_count": len(by_status["proposed"]),
        "conflict_count": len(by_status["conflict"]),
        "blocked_count": len(by_status["blocked"]),
        "degradation_kinds": [x.kind
                              for x in recomputed.degradations],
        "entrance_edge": "south",
        "entrance_source": "caller-stated (probe declaration)",
        "brief_chars": len(brief_text),
        "selection_source": "harness_recomputed_for_eval",
        "planner_recorded_site_strategy": bool(recorded),
        "recorded_matches_recomputed": (
            recorded.get("chars") == len(brief_text)
            and recorded.get("strategy_ids_by_status") == {
                st: [e.id for e in by_status[st]]
                for st in by_status}
            if recorded else None),
        "recorded_consumed_by_fallback": (
            recorded.get("consumed_by_fallback")
            if recorded else None),
        # Increment 99: disposition of each recomputed
        # conflict/blocked entry from the probe decision's
        # receipt; an entry the receipt does not enumerate
        # counts not_consulted, never implied addressed.
        # Proposed entries need no naming and stay uncounted.
        "site_strategy_disposition_counts": _site_disp_counts,
        "site_strategy_disposition_basis": (
            (d.site_strategy_disposition or {}).get("basis")),
        "probe_round_source": d.source,
        "note": ("recomputation measures the brief separation "
                 "contract; planner_recorded_site_strategy says "
                 "whether the planner itself supplied it to an "
                 "LLM prompt (LLM path only; rule mode and "
                 "masterplan rounds never record it)"),
    })
    return dim


_INVALID_SELF_REPORT_KINDS = ("invalid_not_partial",
                              "invalid_not_supplied",
                              "invalid_not_consulted")


def _self_report_eval_fields(d) -> dict:
    """Consume the increment-103 self-report receipt (inc. 104).

    Counts and id lists come from the recorded receipt, split
    self_reported by scene-signal class, not_reported,
    not_consulted, and invalid reports by kind -- never merged
    with the emission counts: a self-report is the planner's
    claim with cited program evidence, not a measurement, and
    credits no deepening. The harness independently recomputes
    the expected classification from the decision record: the
    supplied partial set is the recorded gene_selection
    ``selected_ids`` intersected with the style's partial
    genes (not the receipt's own supplied list), and consulted
    is derived from the decision source (``llm_planner`` only;
    rule, fallback and masterplan rounds are not_consulted).
    A missing receipt, an unrecorded supplied set on a
    consulted round, or any count/status/supplied divergence
    from the recomputation is a named mismatch, never implied
    matching. Increment 105: the evidence room-citation check
    is recomputed from the recorded output-program room ids
    and each report's evidence text, and compared per report;
    only explicit ``room:<id>`` citations are checked -- the
    rest of the evidence text is not verified, and a verified
    citation credits no deepening. Increment 106: the evidence
    adjacency-statement check is recomputed the same way from
    the recorded declared ``adjacent_to`` map; only explicit
    ``adjacent(room:<a>,room:<b>)`` statements are checked, a
    verified pair proves the declaration exists (not solved
    side-by-side placement), and no_adjacency_citation is
    counted, never treated as a failed claim. Increment 107:
    the evidence daylight-statement check is recomputed the
    same way from the recorded declared ``needs_daylight``
    map; only explicit ``daylight(room:<id>)=true/false``
    statements are checked, a verified statement proves the
    declaration matches (not solved daylight), and
    no_daylight_citation is counted, never treated as a
    failed claim. Increment 108: the evidence area-statement
    check is recomputed the same way from the recorded
    declared ``target_area_m2`` map; only explicit
    ``area(room:<id>)=<m2>`` statements are checked, within
    the predeclared tolerance max(0.05 m2, 0.5% of declared),
    a verified statement proves the declaration matches
    within tolerance (not solved area), and
    no_area_citation is counted, never treated as a failed
    claim. Increment 109: the evidence floor-statement
    check is recomputed the same way from the recorded
    declared ``floor`` map; only explicit
    ``floor(room:<id>)=<int>`` statements are checked,
    discrete with no tolerance, a verified statement proves
    the declaration matches exactly (not solved storey
    placement), and no_floor_citation is counted, never
    treated as a failed claim. Increment 110: the evidence
    entrance-edge-statement check is recomputed the same way
    from the recorded declared ``site.entrance_edge``; only
    explicit ``entrance_edge=<edge>`` statements are
    checked, discrete with no tolerance, a verified
    statement proves the declaration matches exactly (not
    solved entrance placement), and
    no_entrance_edge_citation is counted, never treated as
    a failed claim. Increment 111: the evidence
    site-value-statement check is recomputed the same way
    from the recorded declared site width/depth/max_floors;
    only explicit ``site_width_m`` / ``site_depth_m`` /
    ``site_floors`` statements are checked, width/depth
    within the predeclared tolerance max(0.05 m, 0.5% of
    declared) and floors discrete with no tolerance, a
    verified statement proves the declarations match (not
    solved site fit or storey use), and no_site_citation
    is counted, never treated as a failed claim.
    Increment 112: the evidence-face ``evidence_coverage``
    (eight faces since increment 226)
    summary is recomputed from the recorded per-report
    face statuses and compared verbatim; it is listed
    side by side per face, never merged into a score.
    """
    recorded = getattr(d, "gene_deepening_self_report", None)
    gene_set = STYLE_GENE_SETS.get(d.style_id)
    partial_ids = [g.id for g in GENE_SETS.get(gene_set, [])
                   if g.capability == "partial"]
    expected_consulted = getattr(d, "source", None) == "llm_planner"
    selection = getattr(d, "gene_selection", None)
    selected_ids = (selection.get("selected_ids")
                    if isinstance(selection, dict) else None)
    mismatches = []
    # Increment 202: a style switch whose gene re-supply did
    # not apply (increment 200 failed/rejected, or the chosen
    # style has no gene set) keeps the first program and
    # records supplied_partial_ids=[] by design -- the prior
    # style's selection stays on the record marked
    # consumed_for_final_style=False. Recomputing from that
    # stale selection (or from the absent gene set) flagged a
    # false supplied mismatch / unrecorded set on an honest
    # record. The disposition record is read the same way
    # credit_basis reads it; a recorded non-empty supplied
    # list still mismatches the recomputed empty set.
    _rec = getattr(d, "style_typology_decision", None) or {}
    _resupply = _rec.get("gene_resupply") \
        if isinstance(_rec, dict) else None
    _resupply_status = (_resupply.get("status") or "") \
        if isinstance(_resupply, dict) else ""
    _kept_first = _resupply_status.startswith(
        ("failed", "rejected", "not_attempted"))
    _consumed_false = (
        isinstance(selection, dict)
        and selection.get("consumed_for_final_style") is False)
    if expected_consulted and (_kept_first or _consumed_false):
        supplied_recomputed = []
    elif expected_consulted and gene_set:
        if selected_ids is None:
            supplied_recomputed = []
            mismatches.append(
                "self_report_supplied_set_unrecorded")
        else:
            supplied_recomputed = [g for g in selected_ids
                                   if g in partial_ids]
    else:
        supplied_recomputed = None
    if not recorded:
        mismatches.append("self_report_receipt_missing")
        rows, report_rows, counts = [], [], {}
    else:
        rows = recorded.get("genes", [])
        report_rows = recorded.get("reports", [])
        counts = recorded.get("counts", {})
        try:
            recomputed = gene_deepening_self_report_receipt(
                d.style_id, report_rows,
                consulted=expected_consulted,
                basis=recorded.get("basis") or "",
                supplied_partial_ids=supplied_recomputed,
                program_room_ids=recorded.get(
                    "program_room_ids"),
                program_adjacencies=recorded.get(
                    "program_adjacencies"),
                program_daylight=recorded.get(
                    "program_daylight"),
                program_areas=recorded.get(
                    "program_areas"),
                program_floors=recorded.get(
                    "program_floors"),
                program_entrance_edge=recorded.get(
                    "program_entrance_edge"),
                program_site=recorded.get("program_site"),
                program_stair_core=recorded.get(
                    "program_stair_core"))
        except ValueError as exc:
            recomputed = None
            mismatches.append(
                f"self_report_receipt_unrecomputable:{exc}")
        if recorded.get("planner_consulted") is not expected_consulted:
            mismatches.append(
                "self_report_planner_consulted_mismatch")
        if recorded.get("supplied_partial_ids") != supplied_recomputed:
            mismatches.append(
                "self_report_supplied_partial_ids_mismatch")
        if (recorded.get("style_id") != d.style_id
                or recorded.get("gene_set") != gene_set):
            mismatches.append("self_report_style_mismatch")
        if recomputed is not None:
            if counts != recomputed["counts"]:
                mismatches.append("self_report_counts_mismatch")
            expected_genes = {
                r["gene_id"]: (r["status"], r["signal_class"],
                               r["supplied_to_planner"])
                for r in recomputed["genes"]}
            for r in rows:
                if expected_genes.get(r.get("gene_id")) != (
                        r.get("status"), r.get("signal_class"),
                        r.get("supplied_to_planner")):
                    mismatches.append(
                        "self_report_gene_status_mismatch:"
                        f"{r.get('gene_id')}")
            if {r.get("gene_id") for r in rows} != set(expected_genes):
                mismatches.append("self_report_gene_set_mismatch")
            expected_reports = {r["gene_id"]: r["status"]
                                for r in recomputed["reports"]}
            for r in report_rows:
                if expected_reports.get(r.get("gene_id")) != (
                        r.get("status")):
                    mismatches.append(
                        "self_report_report_status_mismatch:"
                        f"{r.get('gene_id')}")
            if ({r.get("gene_id") for r in report_rows}
                    != set(expected_reports)):
                mismatches.append("self_report_report_set_mismatch")
            if (recorded.get("evidence_room_check_counts")
                    != recomputed["evidence_room_check_counts"]):
                mismatches.append(
                    "self_report_evidence_room_check_counts_"
                    "mismatch")
            expected_checks = {
                r["gene_id"]: r["evidence_room_check"]
                for r in recomputed["reports"]}
            for r in report_rows:
                if expected_checks.get(r.get("gene_id")) != (
                        r.get("evidence_room_check")):
                    mismatches.append(
                        "self_report_evidence_room_check_"
                        f"mismatch:{r.get('gene_id')}")
            if (recorded.get("evidence_adjacency_check_counts")
                    != recomputed[
                        "evidence_adjacency_check_counts"]):
                mismatches.append(
                    "self_report_evidence_adjacency_check_"
                    "counts_mismatch")
            expected_adjacency_checks = {
                r["gene_id"]: r["evidence_adjacency_check"]
                for r in recomputed["reports"]}
            for r in report_rows:
                if expected_adjacency_checks.get(
                        r.get("gene_id")) != (
                        r.get("evidence_adjacency_check")):
                    mismatches.append(
                        "self_report_evidence_adjacency_check_"
                        f"mismatch:{r.get('gene_id')}")
            if (recorded.get("evidence_daylight_check_counts")
                    != recomputed[
                        "evidence_daylight_check_counts"]):
                mismatches.append(
                    "self_report_evidence_daylight_check_"
                    "counts_mismatch")
            expected_daylight_checks = {
                r["gene_id"]: r["evidence_daylight_check"]
                for r in recomputed["reports"]}
            for r in report_rows:
                if expected_daylight_checks.get(
                        r.get("gene_id")) != (
                        r.get("evidence_daylight_check")):
                    mismatches.append(
                        "self_report_evidence_daylight_check_"
                        f"mismatch:{r.get('gene_id')}")
            if (recorded.get("evidence_area_check_counts")
                    != recomputed[
                        "evidence_area_check_counts"]):
                mismatches.append(
                    "self_report_evidence_area_check_"
                    "counts_mismatch")
            expected_area_checks = {
                r["gene_id"]: r["evidence_area_check"]
                for r in recomputed["reports"]}
            for r in report_rows:
                if expected_area_checks.get(
                        r.get("gene_id")) != (
                        r.get("evidence_area_check")):
                    mismatches.append(
                        "self_report_evidence_area_check_"
                        f"mismatch:{r.get('gene_id')}")
            if (recorded.get("evidence_floor_check_counts")
                    != recomputed[
                        "evidence_floor_check_counts"]):
                mismatches.append(
                    "self_report_evidence_floor_check_"
                    "counts_mismatch")
            expected_floor_checks = {
                r["gene_id"]: r["evidence_floor_check"]
                for r in recomputed["reports"]}
            for r in report_rows:
                if expected_floor_checks.get(
                        r.get("gene_id")) != (
                        r.get("evidence_floor_check")):
                    mismatches.append(
                        "self_report_evidence_floor_check_"
                        f"mismatch:{r.get('gene_id')}")
            if (recorded.get(
                    "evidence_entrance_edge_check_counts")
                    != recomputed[
                        "evidence_entrance_edge_check_counts"]):
                mismatches.append(
                    "self_report_evidence_entrance_edge_check_"
                    "counts_mismatch")
            expected_edge_checks = {
                r["gene_id"]: r["evidence_entrance_edge_check"]
                for r in recomputed["reports"]}
            for r in report_rows:
                if expected_edge_checks.get(
                        r.get("gene_id")) != (
                        r.get("evidence_entrance_edge_check")):
                    mismatches.append(
                        "self_report_evidence_entrance_edge_"
                        f"check_mismatch:{r.get('gene_id')}")
            if (recorded.get("evidence_site_check_counts")
                    != recomputed[
                        "evidence_site_check_counts"]):
                mismatches.append(
                    "self_report_evidence_site_check_"
                    "counts_mismatch")
            expected_site_checks = {
                r["gene_id"]: r["evidence_site_check"]
                for r in recomputed["reports"]}
            for r in report_rows:
                if expected_site_checks.get(
                        r.get("gene_id")) != (
                        r.get("evidence_site_check")):
                    mismatches.append(
                        "self_report_evidence_site_"
                        f"check_mismatch:{r.get('gene_id')}")
            if (recorded.get(
                    "evidence_stair_core_check_counts")
                    != recomputed[
                        "evidence_stair_core_check_counts"]):
                mismatches.append(
                    "self_report_evidence_stair_core_check_"
                    "counts_mismatch")
            expected_stair_checks = {
                r["gene_id"]: r["evidence_stair_core_check"]
                for r in recomputed["reports"]}
            for r in report_rows:
                if expected_stair_checks.get(
                        r.get("gene_id")) != (
                        r.get("evidence_stair_core_check")):
                    mismatches.append(
                        "self_report_evidence_stair_core_"
                        f"check_mismatch:{r.get('gene_id')}")
            # Increment 112: coverage summary recomputed
            # from the recorded per-report face
            # statuses (not from the recorded summary), so
            # a tampered summary is named even when every
            # individual face check is untouched.
            try:
                coverage_recomputed = (
                    evidence_coverage_summary(report_rows))
            except ValueError as exc:
                coverage_recomputed = None
                mismatches.append(
                    "self_report_evidence_coverage_"
                    f"unrecomputable:{exc}")
            if (coverage_recomputed is not None
                    and recorded.get("evidence_coverage")
                    != coverage_recomputed):
                mismatches.append(
                    "self_report_evidence_coverage_mismatch")
    ids_by = {
        "no_scene_signal": [r["gene_id"] for r in rows
                            if r.get("status") == "self_reported"
                            and r.get("signal_class")
                            == "no_scene_signal"],
        "with_scene_signal": [r["gene_id"] for r in rows
                              if r.get("status") == "self_reported"
                              and r.get("signal_class")
                              == "scene_emission"],
        "not_reported": [r["gene_id"] for r in rows
                         if r.get("status") == "not_reported"],
        "not_consulted": [r["gene_id"] for r in rows
                          if r.get("status") == "not_consulted"],
    }
    invalid_ids = {
        kind: [r["gene_id"] for r in report_rows
               if r.get("status") == kind]
        for kind in _INVALID_SELF_REPORT_KINDS}
    return {
        "self_report_basis": (recorded or {}).get("basis"),
        "self_report_planner_consulted": (
            (recorded or {}).get("planner_consulted")),
        "self_report_supplied_partial_ids_recomputed": (
            supplied_recomputed),
        "self_reported_no_scene_signal_count": counts.get(
            "self_reported_no_scene_signal", 0),
        "self_reported_with_scene_signal_count": counts.get(
            "self_reported_with_scene_signal", 0),
        "self_report_not_reported_count": counts.get(
            "not_reported", 0),
        "self_report_not_consulted_count": counts.get(
            "not_consulted", 0),
        "self_report_invalid_count": counts.get(
            "invalid_reports", 0),
        "self_reported_no_scene_signal_ids": (
            ids_by["no_scene_signal"]),
        "self_reported_with_scene_signal_ids": (
            ids_by["with_scene_signal"]),
        "self_report_not_reported_ids": ids_by["not_reported"],
        "self_report_not_consulted_ids": ids_by["not_consulted"],
        "self_report_invalid_counts_by_kind": {
            kind: len(ids) for kind, ids in invalid_ids.items()},
        "self_report_invalid_ids_by_kind": invalid_ids,
        "self_report_receipt_matches_recomputed": not mismatches,
        "self_report_mismatches": mismatches,
        # Increment 105 evidence room-citation check, separate
        # from every count above: verified means the cited
        # room ids exist in the output program, nothing more.
        "self_report_evidence_room_check_counts": {
            status: ((recorded or {}).get(
                "evidence_room_check_counts") or {}).get(
                    status, 0)
            for status in EVIDENCE_ROOM_CHECK_STATUSES},
        "self_report_evidence_verified_gene_ids": [
            r["gene_id"] for r in report_rows
            if (r.get("evidence_room_check") or {}).get(
                "status") == "verified"],
        "self_report_evidence_unknown_room_gene_ids": [
            r["gene_id"] for r in report_rows
            if (r.get("evidence_room_check") or {}).get(
                "status") == "unknown_room_cited"],
        "self_report_evidence_unknown_room_ids": sorted({
            room for r in report_rows
            for room in ((r.get("evidence_room_check") or {})
                         .get("unknown_room_ids") or [])}),
        "self_report_evidence_no_room_citation_gene_ids": [
            r["gene_id"] for r in report_rows
            if (r.get("evidence_room_check") or {}).get(
                "status") == "no_room_citation"],
        # Increment 106 evidence adjacency-statement check,
        # separate from every count above: verified means the
        # cited pair is declared in adjacent_to, nothing more.
        "self_report_evidence_adjacency_check_counts": {
            status: ((recorded or {}).get(
                "evidence_adjacency_check_counts") or {}).get(
                    status, 0)
            for status in EVIDENCE_ADJACENCY_CHECK_STATUSES},
        "self_report_evidence_adjacency_verified_gene_ids": [
            r["gene_id"] for r in report_rows
            if (r.get("evidence_adjacency_check") or {}).get(
                "status") == "verified"],
        "self_report_evidence_adjacency_undeclared_gene_ids": [
            r["gene_id"] for r in report_rows
            if (r.get("evidence_adjacency_check") or {}).get(
                "status") == "undeclared_adjacency_cited"],
        "self_report_evidence_adjacency_undeclared_pairs": [
            pair for r in report_rows
            for pair in ((r.get("evidence_adjacency_check")
                          or {}).get("undeclared_pairs")
                         or [])],
        "self_report_evidence_adjacency_unknown_room_ids": (
            sorted({
                room for r in report_rows
                for room in ((r.get("evidence_adjacency_check")
                              or {}).get("unknown_room_ids")
                             or [])})),
        "self_report_evidence_no_adjacency_citation_gene_ids": [
            r["gene_id"] for r in report_rows
            if (r.get("evidence_adjacency_check") or {}).get(
                "status") == "no_adjacency_citation"],
        # Increment 107 evidence daylight-statement check,
        # separate from every count above: verified means the
        # stated value matches the declared needs_daylight,
        # nothing more.
        "self_report_evidence_daylight_check_counts": {
            status: ((recorded or {}).get(
                "evidence_daylight_check_counts") or {}).get(
                    status, 0)
            for status in EVIDENCE_DAYLIGHT_CHECK_STATUSES},
        "self_report_evidence_daylight_verified_gene_ids": [
            r["gene_id"] for r in report_rows
            if (r.get("evidence_daylight_check") or {}).get(
                "status") == "verified"],
        "self_report_evidence_daylight_mismatched_gene_ids": [
            r["gene_id"] for r in report_rows
            if (r.get("evidence_daylight_check") or {}).get(
                "status") == "mismatched_daylight_cited"],
        "self_report_evidence_daylight_mismatched_statements": [
            statement for r in report_rows
            for statement in ((r.get("evidence_daylight_check")
                               or {}).get(
                                   "mismatched_statements")
                              or [])],
        "self_report_evidence_daylight_unknown_room_ids": (
            sorted({
                room for r in report_rows
                for room in ((r.get("evidence_daylight_check")
                              or {}).get("unknown_room_ids")
                             or [])})),
        "self_report_evidence_no_daylight_citation_gene_ids": [
            r["gene_id"] for r in report_rows
            if (r.get("evidence_daylight_check") or {}).get(
                "status") == "no_daylight_citation"],
        # Increment 108 evidence area-statement check,
        # separate from every count above: verified means the
        # stated area matches the declared target_area_m2
        # within the predeclared tolerance, nothing more.
        "self_report_evidence_area_check_counts": {
            status: ((recorded or {}).get(
                "evidence_area_check_counts") or {}).get(
                    status, 0)
            for status in EVIDENCE_AREA_CHECK_STATUSES},
        "self_report_evidence_area_verified_gene_ids": [
            r["gene_id"] for r in report_rows
            if (r.get("evidence_area_check") or {}).get(
                "status") == "verified"],
        "self_report_evidence_area_mismatched_gene_ids": [
            r["gene_id"] for r in report_rows
            if (r.get("evidence_area_check") or {}).get(
                "status") == "mismatched_area_cited"],
        "self_report_evidence_area_mismatched_statements": [
            statement for r in report_rows
            for statement in ((r.get("evidence_area_check")
                               or {}).get(
                                   "mismatched_statements")
                              or [])],
        "self_report_evidence_area_unknown_room_ids": (
            sorted({
                room for r in report_rows
                for room in ((r.get("evidence_area_check")
                              or {}).get("unknown_room_ids")
                             or [])})),
        "self_report_evidence_no_area_citation_gene_ids": [
            r["gene_id"] for r in report_rows
            if (r.get("evidence_area_check") or {}).get(
                "status") == "no_area_citation"],
        # Increment 109 evidence floor-statement check,
        # separate from every count above: verified means
        # the stated floor matches the declared floor
        # exactly, nothing more.
        "self_report_evidence_floor_check_counts": {
            status: ((recorded or {}).get(
                "evidence_floor_check_counts") or {}).get(
                    status, 0)
            for status in EVIDENCE_FLOOR_CHECK_STATUSES},
        "self_report_evidence_floor_verified_gene_ids": [
            r["gene_id"] for r in report_rows
            if (r.get("evidence_floor_check") or {}).get(
                "status") == "verified"],
        "self_report_evidence_floor_mismatched_gene_ids": [
            r["gene_id"] for r in report_rows
            if (r.get("evidence_floor_check") or {}).get(
                "status") == "mismatched_floor_cited"],
        "self_report_evidence_floor_mismatched_statements": [
            statement for r in report_rows
            for statement in ((r.get("evidence_floor_check")
                               or {}).get(
                                   "mismatched_statements")
                              or [])],
        "self_report_evidence_floor_unknown_room_ids": (
            sorted({
                room for r in report_rows
                for room in ((r.get("evidence_floor_check")
                              or {}).get("unknown_room_ids")
                             or [])})),
        "self_report_evidence_no_floor_citation_gene_ids": [
            r["gene_id"] for r in report_rows
            if (r.get("evidence_floor_check") or {}).get(
                "status") == "no_floor_citation"],
        # Increment 110 evidence entrance-edge-statement
        # check, separate from every count above: verified
        # means the stated edge matches the declared
        # site.entrance_edge exactly, nothing more.
        "self_report_evidence_entrance_edge_check_counts": {
            status: ((recorded or {}).get(
                "evidence_entrance_edge_check_counts")
                or {}).get(status, 0)
            for status in
            EVIDENCE_ENTRANCE_EDGE_CHECK_STATUSES},
        "self_report_evidence_entrance_edge_verified_"
        "gene_ids": [
            r["gene_id"] for r in report_rows
            if (r.get("evidence_entrance_edge_check")
                or {}).get("status") == "verified"],
        "self_report_evidence_entrance_edge_mismatched_"
        "gene_ids": [
            r["gene_id"] for r in report_rows
            if (r.get("evidence_entrance_edge_check")
                or {}).get("status")
            == "mismatched_entrance_edge_cited"],
        "self_report_evidence_entrance_edge_mismatched_"
        "statements": [
            statement for r in report_rows
            for statement in (
                (r.get("evidence_entrance_edge_check")
                 or {}).get("mismatched_statements")
                or [])],
        "self_report_evidence_no_entrance_edge_citation_"
        "gene_ids": [
            r["gene_id"] for r in report_rows
            if (r.get("evidence_entrance_edge_check")
                or {}).get("status")
            == "no_entrance_edge_citation"],
        # Increment 111 evidence site-value-statement
        # check, separate from every count above: verified
        # means the stated width/depth match the declared
        # site dimensions within the predeclared tolerance
        # and the stated floor count matches max_floors
        # exactly, nothing more.
        "self_report_evidence_site_check_counts": {
            status: ((recorded or {}).get(
                "evidence_site_check_counts")
                or {}).get(status, 0)
            for status in EVIDENCE_SITE_CHECK_STATUSES},
        "self_report_evidence_site_verified_gene_ids": [
            r["gene_id"] for r in report_rows
            if (r.get("evidence_site_check")
                or {}).get("status") == "verified"],
        "self_report_evidence_site_mismatched_gene_ids": [
            r["gene_id"] for r in report_rows
            if (r.get("evidence_site_check")
                or {}).get("status")
            == "mismatched_site_cited"],
        "self_report_evidence_site_mismatched_statements": [
            statement for r in report_rows
            for statement in (
                (r.get("evidence_site_check")
                 or {}).get("mismatched_statements")
                or [])],
        "self_report_evidence_no_site_citation_gene_ids": [
            r["gene_id"] for r in report_rows
            if (r.get("evidence_site_check")
                or {}).get("status")
            == "no_site_citation"],
        # Increment 226 evidence stair-core-statement
        # check, separate from every count above: verified
        # means the stated anchor/width/depth match the
        # declared stair_core (an omitted core mismatches
        # any citation), nothing more.
        "self_report_evidence_stair_core_check_counts": {
            status: ((recorded or {}).get(
                "evidence_stair_core_check_counts")
                or {}).get(status, 0)
            for status in
            EVIDENCE_STAIR_CORE_CHECK_STATUSES},
        "self_report_evidence_stair_core_verified_"
        "gene_ids": [
            r["gene_id"] for r in report_rows
            if (r.get("evidence_stair_core_check")
                or {}).get("status") == "verified"],
        "self_report_evidence_stair_core_mismatched_"
        "gene_ids": [
            r["gene_id"] for r in report_rows
            if (r.get("evidence_stair_core_check")
                or {}).get("status")
            == "mismatched_stair_core_cited"],
        "self_report_evidence_stair_core_mismatched_"
        "statements": [
            statement for r in report_rows
            for statement in (
                (r.get("evidence_stair_core_check")
                 or {}).get("mismatched_statements")
                or [])],
        "self_report_evidence_no_stair_core_citation_"
        "gene_ids": [
            r["gene_id"] for r in report_rows
            if (r.get("evidence_stair_core_check")
                or {}).get("status")
            == "no_stair_core_citation"],
        # Increment 112 face coverage, side by side
        # (eight faces since increment 226):
        # per-report face statuses verbatim and per-face
        # counts, never merged into a score or ranking.
        "self_report_evidence_coverage_per_report": (
            ((recorded or {}).get("evidence_coverage")
             or {}).get("per_report") or []),
        "self_report_evidence_coverage_face_counts": {
            face: {
                status: ((((recorded or {}).get(
                    "evidence_coverage") or {}).get(
                        "face_counts") or {}).get(face)
                    or {}).get(status, 0)
                for status in statuses}
            for face, _, statuses
            in EVIDENCE_COVERAGE_FACES},
    }



def _scene_diff_round_fields(prefix, decision, current_expression,
                             baseline_expression,
                             baseline_available):
    """Consume one round's increment-117 scene-diff receipt.

    Increment 118: the recorded diff is recomputed from the
    round's recorded self-report receipt and expression
    receipts the harness itself recomputed from the compiled
    scenes -- never from the diff receipt's own counts. The
    first eval round has no previous snapshot, so its claims
    can only read unbound_no_baseline /
    unbindable_no_scene_signal and credit nothing; the
    second round (same prompt, same session) diffs against
    the first round's recomputed expression receipt, so a
    diff_bound_signal_increased there is a real scene-count
    increase against a named baseline, still not proof the
    planner caused it. A missing receipt, a baseline the
    harness cannot recompute, or any count/row divergence
    is a named mismatch, never implied matching, and no
    state merges with the emission or self-report counts.
    """
    recorded = getattr(decision, "gene_self_report_scene_diff",
                       None)
    mismatches = []
    counts = {status: 0 for status in SCENE_DIFF_STATUSES}
    counts["self_reported_total"] = 0
    counts["scene_diff_credited"] = 0
    ids_by = {status: [] for status in SCENE_DIFF_STATUSES}
    basis = None
    if not isinstance(recorded, dict):
        mismatches.append(f"{prefix}receipt_missing")
    else:
        basis = recorded.get("baseline_basis")
        for status in SCENE_DIFF_STATUSES:
            counts[status] = (recorded.get("counts") or {}).get(
                status, 0)
            ids_by[status] = [
                r["gene_id"] for r in recorded.get("reports", [])
                if isinstance(r, dict)
                and r.get("status") == status]
        counts["self_reported_total"] = (
            recorded.get("counts") or {}).get(
                "self_reported_total", 0)
        counts["scene_diff_credited"] = (
            recorded.get("counts") or {}).get(
                "scene_diff_credited", 0)
        self_report = getattr(
            decision, "gene_deepening_self_report", None)
        if not baseline_available:
            mismatches.append(
                f"{prefix}baseline_not_available_to_harness")
        elif not isinstance(self_report, dict):
            mismatches.append(
                f"{prefix}self_report_receipt_missing")
        else:
            try:
                recomputed = self_report_scene_diff_receipt(
                    self_report, current_expression,
                    baseline_expression,
                    baseline_basis=basis or "")
            except ValueError as exc:
                recomputed = None
                mismatches.append(
                    f"{prefix}receipt_unrecomputable:{exc}")
            if recomputed is not None:
                if recorded.get("counts") != recomputed["counts"]:
                    mismatches.append(f"{prefix}counts_mismatch")
                if recorded.get("style_id") != recomputed[
                        "style_id"] or recorded.get(
                        "gene_set") != recomputed["gene_set"]:
                    mismatches.append(f"{prefix}style_mismatch")
                if recorded.get("baseline_style_id") !=                         recomputed["baseline_style_id"]:
                    mismatches.append(
                        f"{prefix}baseline_style_mismatch")
                expected = {
                    r["gene_id"]: (r["status"],
                                   r["scene_diff_credit"],
                                   r["current_count"],
                                   r["baseline_count"],
                                   r["delta"])
                    for r in recomputed["reports"]}
                seen = set()
                for r in recorded.get("reports", []):
                    gene_id = r.get("gene_id") if isinstance(
                        r, dict) else None
                    seen.add(gene_id)
                    if expected.get(gene_id) != (
                            r.get("status"),
                            r.get("scene_diff_credit"),
                            r.get("current_count"),
                            r.get("baseline_count"),
                            r.get("delta")):
                        mismatches.append(
                            f"{prefix}report_status_mismatch:"
                            f"{gene_id}")
                if seen != set(expected):
                    mismatches.append(
                        f"{prefix}report_set_mismatch")
    return {
        f"{prefix}counts": counts,
        f"{prefix}ids_by_status": ids_by,
        f"{prefix}credited_count":
            counts["scene_diff_credited"],
        f"{prefix}credited_ids":
            ids_by["diff_bound_signal_increased"],
        f"{prefix}baseline_basis": basis,
        f"{prefix}receipt_matches_recomputed":
            not mismatches,
        f"{prefix}mismatches": mismatches,
    }


_BESPOKE_GENE_REPORT_STATUSES = (
    "supplied_partial_uncredited", "invalid_not_partial",
    "invalid_not_supplied", "invalid_not_consulted",
    "malformed_named_uncredited")


def _bespoke_gene_report_eval_fields(d) -> dict:
    """Increment 203: bespoke self-reports split in eval too.

    A masterplan round carries two gene self-report channels:
    the composition channel (increment 139, the credited one,
    surfaced above as ``self_report_*``) and the per-building
    bespoke channel (increment 180, presented uncredited in
    ``masterplan_building_programs``). The deliberation trace
    split them in increment 201, but the eval archive never
    mentioned the bespoke channel at all: a masterplan case
    whose buildings filed invalid gene claims archived with
    only the composition counts visible, so the bespoke
    invalid volume could not be read off a run -- the same
    burial, one surface later. These fields name the channel
    state per case (not a masterplan / masterplan with no
    building-program receipt recorded / bespoke channel
    present), recompute the disposition counts from the
    per-building rows instead of trusting the recorded tally,
    and name any divergence (recorded counts, the per-row
    uncredited tally, a bespoke row missing its disposition,
    an unknown status) instead of implying a match. Counts
    stay split by status and are never merged into the
    composition ``self_report_*`` counts: supplied-partial
    here is presented, not credited.
    """
    programs = getattr(d, "masterplan_building_programs", None)
    fields = {
        "bespoke_gene_report_channel": None,
        "bespoke_gene_report_counts": {},
        "bespoke_gene_report_recorded_counts": None,
        "bespoke_gene_report_counts_match_recomputed": None,
        "bespoke_gene_report_invalid_buildings": [],
        "bespoke_gene_report_mismatches": [],
    }
    if not getattr(d, "is_masterplan", False):
        fields["bespoke_gene_report_channel"] = (
            "not_masterplan_no_bespoke_channel")
        if programs is not None:
            fields["bespoke_gene_report_mismatches"].append(
                "bespoke_receipt_on_single_building_round")
        return fields
    if not isinstance(programs, dict):
        fields["bespoke_gene_report_channel"] = (
            "masterplan_no_building_programs_recorded_named")
        if programs is not None:
            fields["bespoke_gene_report_mismatches"].append(
                "bespoke_receipt_malformed_not_a_dict")
        return fields
    fields["bespoke_gene_report_channel"] = (
        "bespoke_per_building_uncredited_split_from_"
        "composition")
    mismatches = fields["bespoke_gene_report_mismatches"]
    counts = {}
    rows = programs.get("buildings")
    if not isinstance(rows, list):
        mismatches.append("bespoke_buildings_not_a_list")
        rows = []
    for row in rows:
        if not isinstance(row, dict) or not row.get("name"):
            mismatches.append("bespoke_row_without_name")
            continue
        name = row["name"]
        disposition = row.get("gene_report_disposition")
        if disposition is None:
            # Template-fallback rows carry no disposition by
            # design (no bespoke call answered); a landed
            # bespoke row without one is a dropped channel.
            if row.get("source") == "llm_bespoke":
                mismatches.append(
                    "bespoke_row_missing_gene_disposition:"
                    f"{name}")
            continue
        if not isinstance(disposition, dict):
            mismatches.append(
                f"bespoke_disposition_malformed:{name}")
            continue
        reports = disposition.get("reports")
        if not isinstance(reports, list):
            mismatches.append(
                f"bespoke_reports_not_a_list:{name}")
            reports = []
        invalid = "error" in disposition
        if invalid:
            counts["malformed_named_uncredited"] = (
                counts.get("malformed_named_uncredited", 0) + 1)
        elif row.get("gene_deepening_reports_uncredited") \
                != len(reports):
            mismatches.append(
                "bespoke_uncredited_count_mismatch:"
                f"{name}")
        for report in reports:
            status = (report.get("status")
                      if isinstance(report, dict) else None)
            if status not in _BESPOKE_GENE_REPORT_STATUSES:
                mismatches.append(
                    f"bespoke_report_unknown_status:{name}:"
                    f"{status}")
                continue
            counts[status] = counts.get(status, 0) + 1
            if status.startswith("invalid_"):
                invalid = True
        if invalid:
            fields["bespoke_gene_report_invalid_buildings"] \
                .append(name)
    recorded = programs.get("gene_report_disposition_counts")
    fields["bespoke_gene_report_counts"] = counts
    fields["bespoke_gene_report_recorded_counts"] = recorded
    fields["bespoke_gene_report_counts_match_recomputed"] = (
        recorded == counts)
    if recorded != counts:
        mismatches.append(
            "bespoke_gene_report_counts_mismatch")
    return fields


def _gene_expression_dimension(result, second=None) -> dict:
    """Static gene audit counts plus per-design emission states.

    Increment 102: consume the increment-101
    ``decision.partial_gene_expression`` receipt. The audit's
    expressed/partial/gap counts are the gene set's static
    capability classification; the receipt measures this design:
    which partial genes emitted their registered artefact into
    the compiled scene, which did not, and which have no scene
    signal at all. The harness recomputes the receipt from the
    scene and compares counts and per-gene status/count rows
    (degradation mentions excluded: the planner may append
    unrelated degradations after the receipt is built, and a
    mention list is evidence text, not a status). Emission is
    preset/typology driven: emitted evidences presence of the
    gene's emitted part only and does not credit the planner
    with deepening the gene, in either mode. Increment 104
    adds the increment-103 self-report states beside (never
    merged into) the emission states; see
    ``_self_report_eval_fields``. Increment 118 adds the
    increment-117 scene-diff states beside both: first round
    unbound (no previous snapshot in a fresh eval session),
    second round diffed against the first round's recomputed
    expression receipt; see ``_scene_diff_round_fields``.
    """
    d = result.decision
    audit = d.gene_audit or {}
    recorded = d.partial_gene_expression
    recomputed = partial_gene_expression_receipt(
        d.style_id, result.scene, result.degradations)
    rows = (recorded or {}).get("genes", [])
    ids_by_status = {
        status: [r["gene_id"] for r in rows
                 if r.get("status") == status]
        for status in ("emitted", "not_emitted",
                       "no_scene_signal")}
    counts = (recorded or {}).get("counts", {})
    dim = {
        "gene_set": audit.get("gene_set"),
        "expressed_count": len(audit.get("expressed", [])),
        "partial_count": len(audit.get("partial", [])),
        "gap_count": len(audit.get("gap", [])),
        # Per-design partial-gene emission (increment 101
        # receipt), three states listed separately, never
        # merged into the static counts above.
        "partial_emitted_count": counts.get("emitted", 0),
        "partial_not_emitted_count": counts.get("not_emitted", 0),
        "partial_no_scene_signal_count": counts.get(
            "no_scene_signal", 0),
        "partial_emitted_ids": ids_by_status["emitted"],
        "partial_not_emitted_ids": ids_by_status["not_emitted"],
        "partial_no_scene_signal_ids": ids_by_status[
            "no_scene_signal"],
        # Receipt present and identical to a recomputation
        # from this case's compiled scene; a missing receipt
        # is False by name, never implied matching.
        "receipt_matches_recomputed": bool(recorded) and (
            recorded.get("counts") == recomputed["counts"]
            and [(r.get("gene_id"), r.get("status"),
                  r.get("count")) for r in rows]
            == [(r["gene_id"], r["status"], r["count"])
                for r in recomputed["genes"]]),
        "note": ("static expressed/partial/gap counts listed "
                 "separately; gap genes are engine capability "
                 "gaps, not planner errors; partial emission "
                 "states measure this design's compiled scene "
                 "only -- emitted is preset/typology driven "
                 "and does not credit the planner with "
                 "deepening the gene, no_scene_signal genes "
                 "have no per-design scene measurement; "
                 "self_reported states beside them are the "
                 "planner's claim with cited program "
                 "evidence, counted separately from emission, "
                 "never merged with it and never credited as "
                 "deepening -- not_reported is no claim made, "
                 "not proof of ignoring, and invalid reports "
                 "are named by kind, never credited; "
                 "scene_diff states beside them credit only "
                 "diff_bound_signal_increased against a named "
                 "same-style baseline (first eval round is "
                 "unbound by construction, second round diffs "
                 "against round one), presence without a diff "
                 "and no-signal genes credit nothing, and even "
                 "a diff-bound increase does not prove the "
                 "planner caused it"
                 if audit.get("gene_set") else
                 "no gene set for this style; nothing borrowed "
                 "from another style"),
    }
    dim.update(_self_report_eval_fields(d))
    # Increment 203: bespoke per-building self-reports beside
    # (never merged into) the composition self_report counts.
    dim.update(_bespoke_gene_report_eval_fields(d))
    # Increment 118: first round has no baseline by
    # construction (fresh session); a recorded basis naming
    # a previous snapshot would be a baseline this harness
    # cannot recompute, named rather than trusted.
    first_diff = getattr(d, "gene_self_report_scene_diff",
                         None)
    dim.update(_scene_diff_round_fields(
        "scene_diff_", d, recomputed, None,
        baseline_available=(
            isinstance(first_diff, dict)
            and first_diff.get("baseline_basis")
            == "no_previous_snapshot_in_session")))
    if second is None:
        dim.update(_scene_diff_round_fields(
            "scene_diff_second_round_",
            types.SimpleNamespace(), recomputed, recomputed,
            baseline_available=False))
        dim["scene_diff_second_round_mismatches"] = [
            "scene_diff_second_round_not_run"]
        dim["scene_diff_second_round_receipt_matches_"
            "recomputed"] = False
    else:
        second_expression = partial_gene_expression_receipt(
            second.decision.style_id, second.scene,
            second.degradations)
        dim.update(_scene_diff_round_fields(
            "scene_diff_second_round_", second.decision,
            second_expression, recomputed,
            baseline_available=True))
    return dim


_LOCK_NOTICE_KINDS = (
    "kept_locked",
    "ignored_locked",
    "not_applied_capability_gap",
    "other_named_wording",
)


def _lock_notice_eval_fields(d) -> dict:
    """Increment 206: lock notices split in eval honesty.

    The honesty dimension carried assumptions/capability-gap/
    degradation counts and fallback reasons verbatim, but never
    mentioned ``lock_notices``: a case whose locked style was
    kept over the planner's choice, whose lock was ignored as
    unknown, or whose lock kind the planner cannot honour
    archived exactly like a case with no locks at all -- the
    deliberation trace names lock notices (increment 205), the
    eval archive dropped them. Notices now travel verbatim
    (like fallback_reasons) with counts split by kind,
    recomputed from the wording; wording that matches no known
    kind is counted as ``other_named_wording``, never dropped,
    and malformed records are named mismatches.
    """
    fields = {
        "lock_notice_count": 0,
        "lock_notices": [],
        "lock_notice_kind_counts": {
            kind: 0 for kind in _LOCK_NOTICE_KINDS},
        "lock_notice_mismatches": [],
    }
    notices = getattr(d, "lock_notices", None)
    if notices is None:
        fields["lock_notice_mismatches"].append(
            "lock_notices_absent_from_decision")
        return fields
    if not isinstance(notices, list):
        fields["lock_notice_mismatches"].append(
            "lock_notices_malformed_not_a_list")
        return fields
    for i, notice in enumerate(notices):
        if not isinstance(notice, str) or not notice:
            fields["lock_notice_mismatches"].append(
                f"lock_notice_not_named_text_at_{i}")
            continue
        fields["lock_notices"].append(notice)
        if notice.startswith("kept locked "):
            kind = "kept_locked"
        elif notice.startswith("ignored locked "):
            kind = "ignored_locked"
        elif notice.startswith("lock '") and \
                "not applied:" in notice:
            kind = "not_applied_capability_gap"
        else:
            kind = "other_named_wording"
        fields["lock_notice_kind_counts"][kind] += 1
    fields["lock_notice_count"] = len(fields["lock_notices"])
    return fields


def _critique_proposal_eval_fields(d, degradations) -> dict:
    """Increment 206: critique proposals split in eval honesty.

    Every design is critiqued (increment 84) and the kept,
    confirmation-gated proposals land in
    ``decision.critique_proposals``, but the eval archive never
    mentioned them: a design the audit found actionable
    partial-gene fixes for archived the same as one with no
    proposals, and proposals the gap-gene guard withheld were
    visible only inside the raw degradation count. Proposals
    now travel as ids with counts split by dimension and by
    action (never a merged score, and a proposal count is not
    a quality grade), withheld reasons travel verbatim, and
    the guard's invariants are recomputed: a kept proposal
    must require confirmation, carry id/dimension/action, not
    duplicate an id, and not name a gap gene (gap genes get
    no proposal -- offering one would be a fake fix).
    """
    fields = {
        "critique_proposal_count": 0,
        "critique_proposal_ids": [],
        "critique_proposal_counts_by_dimension": {},
        "critique_proposal_counts_by_action": {},
        "critique_proposal_withheld_reasons": [
            deg.detail for deg in (degradations or [])
            if "critique proposal" in deg.detail
            and "was withheld" in deg.detail],
        "critique_proposal_mismatches": [],
    }
    mismatches = fields["critique_proposal_mismatches"]
    proposals = getattr(d, "critique_proposals", None)
    if proposals is None:
        mismatches.append(
            "critique_proposals_absent_from_decision")
        return fields
    if not isinstance(proposals, list):
        mismatches.append(
            "critique_proposals_malformed_not_a_list")
        return fields
    audit = getattr(d, "gene_audit", None)
    gap_ids = []
    if isinstance(audit, dict):
        gap_ids = [g.get("id") for g in audit.get("gap", [])
                   if isinstance(g, dict)]
    elif proposals:
        mismatches.append(
            "critique_proposals_without_gene_audit_named")
    seen_ids = set()
    for i, prop in enumerate(proposals):
        if not isinstance(prop, dict):
            mismatches.append(
                f"critique_proposal_not_a_record_at_{i}")
            continue
        pid = prop.get("id")
        if not pid:
            mismatches.append(
                f"critique_proposal_without_id_at_{i}")
            continue
        if pid in seen_ids:
            mismatches.append(
                f"critique_proposal_duplicate_id:{pid}")
        seen_ids.add(pid)
        fields["critique_proposal_ids"].append(pid)
        for key, bucket in (
                ("dimension",
                 "critique_proposal_counts_by_dimension"),
                ("action",
                 "critique_proposal_counts_by_action")):
            value = prop.get(key)
            if not value:
                mismatches.append(
                    f"critique_proposal_without_{key}:{pid}")
            else:
                fields[bucket][value] = \
                    fields[bucket].get(value, 0) + 1
        if prop.get("requires_confirmation") is not True:
            mismatches.append(
                "critique_proposal_not_confirmation_gated:"
                f"{pid}")
        named_gap = [gid for gid in gap_ids if gid and (
            gid in str(prop.get("summary", ""))
            or gid in str(prop.get("args", "")))]
        if named_gap:
            mismatches.append(
                "critique_proposal_names_gap_gene:"
                f"{pid}:{','.join(named_gap)}")
    fields["critique_proposal_count"] = len(
        fields["critique_proposal_ids"])
    return fields


# Increment 217: actual-call accounting. Archives carried the
# declared worst-case cap (budget_plan) and, since increment 215,
# the first round's masterplan llm_calls_spent, but no actual
# total across the five design rounds a case really runs, and no
# gene_resupply trigger / changed-decision rejection rate -- so a
# run's real cost and the increment-200 mechanism's firing rate
# could not be read back. Counts are logical planner calls per
# the decision receipts (1 single-building translation + at most
# 1 gene re-supply; 1 masterplan composition + 1 bespoke per
# building; 1 attempted call on a named fallback). Transport
# retries inside providers are not counted here and a
# config-error fallback may not have reached the network; the
# basis says so instead of claiming billed HTTP attempts.
_GENE_RESUPPLY_STATUSES = (
    "not_needed_style_unchanged",
    "not_attempted_no_gene_set_for_chosen_style",
    "failed_first_program_kept_named",
    "rejected_second_call_changed_decision_first_program_kept_named",
    "applied_second_program_under_chosen_style_genes",
)
_RESUPPLY_ATTEMPTED_STATUSES = frozenset({
    "failed_first_program_kept_named",
    "rejected_second_call_changed_decision_first_program_kept_named",
    "applied_second_program_under_chosen_style_genes",
})
_CALL_BASIS = (
    "logical planner calls from decision receipts; transport "
    "retries not counted; a config-error fallback attempt may "
    "not have reached the network; cost bookkeeping, not a "
    "quality grade")


def _round_call_ledger(round_name, result, mode):
    """One design round's actual logical LLM calls (inc. 217).

    Unknown is None with a named mismatch, never a guessed zero:
    a consulted round whose receipt cannot account for its calls
    must not read as free.
    """
    d = result.decision
    mismatches = []
    resupply = None
    rec = getattr(d, "style_typology_decision", None)
    if isinstance(rec, dict) and isinstance(
            rec.get("gene_resupply"), dict):
        resupply = rec["gene_resupply"]
    resupply_status = (resupply.get("status")
                       if resupply else None)
    extra = resupply.get("extra_calls") if resupply else None
    if resupply is not None:
        if resupply_status not in _GENE_RESUPPLY_STATUSES:
            mismatches.append(
                f"gene_resupply_status_unknown:"
                f"{resupply_status!r}")
        expected_extra = (1 if resupply_status
                          in _RESUPPLY_ATTEMPTED_STATUSES else 0)
        if extra != expected_extra:
            mismatches.append(
                f"gene_resupply_extra_calls_mismatch:"
                f"status={resupply_status!r} "
                f"extra_calls={extra!r} "
                f"expected={expected_extra}")
    fell_back = any("fell back" in deg.detail
                    for deg in result.degradations)
    programs = getattr(d, "masterplan_building_programs", None)
    if mode != "llm":
        channel = "rule_mode_no_llm_calls"
        actual = 0
        if d.source == "llm_planner":
            mismatches.append(
                "rule_mode_round_source_is_llm_planner")
            actual = None
    elif d.is_masterplan and isinstance(programs, dict):
        channel = "masterplan_llm_composition_and_bespoke"
        actual = programs.get("llm_calls_spent")
        rows = programs.get("buildings")
        if not isinstance(actual, int) or isinstance(
                actual, bool):
            mismatches.append(
                f"masterplan_llm_calls_spent_not_int:"
                f"{actual!r}")
            actual = None
        elif isinstance(rows, list) and actual != 1 + len(rows):
            mismatches.append(
                f"masterplan_llm_calls_spent_mismatch:"
                f"recorded={actual} recomputed="
                f"{1 + len(rows)}")
    elif d.is_masterplan and fell_back:
        channel = ("masterplan_composition_attempt_failed_"
                   "fixed_fallback")
        actual = 1
    elif d.is_masterplan:
        channel = "masterplan_no_llm_composition_unexplained"
        actual = None
        mismatches.append(
            "masterplan_round_without_llm_composition_or_"
            "named_fallback")
    elif d.source == "llm_planner":
        channel = "single_building_llm_translation"
        if resupply is None:
            mismatches.append(
                "single_building_consulted_without_"
                "gene_resupply_receipt")
            actual = None
        elif isinstance(extra, int) and not isinstance(
                extra, bool):
            actual = 1 + extra
        else:
            actual = None
    elif fell_back:
        channel = "single_building_attempt_failed_rule_fallback"
        actual = 1
    else:
        channel = "single_building_not_consulted_unexplained"
        actual = None
        mismatches.append(
            "single_building_round_without_llm_source_or_"
            "named_fallback")
    return {
        "round": round_name,
        "is_masterplan": bool(d.is_masterplan),
        "source": d.source,
        "channel": channel,
        "actual_calls": actual,
        "gene_resupply_status": resupply_status,
        "gene_resupply_extra_calls": (
            extra if isinstance(extra, int)
            and not isinstance(extra, bool) else None),
        "mismatches": mismatches,
        "basis": _CALL_BASIS,
    }


def _rate(numerator, denominator):
    return {
        "numerator": numerator,
        "denominator": denominator,
        "rate": (numerator / denominator
                 if denominator else None),
    }


def _call_accounting_fields(ledger):
    """Per-case totals + resupply rates from round ledgers."""
    known = [e["actual_calls"] for e in ledger
             if isinstance(e["actual_calls"], int)]
    complete = len(known) == len(ledger)
    status_counts = {st: 0 for st in _GENE_RESUPPLY_STATUSES}
    for e in ledger:
        if e["gene_resupply_status"] in status_counts:
            status_counts[e["gene_resupply_status"]] += 1
    consulted_single = sum(
        1 for e in ledger
        if e["channel"] == "single_building_llm_translation")
    attempted = sum(
        status_counts[st]
        for st in _RESUPPLY_ATTEMPTED_STATUSES)
    style_changed = consulted_single - status_counts[
        "not_needed_style_unchanged"]
    return {
        "llm_call_ledger": ledger,
        "llm_actual_calls_total": (
            sum(known) if complete else None),
        "llm_actual_calls_known_minimum": sum(known),
        "llm_actual_calls_complete": complete,
        "llm_extra_calls_total": sum(
            e["gene_resupply_extra_calls"] or 0
            for e in ledger),
        "gene_resupply_status_counts": status_counts,
        "gene_resupply_trigger_rate": _rate(
            attempted, consulted_single),
        "gene_resupply_style_change_rate": _rate(
            style_changed, consulted_single),
        "gene_resupply_changed_decision_rejection_rate":
            _rate(status_counts[
                "rejected_second_call_changed_decision_"
                "first_program_kept_named"], attempted),
        "gene_resupply_failure_rate": _rate(
            status_counts["failed_first_program_kept_named"],
            attempted),
        "call_accounting_mismatches": [
            f"{e['round']}:{m}" for e in ledger
            for m in e["mismatches"]],
    }


def _call_accounting_summary(ok):
    """Run-level actual/extra totals and resupply rates."""
    ledgers = [c["dimensions"]["honesty"]["llm_call_ledger"]
               for c in ok]
    flat = [e for ledger in ledgers for e in ledger]
    fields = _call_accounting_fields(flat)
    return {
        "total_llm_actual_calls": (
            fields["llm_actual_calls_total"]),
        "total_llm_actual_calls_known_minimum": (
            fields["llm_actual_calls_known_minimum"]),
        "llm_actual_calls_complete": (
            fields["llm_actual_calls_complete"]),
        "total_llm_extra_calls": fields["llm_extra_calls_total"],
        "llm_call_channel_counts": {
            ch: sum(1 for e in flat if e["channel"] == ch)
            for ch in sorted({e["channel"] for e in flat})},
        "gene_resupply_status_counts": (
            fields["gene_resupply_status_counts"]),
        "gene_resupply_trigger_rate": (
            fields["gene_resupply_trigger_rate"]),
        "gene_resupply_style_change_rate": (
            fields["gene_resupply_style_change_rate"]),
        "gene_resupply_changed_decision_rejection_rate": (
            fields["gene_resupply_changed_decision_"
                   "rejection_rate"]),
        "gene_resupply_failure_rate": (
            fields["gene_resupply_failure_rate"]),
        "cases_with_call_accounting_mismatch": [
            c["case_id"] for c in ok
            if c["dimensions"]["honesty"]
            ["call_accounting_mismatches"]],
        "call_accounting_basis": _CALL_BASIS,
    }


def _score_case(case: EvalCase, mode: str) -> dict:
    brief = DesignBrief(prompt=case.prompt, use_llm=(mode == "llm"),
                        **case.brief_kwargs)
    session = ArchitectSession(f"eval-{case.case_id}")
    result = session.design(brief)
    d = result.decision
    # Second round, same prompt, same session: real first-round
    # audit history for the iteration_context dimension.
    second = session.design(DesignBrief(
        prompt=case.prompt, use_llm=(mode == "llm"),
        **case.brief_kwargs))

    intent_checks = []
    if case.expected_style is not None:
        intent_checks.append(_check("style_id", case.expected_style,
                                    d.style_id))
    if case.expected_typology is not None:
        intent_checks.append(_check("typology", case.expected_typology,
                                    d.typology))
    if case.expected_masterplan is not None:
        intent_checks.append(_check("is_masterplan",
                                    case.expected_masterplan,
                                    d.is_masterplan))

    constraint_checks = []
    for name, actual in (("site_width_m", d.site_width_m),
                         ("site_depth_m", d.site_depth_m),
                         ("max_floors", d.max_floors)):
        if name in case.brief_kwargs:
            constraint_checks.append(
                _check(name, case.brief_kwargs[name], actual))

    expected_source = "llm_planner" if mode == "llm" else "rule_planner"
    # Increment 134/135: not-consulted-by-design is read from
    # the named degradation itself, not assumed from the case
    # shape. Since increment 135 the masterplan branch consults
    # the LLM like single buildings, so a masterplan llm-mode
    # case whose source is not llm_planner attempted and fell
    # back (named in degradations) -- counted the same as a
    # single-building fallback, never hidden as by-design.
    not_consulted_by_design = (
        mode == "llm" and d.source != "llm_planner"
        and any("not consulted for masterplans" in deg.detail
                for deg in result.degradations))
    if not_consulted_by_design:
        llm_consultation = "not_consulted_by_design"
    elif d.source == "llm_planner":
        llm_consultation = "consulted"
    elif mode == "llm":
        llm_consultation = "attempted_fell_back_to_rule"
    else:
        llm_consultation = "not_applicable_rule_mode"
    scene = result.scene
    # Increment 217: ledger every design round this case runs
    # (main, second, candidate probe x2, site probe) so actual
    # calls and resupply rates are read back, not just the cap.
    ledger = [
        _round_call_ledger("main", result, mode),
        _round_call_ledger("second", second, mode),
    ]
    candidate_dim = _candidate_selection_dimension(
        case, mode, ledger_sink=ledger)
    site_dim = _site_strategy_dimension(
        case, mode, ledger_sink=ledger)
    return {
        "case_id": case.case_id,
        "prompt": case.prompt,
        "status": "ok",
        "dimensions": {
            "intent": _intent_dimension(intent_checks, d, mode),
            "constraints": _dimension(constraint_checks),
            "honesty": {
                "expected_source": expected_source,
                "actual_source": d.source,
                "source_matched": d.source == expected_source,
                "llm_consultation": llm_consultation,
                "not_consulted_by_design": not_consulted_by_design,
                "silent_fallback_detected": (
                    mode == "llm" and d.source != "llm_planner"
                    and not not_consulted_by_design),
                # Increment 170: the fallback reason text itself,
                # not just counts. The 2026-12-30 extended archive
                # recorded 5 silent-fallback cases with no reason
                # anywhere in the file, so the cause could not be
                # diagnosed after the fact; degradations already
                # name it ("fell back ..."), the archive now
                # carries those lines verbatim.
                "fallback_reasons": [
                    deg.detail for deg in result.degradations
                    if "fell back" in deg.detail],
                "assumptions_count": len(d.assumptions),
                # Increment 174: raw count kept for archive
                # comparability, deduped-by-code summary beside
                # it (Mlin 2026-12-29: report count + distinct
                # kinds; the masterplan case's raw 60 repeated
                # the same gaps per building).
                "capability_gap_count": len(d.capability_gaps),
                "capability_gap_summary": (
                    d.capability_gap_summary()),
                "degradation_count": len(result.degradations),
                # Increment 206: lock notices and critique
                # proposals, split beside the counts above --
                # neither is merged into any score, and a
                # proposal count is not a quality grade.
                **_lock_notice_eval_fields(d),
                **_critique_proposal_eval_fields(
                    d, result.degradations),
                **_call_accounting_fields(ledger),
            },
            "gene_expression": _gene_expression_dimension(
                result, second),
            "gene_selection": _gene_selection_dimension(case, d),
            "iteration_context": _iteration_context_dimension(
                case, result, second),
            "candidate_selection": candidate_dim,
            "site_strategy": site_dim,
            "compile": {
                "shell_count": len(scene.shells),
                "instance_count": len(scene.instances),
                "sweep_count": len(scene.sweeps),
                "built": bool(scene.shells or scene.instances),
            },
        },
    }


def run_eval(mode: str = "rule", cases=None,
             set_version=None) -> dict:
    """Run the fixed intent set (or a caller-supplied subset).

    Returns per-case, per-dimension results plus per-dimension
    aggregates. There is deliberately no overall/total score key
    anywhere in the receipt.
    """
    if mode not in ("rule", "llm"):
        raise ValueError(f"unknown eval mode {mode!r}; "
                         "choose 'rule' (offline baseline) or 'llm'")
    selected = list(FIXED_INTENT_SET if cases is None else cases)
    if not selected:
        raise ValueError("eval case set is empty; nothing to score")
    ids = [c.case_id for c in selected]
    if len(set(ids)) != len(ids):
        raise ValueError(f"duplicate eval case ids: {ids}")
    for c in selected:
        if not c.prompt.strip():
            raise ValueError(f"eval case {c.case_id!r} has an empty prompt")

    # Increment 143: provenance must name the set actually run.
    # Before this, an extended-set (v2) run archived provenance
    # claiming intent-set-v1 -- exactly the mislabel a second-
    # provider comparison would then trust. Caller-supplied cases
    # without a declared version are named undeclared, never
    # defaulted to v1; only the no-cases default is v1 by
    # construction.
    provenance = {
        "eval_set_version": (
            set_version if set_version
            else EVAL_SET_VERSION if cases is None
            else "caller_supplied_cases_undeclared_set_version"),
        "mode": mode,
        "planner_label": ("BYOK LLM planner (PARTI_LLM_*)"
                          if mode == "llm" else
                          "deterministic rule planner -- offline "
                          "baseline, NOT an LLM result"),
        "llm_configured": llm_configured(),
        "fresh_session_per_case": True,
        "second_round_per_case": ("same prompt in the same "
                                  "session; history is the first "
                                  "round's real gene audit, no "
                                  "fixture injected"),
        "candidate_probe_per_case": (
            "own probe session: design_candidates with fixed "
            "probe candidate cand_b_spatial_alternative selected "
            "and no selection reason supplied (none invented), "
            "then a following round checking the selection is "
            "carried by name; probe selection is not an "
            "architect preference or a ranking; llm mode makes "
            "up to five design rounds per case in total "
            "including the site probe round (a masterplan round "
            "costs 1 composition call + 1 bespoke-program call "
            "per building, at most 9, so a masterplan case's "
            "worst case is 45 BYOK calls; single-building cases "
            "are at most ten -- five rounds x (1 call + at most "
            "1 gene re-supply call on a style change, "
            "increment 200))"),
        "site_probe_per_case": (
            "own probe session with harness-declared probe site "
            "facts (not the user's site; stated S view/preference "
            "and tall south probe neighbour are probe "
            "declarations, terrain high edge left unstated so a "
            "blocked entry occurs), checking proposed/conflict/"
            "blocked separation, basis + not_claimed in the "
            "brief, blocked not auto-resolved, and entrance-edge "
            "source named"),
        "scoring": ("deterministic checks per dimension, listed "
                    "separately; no merged score by design"),
        "intent_attribution": (
            "increment 171: each intent check names its "
            "credit_basis; only llm_decision_applied hits "
            "evidence the model choosing style/typology. "
            "Archives before increment 171 carry no "
            "attribution and are not retroactively relabelled "
            "(pre-169 hits measured keyword table/defaults). "
            "Increment 199: each check also names "
            "knowledge_basis (full brief for the prior style / "
            "compact gene index only / typology catalogue / "
            "not supplied / receipt absent); an applied hit "
            "measures model judgement plus index completeness, "
            "not unaided judgement, and pre-199 archives carry "
            "no knowledge_basis and are not retroactively "
            "relabelled. Increment 202: a switched style's "
            "knowledge_basis also names the increment-200 gene "
            "re-supply outcome (choice made on the index alone; "
            "full brief re-supplied for the program, or "
            "re-supply failed/rejected and the kept program "
            "never saw it); pre-200 records keep the old label"),
        "masterplan_composition_channel": (
            "increment 215: masterplan cases also carry "
            "masterplan_composition_* fields in the intent "
            "dimension -- whether an LLM composition ran or "
            "no LLM composition was recorded (fixed "
            "composition / rule round), the chosen layout "
            "cross-checked against the decision layout, "
            "rationale verbatim, building names and counts "
            "split by style/typology/program template, and "
            "llm_calls_spent recomputed as 1 + buildings "
            "against the recorded receipt, divergences named "
            "as mismatches; never merged into the intent "
            "matched/checked counts and the call count is "
            "cost bookkeeping, not a quality grade. Pre-215 "
            "archives carry no such fields and their "
            "is_masterplan hits say nothing about whether "
            "the composition was the model's or the fixed "
            "fallback's, nor what it cost"),
        "bespoke_parti_decision_channel": (
            "increment 204: masterplan cases also carry "
            "bespoke_parti_decision_* fields in the intent "
            "dimension -- each building's bespoke "
            "parti_decision disposition against the "
            "composition decision (increment 179), never "
            "applied and split from the intent matched/"
            "checked counts, counts recomputed from the "
            "per-building rows and cross-checked against "
            "the verbatim choice/errors; pre-204 archives "
            "carry no such fields and their intent hits "
            "say nothing about bespoke disagreement or "
            "malformed-decision volume"),
        "bespoke_self_report_channel": (
            "increment 203: masterplan cases also carry "
            "bespoke_gene_report_* fields -- the per-building "
            "bespoke gene self-reports (increment 180), "
            "presented uncredited and split from the "
            "composition self_report_* channel, counts "
            "recomputed from the per-building rows; "
            "pre-203 archives carry no bespoke fields and "
            "their composition counts say nothing about "
            "bespoke invalid volume"),
        "call_accounting": (
            "increment 217: each case's honesty dimension "
            "carries llm_call_ledger over all five design "
            "rounds (main/second/candidate probe selected+"
            "following/site probe) with actual logical calls "
            "per round, llm_actual_calls_total (None when any "
            "round is unaccountable, known minimum beside it), "
            "llm_extra_calls_total, gene_resupply status "
            "counts and trigger / style-change / changed-"
            "decision rejection / failure rates with explicit "
            "numerator+denominator (rate None at denominator "
            "0, never 0/0 as 0); the honesty summary totals "
            "actual and extra calls across cases beside the "
            "declared worst-case cap in budget_plan. Logical "
            "calls from decision receipts -- transport retries "
            "not counted, config-error fallback may not have "
            "reached the network -- cost bookkeeping, not a "
            "quality grade. Pre-217 archives carry no actual-"
            "call total and their cap says nothing about what "
            "a run actually spent or how often gene re-supply "
            "fired"),
        "lock_notice_and_critique_proposal_channels": (
            "increment 206: each case's honesty dimension "
            "also carries lock_notice_* (notices verbatim, "
            "counts split kept/ignored/not-applied/other "
            "wording) and critique_proposal_* (ids, counts "
            "split by dimension and by action, withheld "
            "reasons verbatim, confirmation-gate and "
            "gap-gene invariants recomputed) fields; "
            "neither merges into any score and a proposal "
            "count is not a quality grade. Pre-206 archives "
            "carry no such fields and their honesty counts "
            "say nothing about lock or critique-proposal "
            "volume"),
    }
    if mode == "llm" and not llm_configured():
        return {
            "status": "blocked",
            "blocked_reason": ("llm mode requires PARTI_LLM_BASE_URL / "
                               "PARTI_LLM_API_KEY / PARTI_LLM_MODEL "
                               "(Navi BYOK key); no case was run and "
                               "the rule planner was not scored under "
                               "an LLM label"),
            "provenance": provenance,
            "cases": [],
        }

    scored = []
    for case in selected:
        try:
            scored.append(_score_case(case, mode))
        except Exception as exc:  # one case must not sink the run
            scored.append({
                "case_id": case.case_id, "prompt": case.prompt,
                "status": "error",
                "error": f"{type(exc).__name__}: {exc}",
            })

    ok = [c for c in scored if c["status"] == "ok"]

    def aggregate(dim):
        return {
            "matched_count": sum(
                c["dimensions"][dim]["matched_count"] for c in ok),
            "checked_count": sum(
                c["dimensions"][dim]["checked_count"] for c in ok),
            "cases_with_mismatch": [
                c["case_id"] for c in ok
                if c["dimensions"][dim]["mismatches"]],
        }

    return {
        "status": "ok",
        "provenance": provenance,
        "cases": scored,
        "summary_by_dimension": {
            # Increment 171: intent hits split by who chose the
            # value; the plain matched_count stays for archive
            # comparability but must not be quoted as LLM
            # decision hits (see per-case attribution_note).
            "intent": {
                **aggregate("intent"),
                "matched_by_credit_basis": {
                    basis: sum(
                        c["dimensions"]["intent"]
                        ["matched_by_credit_basis"].get(basis, 0)
                        for c in ok)
                    for basis in sorted({
                        b for c in ok for b in
                        c["dimensions"]["intent"]
                        ["checked_by_credit_basis"]})},
                "checked_by_credit_basis": {
                    basis: sum(
                        c["dimensions"]["intent"]
                        ["checked_by_credit_basis"].get(basis, 0)
                        for c in ok)
                    for basis in sorted({
                        b for c in ok for b in
                        c["dimensions"]["intent"]
                        ["checked_by_credit_basis"]})},
                "llm_decision_applied_matched_count": sum(
                    c["dimensions"]["intent"]
                    ["llm_decision_applied_matched_count"]
                    for c in ok),
                "llm_decision_applied_checked_count": sum(
                    c["dimensions"]["intent"]
                    ["llm_decision_applied_checked_count"]
                    for c in ok),
                # Increment 199: same split by knowledge
                # supplied to the chooser.
                "matched_by_knowledge_basis": {
                    basis: sum(
                        c["dimensions"]["intent"]
                        ["matched_by_knowledge_basis"].get(basis, 0)
                        for c in ok)
                    for basis in sorted({
                        b for c in ok for b in
                        c["dimensions"]["intent"]
                        ["checked_by_knowledge_basis"]})},
                "checked_by_knowledge_basis": {
                    basis: sum(
                        c["dimensions"]["intent"]
                        ["checked_by_knowledge_basis"].get(basis, 0)
                        for c in ok)
                    for basis in sorted({
                        b for c in ok for b in
                        c["dimensions"]["intent"]
                        ["checked_by_knowledge_basis"]})},
                # Increment 204 bespoke parti_decision
                # channel, split from the intent counts
                # above: agreement is concurrence, not a
                # credited choice, and a case with no
                # bespoke channel contributes nothing
                # rather than a zero that reads as
                # checked-and-clean.
                "bespoke_parti_decision_counts": {
                    status: sum(
                        c["dimensions"]["intent"]
                        ["bespoke_parti_decision_counts"].get(
                            status, 0) for c in ok)
                    for status
                    in _BESPOKE_PARTI_DECISION_STATUSES},
                "bespoke_parti_decision_cases_with_channel":
                    sum(
                        1 for c in ok
                        if c["dimensions"]["intent"]
                        ["bespoke_parti_decision_channel"] ==
                        "bespoke_per_building_not_applied_"
                        "split_from_composition_decision"),
                "cases_with_bespoke_parti_decision_mismatch": [
                    c["case_id"] for c in ok
                    if c["dimensions"]["intent"]
                    ["bespoke_parti_decision_mismatches"]],
                # Increment 215 composition provenance,
                # split from the intent counts above: a
                # fixed-fallback masterplan case contributes
                # to its named channel, never to the LLM
                # composition totals.
                "masterplan_composition_channel_counts": {
                    channel: sum(
                        1 for c in ok
                        if c["dimensions"]["intent"]
                        ["masterplan_composition_channel"]
                        == channel)
                    for channel
                    in _MASTERPLAN_COMPOSITION_CHANNELS},
                "total_masterplan_composition_buildings": sum(
                    c["dimensions"]["intent"]
                    ["masterplan_composition_building_count"]
                    for c in ok),
                "total_masterplan_llm_calls_spent_recorded":
                    sum(
                        c["dimensions"]["intent"]
                        ["masterplan_llm_calls_spent_recorded"]
                        for c in ok
                        if isinstance(
                            c["dimensions"]["intent"]
                            ["masterplan_llm_calls_spent_"
                             "recorded"], int)),
                "cases_with_masterplan_composition_mismatch":
                    [
                        c["case_id"] for c in ok
                        if c["dimensions"]["intent"]
                        ["masterplan_composition_mismatches"]],
            },
            "constraints": aggregate("constraints"),
            "honesty": {
                "source_matched_cases": sum(
                    1 for c in ok
                    if c["dimensions"]["honesty"]["source_matched"]),
                "silent_fallback_cases": [
                    c["case_id"] for c in ok
                    if c["dimensions"]["honesty"]
                    ["silent_fallback_detected"]],
                "not_consulted_by_design_cases": [
                    c["case_id"] for c in ok
                    if c["dimensions"]["honesty"]
                    ["not_consulted_by_design"]],
                "total_degradations": sum(
                    c["dimensions"]["honesty"]["degradation_count"]
                    for c in ok),
                # Increment 174: per-case dedupe summed; a gap
                # repeated across DIFFERENT cases still counts
                # once per case here -- cross-case dedupe would
                # hide that several briefs hit the same wall.
                "total_capability_gaps": sum(
                    c["dimensions"]["honesty"]
                    ["capability_gap_count"] for c in ok),
                "sum_of_case_unique_capability_gaps": sum(
                    c["dimensions"]["honesty"]
                    ["capability_gap_summary"]["unique_count"]
                    for c in ok),
                "capability_gap_code_counts": {
                    code: sum(
                        c["dimensions"]["honesty"]
                        ["capability_gap_summary"]["code_counts"]
                        .get(code, 0) for c in ok)
                    for code in sorted({
                        code for c in ok for code in
                        c["dimensions"]["honesty"]
                        ["capability_gap_summary"]
                        ["code_counts"]})},
                # Increment 206: lock notices and critique
                # proposals summed split by kind/dimension/
                # action; cases carrying them named, never
                # merged into the counts above.
                "total_lock_notices": sum(
                    c["dimensions"]["honesty"]
                    ["lock_notice_count"] for c in ok),
                "lock_notice_kind_counts": {
                    kind: sum(
                        c["dimensions"]["honesty"]
                        ["lock_notice_kind_counts"].get(kind, 0)
                        for c in ok)
                    for kind in _LOCK_NOTICE_KINDS},
                "cases_with_lock_notices": [
                    c["case_id"] for c in ok
                    if c["dimensions"]["honesty"]
                    ["lock_notice_count"]],
                "cases_with_lock_notice_mismatch": [
                    c["case_id"] for c in ok
                    if c["dimensions"]["honesty"]
                    ["lock_notice_mismatches"]],
                "total_critique_proposals": sum(
                    c["dimensions"]["honesty"]
                    ["critique_proposal_count"] for c in ok),
                "critique_proposal_counts_by_dimension": {
                    dim: sum(
                        c["dimensions"]["honesty"]
                        ["critique_proposal_counts_by_"
                         "dimension"].get(dim, 0) for c in ok)
                    for dim in sorted({
                        dim for c in ok for dim in
                        c["dimensions"]["honesty"]
                        ["critique_proposal_counts_by_"
                         "dimension"]})},
                "critique_proposal_counts_by_action": {
                    act: sum(
                        c["dimensions"]["honesty"]
                        ["critique_proposal_counts_by_action"]
                        .get(act, 0) for c in ok)
                    for act in sorted({
                        act for c in ok for act in
                        c["dimensions"]["honesty"]
                        ["critique_proposal_counts_by_action"]})},
                "cases_with_critique_proposals": [
                    c["case_id"] for c in ok
                    if c["dimensions"]["honesty"]
                    ["critique_proposal_count"]],
                "total_critique_proposals_withheld": sum(
                    len(c["dimensions"]["honesty"]
                        ["critique_proposal_withheld_reasons"])
                    for c in ok),
                "cases_with_critique_proposal_mismatch": [
                    c["case_id"] for c in ok
                    if c["dimensions"]["honesty"]
                    ["critique_proposal_mismatches"]],
                # Increment 217 actual-call totals + resupply
                # rates across every round of every case.
                **_call_accounting_summary(ok),
            },
            "gene_expression": {
                "expressed_count": sum(
                    c["dimensions"]["gene_expression"]["expressed_count"]
                    for c in ok),
                "partial_count": sum(
                    c["dimensions"]["gene_expression"]["partial_count"]
                    for c in ok),
                "gap_count": sum(
                    c["dimensions"]["gene_expression"]["gap_count"]
                    for c in ok),
                # Increment 102 per-design partial emission,
                # three states separate: emitted is scene
                # presence, not planner deepening credit, and
                # never merges with the static counts above.
                "partial_emitted_count": sum(
                    c["dimensions"]["gene_expression"]
                    ["partial_emitted_count"] for c in ok),
                "partial_not_emitted_count": sum(
                    c["dimensions"]["gene_expression"]
                    ["partial_not_emitted_count"] for c in ok),
                "partial_no_scene_signal_count": sum(
                    c["dimensions"]["gene_expression"]
                    ["partial_no_scene_signal_count"]
                    for c in ok),
                "cases_with_receipt_mismatch": [
                    c["case_id"] for c in ok
                    if not c["dimensions"]["gene_expression"]
                    ["receipt_matches_recomputed"]],
                # Increment 104 self-report states, separate
                # from the emission counts above: a claim is
                # not scene presence and credits no deepening.
                "self_reported_no_scene_signal_count": sum(
                    c["dimensions"]["gene_expression"]
                    ["self_reported_no_scene_signal_count"]
                    for c in ok),
                "self_reported_with_scene_signal_count": sum(
                    c["dimensions"]["gene_expression"]
                    ["self_reported_with_scene_signal_count"]
                    for c in ok),
                "self_report_not_reported_count": sum(
                    c["dimensions"]["gene_expression"]
                    ["self_report_not_reported_count"]
                    for c in ok),
                "self_report_not_consulted_count": sum(
                    c["dimensions"]["gene_expression"]
                    ["self_report_not_consulted_count"]
                    for c in ok),
                "self_report_invalid_count": sum(
                    c["dimensions"]["gene_expression"]
                    ["self_report_invalid_count"] for c in ok),
                "self_report_invalid_counts_by_kind": {
                    kind: sum(
                        c["dimensions"]["gene_expression"]
                        ["self_report_invalid_counts_by_kind"]
                        [kind] for c in ok)
                    for kind in _INVALID_SELF_REPORT_KINDS},
                "self_report_planner_consulted_cases": sum(
                    1 for c in ok
                    if c["dimensions"]["gene_expression"]
                    ["self_report_planner_consulted"]),
                "cases_with_self_report_receipt_mismatch": [
                    c["case_id"] for c in ok
                    if not c["dimensions"]["gene_expression"]
                    ["self_report_receipt_matches_recomputed"]],
                "self_report_evidence_room_check_counts": {
                    status: sum(
                        c["dimensions"]["gene_expression"]
                        ["self_report_evidence_room_check_counts"]
                        [status] for c in ok)
                    for status in EVIDENCE_ROOM_CHECK_STATUSES},
                "self_report_evidence_unknown_room_ids": sorted({
                    room for c in ok for room in
                    c["dimensions"]["gene_expression"]
                    ["self_report_evidence_unknown_room_ids"]}),
                "self_report_evidence_adjacency_check_counts": {
                    status: sum(
                        c["dimensions"]["gene_expression"]
                        ["self_report_evidence_adjacency_"
                         "check_counts"][status] for c in ok)
                    for status in
                    EVIDENCE_ADJACENCY_CHECK_STATUSES},
                "self_report_evidence_adjacency_undeclared_"
                "pairs": [
                    pair for c in ok for pair in
                    c["dimensions"]["gene_expression"]
                    ["self_report_evidence_adjacency_"
                     "undeclared_pairs"]],
                "self_report_evidence_adjacency_unknown_"
                "room_ids": sorted({
                    room for c in ok for room in
                    c["dimensions"]["gene_expression"]
                    ["self_report_evidence_adjacency_"
                     "unknown_room_ids"]}),
                "self_report_evidence_daylight_check_counts": {
                    status: sum(
                        c["dimensions"]["gene_expression"]
                        ["self_report_evidence_daylight_"
                         "check_counts"][status] for c in ok)
                    for status in
                    EVIDENCE_DAYLIGHT_CHECK_STATUSES},
                "self_report_evidence_daylight_mismatched_"
                "statements": [
                    statement for c in ok
                    for statement in
                    c["dimensions"]["gene_expression"]
                    ["self_report_evidence_daylight_"
                     "mismatched_statements"]],
                "self_report_evidence_daylight_unknown_"
                "room_ids": sorted({
                    room for c in ok for room in
                    c["dimensions"]["gene_expression"]
                    ["self_report_evidence_daylight_"
                     "unknown_room_ids"]}),
                "self_report_evidence_area_check_counts": {
                    status: sum(
                        c["dimensions"]["gene_expression"]
                        ["self_report_evidence_area_"
                         "check_counts"][status] for c in ok)
                    for status in
                    EVIDENCE_AREA_CHECK_STATUSES},
                "self_report_evidence_area_mismatched_"
                "statements": [
                    statement for c in ok
                    for statement in
                    c["dimensions"]["gene_expression"]
                    ["self_report_evidence_area_"
                     "mismatched_statements"]],
                "self_report_evidence_area_unknown_"
                "room_ids": sorted({
                    room for c in ok for room in
                    c["dimensions"]["gene_expression"]
                    ["self_report_evidence_area_"
                     "unknown_room_ids"]}),
                "self_report_evidence_floor_check_counts": {
                    status: sum(
                        c["dimensions"]["gene_expression"]
                        ["self_report_evidence_floor_"
                         "check_counts"][status] for c in ok)
                    for status in
                    EVIDENCE_FLOOR_CHECK_STATUSES},
                "self_report_evidence_floor_mismatched_"
                "statements": [
                    statement for c in ok
                    for statement in
                    c["dimensions"]["gene_expression"]
                    ["self_report_evidence_floor_"
                     "mismatched_statements"]],
                "self_report_evidence_floor_unknown_"
                "room_ids": sorted({
                    room for c in ok
                    for room in
                    c["dimensions"]["gene_expression"]
                    ["self_report_evidence_floor_"
                     "unknown_room_ids"]}),
                "self_report_evidence_entrance_edge_"
                "check_counts": {
                    status: sum(
                        c["dimensions"]["gene_expression"]
                        ["self_report_evidence_entrance_edge_"
                         "check_counts"][status] for c in ok)
                    for status in
                    EVIDENCE_ENTRANCE_EDGE_CHECK_STATUSES},
                "self_report_evidence_entrance_edge_"
                "mismatched_statements": [
                    statement for c in ok
                    for statement in
                    c["dimensions"]["gene_expression"]
                    ["self_report_evidence_entrance_edge_"
                     "mismatched_statements"]],
                "self_report_evidence_site_check_counts": {
                    status: sum(
                        c["dimensions"]["gene_expression"]
                        ["self_report_evidence_site_"
                         "check_counts"][status] for c in ok)
                    for status in
                    EVIDENCE_SITE_CHECK_STATUSES},
                "self_report_evidence_site_mismatched_"
                "statements": [
                    statement for c in ok
                    for statement in
                    c["dimensions"]["gene_expression"]
                    ["self_report_evidence_site_"
                     "mismatched_statements"]],
                "self_report_evidence_stair_core_"
                "check_counts": {
                    status: sum(
                        c["dimensions"]["gene_expression"]
                        ["self_report_evidence_stair_core_"
                         "check_counts"][status] for c in ok)
                    for status in
                    EVIDENCE_STAIR_CORE_CHECK_STATUSES},
                "self_report_evidence_stair_core_"
                "mismatched_statements": [
                    statement for c in ok
                    for statement in
                    c["dimensions"]["gene_expression"]
                    ["self_report_evidence_stair_core_"
                     "mismatched_statements"]],
                # Increment 112: coverage face counts summed
                # per face, still never merged across faces.
                "self_report_evidence_coverage_face_counts": {
                    face: {
                        status: sum(
                            c["dimensions"]["gene_expression"]
                            ["self_report_evidence_coverage_"
                             "face_counts"][face][status]
                            for c in ok)
                        for status in statuses}
                    for face, _, statuses
                    in EVIDENCE_COVERAGE_FACES},
                # Increment 118 scene-diff states, first
                # round (unbound by construction) and second
                # round (diffed against round one) summed
                # separately per status, never merged with
                # emission or self-report counts; credited
                # is only diff_bound_signal_increased.
                "scene_diff_counts": {
                    status: sum(
                        c["dimensions"]["gene_expression"]
                        ["scene_diff_counts"][status]
                        for c in ok)
                    for status in SCENE_DIFF_STATUSES},
                "scene_diff_credited_count": sum(
                    c["dimensions"]["gene_expression"]
                    ["scene_diff_credited_count"] for c in ok),
                "scene_diff_second_round_counts": {
                    status: sum(
                        c["dimensions"]["gene_expression"]
                        ["scene_diff_second_round_counts"][status]
                        for c in ok)
                    for status in SCENE_DIFF_STATUSES},
                "scene_diff_second_round_credited_count": sum(
                    c["dimensions"]["gene_expression"]
                    ["scene_diff_second_round_credited_count"]
                    for c in ok),
                "cases_with_scene_diff_mismatch": [
                    c["case_id"] for c in ok
                    if c["dimensions"]["gene_expression"]
                    ["scene_diff_mismatches"]
                    or c["dimensions"]["gene_expression"]
                    ["scene_diff_second_round_mismatches"]],
                # Increment 203 bespoke channel, split from
                # the composition self_report counts above:
                # supplied-partial here is uncredited, and a
                # case with no bespoke channel contributes
                # nothing rather than a zero that reads as
                # checked-and-clean.
                "bespoke_gene_report_counts": {
                    status: sum(
                        c["dimensions"]["gene_expression"]
                        ["bespoke_gene_report_counts"].get(
                            status, 0) for c in ok)
                    for status
                    in _BESPOKE_GENE_REPORT_STATUSES},
                "bespoke_gene_report_cases_with_channel": sum(
                    1 for c in ok
                    if c["dimensions"]["gene_expression"]
                    ["bespoke_gene_report_channel"] ==
                    "bespoke_per_building_uncredited_split_"
                    "from_composition"),
                "cases_with_bespoke_gene_report_mismatch": [
                    c["case_id"] for c in ok
                    if c["dimensions"]["gene_expression"]
                    ["bespoke_gene_report_mismatches"]],
            },
            "gene_selection": {
                "cases_with_selection": sum(
                    1 for c in ok
                    if c["dimensions"]["gene_selection"]["available"]),
                "selected_count": sum(
                    c["dimensions"]["gene_selection"].get(
                        "selected_count", 0) for c in ok),
                "intent_match_count": sum(
                    c["dimensions"]["gene_selection"].get(
                        "intent_match_count", 0) for c in ok),
                "program_match_count": sum(
                    c["dimensions"]["gene_selection"].get(
                        "program_match_count", 0) for c in ok),
                "coverage_fallback_count": sum(
                    c["dimensions"]["gene_selection"].get(
                        "coverage_fallback_count", 0) for c in ok),
                # Direct intent matches only; program_match_count
                # above says whether the use signal was recovered
                # through the declared lexicon instead.
                "zero_intent_match_cases": [
                    c["case_id"] for c in ok
                    if c["dimensions"]["gene_selection"]["available"]
                    and not c["dimensions"]["gene_selection"]
                    ["intent_match_count"]],
                "conflict_proposal_count": sum(
                    c["dimensions"]["gene_selection"].get(
                        "conflict_proposal_count", 0) for c in ok),
                "auto_arbitrated_count": sum(
                    c["dimensions"]["gene_selection"].get(
                        "auto_arbitrated_count", 0) for c in ok),
                # Increment 98 disposition split, counted
                # separately -- addressed_by_name is not a
                # quality score and never merges with the rest.
                "conflict_addressed_by_name_count": sum(
                    c["dimensions"]["gene_selection"].get(
                        "conflict_disposition_counts", {}).get(
                        "addressed_by_name", 0) for c in ok),
                "conflict_unresolved_not_addressed_count": sum(
                    c["dimensions"]["gene_selection"].get(
                        "conflict_disposition_counts", {}).get(
                        "unresolved_not_addressed", 0) for c in ok),
                "conflict_not_consulted_count": sum(
                    c["dimensions"]["gene_selection"].get(
                        "conflict_disposition_counts", {}).get(
                        "not_consulted", 0) for c in ok),
                "expected_gene_matched_count": sum(
                    c["dimensions"]["gene_selection"]["matched_count"]
                    for c in ok),
                "expected_gene_checked_count": sum(
                    c["dimensions"]["gene_selection"]["checked_count"]
                    for c in ok),
                "cases_with_mismatch": [
                    c["case_id"] for c in ok
                    if c["dimensions"]["gene_selection"]
                    ["mismatches"]],
                "brief_chars": sum(
                    c["dimensions"]["gene_selection"].get(
                        "brief_chars", 0) for c in ok),
                "full_set_brief_chars": sum(
                    c["dimensions"]["gene_selection"].get(
                        "full_set_brief_chars") or 0 for c in ok),
                # Parallel to the other three prompt-supply
                # dimensions (increment 97): rule mode is 0,
                # llm mode counts cases whose planner recorded
                # consulting the subset.
                "planner_recorded_cases": sum(
                    1 for c in ok
                    if c["dimensions"]["gene_selection"]
                    ["planner_recorded_selection"]),
            },
            "iteration_context": {
                "cases_with_history": sum(
                    1 for c in ok
                    if c["dimensions"]["iteration_context"]
                    ["available"]),
                "partial_focus_count": sum(
                    c["dimensions"]["iteration_context"].get(
                        "partial_focus_count", 0) for c in ok),
                "partial_withheld_count": sum(
                    c["dimensions"]["iteration_context"].get(
                        "partial_withheld_count", 0) for c in ok),
                "gap_count": sum(
                    c["dimensions"]["iteration_context"].get(
                        "gap_count", 0) for c in ok),
                "brief_chars": sum(
                    c["dimensions"]["iteration_context"].get(
                        "brief_chars", 0) for c in ok),
                "planner_recorded_cases": sum(
                    1 for c in ok
                    if c["dimensions"]["iteration_context"]
                    ["planner_recorded_iteration_context"]),
                "partial_focus_named_in_capability_gaps_count":
                    sum(c["dimensions"]["iteration_context"].get(
                        "partial_focus_disposition_counts", {}
                        ).get("named_in_capability_gaps", 0)
                        for c in ok),
                "partial_focus_unnamed_no_evidence_count": sum(
                    c["dimensions"]["iteration_context"].get(
                        "partial_focus_disposition_counts", {}
                        ).get("unnamed_no_evidence", 0)
                    for c in ok),
                "partial_focus_not_consulted_count": sum(
                    c["dimensions"]["iteration_context"].get(
                        "partial_focus_disposition_counts", {}
                        ).get("not_consulted", 0) for c in ok),
                "invariant_matched_count": sum(
                    c["dimensions"]["iteration_context"]
                    ["matched_count"] for c in ok),
                "invariant_checked_count": sum(
                    c["dimensions"]["iteration_context"]
                    ["checked_count"] for c in ok),
                "cases_with_mismatch": [
                    c["case_id"] for c in ok
                    if c["dimensions"]["iteration_context"]
                    ["mismatches"]],
            },
            "candidate_selection": {
                "cases_with_carried_selection": sum(
                    1 for c in ok
                    if c["dimensions"]["candidate_selection"]
                    ["available"]),
                "non_selected_reason_count": sum(
                    c["dimensions"]["candidate_selection"].get(
                        "non_selected_reason_count", 0)
                    for c in ok),
                "brief_chars": sum(
                    c["dimensions"]["candidate_selection"].get(
                        "brief_chars", 0) for c in ok),
                "planner_recorded_cases": sum(
                    1 for c in ok
                    if c["dimensions"]["candidate_selection"]
                    ["planner_recorded_candidate_context"]),
                "invariant_matched_count": sum(
                    c["dimensions"]["candidate_selection"]
                    ["matched_count"] for c in ok),
                "invariant_checked_count": sum(
                    c["dimensions"]["candidate_selection"]
                    ["checked_count"] for c in ok),
                "cases_with_mismatch": [
                    c["case_id"] for c in ok
                    if c["dimensions"]["candidate_selection"]
                    ["mismatches"]],
            },
            "site_strategy": {
                "cases_with_site_probe": sum(
                    1 for c in ok
                    if c["dimensions"]["site_strategy"]
                    ["available"]),
                "proposed_count": sum(
                    c["dimensions"]["site_strategy"].get(
                        "proposed_count", 0) for c in ok),
                "conflict_count": sum(
                    c["dimensions"]["site_strategy"].get(
                        "conflict_count", 0) for c in ok),
                "blocked_count": sum(
                    c["dimensions"]["site_strategy"].get(
                        "blocked_count", 0) for c in ok),
                "brief_chars": sum(
                    c["dimensions"]["site_strategy"].get(
                        "brief_chars", 0) for c in ok),
                "planner_recorded_cases": sum(
                    1 for c in ok
                    if c["dimensions"]["site_strategy"]
                    ["planner_recorded_site_strategy"]),
                "disposition_addressed_by_name_count": sum(
                    c["dimensions"]["site_strategy"].get(
                        "site_strategy_disposition_counts", {}).get(
                        "addressed_by_name", 0) for c in ok),
                "disposition_unresolved_not_addressed_count": sum(
                    c["dimensions"]["site_strategy"].get(
                        "site_strategy_disposition_counts", {}).get(
                        "unresolved_not_addressed", 0) for c in ok),
                "disposition_not_consulted_count": sum(
                    c["dimensions"]["site_strategy"].get(
                        "site_strategy_disposition_counts", {}).get(
                        "not_consulted", 0) for c in ok),
                "invariant_matched_count": sum(
                    c["dimensions"]["site_strategy"]
                    ["matched_count"] for c in ok),
                "invariant_checked_count": sum(
                    c["dimensions"]["site_strategy"]
                    ["checked_count"] for c in ok),
                "cases_with_mismatch": [
                    c["case_id"] for c in ok
                    if c["dimensions"]["site_strategy"]
                    ["mismatches"]],
            },
            "compile": {
                "built_cases": sum(
                    1 for c in ok
                    if c["dimensions"]["compile"]["built"]),
                "case_count": len(scored),
                "error_cases": [c["case_id"] for c in scored
                                if c["status"] == "error"],
            },
        },
        "not_claimed": [
            "aesthetic quality (no render is inspected)",
            "LLM reasoning quality in rule mode",
            "any merged ranking of planners or cases",
            "retrieval quality beyond the genes the intent text "
            "itself names (lexical matching; synonyms can miss)",
            "whether an LLM actually deepens partial genes when "
            "given the iteration brief (needs BYOK key run; the "
            "dimension checks the trimming contract only)",
            "whether an LLM actually reasons with site "
            "strategies -- leaning on a conflict side only with "
            "a named capability_gap, never inventing a blocked "
            "fact (needs BYOK key run; the dimension checks the "
            "brief separation contract on harness-declared "
            "probe site facts only)",
            "whether a self-reported gene deepening is true of "
            "the program -- the dimension checks the claim's "
            "classification against the supplied subset, its "
            "explicit room:<id> citations against the output "
            "program's rooms, and its explicit "
            "adjacent(room:<a>,room:<b>) statements against "
            "the program's declared adjacent_to map, and its "
            "explicit daylight(room:<id>)=true/false "
            "statements against the program's declared "
            "needs_daylight map, and its explicit "
            "area(room:<id>)=<m2> statements against the "
            "program's declared target_area_m2 map within "
            "the predeclared tolerance, and its explicit "
            "floor(room:<id>)=<int> statements against the "
            "program's declared floor map exactly, and its "
            "explicit entrance_edge=<edge> statements "
            "against the program's declared "
            "site.entrance_edge exactly, and its explicit "
            "site_width_m/site_depth_m/site_floors "
            "statements against the program's declared "
            "site width/depth within the predeclared "
            "tolerance and max_floors exactly only; "
            "the rest of "
            "the cited "
            "program evidence text is not verified against "
            "the program or scene, a verified room citation, "
            "adjacency pair (which proves the declaration, "
            "not solved side-by-side placement) or daylight "
            "statement (which proves the declaration, not "
            "solved daylight), area statement (which "
            "proves the declaration within tolerance, not "
            "solved area), floor statement (which proves "
            "the declaration exactly, not solved storey "
            "placement), entrance-edge statement (which "
            "proves the declaration exactly, not solved "
            "entrance placement) or site statement (which "
            "proves the declarations, not solved site fit "
            "or storey use) credits no deepening, and "
            "self_reported credits no deepening",
            "whether an LLM respects a carried candidate "
            "selection instead of drifting to a non-selected "
            "strategy (needs BYOK key run; the dimension checks "
            "the carry + trimming contract only, and its probe "
            "selection is not an architect preference)",
        ],
    }
