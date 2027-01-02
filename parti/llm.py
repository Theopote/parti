"""LLM translation layer: natural language -> Program (BYOK).

The LLM only translates language into a functional program; it never
places geometry (see README). This module is split in two:

- Transport: one OpenAI-compatible ``POST {base_url}/chat/completions``
  call via the standard library (``urllib``). Bring your own key: config
  comes from explicit arguments or ``PARTI_LLM_*`` environment variables.
  The key is only ever sent to the configured ``base_url``. There is no
  fallback: no key, an HTTP error, or a malformed response raises an
  explicit error -- never a rule-based guess or a mock in disguise.
- Parsing: :func:`parse_program_json` is a pure function from model text
  to a :class:`ProgramTranslation` (program, capability_gaps, and --
  increment 103 -- gene_deepening_reports, the planner self-report
  channel for partial style genes). It is strict, mirroring the IR rule
  that unknown fields are rejected, never silently kept: unknown fields,
  unknown enum values, duplicate room ids, dangling ``adjacent_to``
  references and non-positive areas are all collected and reported
  together. Nothing is guessed or repaired. Intent the IR cannot express
  must arrive through the sanctioned ``capability_gaps`` channel, where
  it is carried as structured receipts, not dropped.

Decision (unknown fields): an extra field the model invents is an
*error*, not a capability gap. An invented field may carry intent we
would silently drop by ignoring it, and quietly re-filing it as a gap
would hide that the model broke the contract. Rejecting forces the
failure to be seen; ``capability_gaps`` is where extra intent belongs.
"""
from __future__ import annotations

import http.client
import json
import math
import os
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from enum import Enum
from typing import Callable, Optional
from urllib.parse import urlparse

from .ir import (BuildingPlan, Program, RoomProgram, RoomUse, Site,
                 Source, StairCore)

BUILDING_TYPES = ("house", "cafe", "small_office")
ENTRANCE_EDGES = ("south", "north", "east", "west")
STAIR_CORE_ANCHORS = ("east", "west")


class GapKind(str, Enum):
    """Why a piece of the request could not become program."""
    UNSUPPORTED_FEATURE = "unsupported_feature"  # IR/solver cannot express it
    AMBIGUOUS = "ambiguous"                      # request admits >1 reading
    MISSING_INFO = "missing_info"                # assumed; assumption stated


@dataclass(frozen=True)
class CapabilityGap:
    """One receipt for intent that did not become program. ``source_text``
    quotes the user's words; ``detail`` says what was not done and, for
    assumptions, what was assumed instead. Carried on
    ``BuildingPlan.capability_gaps`` so it reaches the user."""
    kind: GapKind
    source_text: str
    detail: str

    def to_dict(self) -> dict:
        return {"kind": self.kind.value, "source_text": self.source_text,
                "detail": self.detail}


def summarize_capability_gap_records(records) -> dict:
    """Dedupe capability gaps by code (increment 174, Mlin
    2026-12-29: report raw count AND distinct kinds -- the
    masterplan real-run case reported 60 gaps, a number that
    counts the same unexpressible intent once per building it
    was repeated for).

    ``records`` are dicts with ``code`` (the GapKind value for
    LLM-reported gaps, or a named internal code) and ``detail``;
    an optional ``scope`` (e.g. the building a bespoke gap was
    repeated for) is carried on the record but is NOT part of
    the dedupe key, so the same gap named for five buildings
    counts once in ``unique_count`` while ``total_count`` keeps
    the raw, archive-comparable number. Same detail under two
    different codes is two gaps, never merged. Whitespace runs
    are collapsed for the key; case is preserved. Malformed
    records raise by name instead of being silently skipped --
    a summary that quietly drops gaps would understate them.
    """
    total = 0
    seen = set()
    code_counts = {}
    for i, record in enumerate(records):
        if not isinstance(record, dict):
            raise ValueError(
                f"capability_gap_records[{i}]: must be an object "
                f"with code/detail, got {type(record).__name__}")
        code = record.get("code")
        detail = record.get("detail")
        if not isinstance(code, str) or not code.strip():
            raise ValueError(
                f"capability_gap_records[{i}].code: must be a "
                f"non-empty string, got {code!r}")
        if not isinstance(detail, str) or not detail.strip():
            raise ValueError(
                f"capability_gap_records[{i}].detail: must be a "
                f"non-empty string, got {detail!r}")
        total += 1
        code_counts[code] = code_counts.get(code, 0) + 1
        seen.add((code, " ".join(detail.split())))
    return {
        "total_count": total,
        "unique_count": len(seen),
        "duplicate_count": total - len(seen),
        "distinct_code_count": len(code_counts),
        "code_counts": {code: code_counts[code]
                        for code in sorted(code_counts)},
        "basis": ("dedupe key is (code, whitespace-normalized "
                  "detail); scope (e.g. building name) is not "
                  "part of the key, so a gap repeated per "
                  "building counts once in unique_count; "
                  "total_count is the raw count and stays "
                  "comparable with pre-174 archives, which "
                  "recorded no codes and are not rewritten"),
    }


@dataclass(frozen=True)
class GeneDeepeningReport:
    """One planner self-report that a partial style gene was
    deepened through program choices (increment 103, candidate p).

    This is a *claim with cited evidence*, not a measurement:
    ``deepening`` says what the planner did with the gene's
    principle, ``program_evidence`` must cite concrete choices in
    the same output (room ids, adjacency, daylight flags,
    entrance edge, site values) that carry it. Whether the gene
    id is really a supplied partial gene of the resolved style
    is checked by the architect session, which names invalid
    reports instead of crediting them; a gap gene can never be
    self-reported as deepened. The gene stays partial either
    way -- a report never upgrades capability.
    """
    gene_id: str
    deepening: str
    program_evidence: str

    def to_dict(self) -> dict:
        return {"gene_id": self.gene_id,
                "deepening": self.deepening,
                "program_evidence": self.program_evidence}


@dataclass(frozen=True)
class PartiDecisionChoice:
    """LLM's style/typology choice for a single building
    (increment 169). Shape-checked here; whether the ids are
    known presets/typologies and whether locks or explicit
    caller preferences block applying them is the architect
    session's check, named in its receipt -- never silently
    substituted here."""
    style_id: str
    typology: str
    rationale: str

    def to_dict(self) -> dict:
        return {"style_id": self.style_id,
                "typology": self.typology,
                "rationale": self.rationale}


@dataclass(frozen=True)
class ProgramTranslation:
    """Result of parsing/translating one model output.

    Iterating yields ``(program, capability_gaps)`` so existing
    two-value unpacking keeps working; the self-report channel
    rides as a named attribute instead of being silently dropped
    by the old two-tuple shape (increment 103).
    """
    program: Program
    capability_gaps: list
    gene_deepening_reports: tuple = ()
    parti_decision: object = None
    # Increment 170: a malformed parti_decision no longer sinks
    # the whole program (the 2026-12-30 extended real run fell
    # back to rule on 5/16 cases after increment 169 added the
    # field; the archive kept no reason text, so a decision-only
    # parse failure taking the entire LLM program down with it
    # is the named suspect). The errors ride here, the decision
    # is None, and the architect names them and retains the
    # prior without credit -- the program itself still lands.
    parti_decision_errors: tuple = ()

    def __iter__(self):
        yield self.program
        yield self.capability_gaps


class LlmConfigError(ValueError):
    """Missing/invalid BYOK configuration. Raised before any network call."""


class LlmTransportError(RuntimeError):
    """The endpoint call failed or its response was not usable."""


class ProgramParseError(ValueError):
    """Model output broke the program contract. ``errors`` lists every
    problem found, not just the first."""
    def __init__(self, errors: list):
        self.errors = list(errors)
        super().__init__("invalid program JSON: " + "; ".join(self.errors))


# --------------------------------------------------------------------------
# Configuration (BYOK)
# --------------------------------------------------------------------------

@dataclass(frozen=True)
class LlmConfig:
    """BYOK endpoint configuration. All three fields are required; there
    are deliberately no defaults for model or key, so a missing key can
    never silently become some other provider."""
    base_url: str = ""
    model: str = ""
    api_key: str = field(default="", repr=False)
    timeout_s: float = 60.0
    # Increment 234: the output-token cap is explicit, not the
    # provider default. The 2027-01-01 channel run lost a case to
    # finish_reason=length at 21329 chars -- a long but valid program
    # (overlong capability_gaps) cut mid-JSON by the provider's
    # default cap, then filed as a generic parse failure. The cap is
    # a ceiling, not spend: billing follows actual output tokens.
    # 8192 sits inside current DeepSeek/Gemini/Claude output limits;
    # a provider with a lower cap rejects by name (HTTP error lands
    # in the decision assumptions verbatim) and
    # PARTI_LLM_MAX_TOKENS lowers it without a code change.
    max_output_tokens: int = 8192

    def __post_init__(self):
        problems = []
        base = (self.base_url or "").strip().rstrip("/")
        if not base:
            problems.append("base_url is missing "
                            "(set PARTI_LLM_BASE_URL or pass base_url=)")
        else:
            parsed = urlparse(base)
            if parsed.scheme not in ("http", "https") or not parsed.netloc:
                problems.append(f"base_url {base!r} is not an http(s) URL")
            if parsed.username or parsed.password:
                problems.append("base_url must not embed credentials")
            if parsed.query or parsed.fragment:
                problems.append("base_url must not carry a query/fragment")
        model = (self.model or "").strip()
        if not model:
            problems.append("model is missing "
                            "(set PARTI_LLM_MODEL or pass model=)")
        elif any(c in model for c in "\r\n"):
            problems.append("model must not contain newlines")
        key = self.api_key or ""
        if not key.strip():
            problems.append("api_key is missing "
                            "(set PARTI_LLM_API_KEY or pass api_key=); "
                            "Parti has no built-in key and no fallback")
        elif key != key.strip() or any(c in key for c in " \t\r\n"):
            problems.append("api_key contains whitespace")
        if not (isinstance(self.timeout_s, (int, float))
                and not isinstance(self.timeout_s, bool)
                and math.isfinite(self.timeout_s) and self.timeout_s > 0):
            problems.append("timeout_s must be a positive number")
        if (isinstance(self.max_output_tokens, bool)
                or not isinstance(self.max_output_tokens, int)
                or not 256 <= self.max_output_tokens <= 131072):
            problems.append(
                "max_output_tokens must be an integer in "
                f"[256, 131072], got {self.max_output_tokens!r} "
                "(set PARTI_LLM_MAX_TOKENS or pass "
                "max_output_tokens=); not coerced")
        if problems:
            raise LlmConfigError("LLM configuration incomplete: "
                                 + "; ".join(problems))
        object.__setattr__(self, "base_url", base)
        object.__setattr__(self, "model", model)

    @classmethod
    def from_env(cls, env: Optional[dict] = None) -> "LlmConfig":
        """Read PARTI_LLM_BASE_URL / PARTI_LLM_MODEL / PARTI_LLM_API_KEY.

        Only Parti-specific names are read -- deliberately not generic
        OPENAI_* variables -- so a key meant for one provider is never
        picked up and sent to a different configured endpoint.
        """
        env = os.environ if env is None else env
        raw_cap = (env.get("PARTI_LLM_MAX_TOKENS", "") or "").strip()
        if raw_cap:
            # Strict: a malformed cap is a named config error before
            # any call, never silently replaced by the default.
            if not raw_cap.isdigit():
                raise LlmConfigError(
                    "LLM configuration incomplete: "
                    "PARTI_LLM_MAX_TOKENS must be a positive "
                    f"integer, got {raw_cap!r}; not coerced")
            cap = int(raw_cap)
        else:
            cap = 8192
        return cls(base_url=env.get("PARTI_LLM_BASE_URL", ""),
                   model=env.get("PARTI_LLM_MODEL", ""),
                   api_key=env.get("PARTI_LLM_API_KEY", ""),
                   max_output_tokens=cap)

    @property
    def chat_completions_url(self) -> str:
        if self.base_url.endswith("/chat/completions"):
            return self.base_url
        return self.base_url + "/chat/completions"


# --------------------------------------------------------------------------
# Prompt + JSON schema (the contract the parser enforces)
# --------------------------------------------------------------------------

PROGRAM_JSON_SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "required": ["building_type", "site", "rooms"],
    "properties": {
        "building_type": {"type": "string", "enum": list(BUILDING_TYPES)},
        "site": {
            "type": "object",
            "additionalProperties": False,
            "required": ["width_m", "depth_m"],
            "properties": {
                "width_m": {"type": "number", "exclusiveMinimum": 0},
                "depth_m": {"type": "number", "exclusiveMinimum": 0},
                "entrance_edge": {"type": "string",
                                  "enum": list(ENTRANCE_EDGES)},
                "max_floors": {"type": "integer", "minimum": 1},
                "floor_height_m": {"type": "number", "exclusiveMinimum": 0},
            },
        },
        "corridor_width_m": {"type": "number", "minimum": 0},
        "stair_core": {
            "type": "object",
            "additionalProperties": False,
            "required": ["anchor"],
            "properties": {
                "anchor": {"type": "string",
                           "enum": list(STAIR_CORE_ANCHORS)},
                "width_m": {"type": "number", "exclusiveMinimum": 0},
                "depth_m": {"type": "number", "exclusiveMinimum": 0},
            },
        },
        "rooms": {
            "type": "array", "minItems": 1,
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["id", "use", "target_area_m2"],
                "properties": {
                    "id": {"type": "string"},
                    "use": {"type": "string",
                            "enum": [u.value for u in RoomUse]},
                    "target_area_m2": {"type": "number",
                                       "exclusiveMinimum": 0},
                    "min_width_m": {"type": "number", "exclusiveMinimum": 0},
                    "needs_daylight": {"type": "boolean"},
                    "floor": {"type": "integer", "minimum": 0},
                    "adjacent_to": {"type": "array",
                                    "items": {"type": "string"}},
                },
            },
        },
        "parti_decision": {
            "type": "object",
            "additionalProperties": False,
            "required": ["style_id", "typology", "rationale"],
            "properties": {
                "style_id": {"type": "string"},
                "typology": {"type": "string"},
                "rationale": {"type": "string"},
            },
        },
        "gene_deepening_reports": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["gene_id", "deepening",
                             "program_evidence"],
                "properties": {
                    "gene_id": {"type": "string"},
                    "deepening": {"type": "string"},
                    "program_evidence": {"type": "string"},
                },
            },
        },
        "capability_gaps": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["kind", "source_text", "detail"],
                "properties": {
                    "kind": {"type": "string",
                             "enum": [k.value for k in GapKind]},
                    "source_text": {"type": "string"},
                    "detail": {"type": "string"},
                },
            },
        },
    },
}

SYSTEM_PROMPT = """\
You are the translation layer of Parti, an AI architecture tool. Your only
job is to translate the user's building description into a functional
program as JSON. You never place geometry, coordinates, walls, doors or
windows; a deterministic solver does that later.

Output ONLY one JSON object, no markdown fences, no commentary, matching
exactly this JSON schema (unknown fields are rejected):

{schema}

Rules:
- Units are metres and square metres. Room ids are short snake_case and
  unique. "use" must be one of the schema enum values; "adjacent_to" may
  only reference ids of rooms in your own output, never the room itself.
- Emit every field you can determine, including optional ones
  (min_width_m, needs_daylight, floor, adjacent_to, corridor_width_m,
  stair_core, entrance_edge, max_floors, floor_height_m). Bathrooms, WCs,
  storage and utility rooms normally have needs_daylight=false.
- Vertical organisation is yours to decide like an architect: each
  room's "floor" is its storey (0 = ground, the default when omitted).
  Put public/day rooms and private/night rooms on the storeys the
  brief implies (e.g. living/kitchen below, bedrooms above in a
  two-storey house), set site.max_floors to cover the highest floor
  you use (max_floors > highest room floor), and only declare
  adjacent_to between rooms on the SAME floor -- a shared wall cannot
  span storeys, so a cross-floor relationship (hall below, gallery
  above) is not adjacency; if the brief leans on one, name it in
  capability_gaps instead of declaring it. The stair trap, named:
  a stair or landing room is an ordinary single-floor room in this
  schema, so never declare adjacent_to between a ground-floor stair
  and an upper landing or corridor (or the reverse) -- the vertical
  connection is the stair_core below, not adjacency, and that one
  declaration invalidates the whole program. A landing declares
  adjacency only to rooms on its own floor. When any room is above
  ground, also decide the stair core like an architect and emit
  "stair_core": {{"anchor": "east"|"west"}} for the side strip the
  vertical core reserves on every floor (choose by entrance, room
  organisation and daylight; width_m/depth_m optional, defaulting
  to a 2.4 x 5.4 m dog-leg footprint). Omit stair_core for a
  single-storey program. Omitting it on a multi-storey program
  leaves the choice to a named solver default, not to you. The
  exact stair position within that strip, split levels and
  double-height voids are not expressible: record those in
  capability_gaps when the brief asks for them.
- capability_gaps is mandatory honesty, not an error: list EVERY part of
  the request you cannot express in this schema, one entry per item,
  quoting the user's words in "source_text" and explaining in "detail"
  (in the user's language). Kinds:
  * "unsupported_feature": e.g. curved walls, roof form, style, materials,
    furniture, exact room dimensions (only area + min width exist),
    exact stair position beyond the east/west core strip, split
    levels, double-height voids,
    views/orientation beyond entrance_edge/daylight,
    a room use or building type outside the enums (then use the closest
    enum value AND record the substitution here).
  * "ambiguous": the request admits more than one reading; state the
    reading you chose.
  * "missing_info": the user did not specify something you had to assume
    (site size, areas, room count...); state the assumed value. Never
    invent a value silently.
- If everything is expressible, capability_gaps is an empty list. An empty
  list while dropping a requirement is the one unforgivable failure.
- parti_decision: include it ONLY when the system context below
  supplies a style/typology catalogue and asks you to decide; then
  it is REQUIRED and must name one catalogue style_id and one
  catalogue typology with a one-or-two-sentence architectural
  rationale in the user's language. Decide like an architect from
  the brief (function, scale, site, stated character), not by
  copying any prior/keyword guess the context shows for checking.
  A locked or explicitly preferred value in that context is a hard
  constraint: repeat it exactly. When no catalogue is supplied,
  omit parti_decision entirely.
- gene_deepening_reports is a self-report channel, not a score: include
  an entry ONLY for a partial style gene supplied in your context that
  you actually deepened through program choices in this output, citing
  those choices in "program_evidence", citing every room you rely
  on explicitly as room:<room_id> using ids from your own rooms
  output, and state every adjacency you rely on explicitly as
  adjacent(room:<a>,room:<b>) -- only for pairs your own output
  actually declares in adjacent_to (either direction); and state
  every daylight fact you rely on explicitly as
  daylight(room:<id>)=true or daylight(room:<id>)=false, matching
  that room's needs_daylight in your own output; and state every
  area you rely on explicitly as area(room:<id>)=<m2>, matching
  that room's target_area_m2 in your own output (checked within
  max 0.05 m2 / 0.5% restatement tolerance); and state every
  floor you rely on explicitly as floor(room:<id>)=<int>,
  matching that room's floor in your own output (0=ground,
  discrete, no tolerance); and state the entrance edge you
  rely on explicitly as entrance_edge=<south|north|east|west>,
  matching site.entrance_edge in your own output (discrete,
  no tolerance); and state every site value you rely on
  explicitly as site_width_m=<m>, site_depth_m=<m> or
  site_floors=<int>, matching site.width_m, site.depth_m
  and site.max_floors in your own output (width/depth
  checked within max 0.05 m / 0.5% restatement tolerance,
  floors discrete, no tolerance); and state every stair
  core fact you rely on explicitly as
  stair_core_anchor=<east|west>, stair_core_width_m=<m>
  or stair_core_depth_m=<m>, matching stair_core in your
  own output (anchor discrete, no tolerance; width/depth
  checked within max 0.05 m / 0.5% restatement tolerance;
  if you omit stair_core, cite no core fact -- the
  solver's defaulted strip is not your declaration).
  Evidence without a room:<id> citation, citing a room not in
  your output, claiming an adjacency your output does not
  declare, stating a daylight value your output does not
  declare for that room, stating an area your output does
  not declare for that room, stating a floor your output
  does not declare for that room, stating an entrance
  edge your output does not declare, or stating a site
  width, depth or floor count your output does not
  declare, or stating a stair core anchor, width or
  depth your output does not declare (including any
  core fact when stair_core is omitted), is named
  unverifiable.
  Never report a gap gene, a gene that
  was not supplied, or geometry/materials/preset behaviour you do not
  control. Reporting a deepening does not remove the capability_gaps
  entry for the gene's missing part. Omit the field or leave it empty
  when you deepened nothing; an empty list claims nothing.
""".format(schema=json.dumps(PROGRAM_JSON_SCHEMA, indent=2))


def build_messages(description: str,
                   style_context: Optional[str] = None,
                   site_strategy_context: Optional[str] = None,
                   iteration_context: Optional[str] = None,
                   parti_decision_context: Optional[str] = None) -> list:
    """Messages for one translation. ``style_context`` is the style
    culture-gene brief (parti.style_genes.gene_brief) for the style
    the architect session resolved: design knowledge the model
    reasons with, not a template. A gene marked gap/partial that
    the design leans on must come back as a capability_gap naming
    the gene id — the brief is never a licence to fake it.
    ``site_strategy_context`` is the site-strategy brief
    (parti.site_strategy.strategy_brief, increment 91): receipt-
    cited proposed/conflict/blocked entries; a conflict leaned on
    or a blocked fact needed must come back as a capability_gap
    naming the strategy id. ``iteration_context`` is the trimmed
    previous-round brief (parti.iteration_context, increment
    92): partial genes to deepen, gap genes never to fake, and
    the candidate the architect selected with why the others
    were not. An empty context of any kind is refused by name
    instead of silently dropped.
    """
    system = SYSTEM_PROMPT
    if parti_decision_context is not None:
        if (not isinstance(parti_decision_context, str)
                or not parti_decision_context.strip()):
            raise ValueError(
                "parti_decision_context must be a non-empty "
                "string or None")
        system += (
            "\nStyle/typology decision catalogue follows. You, "
            "the architect, decide style_id and typology for "
            "this single building and return them in "
            "parti_decision with your rationale; the keyword "
            "prior shown is a check to disagree with by name "
            "in the rationale when your judgement differs, "
            "not an answer to copy. Locked/explicit values "
            "are hard constraints.\n\n"
            + parti_decision_context)
    if style_context is not None:
        if not isinstance(style_context, str) or not style_context.strip():
            raise ValueError(
                "style_context must be a non-empty string or None")
        system += (
            "\nStyle culture genes for the resolved style follow. "
            "Use them as an architect uses cultural knowledge: "
            "apply the principles and taboos with judgement to "
            "this brief, do not copy them as a template, and do "
            "not invent dimensions the schema cannot hold. If "
            "your program leans on a gene whose engine boundary "
            "is partial/gap, add a capability_gaps entry "
            "(unsupported_feature) naming that gene id. If the "
            "brief lists gene conflict proposals, do not silently "
            "pick a side: add a capability_gaps entry naming the "
            "proposal_id verbatim and stating the option you "
            "chose and why, or that you are asking the user; an "
            "unnamed proposal is recorded as not addressed.\n\n"
            + style_context)
    if site_strategy_context is not None:
        if (not isinstance(site_strategy_context, str)
                or not site_strategy_context.strip()):
            raise ValueError(
                "site_strategy_context must be a non-empty "
                "string or None")
        system += (
            "\nSite analysis strategies for this plot follow. "
            "Apply them with judgement to the program (room "
            "placement, entrance edge, which rooms need daylight "
            "or buffering); do not invent dimensions the schema "
            "cannot hold, and do not silently resolve a conflict "
            "entry or invent a blocked entry's missing fact -- "
            "name the strategy id in capability_gaps instead.\n\n"
            + site_strategy_context)
    if iteration_context is not None:
        if (not isinstance(iteration_context, str)
                or not iteration_context.strip()):
            raise ValueError(
                "iteration_context must be a non-empty "
                "string or None")
        system += (
            "\nIteration context for this session follows "
            "below. Treat the partial genes as this round's "
            "design focus: name a partial gene id in "
            "capability_gaps only if you cannot deepen it or "
            "the program leans on its missing part (a partial "
            "gene you did deepen does not belong there), "
            "never fake a gap gene (name its id "
            "in capability_gaps if the program leans on it), "
            "report a partial gene you did deepen through "
            "program choices in gene_deepening_reports with "
            "the program evidence cited, and do not silently "
            "switch to a non-selected candidate's strategy.\n\n"
            + iteration_context)
    return [{"role": "system", "content": system},
            {"role": "user", "content": description}]


# --------------------------------------------------------------------------
# Parsing (pure; strict; collects every error)
# --------------------------------------------------------------------------

_TOP_FIELDS = {"building_type", "site", "rooms", "corridor_width_m",
               "stair_core", "capability_gaps",
               "gene_deepening_reports", "parti_decision"}
_STAIR_CORE_FIELDS = {"anchor", "width_m", "depth_m"}
_PARTI_DECISION_FIELDS = {"style_id", "typology", "rationale"}
_REPORT_FIELDS = {"gene_id", "deepening", "program_evidence"}
_SITE_FIELDS = {"width_m", "depth_m", "entrance_edge", "max_floors",
                "floor_height_m"}
_ROOM_FIELDS = {"id", "use", "target_area_m2", "min_width_m",
                "needs_daylight", "floor", "adjacent_to"}
_GAP_FIELDS = {"kind", "source_text", "detail"}


def unknown_fields(obj: dict, allowed: set, path: str, errors: list):
    for key in sorted(set(obj) - allowed):
        errors.append(f"{path}: unknown field {key!r} (rejected, not kept; "
                      "extra intent belongs in capability_gaps)")


def string_field(obj: dict, key: str, path: str, errors: list,
            required: bool = True):
    if key not in obj:
        if required:
            errors.append(f"{path}.{key}: missing required field")
        return None
    value = obj[key]
    if not isinstance(value, str) or not value.strip():
        errors.append(f"{path}.{key}: must be a non-empty string")
        return None
    return value


def _number(obj: dict, key: str, path: str, errors: list,
            required: bool = True, minimum: float = 0.0,
            exclusive: bool = True):
    if key not in obj:
        if required:
            errors.append(f"{path}.{key}: missing required field")
        return None
    value = obj[key]
    if isinstance(value, bool) or not isinstance(value, (int, float)) \
            or not math.isfinite(value):
        errors.append(f"{path}.{key}: must be a finite number")
        return None
    if (value <= minimum) if exclusive else (value < minimum):
        errors.append(f"{path}.{key}: must be "
                      f"{'>' if exclusive else '>='} {minimum}, got {value}")
        return None
    return float(value)


def _parse_site(raw, errors: list) -> Optional[Site]:
    if not isinstance(raw, dict):
        errors.append("site: must be an object")
        return None
    unknown_fields(raw, _SITE_FIELDS, "site", errors)
    width = _number(raw, "width_m", "site", errors)
    depth = _number(raw, "depth_m", "site", errors)
    entrance = string_field(raw, "entrance_edge", "site", errors, required=False)
    if entrance is not None and entrance not in ENTRANCE_EDGES:
        errors.append(f"site.entrance_edge: {entrance!r} not one of "
                      f"{list(ENTRANCE_EDGES)}")
        entrance = None
    max_floors = 1
    if "max_floors" in raw:
        value = raw["max_floors"]
        if isinstance(value, bool) or not isinstance(value, int) or value < 1:
            errors.append("site.max_floors: must be an integer >= 1")
        else:
            max_floors = value
    floor_height = _number(raw, "floor_height_m", "site", errors,
                           required=False)
    if width is None or depth is None:
        return None
    # Omitted optional fields take the IR defaults (documented, not a
    # repair of invalid values -- invalid values already errored above).
    return Site(width_m=width, depth_m=depth,
                entrance_edge=entrance or "south", max_floors=max_floors,
                floor_height_m=floor_height if floor_height is not None
                else 3.0)


def _parse_stair_core(raw, errors: list) -> Optional[StairCore]:
    """Increment 225: the stair-core side decision. The IR/solver
    have carried ``Program.stair_core`` (anchor east|west strip,
    width/depth) since the multi-floor examples, and the solver's
    ``stair_core_defaulted`` degradation even tells the author to
    "specify stair_core to choose it explicitly" -- but the LLM
    contract had no such field, so every multi-storey model
    program triggered that default and the model could never
    decide which side the vertical core takes. Omitted entirely =
    no explicit core (back-compatible; the solver default stays
    named). Present = an architect decision, so ``anchor`` is
    required: an empty object must not masquerade as a chosen
    core and suppress the defaulted degradation. width/depth
    omitted take the IR dog-leg defaults; stated values are
    strict numbers, and a core that leaves no room width or
    exceeds site depth is rejected by the IR validate() backstop
    in parse_program_json, by name."""
    if raw is None:
        # Increment 243: present-null is not omission. The
        # caller only calls when the field is present; a null
        # here is a stated-but-empty core decision that used
        # to read exactly like no core declared, so the
        # solver default fired with the model's (non)statement
        # nowhere named. Omit the field for no explicit core.
        errors.append("stair_core: must be an object, got null "
                      "(omit the field for no explicit core; "
                      "null is not omission)")
        return None
    if not isinstance(raw, dict):
        errors.append("stair_core: must be an object")
        return None
    unknown_fields(raw, _STAIR_CORE_FIELDS, "stair_core", errors)
    anchor = string_field(raw, "anchor", "stair_core", errors)
    if anchor is not None and anchor not in STAIR_CORE_ANCHORS:
        errors.append(f"stair_core.anchor: {anchor!r} not one of "
                      f"{list(STAIR_CORE_ANCHORS)} (the core reserves "
                      "an east or west strip; a north/south or exact "
                      "stair position belongs in capability_gaps)")
        anchor = None
    width = _number(raw, "width_m", "stair_core", errors,
                    required=False)
    depth = _number(raw, "depth_m", "stair_core", errors,
                    required=False)
    if anchor is None:
        return None
    return StairCore(
        width_m=width if width is not None else 2.4,
        depth_m=depth if depth is not None else 5.4,
        anchor=anchor)


def _parse_rooms(raw, errors: list) -> list:
    if not isinstance(raw, list) or not raw:
        errors.append("rooms: must be a non-empty array")
        return []
    rooms, seen_ids = [], set()
    for i, item in enumerate(raw):
        path = f"rooms[{i}]"
        if not isinstance(item, dict):
            errors.append(f"{path}: must be an object")
            continue
        unknown_fields(item, _ROOM_FIELDS, path, errors)
        rid = string_field(item, "id", path, errors)
        if rid is not None:
            if rid in seen_ids:
                errors.append(f"{path}.id: duplicate room id {rid!r}")
            seen_ids.add(rid)
        use_raw = string_field(item, "use", path, errors)
        use = None
        if use_raw is not None:
            try:
                use = RoomUse(use_raw)
            except ValueError:
                errors.append(
                    f"{path}.use: unknown use {use_raw!r}; expected one of "
                    f"{[u.value for u in RoomUse]} (an unsupported use "
                    "belongs in capability_gaps, not invented here)")
        area = _number(item, "target_area_m2", path, errors)
        min_width = _number(item, "min_width_m", path, errors,
                            required=False)
        daylight = True
        if "needs_daylight" in item:
            if isinstance(item["needs_daylight"], bool):
                daylight = item["needs_daylight"]
            else:
                errors.append(f"{path}.needs_daylight: must be a boolean")
        # Increment 224: vertical organisation. The IR/solver have
        # carried RoomProgram.floor since the multi-floor examples,
        # but the LLM contract had no floor field, so every model
        # program put every room on the ground storey no matter
        # what max_floors said -- and the gene self-report floor
        # evidence check (increment 109) asked the model to cite a
        # floor its own output could not declare. Omitted = ground
        # (the IR default, back-compatible); a stated floor must be
        # a strict int >= 0 (bool/float/str named, never coerced),
        # and floor >= site.max_floors or cross-floor adjacency is
        # rejected by the IR validate() backstop in
        # parse_program_json, by name.
        floor = 0
        if "floor" in item:
            value = item["floor"]
            if isinstance(value, bool) or not isinstance(value, int) \
                    or value < 0:
                errors.append(
                    f"{path}.floor: must be an integer >= 0 "
                    f"(0 = ground storey), got {value!r}")
            else:
                floor = value
        adjacent = []
        if "adjacent_to" in item:
            raw_adj = item["adjacent_to"]
            if not isinstance(raw_adj, list):
                errors.append(f"{path}.adjacent_to: must be an array of "
                              "room ids")
            else:
                for a in raw_adj:
                    if not isinstance(a, str) or not a.strip():
                        errors.append(f"{path}.adjacent_to: entries must be "
                                      "non-empty room id strings")
                    elif a in adjacent:
                        errors.append(f"{path}.adjacent_to: duplicate "
                                      f"entry {a!r}")
                    else:
                        adjacent.append(a)
                if rid is not None and rid in adjacent:
                    errors.append(f"{path}.adjacent_to: room cannot be "
                                  "adjacent to itself")
        if rid is None or use is None or area is None:
            continue
        rooms.append(RoomProgram(
            id=rid, use=use, target_area_m2=area,
            min_width_m=min_width if min_width is not None else 2.4,
            needs_daylight=daylight, floor=floor,
            adjacent_to=tuple(adjacent),
            source=Source.LLM))
    # Dangling references can only be judged once every id is known.
    for room in rooms:
        for a in room.adjacent_to:
            if a not in seen_ids:
                errors.append(f"room {room.id!r}: adjacent_to unknown "
                              f"room {a!r}")
    return rooms


def parse_gaps(raw, errors: list) -> list:
    if raw is None:
        # Increment 243: present-null is not omission (callers
        # pass only a present field). A null gaps channel used
        # to read as "no gaps declared" -- the one channel
        # whose whole job is naming what could not be
        # expressed silently reporting nothing.
        errors.append("capability_gaps: must be an array, got "
                      "null (omit the field or use [] for no "
                      "gaps; null is not omission)")
        return []
    if not isinstance(raw, list):
        errors.append("capability_gaps: must be an array")
        return []
    gaps = []
    for i, item in enumerate(raw):
        path = f"capability_gaps[{i}]"
        if not isinstance(item, dict):
            errors.append(f"{path}: must be an object")
            continue
        unknown_fields(item, _GAP_FIELDS, path, errors)
        kind_raw = string_field(item, "kind", path, errors)
        kind = None
        if kind_raw is not None:
            try:
                kind = GapKind(kind_raw)
            except ValueError:
                errors.append(f"{path}.kind: unknown kind {kind_raw!r}; "
                              f"expected one of {[k.value for k in GapKind]}")
        source_text = string_field(item, "source_text", path, errors)
        detail = string_field(item, "detail", path, errors)
        if kind is not None and source_text and detail:
            gaps.append(CapabilityGap(kind=kind, source_text=source_text,
                                      detail=detail))
    return gaps


def parse_gene_reports(raw, errors: list) -> list:
    """Strict shape check for the self-report channel. Semantic
    validity (is this a supplied partial gene of the resolved
    style?) is the architect session's check, because this
    module does not know the style; shape violations and
    duplicate gene ids are contract errors here."""
    if raw is None:
        # Increment 243: present-null is not omission (see
        # parse_gaps); a null self-report channel read as
        # "deepened nothing" with the statement unnamed.
        errors.append("gene_deepening_reports: must be an "
                      "array, got null (omit the field or use "
                      "[] for no reports; null is not omission)")
        return []
    if not isinstance(raw, list):
        errors.append("gene_deepening_reports: must be an array")
        return []
    reports, seen = [], set()
    for i, item in enumerate(raw):
        path = f"gene_deepening_reports[{i}]"
        if not isinstance(item, dict):
            errors.append(f"{path}: must be an object")
            continue
        unknown_fields(item, _REPORT_FIELDS, path, errors)
        gene_id = string_field(item, "gene_id", path, errors)
        deepening = string_field(item, "deepening", path, errors)
        evidence = string_field(item, "program_evidence", path, errors)
        if gene_id is not None:
            if gene_id in seen:
                errors.append(
                    f"{path}.gene_id: duplicate report for gene "
                    f"{gene_id!r}; one report per gene")
            seen.add(gene_id)
        if gene_id and deepening and evidence:
            reports.append(GeneDeepeningReport(
                gene_id=gene_id, deepening=deepening,
                program_evidence=evidence))
    return reports


def _parse_parti_decision(raw, errors: list):
    if raw is None:
        # Increment 243: present-null is not omission. A null
        # decision used to leave decision_errors empty, so the
        # prior was kept with no named reason -- indistinguish-
        # able from the model simply not deciding. Named here
        # (decision channel only; the program still stands).
        errors.append("parti_decision: must be an object, got "
                      "null (omit the field to make no "
                      "decision; null is not omission)")
        return None
    if not isinstance(raw, dict):
        errors.append("parti_decision: must be an object")
        return None
    unknown_fields(raw, _PARTI_DECISION_FIELDS,
                    "parti_decision", errors)
    style_id = string_field(raw, "style_id", "parti_decision", errors)
    typology = string_field(raw, "typology", "parti_decision", errors)
    rationale = string_field(raw, "rationale", "parti_decision", errors)
    if style_id and typology and rationale:
        return PartiDecisionChoice(style_id=style_id,
                                   typology=typology,
                                   rationale=rationale)
    return None


def parse_program_json(text: str) -> ProgramTranslation:
    """Parse model output into a :class:`ProgramTranslation`
    (iterates as ``(Program, list[CapabilityGap])`` and carries
    ``gene_deepening_reports``).

    Pure and strict: collects every contract violation and raises
    :class:`ProgramParseError` listing them all. Markdown fences, prose
    around the JSON, duplicate keys and NaN/Infinity are rejected, not
    cleaned up -- the prompt demands bare JSON, and quietly repairing
    output would hide a model that is not following the contract.
    """
    if not isinstance(text, str) or not text.strip():
        raise ProgramParseError(["model output is empty"])
    duplicates: list = []

    def _no_duplicate_keys(pairs):
        obj = {}
        for key, value in pairs:
            if key in obj:
                duplicates.append(key)
            obj[key] = value
        return obj

    def _no_constants(name):
        raise ProgramParseError(
            [f"model output contains non-JSON constant {name}"])

    try:
        data = json.loads(text, object_pairs_hook=_no_duplicate_keys,
                          parse_constant=_no_constants)
    except ProgramParseError:
        raise
    except json.JSONDecodeError as exc:
        raise ProgramParseError(
            [f"model output is not valid JSON ({exc.msg} at line "
             f"{exc.lineno} column {exc.colno}); bare JSON object required, "
             "no markdown fences or commentary"]) from None
    errors = [f"duplicate JSON key {key!r}" for key in duplicates]
    if not isinstance(data, dict):
        raise ProgramParseError(errors + ["top level must be a JSON object"])

    unknown_fields(data, _TOP_FIELDS, "$", errors)
    building_type = string_field(data, "building_type", "$", errors)
    if building_type is not None and building_type not in BUILDING_TYPES:
        errors.append(f"$.building_type: {building_type!r} not one of "
                      f"{list(BUILDING_TYPES)} (an unsupported type belongs "
                      "in capability_gaps with the substitution stated)")
    if "site" not in data:
        errors.append("$.site: missing required field")
        site = None
    else:
        site = _parse_site(data["site"], errors)
    if "rooms" not in data:
        errors.append("$.rooms: missing required field")
        rooms = []
    else:
        rooms = _parse_rooms(data["rooms"], errors)
    corridor = _number(data, "corridor_width_m", "$", errors,
                       required=False, minimum=0.0, exclusive=False)
    stair_core = (_parse_stair_core(data["stair_core"], errors)
                  if "stair_core" in data else None)
    gaps = (parse_gaps(data["capability_gaps"], errors)
            if "capability_gaps" in data else [])
    reports = (parse_gene_reports(
        data["gene_deepening_reports"], errors)
        if "gene_deepening_reports" in data else [])
    # Increment 170: parti_decision errors are collected apart
    # from program errors (see ProgramTranslation). Only when
    # the program itself is also invalid do they join the raise,
    # so no error text is ever dropped.
    decision_errors: list = []
    parti_decision = (_parse_parti_decision(
        data["parti_decision"], decision_errors)
        if "parti_decision" in data else None)
    if decision_errors:
        # A malformed decision is not partially applied: the
        # whole choice is withheld, errors named, prior kept.
        parti_decision = None

    if errors:
        raise ProgramParseError(errors + decision_errors)
    program = Program(building_type=building_type, rooms=rooms, site=site,
                      corridor_width_m=corridor if corridor is not None
                      else 1.2,
                      stair_core=stair_core)
    # Backstop: the IR's own validation must agree before this Program is
    # allowed anywhere near the solver.
    ir_errors = program.validate()
    if ir_errors:
        raise ProgramParseError(ir_errors)
    return ProgramTranslation(
        program=program, capability_gaps=gaps,
        gene_deepening_reports=tuple(reports),
        parti_decision=parti_decision,
        parti_decision_errors=tuple(decision_errors))


def to_building_plan(program: Program, capability_gaps: list) -> BuildingPlan:
    """Attach translation receipts to the IR document, where the receipt
    shown to the user picks them up alongside solver degradations."""
    return BuildingPlan(program=program,
                        capability_gaps=list(capability_gaps))


# --------------------------------------------------------------------------
# Transport (OpenAI-compatible chat completions, stdlib only)
# --------------------------------------------------------------------------

# A transport takes (config, request payload) and returns the decoded
# response JSON object. Tests inject a fake; production uses urllib.
Transport = Callable[[LlmConfig, dict], dict]


def _redact(text: str, config: LlmConfig) -> str:
    return text.replace(config.api_key, "***") if config.api_key else text


def _is_anthropic_endpoint(base_url: str, provider: str = "") -> bool:
    prov = (provider or "").strip().lower()
    if prov == "anthropic":
        return True
    host = (urlparse(base_url).hostname or "").lower()
    return host.endswith("anthropic.com")


def _extract_http_error_message(body: str) -> str:
    """Pull provider's concise error.message if response body is JSON."""
    text = (body or "").strip()
    if not text:
        return ""
    try:
        parsed = json.loads(text)
    except json.JSONDecodeError:
        return text[:300]
    if isinstance(parsed, dict):
        err = parsed.get("error")
        if isinstance(err, dict) and err.get("message"):
            return str(err["message"])[:300]
        if isinstance(err, str) and err:
            return err[:300]
        if parsed.get("message"):
            return str(parsed["message"])[:300]
    return text[:300]


def _diagnose_http_error(code: int, raw_msg: str, model: str) -> tuple[str, str, str]:
    """Return (error_code, detail_en, detail_zh) for an upstream LLM HTTP error."""
    suffix = f" ({raw_msg})" if raw_msg else ""
    if code == 401:
        return (
            "invalid_api_key",
            f"HTTP 401 Unauthorized: API key is invalid or revoked{suffix}",
            f"HTTP 401 鉴权失败：API Key 无效、格式错误或已失效{suffix}",
        )
    if code == 402:
        return (
            "insufficient_balance",
            f"HTTP 402 Payment Required: account balance or credits exhausted{suffix}",
            f"HTTP 402 余额不足：当前账号额度已耗尽，请充值后再试{suffix}",
        )
    if code == 403:
        return (
            "forbidden",
            f"HTTP 403 Forbidden: key lacks permission or region is blocked{suffix}",
            f"HTTP 403 拒绝访问：无该模型权限或当前网络地区受限（请检查代理节点）{suffix}",
        )
    if code == 404:
        return (
            "model_or_endpoint_not_found",
            f"HTTP 404 Not Found: model '{model}' or endpoint URL not found{suffix}",
            f"HTTP 404 未找到：模型 '{model}' 不存在或 Base URL 路径不正确{suffix}",
        )
    if code == 429:
        return (
            "rate_limited",
            f"HTTP 429 Too Many Requests: rate limit or quota exceeded{suffix}",
            f"HTTP 429 触发限流/配额耗尽：请稍后重试或检查账户配额{suffix}",
        )
    if code >= 500:
        return (
            "upstream_server_error",
            f"HTTP {code} Upstream Error: provider service or proxy returned an error{suffix}",
            f"HTTP {code} 服务端或代理异常：上游接口或本地代理节点不可用{suffix}",
        )
    return (
        f"http_{code}",
        f"HTTP {code} Error{suffix}",
        f"HTTP {code} 请求失败{suffix}",
    )


def urllib_transport(config: LlmConfig, payload: dict) -> dict:
    provider = os.environ.get("PARTI_LLM_PROVIDER", "")
    is_anthropic = _is_anthropic_endpoint(config.base_url, provider)
    if is_anthropic:
        url = (config.base_url if config.base_url.endswith("/messages")
               else config.base_url + "/messages")
        system_parts = []
        user_msgs = []
        for m in payload.get("messages", []):
            if m.get("role") == "system":
                system_parts.append(str(m.get("content", "")))
            else:
                user_msgs.append({"role": m.get("role", "user"),
                                  "content": str(m.get("content", ""))})
        req_body = {
            "model": payload.get("model", config.model),
            "max_tokens": payload.get("max_tokens", 2048),
            "temperature": payload.get("temperature", 0),
            "messages": user_msgs or [{"role": "user", "content": "OK"}],
        }
        if system_parts:
            req_body["system"] = "\n\n".join(system_parts)
        headers = {
            "Content-Type": "application/json",
            "Accept": "application/json",
            "x-api-key": config.api_key,
            "anthropic-version": "2023-06-01",
        }
    else:
        url = config.chat_completions_url
        req_body = payload
        headers = {
            "Content-Type": "application/json",
            "Accept": "application/json",
            "Authorization": f"Bearer {config.api_key}",
        }

    request = urllib.request.Request(
        url,
        data=json.dumps(req_body).encode("utf-8"),
        headers=headers,
        method="POST")
    try:
        with urllib.request.urlopen(request,
                                    timeout=config.timeout_s) as response:
            body = response.read().decode("utf-8")
    except urllib.error.HTTPError as exc:
        excerpt = ""
        try:
            excerpt = exc.read().decode("utf-8", "replace")[:500]
        except Exception:
            pass
        raise LlmTransportError(
            f"LLM endpoint {url} returned HTTP "
            f"{exc.code}: {_redact(excerpt, config)}") from None
    except http.client.HTTPException as exc:
        # Increment 166: the extended BYOK run lost 15/16 cases to a
        # bare http.client.IncompleteRead escaping this transport
        # (it is not an OSError/URLError), so the eval archive could
        # only file them as unknown. A truncated/dropped response is
        # a named connection failure; no silent retry here -- a
        # retry is another billed call and would break the declared
        # BYOK call cap, so re-running stays a human decision.
        raise LlmTransportError(
            f"connection dropped while reading LLM endpoint "
            f"{url} response ({type(exc).__name__}: "
            f"{_redact(str(exc), config)}); the response was "
            f"truncated, no partial body was used and no automatic "
            f"retry was made") from None
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise LlmTransportError(
            f"could not reach LLM endpoint "
            f"{url}: "
            f"{_redact(str(exc), config)}") from None
    try:
        data = json.loads(body)
    except json.JSONDecodeError:
        raise LlmTransportError(
            "LLM endpoint returned a non-JSON response body: "
            + _redact(body[:500], config)) from None
    if not isinstance(data, dict):
        raise LlmTransportError("LLM endpoint response is not a JSON object")
    if is_anthropic and "choices" not in data and isinstance(data.get("content"), list):
        text_chunks = [
            str(blk.get("text", ""))
            for blk in data["content"]
            if isinstance(blk, dict) and blk.get("type") == "text"
        ]
        # Increment 234: carry stop_reason across the normalization
        # as finish_reason, so an Anthropic max_tokens cut is named
        # output_truncated exactly like an OpenAI length cut instead
        # of surfacing as a generic JSON parse failure.
        stop = data.get("stop_reason")
        finish = {"max_tokens": "length",
                  "end_turn": "stop"}.get(stop, stop)
        return {"choices": [{"message": {"content": "".join(text_chunks)},
                             "finish_reason": finish}]}
    return data


def test_llm_connection(config: Optional[LlmConfig] = None,
                        provider: Optional[str] = None,
                        timeout_s: float = 15.0) -> dict:
    """Send a minimal live probe to verify API key, model, and network reachability.

    Never echoes the raw API key. Returns a structured bilingual diagnostic
    receipt so the UE UI can tell the user the exact failure reason.
    """
    import time

    prov = (provider if provider is not None
            else os.environ.get("PARTI_LLM_PROVIDER", "openai_compatible"))
    try:
        cfg = config if config is not None else LlmConfig.from_env()
    except LlmConfigError as exc:
        return {
            "ok": False,
            "provider": prov,
            "model": os.environ.get("PARTI_LLM_MODEL", ""),
            "http_status": 0,
            "latency_ms": 0.0,
            "error_code": "config_incomplete",
            "detail_en": str(exc),
            "detail_zh": f"LLM 配置不完整（请先填写 API Key 并点击保存）：{exc}",
        }

    probe_cfg = LlmConfig(
        base_url=cfg.base_url,
        model=cfg.model,
        api_key=cfg.api_key,
        timeout_s=min(cfg.timeout_s, timeout_s),
    )
    is_anthropic = _is_anthropic_endpoint(probe_cfg.base_url, prov)
    if is_anthropic:
        url = (probe_cfg.base_url if probe_cfg.base_url.endswith("/messages")
               else probe_cfg.base_url + "/messages")
        req_body = {
            "model": probe_cfg.model,
            "max_tokens": 8,
            "messages": [{"role": "user", "content": "Reply with OK"}],
        }
        headers = {
            "Content-Type": "application/json",
            "Accept": "application/json",
            "x-api-key": probe_cfg.api_key,
            "anthropic-version": "2023-06-01",
        }
    else:
        url = probe_cfg.chat_completions_url
        req_body = {
            "model": probe_cfg.model,
            "max_tokens": 8,
            "temperature": 0,
            "messages": [{"role": "user", "content": "Reply with OK"}],
        }
        headers = {
            "Content-Type": "application/json",
            "Accept": "application/json",
            "Authorization": f"Bearer {probe_cfg.api_key}",
        }

    request = urllib.request.Request(
        url,
        data=json.dumps(req_body).encode("utf-8"),
        headers=headers,
        method="POST",
    )
    t0 = time.perf_counter()
    try:
        with urllib.request.urlopen(request, timeout=probe_cfg.timeout_s) as resp:
            raw = resp.read().decode("utf-8", "replace")
            status = getattr(resp, "status", 200)
        latency_ms = round((time.perf_counter() - t0) * 1000.0, 1)
        data = json.loads(raw)
        if not isinstance(data, dict):
            return {
                "ok": False,
                "provider": prov,
                "model": probe_cfg.model,
                "http_status": status,
                "latency_ms": latency_ms,
                "error_code": "invalid_json",
                "detail_en": "Provider returned a non-JSON-object response.",
                "detail_zh": "上游接口返回了非 JSON 对象响应，请检查 Base URL 是否正确。",
            }
        return {
            "ok": True,
            "provider": prov,
            "model": probe_cfg.model,
            "http_status": status,
            "latency_ms": latency_ms,
            "error_code": "",
            "detail_en": f"Connected to {prov} / {probe_cfg.model} ({latency_ms:.0f} ms).",
            "detail_zh": f"连通成功：{prov} / {probe_cfg.model}（耗时 {latency_ms:.0f} ms）",
        }
    except urllib.error.HTTPError as exc:
        latency_ms = round((time.perf_counter() - t0) * 1000.0, 1)
        body = ""
        try:
            body = exc.read().decode("utf-8", "replace")[:500]
        except Exception:
            pass
        msg = _redact(_extract_http_error_message(body), probe_cfg)
        err_code, en, zh = _diagnose_http_error(exc.code, msg, probe_cfg.model)
        return {
            "ok": False,
            "provider": prov,
            "model": probe_cfg.model,
            "http_status": exc.code,
            "latency_ms": latency_ms,
            "error_code": err_code,
            "detail_en": en,
            "detail_zh": zh,
        }
    except http.client.HTTPException as exc:
        latency_ms = round((time.perf_counter() - t0) * 1000.0, 1)
        reason = _redact(f"{type(exc).__name__}: {exc}", probe_cfg)
        return {
            "ok": False,
            "provider": prov,
            "model": probe_cfg.model,
            "http_status": 0,
            "latency_ms": latency_ms,
            "error_code": "connection_dropped",
            "detail_en": f"Connection dropped while reading {url} "
                         f"response: {reason}",
            "detail_zh": f"读取 {url} 响应时连接中断（响应被截断）：{reason}",
        }
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        latency_ms = round((time.perf_counter() - t0) * 1000.0, 1)
        reason = _redact(str(exc), probe_cfg)
        return {
            "ok": False,
            "provider": prov,
            "model": probe_cfg.model,
            "http_status": 0,
            "latency_ms": latency_ms,
            "error_code": "network_error",
            "detail_en": f"Network/Proxy error reaching {url}: {reason}",
            "detail_zh": f"网络或代理连接失败（无法访问 {url}）：{reason}",
        }
    except json.JSONDecodeError:
        latency_ms = round((time.perf_counter() - t0) * 1000.0, 1)
        return {
            "ok": False,
            "provider": prov,
            "model": probe_cfg.model,
            "http_status": 200,
            "latency_ms": latency_ms,
            "error_code": "non_json_response",
            "detail_en": f"Endpoint {url} returned HTML/non-JSON (check Base URL).",
            "detail_zh": f"接口 {url} 返回了网页或非 JSON 内容，请检查 Base URL 是否填写到 /v1。",
        }


def extract_llm_content(response) -> str:
    """choices[0].message.content, with truncation named as such.

    Increment 234: a finish_reason of ``length`` means the provider
    cut the output at the token cap; the partial text is not a
    contract violation by the model and must not be filed as a
    generic parse failure. The partial JSON is never parsed and no
    retry is made (a retry is another billed call); raising the cap
    is a human decision via PARTI_LLM_MAX_TOKENS.
    """
    try:
        choice = response["choices"][0]
        content = choice["message"]["content"]
    except (KeyError, IndexError, TypeError):
        raise LlmTransportError(
            "LLM response has no choices[0].message.content; keys present: "
            f"{sorted(response) if isinstance(response, dict) else type(response).__name__}"
        ) from None
    if not isinstance(content, str):
        raise LlmTransportError(
            "LLM response choices[0].message.content is not a string")
    finish = choice.get("finish_reason") if isinstance(choice, dict) \
        else None
    if finish == "length":
        raise LlmTransportError(
            "output_truncated: LLM stopped at the output-token cap "
            f"(finish_reason=length) after {len(content)} chars; "
            "the partial output was not parsed and no retry was "
            "made -- raise PARTI_LLM_MAX_TOKENS or shorten the "
            "brief, then re-run as a human decision")
    return content


def translate_description(description: str,
                          config: Optional[LlmConfig] = None,
                          transport: Optional[Transport] = None,
                          style_context: Optional[str] = None,
                          site_strategy_context: Optional[str] = None,
                          iteration_context: Optional[str] = None,
                          parti_decision_context: Optional[str] = None
                          ) -> ProgramTranslation:
    """Translate a natural-language description into a
    :class:`ProgramTranslation` (iterates as
    ``(Program, list[CapabilityGap])``, plus the
    ``gene_deepening_reports`` self-report channel).

    Raises LlmConfigError before any network call if BYOK config is
    incomplete, LlmTransportError if the call/response fails, and
    ProgramParseError if the model broke the contract. No silent
    fallback, no retry-and-repair loop (a later, explicit decision).
    """
    if not isinstance(description, str) or not description.strip():
        raise ValueError("description must be a non-empty string")
    cfg = config if config is not None else LlmConfig.from_env()
    payload = {"model": cfg.model,
               "messages": build_messages(
                   description, style_context,
                   site_strategy_context=site_strategy_context,
                   iteration_context=iteration_context,
                   parti_decision_context=parti_decision_context),
               "temperature": 0,
               "max_tokens": cfg.max_output_tokens}
    send = transport if transport is not None else urllib_transport
    response = send(cfg, payload)
    return parse_program_json(extract_llm_content(response))


_NON_CHAT_MODEL_TOKENS = (
    "embedding", "embed", "whisper", "tts", "dall-e", "imagen",
    "veo", "aqa", "moderation", "audio", "realtime", "transcribe",
    "babbage", "davinci", "rerank", "text-search", "code-search",
)


def list_available_llm_models(config: Optional[LlmConfig] = None,
                              provider: Optional[str] = None,
                              timeout_s: float = 10.0) -> dict:
    """Query the configured provider's live GET /models endpoint.

    Never echoes the raw API key. Strips leading 'models/' prefixes
    (returned by Google Gemini's OpenAI-compatible endpoint) and
    prefers chat-capable models when both chat and utility models
    are returned.
    """
    prov = (provider if provider is not None
            else os.environ.get("PARTI_LLM_PROVIDER", "openai_compatible"))
    try:
        cfg = config if config is not None else LlmConfig.from_env()
    except LlmConfigError as exc:
        return {
            "ok": False,
            "provider": prov,
            "models": [],
            "detail_en": f"LLM config incomplete (enter API key first): {exc}",
            "detail_zh": f"LLM 配置不完整（请先填写 API Key）：{exc}",
        }

    base = cfg.base_url.rstrip("/")
    for suffix in ("/chat/completions", "/messages"):
        if base.endswith(suffix):
            base = base[:-len(suffix)]
    url = base + "/models"

    is_anthropic = _is_anthropic_endpoint(cfg.base_url, prov)
    headers = {"Accept": "application/json"}
    if is_anthropic:
        headers["x-api-key"] = cfg.api_key
        headers["anthropic-version"] = "2023-06-01"
    else:
        headers["Authorization"] = f"Bearer {cfg.api_key}"

    request = urllib.request.Request(url, headers=headers, method="GET")
    try:
        with urllib.request.urlopen(request, timeout=min(cfg.timeout_s, timeout_s)) as resp:
            raw = resp.read().decode("utf-8", "replace")
        data = json.loads(raw)
    except urllib.error.HTTPError as exc:
        err_body = ""
        try:
            err_body = exc.read().decode("utf-8", "replace")[:240]
        except Exception:
            pass
        if cfg.api_key:
            err_body = err_body.replace(cfg.api_key, "***")
        return {
            "ok": False,
            "provider": prov,
            "models": [],
            "detail_en": f"Failed to fetch models (HTTP {exc.code}): {err_body}",
            "detail_zh": f"拉取可用模型失败 (HTTP {exc.code})：{err_body}",
        }
    except Exception as exc:
        msg = str(exc)
        if cfg.api_key:
            msg = msg.replace(cfg.api_key, "***")
        return {
            "ok": False,
            "provider": prov,
            "models": [],
            "detail_en": f"Failed to reach /models endpoint: {msg}",
            "detail_zh": f"无法连接模型列表接口：{msg}",
        }

    entries = data.get("data") if isinstance(data, dict) else None
    if not isinstance(entries, list) and isinstance(data, dict):
        entries = data.get("models")
    raw_ids: list[str] = []
    if isinstance(entries, list):
        for item in entries:
            mid = None
            if isinstance(item, dict):
                mid = item.get("id") or item.get("name")
            elif isinstance(item, str):
                mid = item
            if isinstance(mid, str) and mid.strip():
                cleaned = mid.strip()
                if cleaned.startswith("models/"):
                    cleaned = cleaned[len("models/"):]
                if cleaned not in raw_ids:
                    raw_ids.append(cleaned)

    chat_ids = [
        m for m in raw_ids
        if not any(tok in m.lower() for tok in _NON_CHAT_MODEL_TOKENS)
    ]
    models = chat_ids if chat_ids else raw_ids
    # Keep newest / flash / chat models near the top for convenience
    models.sort(key=lambda m: (
        0 if ("flash" in m.lower() or "chat" in m.lower() or "sonnet" in m.lower() or "gpt-4" in m.lower()) else 1,
        m.lower(),
    ))
    return {
        "ok": len(models) > 0,
        "provider": prov,
        "models": models[:60],
        "count": len(models),
        "detail_en": (
            f"Fetched {len(models)} live model(s) from {prov}."
            if models else f"{prov} returned 0 models."
        ),
        "detail_zh": (
            f"已从 {prov} 自动识别到 {len(models)} 个可用模型。"
            if models else f"{prov} 返回了 0 个可用模型。"
        ),
    }


# Increment 191 (architecture queue P2-1, first batch): see tools.py.
_unknown_fields = unknown_fields
_parse_gaps = parse_gaps
_parse_gene_reports = parse_gene_reports
_string = string_field
_urllib_transport = urllib_transport
