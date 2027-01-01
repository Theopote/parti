"""LLM masterplan planning: brief -> composition intent (increment 135).

Until increment 134 the masterplan branch never consulted the LLM:
a fixed 4-building composition ran whatever the brief said, which
put the AI architect's thinking at single-building level while the
SD (site/masterplan) layer -- first in Navi's SD->DD->CD order --
stayed a rule. This module is step 1 of closing that gap, shaped
like the single-building path: the LLM reasons about the complex
(layout choice, which buildings, in placement order, each with a
typology, style and a stated rationale) and the deterministic
``solve_masterplan`` remains the checking/executing layer. The LLM
never places geometry: slot anchors, spacing, coverage and every
overflow stay solver-measured and named as degradations.

Honest boundary of step 1 was: each building's interior program
one of the four example templates (house/cafe/office/office2),
chosen by the LLM and named as a template stand-in. Increment 137
adds the bespoke step: after a composition lands, each building
goes through the single-building LLM translation with its own
brief (role in the complex, typology, style, the template it
replaces); a per-building failure falls back to that building's
template BY NAME and never sinks the composition. Call accounting
is part of the contract: one masterplan design costs
1 composition call + 1 call per building (at most 8), so the
BYOK plan can cap it before any key is spent. Building count is
bounded per layout by what the
solver actually places (courtyard_complex has 4 anchors,
single_plot 1); a composition outside the bound is a contract
error collected by the parser, never silently truncated by the
solver's skip path. Increment 139 adds the composition gene
self-report channel: the composition may carry
``gene_deepening_reports`` (same shape as the single-building
channel, increment 103) for partial style genes deepened at
complex level, evidence citing the composition itself as
``layout=<layout>`` / ``building:[<name>]``; the architect
checks them against the genes actually supplied and the
composition actually output. Per-building bespoke reports
remain counted, uncredited -- they answer a different prompt
with a different supplied set. Increment 178: the per-building typology choice likewise carries the typology catalogue (spatial idea, volumes, open space, engine limits from typology.py) instead of bare ids. Increment 177: the composition
call chooses a style per building, but its prompt carried only
the bare style-id list plus the resolved style's gene brief --
the same blind spot increment 176 closed for the
single-building decision. The style catalogue now carries the
compact culture-gene index per style (index only, never the
full brief, and an indexed gene is NOT "supplied" for the
self-report channel); the receipt rides on the decision record
and a fixed-composition fallback marks it not consumed.
Increment 227: density is a site-planning decision the
composition could not express -- ``MasterplanSpec`` has carried
``min_building_spacing_m`` (placement gap in courtyard/street/
hillside anchors, pairwise checked) and ``max_coverage_ratio``
(checked cap) since the solver landed, but the composition
contract had no field for either, so every LLM-planned complex
silently ran the 4.0m / 0.55 defaults whatever the brief said
about a dense street wall or a spacious campus. The composition
may now declare both; omission keeps the solver defaults and
records ``None`` (not declared), never a value the model did not
state. Coverage stays a checked cap, not placement enforcement:
exceeding it is a named degradation, buildings are not shrunk.
Increment 228: hierarchy likewise -- the solver has honoured
``skyline_gradient`` / ``principal_lead_m`` (role floor caps in
courtyard/hillside plus an absolute-eave lead check) since WP-2,
but the composition could not declare either, so a rationale
talking hierarchy was never enforced and equal eaves were
indistinguishable from a decided equal-height frontage. The
composition may now declare both; omission records ``None`` and
the gradient stays off (capping floors is a design decision,
never a silent default). A lead declared without the gradient,
and a gradient declared for single_plot, are named not applied;
street_block keeps the solver's own named not-applied degradation.
Increment 230: interior depth likewise -- ``MasterplanSpec``
has carried ``interior_fitout`` (shell-only massing by default,
room partitions solved per building when on) but the composition
could not declare it, so every LLM-planned complex ran shell-only
whatever the brief said about walk-in interiors, and a decided
shell-only composition was indistinguishable from an undeclared
one. The composition may now declare it; omission records
``None`` and the shell-only default applies without the model's
say, ``false`` is a decided shell-only composition.
Increment 229: a bespoke program's declared site footprint was
silently refit to its layout slot by ``_place_slot`` -- the model
stated a size, the solver placed a different one, and nothing in
the receipt said so (template programs' placeholder sizes refit
the same way, but nobody declared those). ``composition_to_spec``
now marks bespoke buildings on the spec so the solver names each
refit that changes the declared footprint, and the bespoke brief
tells the model up front that the slot is solver-assigned.
"""
from __future__ import annotations

import json
import math
from dataclasses import dataclass
from typing import Optional

from .examples import cafe, house, office, office_two_floor
from .ir import Degradation
from .llm import (CapabilityGap, LlmConfig, LlmTransportError,
                  ProgramParseError, Transport, parse_gaps,
                  parse_gene_reports, string_field, unknown_fields,
                  urllib_transport)
from .masterplan import MASTERPLAN_LAYOUTS, MasterplanSpec
from .style import PRESETS
from .style_genes import STYLE_GENE_SETS, gene_index_line
from .typology import TYPOLOGIES, typology_catalogue

# Interior program templates the LLM may assign per building in
# step 1. Named stand-ins, not bespoke programs (see module doc).
PROGRAM_TEMPLATES = ("house", "cafe", "office", "office2")
_TEMPLATE_BUILDERS = {"house": house, "cafe": cafe,
                      "office": office, "office2": office_two_floor}

# (min, max) buildings per layout: exactly what solve_masterplan
# places without its named-skip path. street_block/hillside_cluster
# place every program they are given; 8 caps the composition at a
# size the spacing/coverage checks can still judge on real sites.
LAYOUT_BUILDING_BOUNDS = {
    "single_plot": (1, 1),
    "courtyard_complex": (2, 4),
    "street_block": (1, 8),
    "hillside_cluster": (1, 8),
}

# Increment 137 call accounting: one LLM masterplan design makes
# 1 composition call plus one bespoke-program call per building.
# The bound below is what the BYOK budget plan caps against; a
# design that consults the LLM never exceeds it.
MAX_BUILDINGS_PER_COMPOSITION = max(
    hi for _lo, hi in LAYOUT_BUILDING_BOUNDS.values())
MAX_LLM_CALLS_PER_MASTERPLAN_DESIGN = (
    1 + MAX_BUILDINGS_PER_COMPOSITION)

_TOP_FIELDS = {"layout", "rationale", "buildings",
               "capability_gaps", "gene_deepening_reports",
               "min_building_spacing_m", "max_coverage_ratio",
               "skyline_gradient", "principal_lead_m",
               "interior_fitout"}
_BUILDING_FIELDS = {"name", "typology", "style_id",
                    "program_template", "rationale"}


class MasterplanParseError(ProgramParseError):
    """Model output broke the masterplan composition contract.
    Subclasses ProgramParseError so the architect's existing
    named-fallback handling catches it unchanged."""


@dataclass(frozen=True)
class MasterplanBuildingIntent:
    """One building in the LLM's composition, in placement order.

    Order is placement semantics, not ranking: courtyard_complex
    anchors are north main hall, west wing, east wing, south
    gatehouse; street_block runs west to east; hillside_cluster
    fills contour rows bottom to top (last row reads principal).
    The solver assigns skyline roles by position; the intent does
    not carry a role it cannot enforce.
    """
    name: str
    typology: str
    style_id: str
    program_template: str
    rationale: str

    def to_dict(self) -> dict:
        return {"name": self.name, "typology": self.typology,
                "style_id": self.style_id,
                "program_template": self.program_template,
                "rationale": self.rationale}


@dataclass(frozen=True)
class MasterplanComposition:
    layout: str
    rationale: str
    buildings: tuple          # tuple[MasterplanBuildingIntent, ...]
    capability_gaps: tuple = ()   # tuple[CapabilityGap, ...]
    # tuple[GeneDeepeningReport, ...] (increment 139)
    gene_deepening_reports: tuple = ()
    # Declared density intent (increment 227); None = not
    # declared, solver defaults (4.0m / 0.55) apply and the
    # record says so instead of implying a model decision.
    min_building_spacing_m: Optional[float] = None
    max_coverage_ratio: Optional[float] = None
    # Declared skyline hierarchy (increment 228); None = not
    # declared, gradient stays off and no lead is checked.
    # False is a decided equal-height composition, recorded as
    # such, distinct from omission.
    skyline_gradient: Optional[bool] = None
    principal_lead_m: Optional[float] = None
    # Declared interior depth (increment 230); None = not
    # declared, shell-only default applies. False is a decided
    # shell-only composition, distinct from omission.
    interior_fitout: Optional[bool] = None

    def to_dict(self) -> dict:
        return {"schema": "parti-masterplan-composition-v1",
                "layout": self.layout,
                "rationale": self.rationale,
                "buildings": [b.to_dict() for b in self.buildings],
                "capability_gaps": [g.to_dict()
                                    for g in self.capability_gaps],
                "gene_deepening_reports": [
                    r.to_dict()
                    for r in self.gene_deepening_reports],
                "min_building_spacing_m":
                    self.min_building_spacing_m,
                "max_coverage_ratio": self.max_coverage_ratio,
                "skyline_gradient": self.skyline_gradient,
                "principal_lead_m": self.principal_lead_m,
                "interior_fitout": self.interior_fitout}


def parse_masterplan_json(text: str) -> MasterplanComposition:
    """Parse model output into a MasterplanComposition.

    Pure and strict, mirroring parse_program_json: unknown fields,
    unknown layout/typology/style/template, duplicate building
    names and out-of-bound building counts are all collected and
    reported together; nothing is guessed, repaired or truncated.
    Intent the composition cannot express belongs in
    capability_gaps.
    """
    if not isinstance(text, str) or not text.strip():
        raise MasterplanParseError(["model output is empty"])
    duplicates: list = []

    def _no_duplicate_keys(pairs):
        obj = {}
        for key, value in pairs:
            if key in obj:
                duplicates.append(key)
            obj[key] = value
        return obj

    def _no_constants(name):
        raise MasterplanParseError(
            [f"model output contains non-JSON constant {name}"])

    try:
        data = json.loads(text, object_pairs_hook=_no_duplicate_keys,
                          parse_constant=_no_constants)
    except MasterplanParseError:
        raise
    except json.JSONDecodeError as exc:
        raise MasterplanParseError(
            [f"model output is not valid JSON ({exc.msg} at line "
             f"{exc.lineno} column {exc.colno}); bare JSON object "
             "required, no markdown fences or commentary"]) from None
    errors = [f"duplicate JSON key {key!r}" for key in duplicates]
    if not isinstance(data, dict):
        raise MasterplanParseError(
            errors + ["top level must be a JSON object"])

    unknown_fields(data, _TOP_FIELDS, "$", errors)
    layout = string_field(data, "layout", "$", errors)
    if layout is not None and layout not in MASTERPLAN_LAYOUTS:
        errors.append(
            f"$.layout: {layout!r} not one of "
            f"{list(MASTERPLAN_LAYOUTS)} (an unsupported layout "
            "belongs in capability_gaps with the substitution "
            "stated)")
    rationale = string_field(data, "rationale", "$", errors)

    buildings = []
    raw_buildings = data.get("buildings")
    if raw_buildings is None:
        errors.append("$.buildings: missing required field")
    elif not isinstance(raw_buildings, list):
        errors.append("$.buildings: must be an array")
    else:
        seen_names = set()
        for i, item in enumerate(raw_buildings):
            path = f"buildings[{i}]"
            if not isinstance(item, dict):
                errors.append(f"{path}: must be an object")
                continue
            unknown_fields(item, _BUILDING_FIELDS, path, errors)
            name = string_field(item, "name", path, errors)
            if name is not None:
                if name in seen_names:
                    errors.append(
                        f"{path}.name: duplicate building name "
                        f"{name!r}; names must be unique so solver "
                        "receipts can name each building")
                seen_names.add(name)
            typology = string_field(item, "typology", path, errors)
            if typology is not None and typology not in TYPOLOGIES:
                errors.append(
                    f"{path}.typology: {typology!r} not one of "
                    f"{list(TYPOLOGIES)}")
            style_id = string_field(item, "style_id", path, errors)
            if style_id is not None and style_id not in PRESETS:
                errors.append(
                    f"{path}.style_id: {style_id!r} not one of "
                    f"{sorted(PRESETS)}")
            template = string_field(item, "program_template", path, errors)
            if template is not None and template not in PROGRAM_TEMPLATES:
                errors.append(
                    f"{path}.program_template: {template!r} not one "
                    f"of {list(PROGRAM_TEMPLATES)} (bespoke "
                    "per-building programs are not expressible yet; "
                    "state the substitution in capability_gaps)")
            b_rationale = string_field(item, "rationale", path, errors)
            if None not in (name, typology, style_id, template,
                            b_rationale):
                buildings.append(MasterplanBuildingIntent(
                    name=name, typology=typology, style_id=style_id,
                    program_template=template, rationale=b_rationale))
        if layout in LAYOUT_BUILDING_BOUNDS:
            lo, hi = LAYOUT_BUILDING_BOUNDS[layout]
            if not lo <= len(raw_buildings) <= hi:
                errors.append(
                    f"$.buildings: layout {layout!r} places "
                    f"{lo}-{hi} building(s), got "
                    f"{len(raw_buildings)}; compose within the "
                    "bound instead of relying on solver truncation")

    # Density intent (increment 227): optional, strict when
    # present -- bool/string/non-finite/out-of-range are named
    # contract errors collected with the rest, never coerced.
    # Ranges mirror solve_masterplan's own spec validation.
    density = {}
    for key, lo, hi, lo_open in (
            ("min_building_spacing_m", 0.0, None, False),
            ("max_coverage_ratio", 0.0, 1.0, True)):
        if key not in data:
            density[key] = None
            continue
        value = data[key]
        if isinstance(value, bool) or not isinstance(
                value, (int, float)) or not math.isfinite(value):
            errors.append(
                f"$.{key}: must be a finite number, got "
                f"{value!r}")
            density[key] = None
            continue
        if value < lo or (lo_open and value == lo) or (
                hi is not None and value > hi):
            bound = (f"({lo:g}, {hi:g}]" if hi is not None
                     else f">= {lo:g}")
            errors.append(
                f"$.{key}: {value!r} outside {bound}; state a "
                "density the solver can check instead of one "
                "it must reject")
            density[key] = None
            continue
        density[key] = float(value)

    # Skyline hierarchy intent (increment 228): optional,
    # strict when present. skyline_gradient must be a real
    # boolean (1/"true" are named, never coerced -- a coerced
    # truthy would cap floors the model never asked to cap);
    # principal_lead_m mirrors the solver's finite >= 0 check.
    skyline_gradient = None
    if "skyline_gradient" in data:
        if isinstance(data["skyline_gradient"], bool):
            skyline_gradient = data["skyline_gradient"]
        else:
            errors.append(
                f"$.skyline_gradient: must be a boolean, got "
                f"{data['skyline_gradient']!r}")
    principal_lead_m = None
    if "principal_lead_m" in data:
        value = data["principal_lead_m"]
        if isinstance(value, bool) or not isinstance(
                value, (int, float)) or not math.isfinite(value):
            errors.append(
                f"$.principal_lead_m: must be a finite number, "
                f"got {value!r}")
        elif value < 0:
            errors.append(
                f"$.principal_lead_m: {value!r} outside >= 0; "
                "state a lead the solver can check instead of "
                "one it must reject")
        else:
            principal_lead_m = float(value)

    # Interior depth intent (increment 230): optional, strict
    # when present -- 1/"true" are named, never coerced, so a
    # truthy slip cannot switch on room solving the model never
    # asked for (or a falsy one claim a shell-only decision).
    interior_fitout = None
    if "interior_fitout" in data:
        if isinstance(data["interior_fitout"], bool):
            interior_fitout = data["interior_fitout"]
        else:
            errors.append(
                f"$.interior_fitout: must be a boolean, got "
                f"{data['interior_fitout']!r}")

    gaps = parse_gaps(data.get("capability_gaps"), errors)
    reports = parse_gene_reports(
        data.get("gene_deepening_reports"), errors)
    if errors:
        raise MasterplanParseError(errors)
    return MasterplanComposition(
        layout=layout, rationale=rationale,
        buildings=tuple(buildings), capability_gaps=tuple(gaps),
        gene_deepening_reports=tuple(reports),
        min_building_spacing_m=density["min_building_spacing_m"],
        max_coverage_ratio=density["max_coverage_ratio"],
        skyline_gradient=skyline_gradient,
        principal_lead_m=principal_lead_m,
        interior_fitout=interior_fitout)


MASTERPLAN_SYSTEM_PROMPT = """\
You are the masterplan (site planning) layer of Parti, an AI \
architect. Think like an architect about the whole complex first: \
axes, public space, hierarchy and how the buildings frame negative \
space -- then name the buildings that carry that idea. You do NOT \
place geometry: a deterministic solver lays out slots, spacing and \
coverage from your composition and reports every shortfall by name.

Reply with ONE bare JSON object, no markdown fences, no commentary:
{
  "layout": one of the layouts below,
  "rationale": "the site idea in 1-3 sentences: axis, public space, hierarchy",
  "buildings": [
    {"name": "unique building name",
     "typology": one of the typologies below,
     "style_id": one of the style ids below,
     "program_template": one of the templates below,
     "rationale": "why this building, in this position, in the complex"}
  ],
  "min_building_spacing_m": optional number >= 0,
  "max_coverage_ratio": optional number in (0, 1],
  "skyline_gradient": optional boolean,
  "principal_lead_m": optional number >= 0,
  "interior_fitout": optional boolean,
  "capability_gaps": [
    {"kind": "unsupported_feature|ambiguous|missing_info",
     "source_text": "the brief's words",
     "detail": "what you could not express and what you substituted"}
  ],
  "gene_deepening_reports": [
    {"gene_id": "a partial style gene supplied in your context",
     "deepening": "what you did with its principle at complex level",
     "program_evidence": "cite this composition explicitly: layout=<layout> and building:[<name>] for every building you rely on"}
  ]
}

Layouts (building order is placement order):
- single_plot (exactly 1): one building + front garden.
- courtyard_complex (2-4): central plaza framed by buildings in \
order north main hall, west wing, east wing, south gatehouse; \
with fewer than 4 the later anchors stay empty.
- street_block (1-8): street promenade on the south edge, \
buildings west to east behind it, shared rear garden.
- hillside_cluster (1-8): contour terraces filled bottom row to \
top row, two per row; the top row reads as principal.

__TYPOLOGIES__
__STYLES__
Program templates (interior program stand-ins, not bespoke \
programs -- if the brief needs a program none of these carries, \
pick the closest and state the substitution in capability_gaps):
- house: small dwelling program
- cafe: cafe program
- office: one-storey small office program
- office2: two-storey office program

Density is your decision as the site planner, not a default: \
declare "min_building_spacing_m" (the minimum gap between \
buildings the solver uses when placing courtyard/street/ \
hillside anchors and then checks pairwise -- a dense street \
wall wants a small gap, a spacious campus a large one) and \
"max_coverage_ratio" (the footprint/site cap the solver \
checks; exceeding it is reported by name, buildings are NOT \
shrunk to fit, so compose within your own cap). Omit a field \
only when the solver default (4.0m spacing, 0.55 coverage) \
genuinely fits the brief -- omission is recorded as not \
declared, and the default then applies without your say. \
Spacing has no pair to govern in single_plot; do not declare \
it there. Hierarchy is likewise your decision: declare \
"skyline_gradient": true when the principal building (courtyard \
north hall / hillside top row) must lead the skyline -- the \
solver then caps secondary floors one below the principal and \
tertiary two below, and checks the principal eave stays \
"principal_lead_m" metres (default 1.5 when you declare the \
gradient without a lead) above every other eave, naming any \
inversion instead of silently flattening it. Declare \
"skyline_gradient": false when equal eaves are the design; omit \
both fields only when you make no hierarchy claim -- omission is \
recorded as not declared and no cap or lead check runs, so a \
rationale that talks hierarchy without declaring it is \
unenforced. A lead without the gradient governs nothing and is \
named not applied; street_block frontage is not capped (the \
solver names it), and single_plot has no hierarchy to govern. \
Interior depth is likewise your decision: declare \
"interior_fitout": true when the brief asks for interiors -- \
walk-in rooms, room layout, partitions -- and the solver then \
solves each building's program rooms inside its slot instead \
of shell-only massing; declare "interior_fitout": false when \
shell-only massing (form and negative space first, interiors \
deferred) is the design. Omit it only when you make no \
interior claim -- omission is recorded as not declared and \
the shell-only default then applies without your say, so a \
rationale that talks interiors without declaring it is \
unenforced and every building's rooms stay deferred by name. \
Rules: every building needs its own rationale tied \
to its position in the complex. Anything in the brief you cannot \
express (a layout, a program, a landscape move) goes in \
capability_gaps -- never silently drop it, never invent fields. \
Unknown fields are rejected. gene_deepening_reports is a \
self-report channel, not a score: include an entry ONLY for a \
partial style gene supplied in your context that you actually \
deepened through composition choices in this output, citing \
those choices in "program_evidence" explicitly as \
layout=<layout> and building:[<name>] using this output's own \
layout and building names; never report a gap or expressed \
gene, never report a gene that was not supplied, and reporting \
a deepening does not remove the gene's missing part from \
capability_gaps where the composition leans on it. Omit the \
field or leave it empty when you deepened nothing."""


def masterplan_style_catalogue():
    """(catalogue_text, receipt) for the composition prompt
    (increment 177): every style the LLM may assign per
    building, with its gene-set name and the compact
    culture-gene index (gene names, dimension, engine
    capability incl. ``gap`` warnings) -- the same index the
    single-building parti_decision catalogue carries since
    increment 176.

    Index only: principle/guidance/taboos are supplied in full
    only for the resolved style in this call; a building
    assigned another style gets that style's intent-retrieved
    gene subset in its bespoke call (increment 137), not here.
    An indexed gene does not count as supplied for
    gene_deepening_reports -- only partial genes in the
    resolved style's brief do, and the prompt says so."""
    lines = ["Styles (style_id: gene set; compact culture-gene "
             "index name[dimension/capability] -- index only, "
             "not the full gene brief; capability gap means "
             "the engine cannot express that gene yet; an "
             "indexed gene is not supplied knowledge for "
             "gene_deepening_reports):"]
    indexed = []
    for sid in sorted(PRESETS):
        index = gene_index_line(sid)
        if index is None:
            lines.append(f"- {sid}: no gene set yet")
        else:
            indexed.append(sid)
            lines.append(
                f"- {sid}: {STYLE_GENE_SETS[sid]}; {index}")
    text = "\n".join(lines)
    receipt = {
        "supplied_to_llm_prompt": True,
        "basis": "compact_gene_index_only_not_full_brief",
        "styles_indexed": indexed,
        "styles_without_gene_set": [
            sid for sid in sorted(PRESETS) if sid not in indexed],
        "chars": len(text),
        "note": ("full gene brief supplied in the composition "
                 "call only for the resolved style; a building "
                 "assigned another style receives that style's "
                 "intent-retrieved gene subset in its bespoke "
                 "call, and indexed genes alone never credit "
                 "a gene_deepening_report"),
    }
    return text, receipt


def _checked_context(name, value):
    if value is not None and (not isinstance(value, str)
                              or not value.strip()):
        raise ValueError(f"{name} must be a non-empty string or None")
    return value


def build_masterplan_messages(description: str, site_width_m: float,
                              site_depth_m: float,
                              style_context: Optional[str] = None,
                              site_strategy_context: Optional[str] = None,
                              iteration_context: Optional[str] = None
                              ) -> list:
    """Messages for one masterplan translation (increment 136 adds
    the site-strategy and iteration briefs the single-building
    prompt has carried since increments 91/92; before that the
    masterplan LLM composed without the site analysis or the
    previous round, named as a step-1 boundary). An empty context
    of any kind is refused by name instead of silently dropped."""
    _checked_context("style_context", style_context)
    _checked_context("site_strategy_context", site_strategy_context)
    _checked_context("iteration_context", iteration_context)
    system = (MASTERPLAN_SYSTEM_PROMPT
              .replace("__TYPOLOGIES__", typology_catalogue()[0])
              .replace("__STYLES__", masterplan_style_catalogue()[0]))
    if style_context:
        system += ("\n\nStyle culture genes for the resolved style "
                   "(design knowledge to reason with, not a "
                   "checklist to recite):\n" + style_context)
    if site_strategy_context:
        system += (
            "\n\nSite analysis strategies for this plot follow. "
            "Apply them with judgement to the composition (layout "
            "choice, which building carries the principal role, "
            "how the complex meets street, sun, wind and "
            "neighbours); do not silently resolve a conflict "
            "entry or invent a blocked entry's missing fact -- "
            "name the strategy id in capability_gaps instead.\n\n"
            + site_strategy_context)
    if iteration_context:
        system += (
            "\n\nIteration context for this session follows. "
            "Treat the partial genes as this round's design "
            "focus at complex level: name a partial gene id in "
            "capability_gaps only if the composition cannot "
            "deepen it or leans on its missing part, never fake "
            "a gap gene (name its id in capability_gaps if the "
            "composition leans on it), and do not silently "
            "switch to a non-selected candidate's strategy. "
            "Report a partial gene you deepened at complex "
            "level through gene_deepening_reports, citing "
            "layout=<layout> and building:[<name>] from your "
            "own composition; a deepening you cannot express "
            "in layout/buildings/rationale belongs in "
            "capability_gaps.\n\n" + iteration_context)
    user = (f"Site: {site_width_m:g}m wide (west-east) x "
            f"{site_depth_m:g}m deep (south-north), street edge "
            f"south.\nBrief: {description}")
    return [{"role": "system", "content": system},
            {"role": "user", "content": user}]


def translate_masterplan_description(
        description: str, site_width_m: float, site_depth_m: float,
        config: Optional[LlmConfig] = None,
        transport: Optional[Transport] = None,
        style_context: Optional[str] = None,
        site_strategy_context: Optional[str] = None,
        iteration_context: Optional[str] = None
        ) -> MasterplanComposition:
    """Translate a brief into a MasterplanComposition via BYOK LLM.

    Same failure contract as translate_description: LlmConfigError
    before any network call, LlmTransportError on call/response
    failure, MasterplanParseError on contract violation. No silent
    fallback here -- the caller names any fallback it takes.
    """
    if not isinstance(description, str) or not description.strip():
        raise ValueError("description must be a non-empty string")
    cfg = config if config is not None else LlmConfig.from_env()
    payload = {"model": cfg.model,
               "messages": build_masterplan_messages(
                   description, site_width_m, site_depth_m,
                   style_context=style_context,
                   site_strategy_context=site_strategy_context,
                   iteration_context=iteration_context),
               "temperature": 0}
    send = transport if transport is not None else urllib_transport
    response = send(cfg, payload)
    try:
        content = response["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError):
        raise LlmTransportError(
            "LLM response has no choices[0].message.content; keys "
            "present: "
            f"{sorted(response) if isinstance(response, dict) else type(response).__name__}"
        ) from None
    if not isinstance(content, str):
        raise LlmTransportError(
            "LLM response choices[0].message.content is not a string")
    return parse_masterplan_json(content)


def bespoke_building_brief(composition: MasterplanComposition,
                           building: MasterplanBuildingIntent,
                           brief: str) -> str:
    """The single-building brief for one composition building.

    Carries the whole-complex idea and this building's role so the
    bespoke program is designed as part of the complex, not as an
    isolated house/cafe that happens to share a site. The template
    the composition assigned is named as the stand-in being
    replaced, so the planner knows the program family it refines.
    """
    if not isinstance(brief, str) or not brief.strip():
        raise ValueError("brief must be a non-empty string")
    siblings = ", ".join(
        f"{b.name} ({b.typology})" for b in composition.buildings
        if b.name != building.name) or "none"
    return (
        f"Design the interior program for ONE building of a "
        f"masterplan complex.\n"
        f"Overall brief: {brief.strip()}\n"
        f"Complex layout: {composition.layout}; complex idea: "
        f"{composition.rationale}\n"
        f"This building: {building.name} -- typology "
        f"{building.typology}, style {building.style_id}; its "
        f"role in the complex: {building.rationale}\n"
        f"Sibling buildings (do not duplicate their program): "
        f"{siblings}\n"
        f"The composition assigned the {building.program_template!r} "
        f"example template as a stand-in; replace it with a bespoke "
        f"program fitted to this building's role. The building's "
        f"footprint slot is assigned by the deterministic solver "
        f"from the layout and site size, not by your program: "
        f"declare the site width/depth your program is designed "
        f"for, and if the slot differs the refit is named in the "
        f"receipt -- design rooms that still work refit to a "
        f"neighbouring footprint rather than assuming your exact "
        f"declared size is placed. Anything you "
        f"cannot express belongs in capability_gaps.")


def composition_to_spec(composition: MasterplanComposition,
                        site_width_m: float, site_depth_m: float,
                        style_family: str, programs=None):
    """Build the solver spec from an LLM composition.

    ``programs`` maps building name -> bespoke Program from the
    per-building LLM translation (increment 137). Buildings absent
    from it keep their example template, named per building --
    the caller names WHY (translation failed / not attempted) in
    its own receipt; this function never implies a template is
    bespoke. Unknown program names are refused by name instead of
    silently dropped.
    Returns (MasterplanSpec, degradations).
    """
    programs = dict(programs or {})
    known = {b.name for b in composition.buildings}
    unknown = sorted(set(programs) - known)
    if unknown:
        raise ValueError(
            f"bespoke programs for unknown buildings {unknown}; "
            f"composition buildings are {sorted(known)}")
    degs = []
    spec_programs = []
    for b in composition.buildings:
        bespoke = programs.get(b.name)
        if bespoke is not None:
            spec_programs.append(
                (b.name, bespoke, b.typology, b.style_id))
            continue
        spec_programs.append(
            (b.name, _TEMPLATE_BUILDERS[b.program_template](),
             b.typology, b.style_id))
        degs.append(Degradation(
            "capability_gap", f"masterplan_llm:{b.name}",
            f"{b.name}: interior program is the "
            f"{b.program_template!r} example template chosen by "
            "the LLM planner, not a bespoke program for this "
            "building"))
    # Declared density (increment 227) reaches the solver;
    # undeclared fields are left to MasterplanSpec defaults so
    # the default lives in exactly one place.
    density_kwargs = {}
    if composition.min_building_spacing_m is not None:
        density_kwargs["min_building_spacing_m"] = (
            composition.min_building_spacing_m)
        if composition.layout == "single_plot":
            degs.append(Degradation(
                "capability_gap", "masterplan_llm:spacing",
                f"declared min_building_spacing_m="
                f"{composition.min_building_spacing_m:g} has no "
                "building pair to govern in single_plot; "
                "recorded, not applied"))
    if composition.max_coverage_ratio is not None:
        density_kwargs["max_coverage_ratio"] = (
            composition.max_coverage_ratio)
    # Declared hierarchy (increment 228) reaches the solver;
    # undeclared fields leave the gradient off. A lead without
    # the gradient and a gradient in single_plot govern
    # nothing and are named, never silently dropped;
    # street_block's not-applied naming stays the solver's.
    hierarchy_kwargs = {}
    if composition.skyline_gradient is not None:
        hierarchy_kwargs["skyline_gradient"] = (
            composition.skyline_gradient)
        if (composition.skyline_gradient
                and composition.layout == "single_plot"):
            degs.append(Degradation(
                "capability_gap", "masterplan_llm:skyline",
                "declared skyline_gradient=true has no "
                "hierarchy to govern in single_plot (one "
                "building, no secondary eave); recorded, "
                "not applied"))
    if composition.principal_lead_m is not None:
        hierarchy_kwargs["principal_lead_m"] = (
            composition.principal_lead_m)
        if composition.skyline_gradient is not True:
            degs.append(Degradation(
                "capability_gap", "masterplan_llm:skyline_lead",
                f"declared principal_lead_m="
                f"{composition.principal_lead_m:g} without "
                "skyline_gradient=true governs nothing (no "
                "lead check runs); recorded, not applied"))
    # Declared interior depth (increment 230) reaches the
    # solver; undeclared leaves the shell-only default in
    # MasterplanSpec, the one place it lives.
    interior_kwargs = {}
    if composition.interior_fitout is not None:
        interior_kwargs["interior_fitout"] = (
            composition.interior_fitout)
    spec = MasterplanSpec(
        name=f"parti_{composition.layout}_llm",
        layout=composition.layout,
        site_width_m=site_width_m,
        site_depth_m=site_depth_m,
        style_family=style_family,
        building_programs=spec_programs,
        # Increment 229: bespoke programs carry a declared
        # footprint; template stand-ins do not. Marking only the
        # bespoke names lets the solver name refits of a stated
        # size without reporting placeholder refits as decisions.
        bespoke_program_buildings=tuple(
            b.name for b in composition.buildings
            if b.name in programs),
        **density_kwargs,
        **hierarchy_kwargs,
        **interior_kwargs,
    )
    return spec, degs


def declared_vs_actual_receipt(composition, spec, result):
    """Juxtapose declared density/hierarchy with solver actuals.

    Increment 231 (Mlin review adopted by Navi 2027-01-01):
    increments 227/228 let the composition declare spacing,
    coverage and skyline hierarchy, and the receipt named the
    declaration -- but the measured outcome lived only in
    metrics/degradations, so closing the loop meant reading
    three places and remembering which number was whose. This
    receipt puts declared (or solver default, basis named)
    beside actual per channel with a verdict that mirrors the
    solver's own checks and tolerances; it recomputes nothing
    the solver did not already measure, and a shortfall verdict
    points at the degradation that names it rather than
    restating a second judgement. Channels the declaration
    could not govern (single_plot spacing, street_block
    gradient, lead without gradient) keep their not-applied
    verdict instead of reading as met. Interior fitout is not
    juxtaposed: its actual is per-building room solving, not a
    single measured number. Returns (receipt dict, assumption
    text).
    """
    metrics = result.metrics
    # Spacing: metrics carries 0.0 as the no-pair sentinel;
    # presenting that as a measured 0m gap would be a false
    # actual, so no-pair reads as None with its own verdict.
    spacing_declared = composition.min_building_spacing_m
    spacing_actual = (metrics.min_actual_spacing_m
                      if metrics.building_count >= 2 else None)
    if (spacing_declared is not None
            and composition.layout == "single_plot"):
        spacing_verdict = "declared_not_applied_single_plot_named"
    elif spacing_actual is None:
        spacing_verdict = "no_building_pair_to_govern"
    elif spacing_actual < spec.min_building_spacing_m - 1e-3:
        spacing_verdict = "shortfall_named_in_degradations"
    else:
        spacing_verdict = "met"
    spacing = {
        "declared_m": spacing_declared,
        "effective_m": spec.min_building_spacing_m,
        "effective_basis": ("declared" if spacing_declared
                            is not None else "solver_default"),
        "actual_min_m": spacing_actual,
        "verdict": spacing_verdict,
    }
    coverage_declared = composition.max_coverage_ratio
    coverage = {
        "declared_ratio": coverage_declared,
        "effective_ratio": spec.max_coverage_ratio,
        "effective_basis": ("declared" if coverage_declared
                            is not None else "solver_default"),
        "actual_ratio": metrics.coverage_ratio,
        "verdict": ("exceeds_cap_named_in_degradations"
                    if metrics.coverage_ratio
                    > spec.max_coverage_ratio else "within_cap"),
    }
    principals = [s for s in result.buildings
                  if s.role == "principal"]
    others = [s for s in result.buildings
              if s.role != "principal"]
    principal_eave = (min(s.eave_height_m for s in principals)
                      if principals else None)
    max_other_eave = (max(s.eave_height_m for s in others)
                      if others else None)
    actual_lead = (round(principal_eave - max_other_eave, 3)
                   if principal_eave is not None
                   and max_other_eave is not None else None)
    gradient = composition.skyline_gradient
    lead_declared = composition.principal_lead_m
    if gradient is None:
        skyline_verdict = "not_declared_no_check_ran"
    elif gradient is False:
        skyline_verdict = "declared_equal_eaves_no_check_ran"
    elif composition.layout == "single_plot":
        skyline_verdict = "declared_not_applied_single_plot_named"
    elif composition.layout == "street_block":
        skyline_verdict = "declared_not_applied_street_block_named"
    elif principal_eave is None:
        skyline_verdict = "no_principal_named_in_degradations"
    elif max_other_eave is None:
        skyline_verdict = "no_secondary_building_to_lead"
    elif actual_lead < spec.principal_lead_m - 1e-3:
        skyline_verdict = "lead_shortfall_named_in_degradations"
    else:
        skyline_verdict = "lead_met"
    skyline = {
        "declared_gradient": gradient,
        "declared_lead_m": lead_declared,
        "effective_lead_m": (spec.principal_lead_m
                             if gradient is True else None),
        "effective_lead_basis": (
            None if gradient is not True else
            "declared" if lead_declared is not None
            else "solver_default"),
        "principal_eave_m": principal_eave,
        "max_other_eave_m": max_other_eave,
        "actual_lead_m": actual_lead,
        "verdict": skyline_verdict,
    }
    receipt = {
        "schema": "parti-masterplan-declared-vs-actual-v1",
        "basis": ("declared values are the LLM composition's; "
                  "effective values add the solver default "
                  "where undeclared (basis per channel); "
                  "actuals are solve_masterplan measurements, "
                  "verdicts mirror its checks -- a shortfall "
                  "verdict names the degradation carrying the "
                  "detail, this receipt adds no second "
                  "judgement; interior_fitout not juxtaposed "
                  "(per-building room solving, no single "
                  "measured actual)"),
        "spacing": spacing,
        "coverage": coverage,
        "skyline": skyline,
    }
    def _num(value, unit=""):
        return "n/a" if value is None else f"{value:g}{unit}"
    text = (
        "masterplan declared vs actual: spacing declared "
        f"{_num(spacing_declared, 'm')} (effective "
        f"{spec.min_building_spacing_m:g}m "
        f"{spacing['effective_basis']}) vs actual min "
        f"{_num(spacing_actual, 'm')} [{spacing_verdict}]; "
        "coverage declared "
        f"{_num(coverage_declared)} (effective cap "
        f"{spec.max_coverage_ratio:g} "
        f"{coverage['effective_basis']}) vs actual "
        f"{metrics.coverage_ratio:g} [{coverage['verdict']}]; "
        "skyline gradient "
        f"{'not declared' if gradient is None else 'declared ' + str(gradient).lower()} "
        f"lead declared {_num(lead_declared, 'm')} vs actual "
        f"lead {_num(actual_lead, 'm')} (principal eave "
        f"{_num(principal_eave, 'm')}, max other eave "
        f"{_num(max_other_eave, 'm')}) [{skyline_verdict}]; "
        "structured receipt in decision."
        "masterplan_declared_vs_actual")
    return receipt, text
