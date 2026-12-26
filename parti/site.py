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
does not move geometry. Neighbouring buildings are assessed separately by
assess_neighbor_context (WP-3, bounding-box geometry only);
slope, easements and view corridors are not modelled here. Frontage is wall length, not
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


# --- WP-3: neighbouring-building context (increment 59) -------------
# UE scans StaticMeshActor bounds within 30 m of the plot and sends
# axis-aligned boxes in plot coordinates (+x east, +y north, origin
# plot SW, z relative to the plot origin datum). This layer turns
# those boxes into a receipt: bearing/compass, rect-to-rect gap,
# height and a geometric obstruction angle. It is NOT a sunlight
# simulation (no date/time/latitude/shadow casting) and invents no
# setback regulation: the daylight hint is a named heuristic
# (south-sector neighbour whose obstruction angle passes a stated
# threshold), and a minimum-gap check runs only when the caller
# supplies min_gap_m. Borrowed: context-mass / obstruction-angle
# practice from urban-design site analysis (adopted as geometry);
# rejected: presenting an angle as a daylight-hours result.

@dataclass
class NeighborBuilding:
    """One existing building beside the plot, as an axis-aligned
    bounding box in plot coordinates. A rotated building arrives as
    its AABB, so gap/height are bounds, not exact facade facts."""
    name: str
    min_x_m: float
    min_y_m: float
    max_x_m: float
    max_y_m: float
    height_m: float
    base_z_m: float = 0.0

    def __post_init__(self):
        if not isinstance(self.name, str) or not self.name.strip():
            raise ValueError(f"neighbor name must be non-empty, "
                             f"got {self.name!r}")
        for f in ("min_x_m", "min_y_m", "max_x_m", "max_y_m",
                  "height_m", "base_z_m"):
            v = getattr(self, f)
            if not math.isfinite(v):
                raise ValueError(f"neighbor {self.name!r} {f} must "
                                 f"be finite, got {v!r}")
        if self.max_x_m <= self.min_x_m or self.max_y_m <= self.min_y_m:
            raise ValueError(
                f"neighbor {self.name!r} bounds must have positive "
                f"extent, got x [{self.min_x_m}, {self.max_x_m}] "
                f"y [{self.min_y_m}, {self.max_y_m}]")
        if self.height_m <= 0:
            raise ValueError(f"neighbor {self.name!r} height_m "
                             f"must be > 0, got {self.height_m!r}")

    @property
    def top_z_m(self) -> float:
        return self.base_z_m + self.height_m


@dataclass
class NeighborAssessment:
    name: str
    bearing_deg: float        # true bearing plot centre -> neighbour
    compass: str
    gap_m: float              # rect-to-rect distance to the plot
    overlaps_plot: bool
    height_m: float
    top_z_m: float
    obstruction_angle_deg: Optional[float]  # None when gap == 0
    hints: list = field(default_factory=list)


@dataclass
class NeighborContextResult:
    radius_m: float
    assessments: list = field(default_factory=list)
    excluded_beyond_radius: list = field(default_factory=list)
    degradations: list = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "radius_m": self.radius_m,
            "neighbor_count": len(self.assessments),
            "neighbors": [
                {"name": a.name, "bearing_deg": round(a.bearing_deg, 1),
                 "compass": a.compass, "gap_m": round(a.gap_m, 2),
                 "overlaps_plot": a.overlaps_plot,
                 "height_m": a.height_m, "top_z_m": a.top_z_m,
                 "obstruction_angle_deg": (
                     None if a.obstruction_angle_deg is None
                     else round(a.obstruction_angle_deg, 1)),
                 "hints": list(a.hints)}
                for a in self.assessments],
            "excluded_beyond_radius": list(self.excluded_beyond_radius),
            "degradations": [
                {"kind": d.kind, "element_id": d.element_id,
                 "detail": d.detail} for d in self.degradations],
            "method": ("bounding-box geometry only: bearing, gap and "
                       "obstruction angle; not a sunlight/shadow "
                       "simulation and not a setback regulation"),
        }


def assess_neighbor_context(plot_width_m: float, plot_depth_m: float,
                            neighbors, north_offset_deg: float = 0.0,
                            radius_m: float = 30.0,
                            min_gap_m: Optional[float] = None,
                            daylight_angle_warn_deg: float = 35.0
                            ) -> NeighborContextResult:
    """Assess scanned neighbours against the plot rectangle
    [0, plot_width] x [0, plot_depth]. Pure; reports, never moves
    geometry. An empty neighbour list is a stated scan result
    (none found), distinct from not scanning at all."""
    for name, v in (("plot_width_m", plot_width_m),
                    ("plot_depth_m", plot_depth_m),
                    ("radius_m", radius_m)):
        if not math.isfinite(v) or v <= 0:
            raise ValueError(f"{name} must be > 0, got {v!r}")
    if not math.isfinite(north_offset_deg) \
            or not -180.0 < north_offset_deg <= 180.0:
        raise ValueError("north_offset_deg must lie in (-180, 180], "
                         f"got {north_offset_deg!r}")
    if min_gap_m is not None and (not math.isfinite(min_gap_m)
                                  or min_gap_m < 0):
        raise ValueError(f"min_gap_m must be >= 0 or None, "
                         f"got {min_gap_m!r}")
    if not 0 < daylight_angle_warn_deg < 90:
        raise ValueError("daylight_angle_warn_deg must lie in "
                         f"(0, 90), got {daylight_angle_warn_deg!r}")
    neighbors = list(neighbors)
    names = [n.name for n in neighbors]
    if len(set(names)) != len(names):
        raise ValueError(f"neighbor names must be unique, got {names!r}")

    result = NeighborContextResult(radius_m=radius_m)
    cx, cy = plot_width_m / 2.0, plot_depth_m / 2.0
    for n in neighbors:
        dx = max(-n.max_x_m, n.min_x_m - plot_width_m, 0.0)
        dy = max(-n.max_y_m, n.min_y_m - plot_depth_m, 0.0)
        gap = math.hypot(dx, dy)
        overlaps = (n.min_x_m < plot_width_m and n.max_x_m > 0
                    and n.min_y_m < plot_depth_m and n.max_y_m > 0)
        if gap > radius_m and not overlaps:
            result.excluded_beyond_radius.append(n.name)
            continue
        ncx = (n.min_x_m + n.max_x_m) / 2.0
        ncy = (n.min_y_m + n.max_y_m) / 2.0
        bearing = (math.degrees(math.atan2(ncx - cx, ncy - cy))
                   + north_offset_deg) % 360.0
        compass = COMPASS[int((bearing + 22.5) // 45.0) % 8]
        angle = None
        if gap > _EPS:
            angle = math.degrees(math.atan2(max(n.top_z_m, 0.0), gap))
        hints = []
        if overlaps:
            result.degradations.append(Degradation(
                "neighbor_overlaps_plot", n.name,
                f"neighbour {n.name!r} bounding box overlaps the "
                f"plot (x [{n.min_x_m:.1f}, {n.max_x_m:.1f}], "
                f"y [{n.min_y_m:.1f}, {n.max_y_m:.1f}] on a "
                f"{plot_width_m:.1f} x {plot_depth_m:.1f} m plot); "
                "it may be an on-site actor the scan should have "
                "ignored, or a real encroachment — resolve before "
                "trusting setback/daylight hints for it"))
            hints.append("overlaps the plot; hints withheld until "
                         "the overlap is resolved")
        else:
            # South sector in true bearing: where a tall neighbour
            # can shade the plot in the northern-hemisphere reading
            # the caller opted into by supplying north_offset; the
            # hint names the heuristic instead of claiming sun hours.
            if 112.5 <= bearing <= 247.5 and angle is not None \
                    and angle >= daylight_angle_warn_deg:
                hints.append(
                    f"daylight: {compass} neighbour {n.height_m:.1f} m "
                    f"tall at {gap:.1f} m gap subtends a "
                    f"{angle:.0f} deg obstruction angle (>= "
                    f"{daylight_angle_warn_deg:.0f} deg heuristic); "
                    "expect south-side shading risk — geometric "
                    "hint only, not a sunlight simulation")
                result.degradations.append(Degradation(
                    "neighbor_daylight_obstruction_risk", n.name,
                    hints[-1]))
            if min_gap_m is not None and gap < min_gap_m:
                hints.append(
                    f"setback: gap {gap:.1f} m is below the "
                    f"caller-supplied minimum {min_gap_m:.1f} m")
                result.degradations.append(Degradation(
                    "neighbor_gap_below_minimum", n.name, hints[-1]))
            if not hints:
                hints.append(
                    f"{compass} neighbour {n.height_m:.1f} m tall, "
                    f"{gap:.1f} m gap; no daylight/setback hint "
                    "triggered under the stated thresholds")
        result.assessments.append(NeighborAssessment(
            name=n.name, bearing_deg=bearing, compass=compass,
            gap_m=gap, overlaps_plot=overlaps, height_m=n.height_m,
            top_z_m=n.top_z_m, obstruction_angle_deg=angle,
            hints=hints))
    return result
