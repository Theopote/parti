"""SiteContext IR v0 — typed site facts, plot/footprint split.

Until now ``ir.Site`` conflated plot and footprint: the solver tiles
the whole rectangle, so coverage was 1.0 by construction and there
was nowhere to state a setback, a street edge, or where true north
actually is (massing v0 named this as its honest limit). This module
is the typed place for those facts and the evaluation that reads
them:

- plot rectangle + per-edge setbacks -> buildable envelope rect;
- street edges (a corner plot has two) vs the program's entrance
  edge, checked against each other and against where the entry
  room actually landed;
- ``north_offset_deg``: how far plot-north is rotated clockwise
  from true north, so an edge's compass orientation is computed,
  not assumed from its name;
- main-room frontage: exterior wall length of the principal rooms
  (living / cafe seating / office) per edge and per compass point,
  with an opt-in preferred orientation that reports by name when
  the main rooms get none of it.

Degradation speaks, as everywhere in Parti. No context supplied ->
one is defaulted from ``ir.Site`` (plot == footprint, zero
setbacks, street == entrance edge) and the receipt says so
(``site_context_defaulted``) instead of letting coverage 1.0 pass
as a measured fact. Limits are opt-in: Parti has no zoning data,
so it invents no default setback or coverage cap.

Honest limits (v0): rectangular plot only; the footprint is the
solver's rectangle, assumed placed at the envelope's south-west
offset — the solver does not yet choose a footprint inside the
envelope, shrink to fit setbacks, or rotate to north. This layer
evaluates and names the gap (``footprint_exceeds_envelope``); it
does not move geometry. Neighbouring buildings, slope, easements
and view corridors are not modelled. Frontage is wall length, not
daylight simulation; preferred orientation is the caller's call
(climate/hemisphere), never a built-in "south is good" claim.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Optional

from .ir import BuildingPlan, Degradation, FloorPlan, RoomUse, Site

EDGES = ("south", "north", "east", "west")
COMPASS = ("N", "NE", "E", "SE", "S", "SW", "W", "NW")
# Bearing (deg clockwise from true north) of each edge's outward
# normal when plot-north == true north.
_EDGE_BEARING = {"north": 0.0, "east": 90.0, "south": 180.0,
                 "west": 270.0}
_MAIN_USES = (RoomUse.LIVING, RoomUse.CAFE_SEATING, RoomUse.OFFICE)
_EPS = 0.01          # m, extent tolerance (matches PlacedRoom.touches)


@dataclass
class Setbacks:
    """Minimum distance from each plot edge to the footprint, m.
    Zero is a stated fact (build to the line), not a missing value."""
    south: float = 0.0
    north: float = 0.0
    east: float = 0.0
    west: float = 0.0

    def __post_init__(self):
        for edge in EDGES:
            v = getattr(self, edge)
            if not math.isfinite(v) or v < 0:
                raise ValueError(f"setback {edge} must be a finite "
                                 f"number >= 0, got {v!r}")


@dataclass
class SiteContext:
    """Typed site facts. The plot is what you own; the footprint is
    what the solver tiles (``ir.Site``); the envelope is where the
    footprint is allowed to sit. All three are different numbers
    and this type keeps them apart."""
    plot_width_m: float              # east-west, plot-local
    plot_depth_m: float              # north-south, plot-local
    setbacks: Setbacks = field(default_factory=Setbacks)
    street_edges: tuple = ("south",)  # edges facing a street
    north_offset_deg: float = 0.0    # plot-north clockwise from true
                                     # north, (-180, 180]
    preferred_main_orientation: Optional[str] = None  # COMPASS label
    max_coverage: Optional[float] = None  # footprint / plot, (0, 1]

    def __post_init__(self):
        for name in ("plot_width_m", "plot_depth_m"):
            v = getattr(self, name)
            if not math.isfinite(v) or v <= 0:
                raise ValueError(f"{name} must be > 0, got {v!r}")
        edges = tuple(self.street_edges)
        if not edges:
            raise ValueError("street_edges must name at least one "
                             "edge; a landlocked plot is a fact to "
                             "state, not an empty tuple to guess at")
        bad = [e for e in edges if e not in EDGES]
        if bad:
            raise ValueError(f"street_edges must be drawn from "
                             f"{EDGES}, got {bad!r}")
        if len(set(edges)) != len(edges):
            raise ValueError(f"street_edges has duplicates: "
                             f"{edges!r}")
        self.street_edges = edges
        if not math.isfinite(self.north_offset_deg) \
                or not -180.0 < self.north_offset_deg <= 180.0:
            raise ValueError("north_offset_deg must lie in "
                             f"(-180, 180], got "
                             f"{self.north_offset_deg!r}; normalise "
                             "at the boundary, not silently here")
        if self.preferred_main_orientation is not None \
                and self.preferred_main_orientation not in COMPASS:
            raise ValueError("preferred_main_orientation must be "
                             f"one of {COMPASS} or None, got "
                             f"{self.preferred_main_orientation!r}")
        if self.max_coverage is not None \
                and not 0 < self.max_coverage <= 1:
            raise ValueError("max_coverage must lie in (0, 1], got "
                             f"{self.max_coverage!r}")

    @property
    def plot_area_m2(self) -> float:
        return self.plot_width_m * self.plot_depth_m

    @classmethod
    def from_site(cls, site: Site) -> "SiteContext":
        """The pre-SiteContext world, stated plainly: plot ==
        footprint, no setbacks, street == entrance edge."""
        return cls(plot_width_m=site.width_m,
                   plot_depth_m=site.depth_m,
                   street_edges=(site.entrance_edge,))


@dataclass
class EnvelopeRect:
    """Buildable envelope in plot coordinates (origin plot SW).
    ``w``/``d`` may be <= 0 when setbacks consume the plot; that is
    reported by evaluation, not clamped away here."""
    x: float
    y: float
    w: float
    d: float

    @property
    def area_m2(self) -> float:
        return max(self.w, 0.0) * max(self.d, 0.0)


def buildable_envelope(ctx: SiteContext) -> EnvelopeRect:
    sb = ctx.setbacks
    return EnvelopeRect(
        x=sb.west, y=sb.south,
        w=ctx.plot_width_m - sb.west - sb.east,
        d=ctx.plot_depth_m - sb.south - sb.north)


def compass_of_edge(edge: str, north_offset_deg: float = 0.0) -> str:
    """Compass point an edge's outward normal faces, given how far
    plot-north is rotated from true north. Bucketed to 8 winds;
    the exact bearing is the caller's if they need finer."""
    if edge not in EDGES:
        raise ValueError(f"edge must be one of {EDGES}, got {edge!r}")
    bearing = (_EDGE_BEARING[edge] + north_offset_deg) % 360.0
    return COMPASS[int((bearing + 22.5) // 45.0) % 8]


@dataclass
class SiteMetrics:
    plot_area_m2: float
    envelope: EnvelopeRect
    envelope_area_m2: float
    footprint_area_m2: float         # solver rectangle (ir.Site)
    coverage: float                  # footprint / plot
    open_area_m2: float              # plot - footprint (yard etc.)
    street_frontage_m: float         # plot edge length on streets
    footprint_street_frontage_m: float  # footprint wall facing street
    main_room_frontage_m: dict       # edge -> exterior wall of main
                                     # rooms, all floors
    main_room_compass_frontage_m: dict  # compass -> same, rotated
    preferred_frontage_share: Optional[float]  # None: not asked, or
                                     # main rooms have no exterior
                                     # wall at all (named, not 0.0)
    entrance_on_street: bool         # entrance edge is a street edge


@dataclass
class SiteResult:
    context: SiteContext
    metrics: SiteMetrics
    degradations: list = field(default_factory=list)
    defaulted: bool = False          # context was derived, not given


def _resolve(program_or_doc, plan):
    if isinstance(program_or_doc, BuildingPlan):
        doc = program_or_doc
        if doc.plan is None:
            raise ValueError("BuildingPlan has no floor plan yet; "
                             "solve before evaluating the site")
        return doc.program, doc.plan
    if plan is None:
        raise ValueError("pass (program, plan) or a BuildingPlan")
    return program_or_doc, plan


def _edge_length(edge: str, w: float, d: float) -> float:
    return w if edge in ("south", "north") else d


def _main_frontage(plan: FloorPlan, site: Site) -> dict:
    frontage = {edge: 0.0 for edge in EDGES}
    for r in plan.rooms:
        if r.use not in _MAIN_USES:
            continue
        if r.y <= _EPS:
            frontage["south"] += r.w
        if r.y + r.d >= site.depth_m - _EPS:
            frontage["north"] += r.w
        if r.x <= _EPS:
            frontage["west"] += r.d
        if r.x + r.w >= site.width_m - _EPS:
            frontage["east"] += r.d
    return frontage


def evaluate_site(program_or_doc, plan: FloorPlan = None,
                  context: SiteContext = None) -> SiteResult:
    """Evaluate a solved plan against typed site facts. Pure: same
    plan and context, same result. Reports; never moves geometry."""
    program, plan = _resolve(program_or_doc, plan)
    site = program.site
    defaulted = context is None
    ctx = context or SiteContext.from_site(site)
    degradations = []
    if defaulted:
        degradations.append(Degradation(
            "site_context_defaulted", "site",
            "no SiteContext supplied; plot assumed equal to the "
            "footprint with zero setbacks and street on the "
            f"{site.entrance_edge} entrance edge, so coverage is "
            "1.0 by construction, not measured"))

    envelope = buildable_envelope(ctx)
    if envelope.w <= _EPS or envelope.d <= _EPS:
        degradations.append(Degradation(
            "buildable_envelope_empty", "site",
            f"setbacks leave a {envelope.w:.2f} x {envelope.d:.2f} "
            f"m envelope on a {ctx.plot_width_m:.2f} x "
            f"{ctx.plot_depth_m:.2f} m plot; nothing can be built "
            "inside it"))
    elif site.width_m > envelope.w + _EPS \
            or site.depth_m > envelope.d + _EPS:
        degradations.append(Degradation(
            "footprint_exceeds_envelope", "site",
            f"footprint {site.width_m:.2f} x {site.depth_m:.2f} m "
            f"does not fit the {envelope.w:.2f} x {envelope.d:.2f} "
            "m buildable envelope; the solver does not shrink to "
            "setbacks yet, so shrink the program site or relax "
            "the setbacks"))

    footprint_area = site.area_m2
    coverage = footprint_area / ctx.plot_area_m2
    if ctx.max_coverage is not None and coverage > ctx.max_coverage:
        degradations.append(Degradation(
            "coverage_exceeded", "site",
            f"site coverage {coverage:.2f} exceeds limit "
            f"{ctx.max_coverage:.2f} (footprint "
            f"{footprint_area:.1f} m2 on a {ctx.plot_area_m2:.1f} "
            "m2 plot)"))

    entrance_on_street = site.entrance_edge in ctx.street_edges
    if not entrance_on_street:
        degradations.append(Degradation(
            "entrance_not_on_street", "site",
            f"entrance edge {site.entrance_edge!r} is not a street "
            f"edge {ctx.street_edges!r}; the front door would open "
            "onto a neighbour or a yard, not the street"))
    # Entry room placement is only judged when the program has one;
    # open-plan types (cafe seating) enter through a main room and
    # the openings layer owns the door check there.
    entry_rooms = [r for r in plan.rooms
                   if r.use is RoomUse.ENTRY and r.floor == 0]
    if entry_rooms and entrance_on_street:
        edge = site.entrance_edge
        def touches_entrance(r):
            return {"south": r.y <= _EPS,
                    "north": r.y + r.d >= site.depth_m - _EPS,
                    "west": r.x <= _EPS,
                    "east": r.x + r.w >= site.width_m - _EPS}[edge]
        # Arrival may be corridor-mediated: a corridor strip on
        # the entrance edge that the entry room opens onto is a
        # working arrival sequence, not a miss.
        corridors = [r for r in plan.rooms
                     if r.use is RoomUse.CORRIDOR and r.floor == 0
                     and touches_entrance(r)]
        arrives = any(touches_entrance(r) for r in entry_rooms) \
            or any(r.touches(c) for r in entry_rooms
                   for c in corridors)
        if not arrives:
            degradations.append(Degradation(
                "entrance_room_off_street", entry_rooms[0].id,
                f"no ground-floor entry room touches the {edge} "
                "entrance edge or a corridor on it; arriving at "
                "the street frontage does not reach the entry"))

    frontage = _main_frontage(plan, site)
    compass_frontage = {point: 0.0 for point in COMPASS}
    for edge, length in frontage.items():
        compass_frontage[compass_of_edge(
            edge, ctx.north_offset_deg)] += length
    preferred_share = None
    if ctx.preferred_main_orientation is not None:
        total = sum(frontage.values())
        if total <= _EPS:
            degradations.append(Degradation(
                "main_room_frontage_missed", "site",
                "main rooms have no exterior wall at all, so the "
                f"preferred {ctx.preferred_main_orientation} "
                "orientation gets no frontage"))
        else:
            preferred_share = (compass_frontage[
                ctx.preferred_main_orientation] / total)
            if preferred_share <= 0.0:
                degradations.append(Degradation(
                    "main_room_frontage_missed", "site",
                    "main rooms get no "
                    f"{ctx.preferred_main_orientation}-facing "
                    f"frontage (frontage by compass: "
                    + ", ".join(
                        f"{k} {v:.1f} m" for k, v in
                        compass_frontage.items() if v > _EPS)
                    + f"; north offset {ctx.north_offset_deg:.0f} "
                    "deg)"))

    metrics = SiteMetrics(
        plot_area_m2=ctx.plot_area_m2,
        envelope=envelope,
        envelope_area_m2=envelope.area_m2,
        footprint_area_m2=footprint_area,
        coverage=coverage,
        open_area_m2=ctx.plot_area_m2 - footprint_area,
        street_frontage_m=sum(
            _edge_length(e, ctx.plot_width_m, ctx.plot_depth_m)
            for e in ctx.street_edges),
        footprint_street_frontage_m=sum(
            _edge_length(e, site.width_m, site.depth_m)
            for e in ctx.street_edges),
        main_room_frontage_m=frontage,
        main_room_compass_frontage_m=compass_frontage,
        preferred_frontage_share=preferred_share,
        entrance_on_street=entrance_on_street)
    return SiteResult(context=ctx, metrics=metrics,
                      degradations=degradations, defaulted=defaulted)
