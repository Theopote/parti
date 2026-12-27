"""Site analysis -> design strategy reasoning (increment 86).

Candidate c of the AI-architect reasoning layer: the receipts Parti
already produces about a site -- ``SiteContext`` facts (plot,
setbacks, street edges, true-north offset, a caller-stated preferred
orientation, an opt-in coverage cap) and the WP-3 neighbour
assessment (bearing, gap, height, obstruction angle) -- are turned
into named design-strategy entries an architect (human or LLM) can
reason with: borrow a stated view, avoid a tall/close neighbour,
step the section back on a slope or a deep setback, face the main
openings a stated way.

Every entry carries its basis: the receipt it came from and the
measured values behind it. Nothing here invents a regulation --
setbacks, coverage caps and minimum gaps are caller-supplied facts
quoted back, thresholds reused from existing Parti layers (the
35 deg neighbour obstruction heuristic, the 0.45 m site-works
terrace trigger, the 2.5 m masterplan slope warning) are named as
heuristics, and a preferred orientation is the caller's call
(climate/hemisphere), never a built-in "south is good" claim. A
borrowed view exists only when the caller states a view direction;
an empty neighbour scan is an open outlook within the scan radius,
not scenery.

Increment 91: ``strategy_brief`` renders a result for the LLM
prompt (candidate f②) -- proposed/conflict/blocked stay separate,
every entry keeps its basis and not_claimed, and the header tells
the model a conflict it leans on, or a blocked fact it needs, must
come back as a capability_gap naming the strategy id instead of a
silent choice or an invented fact.

Increment 99: ``site_strategy_disposition_receipt`` checks whether
the planner faced each conflict/blocked entry, the same gap
increment 98 closed for gene conflict proposals. The brief only
requires naming when the program leans on a conflict side or needs
a blocked fact, so an unnamed entry is recorded
``unresolved_not_addressed`` -- no evidence it was faced, not proof
it was ignored or that the program leaned on it.

Missing input speaks instead of being papered over: neighbours not
scanned, no view direction stated, no terrain supplied and no
preferred orientation stated each land as a named degradation, and
strategies that depend on the missing fact are ``blocked`` entries,
not quiet guesses. Strategies are proposals for the decision
record; this layer moves no geometry and applies nothing by itself.

Borrowed: site-analysis practice of deriving parti moves
(orientation, outlook, buffer, section) from surveyed context
(adopted as receipt-cited entries). Rejected: scoring or ranking
the strategies against each other, presenting an obstruction angle
as sunlight hours, and treating an unscanned surrounding as empty.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Optional

from .ir import Degradation
from .site import (COMPASS, EDGES, NeighborBuilding, SiteContext,
                   assess_neighbor_context, buildable_envelope,
                   compass_of_edge)

# Existing Parti thresholds, reused and named as heuristics where
# they fire -- not regulations and not new magic numbers.
TERRACE_TRIGGER_M = 0.45     # hybrid site-works plinth trigger
SLOPE_WARN_M = 2.5           # masterplan terrain-drop warning
_EDGE_BEARING = {"north": 0.0, "east": 90.0, "south": 180.0,
                 "west": 270.0}
_COMPASS_BEARING = {c: i * 45.0 for i, c in enumerate(COMPASS)}
_EPS = 0.01


@dataclass
class StrategyEntry:
    id: str
    category: str        # borrow_view | avoid | step_back |
                         # opening_orientation | street_interface |
                         # envelope | resolve_first
    status: str          # proposed | conflict | blocked
    action: str
    target_edges: list = field(default_factory=list)
    target_compass: list = field(default_factory=list)
    # Each basis item: {"source": receipt name, "detail": measured
    # fact}. An entry with no basis is a bug, not a strategy.
    basis: list = field(default_factory=list)
    not_claimed: list = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "id": self.id, "category": self.category,
            "status": self.status, "action": self.action,
            "target_edges": list(self.target_edges),
            "target_compass": list(self.target_compass),
            "basis": [dict(b) for b in self.basis],
            "not_claimed": list(self.not_claimed),
        }


@dataclass
class SiteStrategyResult:
    strategies: list = field(default_factory=list)
    degradations: list = field(default_factory=list)
    neighbor_context: Optional[dict] = None   # None: not scanned
    inputs: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "strategies": [s.to_dict() for s in self.strategies],
            "strategy_count": len(self.strategies),
            "categories": sorted({s.category
                                  for s in self.strategies}),
            "degradations": [
                {"kind": d.kind, "element_id": d.element_id,
                 "detail": d.detail} for d in self.degradations],
            "neighbor_context": self.neighbor_context,
            "inputs": dict(self.inputs),
            "method": ("deterministic strategy derivation from "
                       "SiteContext and neighbour receipts; every "
                       "entry cites its basis, no regulation is "
                       "invented, no merged ranking is computed "
                       "and nothing is auto-applied to geometry"),
        }


def _basis(source: str, detail: str) -> dict:
    return {"source": source, "detail": detail}


def _bearing_diff(a: float, b: float) -> float:
    return abs((a - b + 180.0) % 360.0 - 180.0)


def _closest_edges(ctx: SiteContext, compass: str) -> list:
    """Plot edges whose outward normal is closest to a compass
    direction (one edge, or two when the direction falls between
    them, e.g. SE on an unrotated plot)."""
    target = _COMPASS_BEARING[compass]
    scored = sorted(
        (_bearing_diff((_EDGE_BEARING[e] + ctx.north_offset_deg)
                       % 360.0, target), e) for e in EDGES)
    best = scored[0][0]
    return [e for diff, e in scored if diff <= best + _EPS]



def strategy_brief(result: SiteStrategyResult) -> str:
    """Render strategies as LLM-prompt design knowledge.

    Not a ranking and not instructions to obey blindly: proposed
    entries are receipt-cited moves to reason with, conflict
    entries are unresolved tensions (the model must name the
    strategy id in capability_gaps if its program leans on one
    side), blocked entries mark a missing stated fact (never
    invent it). Basis and not_claimed travel with every entry so
    the model cannot upgrade a heuristic into a regulation or an
    obstruction angle into sunlight hours.
    """
    if not isinstance(result, SiteStrategyResult):
        raise ValueError(
            f"result must be a SiteStrategyResult, got {result!r}")
    lines = [
        "Site strategies derived deterministically from stated "
        "site receipts (plot/street/north facts and, when scanned, "
        "neighbour geometry). Reason with them as an architect "
        "reasons with a site analysis: they are proposals citing "
        "their basis, not regulations and not a ranking. If your "
        "program leans on a CONFLICT entry, add a capability_gaps "
        "entry naming that strategy id and the side you took; if "
        "it needs a fact a BLOCKED entry says is missing, name "
        "that strategy id instead of inventing the fact. Never "
        "restate a not_claimed item as established.",
        f"Inputs: {result.inputs}",
    ]
    for status in ("proposed", "conflict", "blocked"):
        entries = [e for e in result.strategies
                   if e.status == status]
        lines.append(f"{status.upper()} ({len(entries)}):")
        if not entries:
            lines.append("- none")
        for e in entries:
            targets = (f" edges={e.target_edges}"
                       if e.target_edges else "")
            targets += (f" compass={e.target_compass}"
                        if e.target_compass else "")
            lines.append(
                f"- [{e.id}] {e.category}{targets}: {e.action}")
            for b in e.basis:
                lines.append(f"  basis ({b['source']}): "
                             f"{b['detail']}")
            for n in e.not_claimed:
                lines.append(f"  not_claimed: {n}")
    if result.degradations:
        lines.append("Named gaps in the site receipts:")
        for d in result.degradations:
            lines.append(f"- {d.kind}: {d.detail}")
    return "\n".join(lines)


def site_strategy_disposition_receipt(entries, capability_gap_texts,
                                      *, consulted: bool,
                                      basis: str) -> dict:
    """Increment 99: did the planner face each conflict/blocked entry?

    ``entries`` are the entries actually supplied to the LLM when
    consulted (the pre-LLM derivation, which can differ from the
    final re-derived receipt), or the final receipt's entries when
    not -- enumerated so what was not faced stays visible. A
    conflict/blocked entry counts ``addressed_by_name`` only when
    the LLM's capability_gaps name its strategy id verbatim, as
    the brief and system prompt instruct. Unlike gene conflict
    proposals (increment 98), naming is only required when the
    program leans on a conflict side or needs a blocked entry's
    missing fact, so ``unresolved_not_addressed`` means no evidence
    the entry was faced -- not proof it was ignored, and not proof
    the program leaned on it. Naming likewise is not proof the
    side taken was sound. Proposed entries need no naming: they
    are listed separately and never counted in the three states.
    When the LLM was not consulted (rule planner, fallback after
    a failed call, masterplan, rollback, no site context) every
    conflict/blocked entry is ``not_consulted`` by name.
    """
    texts = [t for t in (capability_gap_texts or ()) if t]
    rows = []
    counts = {"addressed_by_name": 0,
              "unresolved_not_addressed": 0,
              "not_consulted": 0}
    proposed_ids = []
    seen_ids = set()
    for entry in entries or ():
        if isinstance(entry, dict):
            entry_id, status = entry["id"], entry["status"]
            category = entry.get("category")
        else:
            entry_id, status = entry.id, entry.status
            category = entry.category
        if status not in ("proposed", "conflict", "blocked"):
            raise ValueError(
                f"unknown strategy status {status!r} for "
                f"{entry_id!r}; disposition not guessed")
        if entry_id in seen_ids:
            raise ValueError(
                f"duplicate strategy id {entry_id!r}; naming it "
                "in capability_gaps could not identify one entry")
        seen_ids.add(entry_id)
        if status == "proposed":
            proposed_ids.append(entry_id)
            continue
        if not consulted:
            disposition = "not_consulted"
        elif any(entry_id in t for t in texts):
            disposition = "addressed_by_name"
        else:
            disposition = "unresolved_not_addressed"
        counts[disposition] += 1
        rows.append({
            "strategy_id": entry_id,
            "status": status,
            "category": category,
            "disposition": disposition,
        })
    return {
        "planner_consulted": consulted,
        "basis": basis,
        "entries": rows,
        "counts": counts,
        "proposed_ids_not_required_to_name": proposed_ids,
        "note": ("addressed_by_name means the planner named the "
                 "strategy id in capability_gaps; it is not proof "
                 "the side taken was sound. Naming is required "
                 "only when the program leans on a conflict side "
                 "or needs a blocked entry's missing fact, so "
                 "unresolved_not_addressed means no evidence the "
                 "entry was faced, not proof it was ignored. "
                 "Proposed entries need no naming and are not "
                 "counted in the three states; nothing here is "
                 "auto-resolved"),
    }


def derive_site_strategies(
        context: SiteContext, *,
        neighbors: Optional[list] = None,
        entrance_edge: Optional[str] = None,
        view_compass: Optional[str] = None,
        terrain_drop_m: Optional[float] = None,
        terrain_high_edge: Optional[str] = None,
        neighbor_radius_m: float = 30.0,
        neighbor_min_gap_m: Optional[float] = None,
        daylight_angle_warn_deg: float = 35.0) -> SiteStrategyResult:
    """Derive strategy entries from site receipts. Pure.

    ``neighbors=None`` means not scanned (no neighbour claim);
    ``neighbors=[]`` means scanned, none found within the radius.
    ``view_compass`` / ``terrain_*`` / the context's preferred
    orientation are caller-stated facts; absent ones are named
    gaps, never defaulted.
    """
    if not isinstance(context, SiteContext):
        raise ValueError(f"context must be a SiteContext, "
                         f"got {context!r}")
    if entrance_edge is not None and entrance_edge not in EDGES:
        raise ValueError(f"entrance_edge must be one of {EDGES} "
                         f"or None, got {entrance_edge!r}")
    if view_compass is not None and view_compass not in COMPASS:
        raise ValueError(f"view_compass must be one of {COMPASS} "
                         f"or None, got {view_compass!r}")
    if terrain_high_edge is not None \
            and terrain_high_edge not in EDGES:
        raise ValueError(f"terrain_high_edge must be one of "
                         f"{EDGES} or None, "
                         f"got {terrain_high_edge!r}")
    if terrain_drop_m is not None and (
            not math.isfinite(terrain_drop_m) or terrain_drop_m < 0):
        raise ValueError(f"terrain_drop_m must be a finite number "
                         f">= 0 or None, got {terrain_drop_m!r}")
    if neighbors is not None:
        neighbors = list(neighbors)
        bad = [n for n in neighbors
               if not isinstance(n, NeighborBuilding)]
        if bad:
            raise ValueError(f"neighbors must be NeighborBuilding "
                             f"items, got {bad!r}")

    ctx = context
    result = SiteStrategyResult(inputs={
        "plot_width_m": ctx.plot_width_m,
        "plot_depth_m": ctx.plot_depth_m,
        "street_edges": list(ctx.street_edges),
        "north_offset_deg": ctx.north_offset_deg,
        "preferred_main_orientation":
            ctx.preferred_main_orientation,
        "max_coverage": ctx.max_coverage,
        "entrance_edge": entrance_edge,
        "view_compass": view_compass,
        "terrain_drop_m": terrain_drop_m,
        "terrain_high_edge": terrain_high_edge,
        "neighbors_scanned": neighbors is not None,
    })
    strategies = result.strategies
    degs = result.degradations

    def gap(kind, detail):
        degs.append(Degradation(kind, "site_strategy", detail))

    # --- neighbour receipt (WP-3), reused not recomputed ad hoc --
    neighbor_result = None
    if neighbors is None:
        gap("site_strategy_neighbors_not_scanned",
            "neighbours were not scanned (neighbors omitted); no "
            "borrow-view, avoidance or outlook claim is made for "
            "the surroundings -- an unscanned surrounding is not "
            "an empty one")
    else:
        neighbor_result = assess_neighbor_context(
            ctx.plot_width_m, ctx.plot_depth_m, neighbors,
            north_offset_deg=ctx.north_offset_deg,
            radius_m=neighbor_radius_m,
            min_gap_m=neighbor_min_gap_m,
            daylight_angle_warn_deg=daylight_angle_warn_deg)
        result.neighbor_context = neighbor_result.to_dict()
        degs.extend(neighbor_result.degradations)
    assessments = (neighbor_result.assessments
                   if neighbor_result is not None else [])
    daylight_risk = {d.element_id for d in
                     (neighbor_result.degradations
                      if neighbor_result is not None else [])
                     if d.kind ==
                     "neighbor_daylight_obstruction_risk"}
    below_min_gap = {d.element_id for d in
                     (neighbor_result.degradations
                      if neighbor_result is not None else [])
                     if d.kind == "neighbor_gap_below_minimum"}

    # --- envelope / setbacks / coverage --------------------------
    envelope = buildable_envelope(ctx)
    sb = ctx.setbacks
    setback_basis = _basis(
        "site_context.setbacks",
        f"caller-stated setbacks south {sb.south:g} m, north "
        f"{sb.north:g} m, east {sb.east:g} m, west {sb.west:g} m "
        f"on a {ctx.plot_width_m:g} x {ctx.plot_depth_m:g} m "
        f"plot; buildable envelope {envelope.w:g} x "
        f"{envelope.d:g} m ({envelope.area_m2:g} m2)")
    if envelope.w <= _EPS or envelope.d <= _EPS:
        strategies.append(StrategyEntry(
            id="resolve_empty_envelope", category="resolve_first",
            status="blocked",
            action="resolve the setbacks before any parti move: "
                   "they consume the whole plot, so no footprint "
                   "fits inside the envelope",
            basis=[setback_basis],
            not_claimed=["which setback should relax; that is "
                         "the caller's regulation call"]))
        gap("buildable_envelope_empty",
            f"setbacks leave a {envelope.w:.2f} x "
            f"{envelope.d:.2f} m envelope; strategy derivation "
            "continues for the record but nothing can be built "
            "inside it")
    else:
        deepest = max(EDGES, key=lambda e: getattr(sb, e))
        shallowest = min(EDGES, key=lambda e: getattr(sb, e))
        if getattr(sb, deepest) - getattr(sb, shallowest) >= 1.0:
            strategies.append(StrategyEntry(
                id=f"setback_forecourt_{deepest}",
                category="step_back", status="proposed",
                action=f"use the deep {deepest} setback strip "
                       f"({getattr(sb, deepest):g} m) as the "
                       "forecourt / terrace transition and hold "
                       "the main mass on the envelope line "
                       "behind it, instead of spreading the "
                       "footprint evenly to every edge",
                target_edges=[deepest],
                target_compass=[compass_of_edge(
                    deepest, ctx.north_offset_deg)],
                basis=[setback_basis],
                not_claimed=["the setback values themselves; "
                             "they are caller-stated, not a "
                             "regulation Parti derived"]))
        elif all(getattr(sb, e) <= _EPS for e in EDGES):
            strategies.append(StrategyEntry(
                id="build_to_line_street_wall",
                category="street_interface", status="proposed",
                action="zero setbacks are stated on every edge, "
                       "so the street wall itself is the "
                       "transition: carry the public interface "
                       "(entrance, openings, threshold depth) in "
                       "the facade instead of a forecourt",
                target_edges=list(ctx.street_edges),
                target_compass=[compass_of_edge(
                    e, ctx.north_offset_deg)
                    for e in ctx.street_edges],
                basis=[setback_basis],
                not_claimed=["that building to the line is "
                             "permitted; zero is the caller's "
                             "stated fact"]))
    if ctx.max_coverage is not None:
        strategies.append(StrategyEntry(
            id="coverage_open_ground", category="envelope",
            status="proposed",
            action=f"keep the footprint within "
                   f"{ctx.max_coverage:.0%} coverage "
                   f"({ctx.max_coverage * ctx.plot_area_m2:.0f} "
                   f"m2 of {ctx.plot_area_m2:.0f} m2) and spend "
                   "the remaining open ground as one usable "
                   "court/garden piece rather than leftover "
                   "slivers on every side",
            basis=[_basis(
                "site_context.max_coverage",
                f"caller-stated coverage cap "
                f"{ctx.max_coverage:.2f}; plot area "
                f"{ctx.plot_area_m2:.0f} m2")],
            not_claimed=["the coverage cap value; no default "
                         "cap is invented when none is stated"]))
    else:
        gap("site_strategy_coverage_not_stated",
            "no max_coverage stated; no coverage limit is "
            "assumed and open-ground sizing stays the "
            "architect's call")

    # --- street interface / entrance -----------------------------
    street_compass = [compass_of_edge(e, ctx.north_offset_deg)
                      for e in ctx.street_edges]
    street_basis = _basis(
        "site_context.street_edges",
        f"street edge(s) {list(ctx.street_edges)} facing "
        f"{street_compass} (north offset "
        f"{ctx.north_offset_deg:g} deg); street frontage "
        + ", ".join(
            f"{e} {ctx.plot_width_m if e in ('south', 'north') else ctx.plot_depth_m:g} m"
            for e in ctx.street_edges))
    if len(ctx.street_edges) >= 2:
        longest = max(
            ctx.street_edges,
            key=lambda e: ctx.plot_width_m
            if e in ("south", "north") else ctx.plot_depth_m)
        strategies.append(StrategyEntry(
            id="corner_dual_frontage",
            category="street_interface", status="proposed",
            action=f"corner plot: treat every street edge as a "
                   f"public frontage (no blank side to a street), "
                   f"put the main entrance on the longest "
                   f"frontage ({longest}) and let the other "
                   "street edge carry secondary openings / "
                   "service access",
            target_edges=list(ctx.street_edges),
            target_compass=street_compass,
            basis=[street_basis],
            not_claimed=["traffic, noise or planning rules for "
                         "either street; none were supplied"]))
    else:
        strategies.append(StrategyEntry(
            id="street_public_interface",
            category="street_interface", status="proposed",
            action=f"put the entrance and the public openings "
                   f"on the {ctx.street_edges[0]} street edge "
                   f"({street_compass[0]}-facing) and keep the "
                   "private rooms / court toward the quieter "
                   "non-street side",
            target_edges=list(ctx.street_edges),
            target_compass=street_compass,
            basis=[street_basis],
            not_claimed=["that the non-street side is quiet; "
                         "no noise data was supplied"]))
    if entrance_edge is None:
        gap("site_strategy_entrance_not_stated",
            "no entrance_edge stated; the street-interface "
            "strategy names the candidate edge(s), it does not "
            "confirm where the door is")
    elif entrance_edge not in ctx.street_edges:
        strategies.append(StrategyEntry(
            id="entrance_off_street", category="resolve_first",
            status="conflict",
            action=f"the stated entrance edge "
                   f"{entrance_edge!r} is not a street edge "
                   f"{list(ctx.street_edges)}: move the entrance "
                   "to a street edge, or state the access "
                   "easement that makes the current edge "
                   "reachable (easements are not modelled)",
            target_edges=[entrance_edge],
            target_compass=[compass_of_edge(
                entrance_edge, ctx.north_offset_deg)],
            basis=[street_basis, _basis(
                "caller.entrance_edge",
                f"entrance_edge={entrance_edge!r}")],
            not_claimed=["legal access rights; none were "
                         "supplied"]))
        gap("entrance_not_on_street",
            f"entrance edge {entrance_edge!r} is not a street "
            f"edge {ctx.street_edges!r}")

    # --- preferred orientation / opening direction ---------------
    preferred = ctx.preferred_main_orientation
    if preferred is None:
        gap("site_strategy_preferred_orientation_not_stated",
            "no preferred_main_orientation stated; no "
            "'south is good' default is assumed (climate and "
            "hemisphere are the caller's call), so opening "
            "direction is argued only from street, view and "
            "neighbour receipts")
    else:
        edges = _closest_edges(ctx, preferred)
        obstructors = [a for a in assessments
                       if a.compass == preferred
                       and a.name in daylight_risk]
        entry = StrategyEntry(
            id=f"main_openings_{preferred.lower()}",
            category="opening_orientation",
            status="conflict" if obstructors else "proposed",
            action=f"face the main rooms' openings toward the "
                   f"caller-stated preferred orientation "
                   f"{preferred} via the {edges} edge(s)"
                   + (f", but neighbour(s) "
                      f"{[a.name for a in obstructors]} obstruct "
                      "that sector: step the upper floors back, "
                      "lift the main rooms, or turn them onto a "
                      "courtyard instead of relying on that "
                      "facade alone"
                      if obstructors else ""),
            target_edges=edges, target_compass=[preferred],
            basis=[_basis(
                "site_context.preferred_main_orientation",
                f"preferred_main_orientation={preferred!r} "
                f"(caller-stated); closest plot edge(s) {edges} "
                f"at north offset {ctx.north_offset_deg:g} deg")]
            + [_basis(
                "neighbor_context",
                f"{a.name}: {a.compass} neighbour {a.height_m:g} "
                f"m tall, {a.gap_m:.1f} m gap, obstruction "
                f"angle {a.obstruction_angle_deg:.0f} deg "
                f"(>= {daylight_angle_warn_deg:g} deg heuristic)")
               for a in obstructors],
            not_claimed=["daylight hours or sun angles; "
                         "frontage direction is not a sunlight "
                         "simulation"])
        strategies.append(entry)
        # Street vs preferred tension / synergy.
        street_bearings = [(_EDGE_BEARING[e]
                            + ctx.north_offset_deg) % 360.0
                           for e in ctx.street_edges]
        diff = min(_bearing_diff(b, _COMPASS_BEARING[preferred])
                   for b in street_bearings)
        if diff >= 112.5:
            strategies.append(StrategyEntry(
                id="street_vs_preferred_split",
                category="opening_orientation", status="conflict",
                action="the street frontage and the preferred "
                       "main-room orientation face away from "
                       "each other: split the parti front/back "
                       "(public rooms and entrance to the "
                       "street, main rooms to the preferred "
                       "side) or organise around a courtyard so "
                       "both claims get a facade",
                target_edges=list(ctx.street_edges) + edges,
                target_compass=street_compass + [preferred],
                basis=[street_basis, _basis(
                    "site_context.preferred_main_orientation",
                    f"preferred {preferred} is {diff:.0f} deg "
                    "from the nearest street-edge bearing")],
                not_claimed=["which claim wins; that weighting "
                             "is the architect's"]))

    # --- neighbours: avoid / resolve -----------------------------
    for a in assessments:
        if a.overlaps_plot:
            strategies.append(StrategyEntry(
                id=f"resolve_overlap_{a.name}",
                category="resolve_first", status="blocked",
                action=f"neighbour {a.name!r} overlaps the "
                       "plot: resolve whether it is an on-site "
                       "actor the scan should have ignored or a "
                       "real encroachment before trusting any "
                       "strategy toward it",
                target_compass=[a.compass],
                basis=[_basis(
                    "neighbor_context",
                    f"{a.name}: bounding box overlaps the plot, "
                    f"compass {a.compass}, height "
                    f"{a.height_m:g} m")],
                not_claimed=["setback or daylight facts for "
                             "this neighbour; hints are "
                             "withheld until the overlap is "
                             "resolved"]))
            continue
        reasons = []
        if a.name in daylight_risk:
            reasons.append(
                f"daylight obstruction risk in the {a.compass} "
                f"sector (angle {a.obstruction_angle_deg:.0f} "
                f"deg >= {daylight_angle_warn_deg:g} deg "
                "heuristic)")
        if a.name in below_min_gap:
            reasons.append(
                f"gap {a.gap_m:.1f} m is below the "
                f"caller-supplied minimum "
                f"{neighbor_min_gap_m:g} m")
        if (not reasons and a.obstruction_angle_deg is not None
                and a.obstruction_angle_deg
                >= daylight_angle_warn_deg):
            reasons.append(
                f"tall/close {a.compass} neighbour (angle "
                f"{a.obstruction_angle_deg:.0f} deg) -- "
                "overlook/privacy pressure even though the "
                "south-sector daylight heuristic does not fire")
        if reasons:
            strategies.append(StrategyEntry(
                id=f"avoid_neighbor_{a.name}", category="avoid",
                status="proposed",
                action=f"buffer the {a.compass} side against "
                       f"{a.name!r}: put service/core/circulation "
                       "toward it, offset or screen openings "
                       "facing it, and step upper floors back "
                       "from that edge instead of opening main "
                       "rooms straight at it",
                target_edges=_closest_edges(ctx, a.compass),
                target_compass=[a.compass],
                basis=[_basis(
                    "neighbor_context",
                    f"{a.name}: {a.compass} neighbour "
                    f"{a.height_m:g} m tall, {a.gap_m:.1f} m "
                    f"gap, obstruction angle "
                    f"{a.obstruction_angle_deg:.0f} deg; "
                    + "; ".join(reasons))],
                not_claimed=["a required step-back distance or "
                             "sunlight hours; quantifying "
                             "either needs data/simulation "
                             "not supplied"]))

    # --- borrowed view -------------------------------------------
    if view_compass is None:
        gap("site_strategy_view_not_stated",
            "no view_compass stated; no borrowed-view strategy "
            "is invented from an empty scan -- open outlook is "
            "not scenery")
    elif neighbors is None:
        strategies.append(StrategyEntry(
            id=f"borrow_view_{view_compass.lower()}_unverified",
            category="borrow_view", status="blocked",
            action=f"a {view_compass} view is stated but the "
                   "surroundings were not scanned: scan the "
                   "neighbours before fixing an axis or openings "
                   "toward it",
            target_edges=_closest_edges(ctx, view_compass),
            target_compass=[view_compass],
            basis=[_basis("caller.view_compass",
                          f"view_compass={view_compass!r}")],
            not_claimed=["that the view is unobstructed; "
                         "nothing was scanned"]))
    else:
        in_sector = [a for a in assessments
                     if a.compass == view_compass
                     and not a.overlaps_plot]
        blockers = [a for a in in_sector
                    if a.obstruction_angle_deg is not None
                    and a.obstruction_angle_deg
                    >= daylight_angle_warn_deg]
        if blockers:
            # Adjacent compass sectors the scan shows clear are
            # the honest alternative axis candidates.
            idx = COMPASS.index(view_compass)
            clear_adjacent = [
                COMPASS[(idx + step) % 8] for step in (-1, 1)
                if not any(a.compass == COMPASS[(idx + step) % 8]
                           and not a.overlaps_plot
                           and a.obstruction_angle_deg is not None
                           and a.obstruction_angle_deg
                           >= daylight_angle_warn_deg
                           for a in assessments)]
            strategies.append(StrategyEntry(
                id=f"borrow_view_{view_compass.lower()}_blocked",
                category="borrow_view", status="conflict",
                action=f"the stated {view_compass} view is "
                       f"blocked by neighbour(s) "
                       f"{[a.name for a in blockers]}: raise the "
                       "main rooms / step the section so the "
                       "opening clears the obstruction, frame "
                       "the view through a courtyard slot"
                       + (f", or swing the axis to the clear "
                          f"adjacent sector(s) {clear_adjacent} "
                          "the scan shows unobstructed"
                          if clear_adjacent else
                          "; no adjacent sector is clear in "
                          "the scan either"),
                target_edges=_closest_edges(ctx, view_compass),
                target_compass=[view_compass] + clear_adjacent,
                basis=[_basis("caller.view_compass",
                              f"view_compass={view_compass!r}")]
                + [_basis(
                    "neighbor_context",
                    f"{a.name}: {a.compass} neighbour "
                    f"{a.height_m:g} m tall, {a.gap_m:.1f} m "
                    f"gap, obstruction angle "
                    f"{a.obstruction_angle_deg:.0f} deg "
                    f"(>= {daylight_angle_warn_deg:g} deg "
                    "heuristic)") for a in blockers],
                not_claimed=["the view content itself; it is "
                             "caller-stated, and clearance "
                             "above the obstruction is not "
                             "computed here"]))
        else:
            nearest = min(in_sector, key=lambda a: a.gap_m,
                          default=None)
            strategies.append(StrategyEntry(
                id=f"borrow_view_{view_compass.lower()}",
                category="borrow_view", status="proposed",
                action=f"borrow the stated {view_compass} view: "
                       "align the main openings / courtyard axis "
                       f"toward the "
                       f"{_closest_edges(ctx, view_compass)} "
                       "edge(s) and keep that sightline free of "
                       "the building's own wings"
                       + (f"; the opening looks over "
                          f"{nearest.name!r} "
                          f"({nearest.height_m:g} m at "
                          f"{nearest.gap_m:.1f} m, angle "
                          f"{nearest.obstruction_angle_deg:.0f} "
                          "deg)"
                          if nearest is not None else
                          f"; no neighbour in that sector "
                          f"within the {neighbor_radius_m:g} m "
                          "scan radius"),
                target_edges=_closest_edges(ctx, view_compass),
                target_compass=[view_compass],
                basis=[_basis("caller.view_compass",
                              f"view_compass={view_compass!r}"),
                       _basis(
                           "neighbor_context",
                           f"scan radius {neighbor_radius_m:g} "
                           f"m; {len(assessments)} neighbour(s) "
                           "assessed, none obstructing the "
                           f"{view_compass} sector at or above "
                           f"{daylight_angle_warn_deg:g} deg")],
                not_claimed=["the view content or anything "
                             "beyond the scan radius; both "
                             "are caller-stated / unscanned"]))

    # --- terrain section -----------------------------------------
    if terrain_drop_m is None:
        gap("site_strategy_terrain_not_supplied",
            "no terrain_drop_m supplied; no slope/terrace "
            "strategy is derived and flat ground is not assumed")
        if terrain_high_edge is not None:
            gap("site_strategy_terrain_high_edge_without_drop",
                f"terrain_high_edge={terrain_high_edge!r} was "
                "given without terrain_drop_m; the direction "
                "is not used on its own")
    else:
        if terrain_drop_m <= _EPS and terrain_high_edge is not None:
            gap("site_strategy_terrain_high_edge_without_drop",
                f"terrain_high_edge={terrain_high_edge!r} with "
                "zero drop is contradictory; the direction is "
                "not used")
            terrain_high_edge = None
        terrain_basis = _basis(
            "caller.terrain",
            f"terrain_drop_m={terrain_drop_m:g}"
            + (f", high edge {terrain_high_edge!r}"
               if terrain_high_edge else
               ", high edge not stated")
            + f"; Parti heuristics: terrace trigger "
              f"{TERRACE_TRIGGER_M:g} m (site-works), slope "
              f"warning {SLOPE_WARN_M:g} m (masterplan)")
        if terrain_drop_m <= TERRACE_TRIGGER_M:
            strategies.append(StrategyEntry(
                id="terrain_single_datum", category="step_back",
                status="proposed",
                action="the stated drop is within the "
                       "single-datum range: one plinth level "
                       "absorbs it, no terracing move is "
                       "needed",
                basis=[terrain_basis],
                not_claimed=["foundation or drainage design; "
                             "not modelled"]))
        else:
            strong = terrain_drop_m > SLOPE_WARN_M
            direction = (
                f"stepping down away from the "
                f"{terrain_high_edge} high edge"
                if terrain_high_edge else
                "but the high edge was not stated, so the "
                "step direction cannot be fixed yet")
            strategies.append(StrategyEntry(
                id="terrain_stepped_section",
                category="step_back",
                status=("proposed" if terrain_high_edge
                        else "blocked"),
                action=("split the section into stepped "
                        "terraces / split levels "
                        if strong else
                        "terrace the section in stepped "
                        "platforms ")
                       + direction
                       + ("; at this drop a single flat "
                          "platform would need major retaining "
                          "works" if strong else
                          "; keep each platform's retaining "
                          "edge on the contour, not across it"),
                target_edges=([terrain_high_edge]
                              if terrain_high_edge else []),
                target_compass=([compass_of_edge(
                    terrain_high_edge, ctx.north_offset_deg)]
                    if terrain_high_edge else []),
                basis=[terrain_basis],
                not_claimed=["earthwork quantities, retaining "
                             "design or a regulation slope "
                             "limit; the thresholds are Parti "
                             "heuristics"]))
            if terrain_high_edge is None:
                gap("site_strategy_terrain_direction_not_stated",
                    "terrain drop stated without "
                    "terrain_high_edge; the stepped-section "
                    "strategy is blocked on direction")

    # Guard the contract: no basis, no strategy.
    for entry in strategies:
        if not entry.basis:
            raise AssertionError(
                f"strategy {entry.id!r} has no basis receipt")
    return result
