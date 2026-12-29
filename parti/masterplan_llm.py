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

Honest boundary of step 1: each building's interior program is one
of the four example templates (house/cafe/office/office2), chosen
by the LLM and named as a template stand-in in the receipt -- a
bespoke per-building program is the next step, not silently
implied here. Building count is bounded per layout by what the
solver actually places (courtyard_complex has 4 anchors,
single_plot 1); a composition outside the bound is a contract
error collected by the parser, never silently truncated by the
solver's skip path.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Optional

from .examples import cafe, house, office, office_two_floor
from .ir import Degradation
from .llm import (CapabilityGap, LlmConfig, LlmTransportError,
                  ProgramParseError, Transport, _parse_gaps,
                  _string, _unknown_fields, _urllib_transport)
from .masterplan import MASTERPLAN_LAYOUTS, MasterplanSpec
from .style import PRESETS
from .typology import TYPOLOGIES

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

_TOP_FIELDS = {"layout", "rationale", "buildings", "capability_gaps"}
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

    def to_dict(self) -> dict:
        return {"schema": "parti-masterplan-composition-v1",
                "layout": self.layout,
                "rationale": self.rationale,
                "buildings": [b.to_dict() for b in self.buildings],
                "capability_gaps": [g.to_dict()
                                    for g in self.capability_gaps]}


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

    _unknown_fields(data, _TOP_FIELDS, "$", errors)
    layout = _string(data, "layout", "$", errors)
    if layout is not None and layout not in MASTERPLAN_LAYOUTS:
        errors.append(
            f"$.layout: {layout!r} not one of "
            f"{list(MASTERPLAN_LAYOUTS)} (an unsupported layout "
            "belongs in capability_gaps with the substitution "
            "stated)")
    rationale = _string(data, "rationale", "$", errors)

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
            _unknown_fields(item, _BUILDING_FIELDS, path, errors)
            name = _string(item, "name", path, errors)
            if name is not None:
                if name in seen_names:
                    errors.append(
                        f"{path}.name: duplicate building name "
                        f"{name!r}; names must be unique so solver "
                        "receipts can name each building")
                seen_names.add(name)
            typology = _string(item, "typology", path, errors)
            if typology is not None and typology not in TYPOLOGIES:
                errors.append(
                    f"{path}.typology: {typology!r} not one of "
                    f"{list(TYPOLOGIES)}")
            style_id = _string(item, "style_id", path, errors)
            if style_id is not None and style_id not in PRESETS:
                errors.append(
                    f"{path}.style_id: {style_id!r} not one of "
                    f"{sorted(PRESETS)}")
            template = _string(item, "program_template", path, errors)
            if template is not None and template not in PROGRAM_TEMPLATES:
                errors.append(
                    f"{path}.program_template: {template!r} not one "
                    f"of {list(PROGRAM_TEMPLATES)} (bespoke "
                    "per-building programs are not expressible yet; "
                    "state the substitution in capability_gaps)")
            b_rationale = _string(item, "rationale", path, errors)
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

    gaps = _parse_gaps(data.get("capability_gaps"), errors)
    if errors:
        raise MasterplanParseError(errors)
    return MasterplanComposition(
        layout=layout, rationale=rationale,
        buildings=tuple(buildings), capability_gaps=tuple(gaps))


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
  "capability_gaps": [
    {"kind": "unsupported_feature|ambiguous|missing_info",
     "source_text": "the brief's words",
     "detail": "what you could not express and what you substituted"}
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

Typologies: __TYPOLOGIES__
Style ids: __STYLES__
Program templates (interior program stand-ins, not bespoke \
programs -- if the brief needs a program none of these carries, \
pick the closest and state the substitution in capability_gaps):
- house: small dwelling program
- cafe: cafe program
- office: one-storey small office program
- office2: two-storey office program

Rules: every building needs its own rationale tied to its \
position in the complex. Anything in the brief you cannot \
express (a layout, a program, a landscape move) goes in \
capability_gaps -- never silently drop it, never invent fields. \
Unknown fields are rejected."""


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
              .replace("__TYPOLOGIES__", ", ".join(TYPOLOGIES))
              .replace("__STYLES__", ", ".join(sorted(PRESETS))))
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
            "switch to a non-selected candidate's strategy. The "
            "composition schema has no gene_deepening_reports "
            "field -- do not invent one; a deepening you cannot "
            "express in layout/buildings/rationale belongs in "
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
    send = transport if transport is not None else _urllib_transport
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


def composition_to_spec(composition: MasterplanComposition,
                        site_width_m: float, site_depth_m: float,
                        style_family: str):
    """Build the solver spec from an LLM composition.

    Returns (MasterplanSpec, degradations). The template stand-in
    boundary is named per building: the LLM chose the composition,
    the interior program is still an example template.
    """
    degs = []
    programs = []
    for b in composition.buildings:
        programs.append((b.name, _TEMPLATE_BUILDERS[b.program_template](),
                         b.typology, b.style_id))
        degs.append(Degradation(
            "capability_gap", f"masterplan_llm:{b.name}",
            f"{b.name}: interior program is the "
            f"{b.program_template!r} example template chosen by "
            "the LLM planner, not a bespoke program for this "
            "building (step-1 boundary)"))
    spec = MasterplanSpec(
        name=f"parti_{composition.layout}_llm",
        layout=composition.layout,
        site_width_m=site_width_m,
        site_depth_m=site_depth_m,
        style_family=style_family,
        building_programs=programs,
    )
    return spec, degs
