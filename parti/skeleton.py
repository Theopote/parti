"""Semantic Skeleton v0 — the style-invariant building logic, derived.

Adopted 2026-12-24 from an external concept review (Style DNA schema +
Semantic Skeleton, see docs/style-dna.md): between the solved plan and
any style translation sits a de-stylised, lightweight-BIM skeleton —
levels, structural grid axes, spatial zones, envelope segments with
semantic labels (orientation / adjacent zone / facade hierarchy) and
semantic anchors (where an entrance or window zone belongs, without
dictating the exact door/window). Style DNA compiles *against* this
skeleton; switching style never rewrites it.

v0 derives the skeleton deterministically from a solved BuildingPlan.
Honest limits, stated not hidden:

- zones and slabs are rectangles (the solver's guillotine tiling);
  arbitrary polygons, atrium voids, double-height spaces and
  cantilevers are named capability gaps when requested through
  ``SkeletonRequests``, never faked;
- the grid is the set of room-boundary axes plus perimeter column
  positions referenced by ``grid_ref`` (topological reference, so a
  future grid stretch moves columns with it) — it is a coordination
  grid, not a structural design; no load claim is made;
- site environmental vectors (best view / noise) are ``None`` unless
  supplied: Parti does not invent site facts. Access edge comes from
  the program; north is +y by IR convention.

Units/coordinate contract (adopted from the source concept): metres,
x east / y north / z up, origin at site SW corner, ground floor
level z=0. The UE backend converts at its boundary only: x100 to
centimetres and y-flip for UE's left-handed Y axis — conversion lives
in exactly one place, never sprinkled through the core.

Dirty-flag contract: every segment carries a content hash;
``diff_skeletons`` returns the segment ids whose hash changed, which
is the local-recompile set for a backend. Unchanged segments must not
be regenerated.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field

from .ir import BuildingPlan, Degradation, RoomUse
from .openings import WallEdge, exterior_segments

FACADE_HIERARCHIES = ("primary", "secondary", "service")
DAYLIGHT_PRIORITIES = ("high", "diffused_only", "none")
PRIVACY_LEVELS = ("public", "semi_private", "private", "service")

# Room use -> (daylight priority, privacy). Storage/WC/bath are the
# "solid wall" zones of the source concept; meeting/study want
# diffused light (glare control), which is what activates shading.
_USE_SEMANTICS = {
    RoomUse.LIVING: ("high", "semi_private"),
    RoomUse.DINING: ("high", "semi_private"),
    RoomUse.CAFE_SEATING: ("high", "public"),
    RoomUse.OFFICE: ("high", "semi_private"),
    RoomUse.BEDROOM: ("high", "private"),
    RoomUse.KITCHEN: ("high", "service"),
    RoomUse.MEETING: ("diffused_only", "semi_private"),
    RoomUse.STUDY: ("diffused_only", "private"),
    RoomUse.COUNTER: ("diffused_only", "public"),
    RoomUse.ENTRY: ("diffused_only", "public"),
    RoomUse.PANTRY: ("diffused_only", "semi_private"),
    RoomUse.CORRIDOR: ("none", "public"),
    RoomUse.STAIR: ("none", "public"),
    RoomUse.BATHROOM: ("none", "private"),
    RoomUse.WC: ("none", "private"),
    RoomUse.STORAGE: ("none", "service"),
    RoomUse.UTILITY: ("none", "service"),
}
_SERVICE_USES = (RoomUse.STORAGE, RoomUse.UTILITY, RoomUse.WC,
                 RoomUse.BATHROOM, RoomUse.STAIR)


@dataclass(frozen=True)
class SiteSemantics:
    north_vector: tuple = (0.0, 1.0)     # IR convention: +y is north
    ground_elevation_m: float = 0.0
    access_edge: str = "south"           # from Program.site
    best_view_edge: str = None           # None = unknown, not invented
    noise_edge: str = None


@dataclass(frozen=True)
class Level:
    index: int
    elevation_m: float                   # finished floor level, z-up
    floor_height_m: float
    slab_thickness_m: float = 0.2        # nominal, coordination only


@dataclass(frozen=True)
class Column:
    grid_ref: str                        # e.g. "C3" = grid_x[2] x grid_y[3]... see derive
    x_m: float
    y_m: float
    is_corner: bool = False
    load_bearing: bool = True            # coordination assumption, stated


@dataclass(frozen=True)
class Core:
    id: str
    footprint: tuple                     # (x, y, w, d) metres
    floors: tuple


@dataclass(frozen=True)
class SpatialZone:
    id: str
    use: str
    floor: int
    polygon: tuple                       # rectangle corners (x, y), CCW
    daylight_priority: str               # high | diffused_only | none
    privacy_level: str
    double_height: bool = False


@dataclass(frozen=True)
class SemanticAnchor:
    """Where something belongs, not what it looks like: an entrance or
    window zone on a segment, positioned by u (0..1 along segment)
    with minimum clear size. Style decides the actual door/window."""
    kind: str                            # entrance | window_zone
    u_position: float                    # 0..1 along the segment
    min_width_m: float
    min_height_m: float


@dataclass(frozen=True)
class EnvelopeSegment:
    id: str
    edge: str                            # north|south|east|west
    floor: int
    start_m: float                       # along-wall offset (openings convention)
    end_m: float
    height_m: float
    adjacent_zone: str                   # room id behind this wall
    adjacent_use: str
    facade_hierarchy: str                # primary|secondary|service
    structural_bay_span_m: float         # segment length (bay it spans)
    daylight_priority: str
    anchors: tuple = ()                  # tuple[SemanticAnchor]
    content_hash: str = ""

    @property
    def length_m(self) -> float:
        return self.end_m - self.start_m

    @property
    def area_m2(self) -> float:
        return self.length_m * self.height_m


@dataclass(frozen=True)
class Slab:
    floor: int
    boundary: tuple                      # rectangle corners (x, y)
    voids: tuple = ()                    # atrium voids: none in v0
    cantilever_edges: tuple = ()         # none in v0 (see requests)


@dataclass(frozen=True)
class RoofZone:
    role: str = "roof"                   # roof | terrace (terrace: gap v0)
    max_ridge_height_m: float = None     # None = no limit supplied


@dataclass
class SkeletonRequests:
    """Skeleton features a program/style may ask for that v0 cannot
    derive. Requesting one yields a named capability gap, not silence."""
    double_height_zones: tuple = ()
    atrium_voids: bool = False
    cantilever_edges: tuple = ()
    terrace_roof: bool = False


@dataclass
class SemanticSkeleton:
    site: SiteSemantics
    levels: list
    grid_x_m: list                       # structural axes, metres from origin
    grid_y_m: list
    columns: list
    cores: list
    zones: list
    envelope_segments: list
    slabs: list
    roof_zone: RoofZone = field(default_factory=RoofZone)
    degradations: list = field(default_factory=list)

    def segment(self, seg_id: str):
        return next((s for s in self.envelope_segments
                     if s.id == seg_id), None)


def _hash_segment(seg: EnvelopeSegment) -> str:
    payload = {
        "edge": seg.edge, "floor": seg.floor,
        "start": round(seg.start_m, 4), "end": round(seg.end_m, 4),
        "height": round(seg.height_m, 4), "zone": seg.adjacent_zone,
        "use": seg.adjacent_use, "hierarchy": seg.facade_hierarchy,
        "daylight": seg.daylight_priority,
        "anchors": [(a.kind, round(a.u_position, 4), a.min_width_m,
                     a.min_height_m) for a in seg.anchors],
    }
    return hashlib.sha256(
        json.dumps(payload, sort_keys=True).encode()).hexdigest()[:16]


def _hierarchy(edge: str, use: RoomUse, entrance_edge: str) -> str:
    if use in _SERVICE_USES:
        return "service"
    if edge == entrance_edge:
        return "primary"
    return "secondary"


def derive_skeleton(doc: BuildingPlan, requests: SkeletonRequests = None,
                    site_semantics: SiteSemantics = None,
                    max_ridge_height_m: float = None) -> SemanticSkeleton:
    """Derive the semantic skeleton from a solved BuildingPlan.

    Deterministic; mutates nothing. Envelope segments are the exterior
    wall pieces per room/floor, labelled with orientation, adjacent
    zone/use, facade hierarchy and daylight priority, carrying
    semantic anchors (entrance on the access-edge entry/corridor
    segment, window zone on every daylight segment)."""
    if doc.plan is None:
        raise ValueError("BuildingPlan has no floor plan yet; solve first")
    program, plan = doc.program, doc.plan
    site = program.site
    requests = requests or SkeletonRequests()
    degradations = []

    for zone_id in requests.double_height_zones:
        degradations.append(Degradation(
            "capability_gap", zone_id,
            "double-height zone requested; solver/massing v0 stack "
            "uniform floors, no double-height void"))
    if requests.atrium_voids:
        degradations.append(Degradation(
            "capability_gap", "slabs",
            "atrium slab voids requested; slabs are solid rectangles "
            "in v0"))
    for edge in requests.cantilever_edges:
        degradations.append(Degradation(
            "capability_gap", f"cantilever_{edge}",
            "cantilever edge requested (requires support expression); "
            "multi-box massing can measure it, but skeleton "
            "slabs/segments do not carry cantilever geometry"))
    if requests.terrace_roof:
        degradations.append(Degradation(
            "capability_gap", "roof_zone",
            "terrace roof zone requested; roof is a single zone in v0"))

    floors = plan.floors
    levels = [Level(index=f, elevation_m=f * site.floor_height_m,
                    floor_height_m=site.floor_height_m) for f in floors]

    # Coordination grid: room-boundary axes. Columns sit on perimeter
    # grid intersections and reference the grid topologically
    # (grid_ref "x{i}y{j}"), so stretching an axis moves its columns.
    grid_x = sorted({0.0, site.width_m} |
                    {round(r.x, 4) for r in plan.rooms} |
                    {round(r.x + r.w, 4) for r in plan.rooms})
    grid_y = sorted({0.0, site.depth_m} |
                    {round(r.y, 4) for r in plan.rooms} |
                    {round(r.y + r.d, 4) for r in plan.rooms})
    columns = []
    for i, x in enumerate(grid_x):
        for j, y in enumerate(grid_y):
            on_perimeter = (x in (grid_x[0], grid_x[-1])
                            or y in (grid_y[0], grid_y[-1]))
            if not on_perimeter:
                continue
            columns.append(Column(
                grid_ref=f"x{i}y{j}", x_m=x, y_m=y,
                is_corner=(x in (grid_x[0], grid_x[-1])
                           and y in (grid_y[0], grid_y[-1]))))

    cores = []
    stair_rooms = [r for r in plan.rooms if r.use == RoomUse.STAIR]
    if stair_rooms:
        r0 = stair_rooms[0]
        cores.append(Core(
            id="stair_core", footprint=(r0.x, r0.y, r0.w, r0.d),
            floors=tuple(sorted({r.floor for r in stair_rooms}))))

    req_by_id = {r.id: r for r in program.rooms}
    zones, segments = [], []
    for room in plan.rooms:
        daylight, privacy = _USE_SEMANTICS.get(
            room.use, ("none", "service"))
        req = req_by_id.get(room.id)
        if req is not None and not req.needs_daylight:
            daylight = "none"
        zones.append(SpatialZone(
            id=room.id, use=room.use.value, floor=room.floor,
            polygon=((room.x, room.y), (room.x + room.w, room.y),
                     (room.x + room.w, room.y + room.d),
                     (room.x, room.y + room.d)),
            daylight_priority=daylight, privacy_level=privacy,
            double_height=room.id in requests.double_height_zones))
        for edge, start, end in exterior_segments(room, site):
            anchors = []
            if daylight != "none":
                anchors.append(SemanticAnchor(
                    kind="window_zone", u_position=0.5,
                    min_width_m=0.9, min_height_m=1.2))
            if edge.value == site.entrance_edge and room.floor == 0 \
                    and room.use in (RoomUse.ENTRY, RoomUse.CORRIDOR):
                anchors.append(SemanticAnchor(
                    kind="entrance", u_position=0.5,
                    min_width_m=1.0, min_height_m=2.1))
            seg = EnvelopeSegment(
                id=f"{room.id}_{edge.value}_f{room.floor}",
                edge=edge.value, floor=room.floor,
                start_m=start, end_m=end,
                height_m=site.floor_height_m,
                adjacent_zone=room.id, adjacent_use=room.use.value,
                facade_hierarchy=_hierarchy(edge.value, room.use,
                                            site.entrance_edge),
                structural_bay_span_m=end - start,
                daylight_priority=daylight, anchors=tuple(anchors))
            segments.append(EnvelopeSegment(
                **{**seg.__dict__, "content_hash": _hash_segment(seg)}))

    slabs = [Slab(floor=f, boundary=((0.0, 0.0), (site.width_m, 0.0),
                                     (site.width_m, site.depth_m),
                                     (0.0, site.depth_m)))
             for f in floors]
    semantics = site_semantics or SiteSemantics(
        access_edge=site.entrance_edge)
    return SemanticSkeleton(
        site=semantics, levels=levels, grid_x_m=grid_x, grid_y_m=grid_y,
        columns=columns, cores=cores, zones=zones,
        envelope_segments=segments, slabs=slabs,
        roof_zone=RoofZone(max_ridge_height_m=max_ridge_height_m),
        degradations=degradations)


def segment_endpoints_m(seg: EnvelopeSegment, width_m: float,
                        depth_m: float) -> tuple:
    """World endpoints (x, y) of an envelope segment, ordered so the
    wall-local frame U (start->end), V (up), W = U x V has W pointing
    OUTWARD on every edge. That ordering is CCW around the footprint
    viewed from above: south W->E, east S->N, north E->W, west N->S.

    The start_m/end_m offsets keep the openings convention (always
    increasing along +x/+y); under that convention alone U x V points
    outward only on south/east and inward on north/west, so a builder
    that trusts endpoint order would extrude north/west walls into
    the building. Exporters must use these endpoints, not raw
    offsets. Pinned by tests/test_ue_skeleton.py."""
    s, e = seg.start_m, seg.end_m
    if seg.edge == "south":
        return (s, 0.0), (e, 0.0)
    if seg.edge == "east":
        return (width_m, s), (width_m, e)
    if seg.edge == "north":
        return (e, depth_m), (s, depth_m)
    if seg.edge == "west":
        return (0.0, e), (0.0, s)
    raise ValueError(f"unknown edge {seg.edge!r}")


def outward_normal(edge: str) -> tuple:
    """Unit outward normal (x, y) per edge, IR convention."""
    return {"south": (0.0, -1.0), "north": (0.0, 1.0),
            "west": (-1.0, 0.0), "east": (1.0, 0.0)}[edge]


def diff_skeletons(before: SemanticSkeleton,
                   after: SemanticSkeleton) -> list:
    """Dirty set: segment ids added, removed, or hash-changed between
    two skeletons. A backend recompiles exactly these, nothing else."""
    old = {s.id: s.content_hash for s in before.envelope_segments}
    new = {s.id: s.content_hash for s in after.envelope_segments}
    return sorted(sid for sid in set(old) | set(new)
                  if old.get(sid) != new.get(sid))
