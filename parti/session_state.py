"""Co-design session state: decision record, locks, snapshots.

Increment 221: extracted verbatim from ``architect_agent`` (the
queue's "design stage functions sink to a submodule" step, applied
to the state layer first). This module owns the session's data --
``PartiDecision`` (the planner's decision record), ``LockedElement``,
``DesignSnapshot`` and the ``ArchitectSessionState`` container with
its strict versioned JSON export/restore (increments 218/219).
``ArchitectSession`` in ``architect_agent`` keeps the behaviour
(pipeline stages, locking, rollback) and re-exports these names, so
existing imports keep working against the same classes.

The dependency direction is one-way: this module imports nothing
from ``architect_agent``, so the state document form can be read
and validated without pulling in the design pipeline.
"""
from __future__ import annotations

import copy
import math
from dataclasses import asdict, dataclass, field, fields
from types import MappingProxyType
from typing import Mapping, Optional

from .llm import summarize_capability_gap_records
from .site import Setbacks, SiteContext

MAX_SNAPSHOTS = 50


@dataclass
class PartiDecision:
    source: str                  # "rule_planner" | "llm_planner"
    rationale: str
    example_program: str         # house | cafe | office | office2
    typology: str
    style_id: str
    is_masterplan: bool
    masterplan_layout: str
    site_width_m: float
    site_depth_m: float
    max_floors: int
    lock_notices: list = field(default_factory=list)
    capability_gaps: list = field(default_factory=list)
    # Increment 174: structured parallel record per gap --
    # {code, detail, scope?}. capability_gaps above stays the
    # human-readable text list (bespoke gaps carry their
    # building-name prefix there); the record keeps the code
    # (GapKind value or a named internal code) that the text
    # list used to drop, so gaps can be deduped by code
    # instead of reported as one inflated raw count (the
    # 2026-12-29 masterplan real run reported 60). Every gap
    # goes through add_capability_gap; a test pins that no
    # other site appends to capability_gaps directly.
    capability_gap_records: list = field(default_factory=list)

    def add_capability_gap(self, code, detail, scope=None,
                           text=None):
        record = {"code": code, "detail": detail}
        if scope is not None:
            record["scope"] = scope
        self.capability_gap_records.append(record)
        self.capability_gaps.append(
            text if text is not None else detail)

    def capability_gap_summary(self) -> dict:
        return summarize_capability_gap_records(
            self.capability_gap_records)
    # Every value the planner defaulted, clamped or substituted because
    # the brief did not state it (or stated something unknown), named
    # one by one. Empty only when the brief fully determined the plan.
    assumptions: list = field(default_factory=list)
    # Increment 84: critique gene self-audit of THIS design
    # (expressed/partial/gap listed separately, never merged into a
    # score) and the confirmation-gated proposals it produced.
    # Gap genes produce no proposal by construction; the guard in
    # ArchitectSession.design names any that ever would.
    gene_audit: Optional[dict] = None
    critique_proposals: list = field(default_factory=list)
    # Previous version's audit distilled for this round's proposal
    # context (partial genes are the actionable focus; gap genes
    # are carried as named capability gaps, never as fix offers).
    # None on a session's first design.
    proposal_context: Optional[dict] = None
    # Increment 85: when this design was selected from
    # design_candidates(), the full comparison (every candidate's
    # axes and separately-listed evaluation, the selection reason
    # as given, and why each other candidate was not selected).
    # Never a merged ranking. Increment 95: the selection is
    # session memory, carried into later rounds (like the gene
    # audit proposal_context) until a new selection supersedes
    # it or a rollback to a pre-selection version clears it;
    # None only when the session has no live selection.
    candidate_comparison: Optional[dict] = None
    # Increment 95: where candidate_comparison came from this
    # round -- {"origin": "selected_this_round" |
    # "carried_from_session" | "rollback_snapshot",
    # "source_version": int, "selected_candidate_id": str}.
    # A carried selection must never masquerade as a fresh
    # architect choice made this round. None iff no comparison.
    candidate_comparison_source: Optional[dict] = None
    # Increment 86: site-analysis strategy entries derived from
    # the brief's stated SiteContext/neighbour receipts, each
    # citing its basis. None when no SiteContext was supplied
    # (named in assumptions only then if other site facts were
    # given without a context to attach them to).
    site_strategies: Optional[dict] = None
    # Increment 89: the intent-scoped gene subset actually put in
    # the LLM prompt (selected/not-selected/conflict proposals),
    # so withheld gene knowledge is on the record. None when the
    # LLM was not consulted or the style has no gene set.
    gene_selection: Optional[dict] = None
    # Increment 135: the LLM masterplan composition actually
    # built from (layout, per-building intent + rationale,
    # capability gaps), or None when the fixed rule composition
    # ran. Rollback does not carry it: composition is not
    # re-derived, the fixed composition runs and is named.
    masterplan_composition: Optional[dict] = None
    # Increment 137: per-building interior-program provenance for
    # an LLM composition -- bespoke (single-building LLM
    # translation) vs template fallback named with its reason,
    # plus the LLM call count this design actually spent
    # (1 composition + 1 per building attempted). None when no
    # LLM composition ran.
    masterplan_building_programs: Optional[dict] = None
    # Increment 231: declared-vs-actual receipt for an LLM
    # composition -- spacing/coverage/skyline declarations (or
    # solver defaults, basis named) beside solve_masterplan's
    # measured actuals with verdicts mirroring its checks.
    # None when no LLM composition ran (fixed composition has
    # no declarer to juxtapose).
    masterplan_declared_vs_actual: Optional[dict] = None
    # Increment 177: receipt for the style catalogue put in
    # the LLM composition prompt (compact culture-gene index
    # per style, index only -- see masterplan_llm). None when
    # no LLM composition was attempted; a fixed-composition
    # fallback marks consumed_by_fallback=False.
    masterplan_style_catalogue: Optional[dict] = None
    # Increment 178: receipt for the typology catalogue put in
    # the LLM composition prompt (spatial idea + engine limits
    # per typology, see typology.typology_catalogue). None when
    # no LLM composition was attempted; a fixed-composition
    # fallback marks consumed_by_fallback=False.
    masterplan_typology_catalogue: Optional[dict] = None
    # Increment 91: receipt for the site-strategy brief actually
    # put in the LLM prompt (strategy ids by status, chars,
    # entrance edge used and its source). None when the LLM was
    # not consulted or no SiteContext was supplied; the final
    # site_strategies receipt is re-derived after compilation
    # and can differ when the program entrance edge only became
    # known then -- that possibility is stated in the receipt.
    site_strategy_prompt: Optional[dict] = None
    # Increment 92: receipt for the iteration-context brief
    # actually put in the LLM prompt (previous gene audit
    # trimmed to the intent subset's partial focus, gap genes
    # in full, selected candidate + non-selection reasons,
    # metrics withheld). None when the LLM was not consulted
    # or the session had neither a previous audit nor a
    # candidate selection -- named in assumptions, not invented.
    iteration_context_prompt: Optional[dict] = None
    # Increment 98: per-proposal disposition of the gene
    # conflict proposals for this round -- addressed_by_name
    # (LLM named the proposal_id in capability_gaps),
    # unresolved_not_addressed (consulted but unnamed), or
    # not_consulted (rule/fallback/masterplan/rollback, named
    # by basis). Naming is not proof of a sound choice and no
    # proposal is auto-arbitrated. None only before design()
    # fills it; every completed design carries the receipt.
    conflict_disposition: Optional[dict] = None
    # Increment 99: per-entry disposition of the site-strategy
    # conflict/blocked entries for this round, same three states
    # as conflict_disposition. Checked against the entries
    # actually supplied to the LLM (pre-LLM derivation), not the
    # final re-derived receipt, which can differ. Proposed
    # entries need no naming and are listed uncounted. Unnamed
    # is no evidence faced, not proof ignored: naming is only
    # required when leaning on a conflict / needing a blocked
    # fact. None only before design() fills it.
    site_strategy_disposition: Optional[dict] = None
    # Increment 100: per-gene disposition of the previous
    # audit's partial focus genes. Unlike the two receipts
    # above, naming in capability_gaps is the not-deepened
    # signal (the brief instructs it only when the planner
    # cannot deepen the gene or leans on its missing part),
    # and consulted-but-unnamed is unnamed_no_evidence:
    # deepened-or-ignored cannot be distinguished because
    # gene capability is a static gene-set classification,
    # not a per-design measurement. Withheld / not-applied /
    # gap genes listed uncounted. None only before design()
    # fills it; every completed design carries the receipt.
    partial_focus_disposition: Optional[dict] = None
    # Increment 101: per-design expression check for THIS
    # design's partial genes -- emitted / not_emitted where a
    # compiled-scene emission signal is registered (sweep kind,
    # kit tag/role, loggia face marker), no_scene_signal where
    # no per-design measurement exists and only a planner
    # self-report channel could evidence deepening. Emission
    # is preset/typology driven: it evidences presence in this
    # design, never planner deepening, and does not rewrite
    # the partial-focus disposition. None only before design()
    # fills it; every completed design carries the receipt.
    partial_gene_expression: Optional[dict] = None
    # Increment 103: planner self-report channel for partial
    # genes (candidate p) -- the dedicated channel increment
    # 101 said the 68 no-scene-signal partial genes need. A
    # report is credited self_reported only for a partial gene
    # actually supplied to the LLM; gap/expressed/unknown/
    # not-supplied reports are named invalid, never credited.
    # Self-report is a claim with cited program evidence, not
    # a measurement, and rewrites neither the disposition nor
    # the emission receipt. None only before design() fills it.
    gene_deepening_self_report: Optional[dict] = None
    # Increment 117: scene-diff binding for those self-reports
    # (queue item 3, Mlin's rule: bind to a checkable scene
    # difference or credit nothing). Credited only when a
    # registered signal count strictly increased against the
    # previous snapshot's same-style expression receipt;
    # presence without a diff, no-signal genes, no baseline
    # and style-mismatched baselines are named uncredited.
    # Even a diff-bound increase does not prove the planner
    # caused it. None only before design() fills it.
    gene_self_report_scene_diff: Optional[dict] = None
    # Increment 115: deliberation trace -- the five-stage
    # reasoning chain (parti sketch -> candidates/losers -> site
    # & massing -> facade genes -> gaps/assumptions) assembled
    # from this record for same-screen presentation, one reason
    # per stage derived only from recorded fields, absent stages
    # named, no merged ranking. A presentation of the record,
    # not new reasoning. None only before design() fills it;
    # every completed design carries it.
    deliberation_trace: Optional[dict] = None
    # Increment 169: style/typology provenance. Prior = keyword
    # table / default / explicit preference / lock resolved
    # before any LLM call; llm_decision = the model's own
    # parti_decision choice + rationale when consulted on the
    # single-building path; final = what was built. A prior/LLM
    # disagreement is named in conflicts, never silently
    # overwritten either way; locks and explicit preferences
    # block applying the LLM value for that field.
    style_typology_decision: Optional[dict] = None
    # Increment 235: single-building LLM program declaration
    # receipt -- per-room declared floor/use and the declared
    # stair_core (or "absent" when omitted), copied from the
    # program the model actually output. Before this, room
    # floors (224) and the stair core (225) lived only in the
    # transient program object, so the channel-probe scoring
    # dimension (233 criteria) had no decision record to grade
    # and a real run would have archived verdicts it could not
    # recompute. None when no LLM single-building program ran
    # (rule planner, fallback, masterplan bespoke rows carry
    # their own per-building record); absence is named by the
    # scorer, never read as all-floor-0 or a defaulted core.
    llm_program_declaration: Optional[dict] = None


@dataclass
class LockedElement:
    element_id: str              # e.g. "typology", "style_id", "site", "room:living"
    kind: str                    # typology | style | site | room
    pinned_value: str
    reason: str = "user_locked"
    # Set when this lock replaced an existing lock on the same element,
    # so re-locking never silently discards the earlier pin.
    replaced_pinned_value: Optional[str] = None


@dataclass
class DesignSnapshot:
    version: int
    prompt: str
    decision: PartiDecision
    metrics_summary: dict
    degradation_count: int
    # Rollback re-derives the design; without the original seed it
    # could silently produce a different building.
    seed: int = 0
    # Increment 86: site-strategy inputs, carried so rollback
    # re-derives the same strategy receipt instead of silently
    # dropping it.
    site_context: Optional[SiteContext] = None
    site_neighbors: Optional[list] = None
    entrance_edge: Optional[str] = None
    view_compass: Optional[str] = None
    terrain_drop_m: Optional[float] = None
    terrain_high_edge: Optional[str] = None
    # Increment 159: declared external-asset mapping, carried so
    # rollback re-derives the same material payload instead of
    # silently dropping the user's mapping.
    external_asset_mapping: Optional[dict] = None


# Increment 219: session state export / restore. The state
# container (increment 218) gets a versioned JSON document form
# so a co-design session -- locks, snapshots with their decision
# records, design log, carried proposal/candidate memory --
# survives a backend restart instead of living only in process
# memory. Restore is strict: unknown or missing fields, a wrong
# schema tag, inconsistent versions and non-JSON values are
# rejected by name, never silently dropped or defaulted (the
# same no-silent-loss rule the endpoint registries enforce).
# The document carries no credentials: LLM settings live outside
# session state, and an injected key field is an unknown field.
# Boundary, stated plainly: snapshots store decision records,
# not LLM programs, so a restored session rolls back exactly
# like a live one -- re-derived deterministically, with the
# existing named degradation when the original was LLM-planned.
SESSION_STATE_SCHEMA = "parti-architect-session-state/v1"

_STATE_FIELDS = (
    "session_id", "version", "locks", "snapshots", "design_log",
    "evicted_versions", "last_proposal_context",
    "last_candidate_comparison", "last_candidate_source_version",
)


def _plain_json_copy(value, label):
    """Deep copy restricted to JSON-plain values, or raise named.

    Tuples become lists (JSON has no tuple); non-finite floats,
    non-string dict keys and arbitrary objects are rejected by
    name instead of being coerced into something the exporter
    never wrote.
    """
    if value is None or isinstance(value, (str, bool)):
        return value
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        if not math.isfinite(value):
            raise ValueError(
                f"{label} must be a finite number, got {value!r}")
        return value
    if isinstance(value, dict):
        out = {}
        for key, item in value.items():
            if not isinstance(key, str):
                raise ValueError(
                    f"{label} keys must be strings, got {key!r}")
            out[key] = _plain_json_copy(item, f"{label}.{key}")
        return out
    if isinstance(value, (list, tuple)):
        return [_plain_json_copy(item, f"{label}[{i}]")
                for i, item in enumerate(value)]
    raise ValueError(
        f"{label} must be a JSON-plain value, got "
        f"{type(value).__name__}")


def _exact_state_keys(obj, expected, label):
    if not isinstance(obj, dict):
        raise ValueError(f"{label} must be an object, got {obj!r}")
    unknown = sorted(set(obj) - set(expected))
    missing = sorted(set(expected) - set(obj))
    if unknown or missing:
        raise ValueError(
            f"{label}: unknown field(s) {unknown}, missing "
            f"field(s) {missing}; expected exactly "
            f"{sorted(expected)}")


def _state_str(value, label, *, allow_empty=False):
    if not isinstance(value, str) or (not allow_empty
                                      and not value):
        raise ValueError(
            f"{label} must be a "
            f"{'' if allow_empty else 'non-empty '}string, "
            f"got {value!r}")
    return value


def _state_int(value, label, *, minimum=None):
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{label} must be an integer, got {value!r}")
    if minimum is not None and value < minimum:
        raise ValueError(f"{label} must be >= {minimum}, got {value}")
    return value


def _state_num(value, label):
    if (isinstance(value, bool)
            or not isinstance(value, (int, float))
            or not math.isfinite(value)):
        raise ValueError(
            f"{label} must be a finite number, got {value!r}")
    return float(value)


def _state_opt_str(value, label):
    return None if value is None else _state_str(
        value, label, allow_empty=True)


_DECISION_STR_FIELDS = (
    "source", "rationale", "example_program", "typology",
    "style_id", "masterplan_layout")
_DECISION_LIST_FIELDS = (
    "lock_notices", "capability_gaps", "capability_gap_records",
    "assumptions", "critique_proposals")
_DECISION_OPT_DICT_FIELDS = (
    "gene_audit", "proposal_context", "candidate_comparison",
    "candidate_comparison_source", "site_strategies",
    "gene_selection", "masterplan_composition",
    "masterplan_building_programs",
    "masterplan_declared_vs_actual", "masterplan_style_catalogue",
    "masterplan_typology_catalogue", "site_strategy_prompt",
    "iteration_context_prompt", "conflict_disposition",
    "site_strategy_disposition", "partial_focus_disposition",
    "partial_gene_expression", "gene_deepening_self_report",
    "gene_self_report_scene_diff", "deliberation_trace",
    "style_typology_decision", "llm_program_declaration")


def _decision_from_state_dict(raw, label):
    names = tuple(f.name for f in fields(PartiDecision))
    _exact_state_keys(raw, names, label)
    categorized = (
        set(_DECISION_STR_FIELDS) | set(_DECISION_LIST_FIELDS)
        | set(_DECISION_OPT_DICT_FIELDS)
        | {"is_masterplan", "site_width_m", "site_depth_m",
           "max_floors"})
    if categorized != set(names):
        # A future PartiDecision field must be categorized here
        # before it can ride the export; failing loudly beats
        # restoring it unvalidated.
        raise ValueError(
            f"{label}: decision field(s) "
            f"{sorted(set(names) - categorized)} are not "
            "categorized for session-state restore")
    kwargs = {}
    for name in _DECISION_STR_FIELDS:
        kwargs[name] = _state_str(
            raw[name], f"{label}.{name}", allow_empty=True)
    if not isinstance(raw["is_masterplan"], bool):
        raise ValueError(
            f"{label}.is_masterplan must be a boolean, got "
            f"{raw['is_masterplan']!r}")
    kwargs["is_masterplan"] = raw["is_masterplan"]
    kwargs["site_width_m"] = _state_num(
        raw["site_width_m"], f"{label}.site_width_m")
    kwargs["site_depth_m"] = _state_num(
        raw["site_depth_m"], f"{label}.site_depth_m")
    kwargs["max_floors"] = _state_int(
        raw["max_floors"], f"{label}.max_floors", minimum=1)
    for name in _DECISION_LIST_FIELDS:
        if not isinstance(raw[name], list):
            raise ValueError(
                f"{label}.{name} must be a list, got {raw[name]!r}")
        kwargs[name] = _plain_json_copy(raw[name], f"{label}.{name}")
    for name in _DECISION_OPT_DICT_FIELDS:
        value = raw[name]
        if value is not None and not isinstance(value, dict):
            raise ValueError(
                f"{label}.{name} must be an object or null, got "
                f"{value!r}")
        kwargs[name] = _plain_json_copy(value, f"{label}.{name}")
    return PartiDecision(**kwargs)


def _site_context_from_state_dict(raw, label):
    if raw is None:
        return None
    names = tuple(f.name for f in fields(SiteContext))
    _exact_state_keys(raw, names, label)
    setbacks_raw = raw["setbacks"]
    _exact_state_keys(
        setbacks_raw, ("south", "north", "east", "west"),
        f"{label}.setbacks")
    edges = raw["street_edges"]
    if (not isinstance(edges, list)
            or not all(isinstance(e, str) for e in edges)):
        raise ValueError(
            f"{label}.street_edges must be a list of edge "
            f"names, got {edges!r}")
    try:
        return SiteContext(
            plot_width_m=_state_num(
                raw["plot_width_m"], f"{label}.plot_width_m"),
            plot_depth_m=_state_num(
                raw["plot_depth_m"], f"{label}.plot_depth_m"),
            setbacks=Setbacks(**{
                edge: _state_num(
                    setbacks_raw[edge],
                    f"{label}.setbacks.{edge}")
                for edge in ("south", "north", "east", "west")}),
            street_edges=tuple(edges),
            north_offset_deg=_state_num(
                raw["north_offset_deg"],
                f"{label}.north_offset_deg"),
            preferred_main_orientation=_state_opt_str(
                raw["preferred_main_orientation"],
                f"{label}.preferred_main_orientation"),
            max_coverage=(None if raw["max_coverage"] is None
                          else _state_num(
                              raw["max_coverage"],
                              f"{label}.max_coverage")))
    except ValueError as exc:
        raise ValueError(f"{label}: {exc}") from exc


def _snapshot_from_state_dict(raw, label):
    names = tuple(f.name for f in fields(DesignSnapshot))
    _exact_state_keys(raw, names, label)
    if not isinstance(raw["metrics_summary"], dict):
        raise ValueError(
            f"{label}.metrics_summary must be an object, got "
            f"{raw['metrics_summary']!r}")
    neighbors = raw["site_neighbors"]
    if neighbors is not None and not isinstance(neighbors, list):
        raise ValueError(
            f"{label}.site_neighbors must be a list or null, "
            f"got {neighbors!r}")
    mapping = raw["external_asset_mapping"]
    if mapping is not None:
        if not isinstance(mapping, dict) or not all(
                isinstance(k, str) and k
                and isinstance(v, str)
                for k, v in mapping.items()):
            raise ValueError(
                f"{label}.external_asset_mapping must be an "
                "object of semantic -> UE asset path strings or "
                f"null, got {mapping!r}")
        mapping = dict(mapping)
    return DesignSnapshot(
        version=_state_int(raw["version"], f"{label}.version",
                           minimum=1),
        prompt=_state_str(raw["prompt"], f"{label}.prompt",
                          allow_empty=True),
        decision=_decision_from_state_dict(
            raw["decision"], f"{label}.decision"),
        metrics_summary=_plain_json_copy(
            raw["metrics_summary"], f"{label}.metrics_summary"),
        degradation_count=_state_int(
            raw["degradation_count"],
            f"{label}.degradation_count", minimum=0),
        seed=_state_int(raw["seed"], f"{label}.seed"),
        site_context=_site_context_from_state_dict(
            raw["site_context"], f"{label}.site_context"),
        site_neighbors=_plain_json_copy(
            neighbors, f"{label}.site_neighbors"),
        entrance_edge=_state_opt_str(
            raw["entrance_edge"], f"{label}.entrance_edge"),
        view_compass=_state_opt_str(
            raw["view_compass"], f"{label}.view_compass"),
        terrain_drop_m=(None if raw["terrain_drop_m"] is None
                        else _state_num(
                            raw["terrain_drop_m"],
                            f"{label}.terrain_drop_m")),
        terrain_high_edge=_state_opt_str(
            raw["terrain_high_edge"], f"{label}.terrain_high_edge"),
        external_asset_mapping=mapping)



def _freeze_plain(value):
    """Recursively freeze JSON-plain data (dict/list) for a view.

    Dicts become mapping proxies, lists/tuples become tuples;
    scalars pass through. Anything else is deep-copied so the
    view never aliases live session objects.
    """
    if isinstance(value, dict):
        return MappingProxyType(
            {k: _freeze_plain(v) for k, v in value.items()})
    if isinstance(value, (list, tuple)):
        return tuple(_freeze_plain(v) for v in value)
    return copy.deepcopy(value)


@dataclass(frozen=True)
class ArchitectSessionStateView:
    """Detached read-only view of session state (increment 251).

    Mlin's residual from the container extraction (218/221): the
    container is one named home, but anyone holding ``session``
    could still reach the live mutable fields through
    ``session.state`` / the delegating properties and mutate them
    bypassing the session lock and its log. This view is the
    supported read surface for outsiders: a frozen dataclass whose
    containers are mapping proxies / tuples over deep copies, so
    neither attribute assignment nor nested mutation through the
    view can reach the live session, and later session changes do
    not leak into an already-taken view. It is a snapshot, not a
    live window -- take a fresh view for fresh values.
    """

    session_id: str
    version: int
    locks: Mapping
    snapshots: tuple
    design_log: tuple
    evicted_versions: tuple
    last_proposal_context: Optional[Mapping]
    last_candidate_comparison: Optional[Mapping]
    last_candidate_source_version: Optional[int]


@dataclass
class ArchitectSessionState:
    """All mutable state of one co-design session (increment 218).

    Mlin's 2026-12-31 queue, third item: extract the state
    container first, behaviour unchanged. ArchitectSession keeps
    the behaviour (pipeline stages, locking, rollback) and
    delegates every state attribute to this container, so the
    session's data has one named home that later steps (session
    merging, persistence) can address without reaching through
    the behaviour class. The instance RLock deliberately stays
    on ArchitectSession: it guards method execution, it is not
    design state.
    """

    session_id: str = "default"
    version: int = 0
    locks: dict[str, LockedElement] = field(default_factory=dict)
    snapshots: list[DesignSnapshot] = field(default_factory=list)
    design_log: list[dict] = field(default_factory=list)
    evicted_versions: list[int] = field(default_factory=list)
    last_proposal_context: Optional[dict] = None
    # Increment 95: last candidate selection, carried into
    # later rounds so the deepening round still sees why
    # this candidate was picked (it used to stop at the
    # selected round's decision record).
    last_candidate_comparison: Optional[dict] = None
    last_candidate_source_version: Optional[int] = None


    def read_only_view(self) -> ArchitectSessionStateView:
        """Snapshot this state as a detached read-only view.

        Locks and snapshots are deep copies (their nested records
        stay mutable dataclasses, but detached: editing them edits
        only the view's copy); the plain-data fields are frozen
        recursively. Callers that need consistency against a
        concurrent design should go through
        ``ArchitectSession.state_view``, which takes the view
        under the instance lock.
        """
        return ArchitectSessionStateView(
            session_id=self.session_id,
            version=self.version,
            locks=MappingProxyType(copy.deepcopy(self.locks)),
            snapshots=tuple(copy.deepcopy(self.snapshots)),
            design_log=_freeze_plain(self.design_log),
            evicted_versions=tuple(self.evicted_versions),
            last_proposal_context=_freeze_plain(
                self.last_proposal_context),
            last_candidate_comparison=_freeze_plain(
                self.last_candidate_comparison),
            last_candidate_source_version=(
                self.last_candidate_source_version))

    def to_dict(self) -> dict:
        """Versioned JSON-plain export of this state (inc. 219).

        Detached deep copy: mutating the document cannot reach
        back into the live session. Raises by name if any part
        of the state is not JSON-plain, rather than emitting a
        document restore would have to guess at.
        """
        doc = {"schema": SESSION_STATE_SCHEMA, **asdict(self)}
        return _plain_json_copy(doc, "session_state")

    @classmethod
    def from_dict(cls, raw) -> "ArchitectSessionState":
        """Strict restore of a ``to_dict`` document (inc. 219).

        Every field must be present and no other field may ride
        along; version bookkeeping must be self-consistent
        (snapshot versions strictly increasing and within the
        session version, evicted versions disjoint from live
        snapshots, snapshot count within the store cap --
        an over-cap document is rejected by name, never
        truncated to fit).
        """
        label = "session_state"
        _exact_state_keys(raw, ("schema",) + _STATE_FIELDS, label)
        if raw["schema"] != SESSION_STATE_SCHEMA:
            raise ValueError(
                f"{label}.schema must be "
                f"{SESSION_STATE_SCHEMA!r}, got {raw['schema']!r}")
        session_id = _state_str(
            raw["session_id"], f"{label}.session_id")
        version = _state_int(
            raw["version"], f"{label}.version", minimum=0)
        if not isinstance(raw["locks"], dict):
            raise ValueError(
                f"{label}.locks must be an object, got "
                f"{raw['locks']!r}")
        locks = {}
        for element_id, item in raw["locks"].items():
            item_label = f"{label}.locks[{element_id!r}]"
            _exact_state_keys(
                item,
                tuple(f.name for f in fields(LockedElement)),
                item_label)
            if item["element_id"] != element_id:
                raise ValueError(
                    f"{item_label}.element_id "
                    f"{item['element_id']!r} does not match its "
                    f"lock key {element_id!r}")
            locks[element_id] = LockedElement(
                element_id=element_id,
                kind=_state_str(item["kind"], f"{item_label}.kind"),
                pinned_value=_state_str(
                    item["pinned_value"],
                    f"{item_label}.pinned_value", allow_empty=True),
                reason=_state_str(
                    item["reason"], f"{item_label}.reason",
                    allow_empty=True),
                replaced_pinned_value=_state_opt_str(
                    item["replaced_pinned_value"],
                    f"{item_label}.replaced_pinned_value"))
        if not isinstance(raw["snapshots"], list):
            raise ValueError(
                f"{label}.snapshots must be a list, got "
                f"{raw['snapshots']!r}")
        if len(raw["snapshots"]) > MAX_SNAPSHOTS:
            raise ValueError(
                f"{label}.snapshots holds "
                f"{len(raw['snapshots'])} snapshots, over the "
                f"store cap {MAX_SNAPSHOTS}; refusing to "
                "truncate silently")
        snapshots = [
            _snapshot_from_state_dict(
                item, f"{label}.snapshots[{i}]")
            for i, item in enumerate(raw["snapshots"])]
        snap_versions = [snap.version for snap in snapshots]
        if snap_versions != sorted(set(snap_versions)):
            raise ValueError(
                f"{label}.snapshots versions must be strictly "
                f"increasing, got {snap_versions}")
        if snap_versions and snap_versions[-1] > version:
            raise ValueError(
                f"{label}.snapshots newest version "
                f"{snap_versions[-1]} exceeds session version "
                f"{version}")
        if not isinstance(raw["design_log"], list) or not all(
                isinstance(entry, dict)
                for entry in raw["design_log"]):
            raise ValueError(
                f"{label}.design_log must be a list of objects, "
                f"got {raw['design_log']!r}")
        if not isinstance(raw["evicted_versions"], list):
            raise ValueError(
                f"{label}.evicted_versions must be a list, got "
                f"{raw['evicted_versions']!r}")
        evicted = [
            _state_int(v, f"{label}.evicted_versions[{i}]",
                       minimum=1)
            for i, v in enumerate(raw["evicted_versions"])]
        if len(set(evicted)) != len(evicted):
            raise ValueError(
                f"{label}.evicted_versions has duplicates: "
                f"{evicted}")
        overlap = sorted(set(evicted) & set(snap_versions))
        if overlap:
            raise ValueError(
                f"{label}: version(s) {overlap} are both live "
                "snapshots and evicted")
        for name in ("last_proposal_context",
                     "last_candidate_comparison"):
            if raw[name] is not None and not isinstance(
                    raw[name], dict):
                raise ValueError(
                    f"{label}.{name} must be an object or null, "
                    f"got {raw[name]!r}")
        source_version = raw["last_candidate_source_version"]
        if source_version is not None:
            source_version = _state_int(
                source_version,
                f"{label}.last_candidate_source_version",
                minimum=1)
        return cls(
            session_id=session_id,
            version=version,
            locks=locks,
            snapshots=snapshots,
            design_log=_plain_json_copy(
                raw["design_log"], f"{label}.design_log"),
            evicted_versions=evicted,
            last_proposal_context=_plain_json_copy(
                raw["last_proposal_context"],
                f"{label}.last_proposal_context"),
            last_candidate_comparison=_plain_json_copy(
                raw["last_candidate_comparison"],
                f"{label}.last_candidate_comparison"),
            last_candidate_source_version=source_version)
