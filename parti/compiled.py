"""CompiledGeometry v0 — absolute geometry hand-off (increment 17).

The thin-compiler decision (docs/external-review-evaluation.md,
docs/decisions.md 2026-12-25) splits the system in three: the
semantic BuildingPlan IR is the single source of truth, Python
compiles it deterministically, and the UE PartiCore side only
executes the result — DynamicMesh / ISM / materials / collision /
receipt, never a second rule engine. This module is the middle
step that was missing: the CompiledGeometry document.

What the document contains, and nothing else:

- ``vertices_cm``: absolute vertices already converted through the
  single conversion point (``geometry.to_ue_cm``): UE centimetres,
  x east, y south, z up. The consumer converts nothing.
- ``faces``: polygons (quads, roof triangles) over those vertices,
  each carrying ``kind``, ``semantic_id`` (the IR element it came
  from — wall edge/floor, opening id, room partition line, slab,
  roof facet) and ``material_slot`` (parti.compile.MATERIAL_SLOTS,
  the one slot table). Face order is reversed after the y-flip
  conversion so the right-hand-rule normal stays outward; whether
  UE's triangulator wants that exact winding is an S0 check, named
  in docs/compiled-geometry.md, not assumed here.
- ``metrics`` / ``degradations`` / ``receipt``: counts, area
  conservation for exterior walls, and every place compilation
  could not honour the IR, named. A compile that hides a shortfall
  is the failure mode the receipt contract exists to prevent.

Compilation rules (all here, none on the UE side):

- Exterior walls are boxes of ``wall_thickness_m`` centred on the
  footprint edge line, decomposed around openings into piers, sill
  panels and headers, so net wall face area + opening area equals
  gross wall area exactly (pinned by test). Openings that fall
  outside their wall or overlap a neighbour are named and skipped,
  never clamped into place.
- Windows compile to a glazing box (glass slot), entrance doors to
  a door-leaf box (trim slot) the consumer may hide or animate;
  the opening void itself is the gap in the wall decomposition.
- Stair flights (parti.stair) compile as tread/landing slabs
  inside the placed core, and the slab above a flight is cut
  around the core footprint so the well is real geometry, not a
  stair poking through a floor. Doors serving the core are
  checked against the entry/arrival flight spans and named when
  they straddle or miss.
- Interior partitions are derived from placed-room edges: interior
  edge segments on a shared line are unioned, so two rooms sharing
  a wall compile one partition, not two coincident ones. Interior
  doorways (parti.interior_doors) cut the partition into piers and
  a header with the same area conservation as exterior walls, and
  compile a leaf box (kind ``interior_door_leaf``) the consumer
  may hide or animate; a doorway that does not fit its partition
  interval is named and skipped, never clamped.
- One slab box per storey, top at the floor level; flat roof is a
  slab whose top is the eaves line, gable/hip roofs are sloped
  facets plus gable triangles, ridge along the longer axis exactly
  as parti.massing computes rise — same convention, no re-derivation
  with different numbers.

Honest limits, named in every result: door swing/furniture
clearance and open-plan cased openings are not modelled (every
doorway gets the same leaf); stair stringer, wall-side handrail
and under-stair use are not modelled, and the inner handrail
(increment 33) is stepped per tread rather than sloped; no roof
overhang, no
wall finish layers, no collision proxies (the UE side derives
those from faces, or S0 says otherwise). Rooms no doorway can
reach are named per room by the door layer, not hidden here.
"""
from __future__ import annotations

import math
from dataclasses import asdict, dataclass, field

from .compile import MATERIAL_SLOTS, CompileReceipt
from .geometry import to_ue_cm
from .ir import DOCUMENT_SCHEMA_VERSION, BuildingPlan, Degradation
from .interior_doors import generate_interior_doors
from .massing import MassingParams
from .openings import OpeningKind, WallEdge, generate_openings
from .stair import (StairParams, check_stair_doors, plan_stair,
                    plan_stair_guard)

_EPS = 1e-9

# Slot numbers come from the one table; names resolved here so a
# renumbering there cannot drift from this module.
_SLOT = {name: number for number, name in MATERIAL_SLOTS.items()}


@dataclass
class CompiledParams:
    """Stated thicknesses (metres). Defaults are common ArchViz
    values, argued here rather than buried in geometry code."""
    wall_thickness_m: float = 0.2        # exterior wall
    partition_thickness_m: float = 0.1   # interior partition
    slab_thickness_m: float = 0.2        # floor / flat-roof slab
    glazing_thickness_m: float = 0.02    # window pane box
    door_leaf_thickness_m: float = 0.05  # entrance door leaf box

    def validate(self) -> None:
        for name in ("wall_thickness_m", "partition_thickness_m",
                     "slab_thickness_m", "glazing_thickness_m",
                     "door_leaf_thickness_m"):
            if getattr(self, name) <= 0:
                raise ValueError(f"{name} must be > 0, "
                                 f"got {getattr(self, name)}")


@dataclass
class CompiledFace:
    kind: str            # exterior_wall | partition | slab | roof |
                         # gable | glazing | door_leaf
    semantic_id: str     # IR element this face came from
    material_slot: int   # parti.compile.MATERIAL_SLOTS key
    vertices: list       # indices into CompiledGeometry.vertices_cm


@dataclass
class CompiledMetrics:
    vertex_count: int
    face_count: int
    element_counts: dict          # kind -> face count
    material_slots_used: tuple    # sorted slot numbers present
    bbox_min_cm: tuple
    bbox_max_cm: tuple
    exterior_wall_gross_area_m2: float   # all storeys, before cuts
    exterior_wall_net_area_m2: float     # after opening cuts
    opening_cut_area_m2: float           # gross - net, by construction
    partition_length_m: float            # unioned interior wall length
    interior_door_count: int             # doorway cuts compiled
    stair_flight_count: int              # dog-leg flights compiled
    stair_step_count: int                # tread + landing slabs
    slab_opening_area_m2: float          # stair wells cut in slabs
    partition_gross_area_m2: float       # length x floor height
    partition_net_area_m2: float         # after doorway cuts
    partition_cut_area_m2: float         # gross - net, by construction
    roof_area_m2: float                  # sloped surface compiled
    stair_guard_segment_count: int = 0   # handrail + baluster boxes


@dataclass
class CompiledGeometry:
    """The hand-off document. ``frame``/``units`` are stated in the
    document itself so a consumer never guesses the convention."""
    schema_version: str
    frame: str                    # "ue_cm:x_east,y_south,z_up"
    units: str                    # "cm"
    vertices_cm: list             # list[[x, y, z], ...]
    faces: list                   # list[CompiledFace]
    metrics: CompiledMetrics
    degradations: list = field(default_factory=list)
    receipt: CompileReceipt = None

    def to_dict(self) -> dict:
        return asdict(self)


class _MeshBuilder:
    """Vertex-deduping face accumulator in Parti metres; conversion
    to UE cm happens once, at emission, through to_ue_cm."""

    def __init__(self):
        self._vertices = []       # metre tuples, insertion order
        self._index = {}
        self.faces = []

    def _vertex(self, point_m) -> int:
        key = tuple(round(c, 6) for c in point_m)
        idx = self._index.get(key)
        if idx is None:
            idx = len(self._vertices)
            self._index[key] = idx
            self._vertices.append(key)
        return idx

    def face(self, kind, semantic_id, slot_name, points_m):
        # Points arrive CCW seen from outside (right-hand normal
        # outward) in Parti metres. The y-flip in to_ue_cm is a
        # reflection and would invert that; reversing the ring
        # restores the outward normal in document coordinates.
        indices = [self._vertex(p) for p in reversed(points_m)]
        self.faces.append(CompiledFace(
            kind=kind, semantic_id=semantic_id,
            material_slot=_SLOT[slot_name], vertices=indices))

    def box(self, kind, semantic_id, slot_name,
            x0, y0, z0, x1, y1, z1):
        """Axis-aligned box, six outward faces. Degenerate boxes
        (zero extent on any axis) emit nothing and return False so
        the caller can name the skip instead of shipping a sliver."""
        if x1 - x0 <= _EPS or y1 - y0 <= _EPS or z1 - z0 <= _EPS:
            return False
        c = [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0),
             (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]
        for ring in ((0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4),
                     (2, 3, 7, 6), (0, 4, 7, 3), (1, 2, 6, 5)):
            self.face(kind, semantic_id, slot_name,
                      [c[i] for i in ring])
        return True

    def vertices_cm(self):
        return [list(to_ue_cm(x, y, z)) for x, y, z in self._vertices]


def _resolve(program_or_doc, plan):
    if isinstance(program_or_doc, BuildingPlan):
        doc = program_or_doc
        if doc.plan is None:
            raise ValueError("BuildingPlan has no floor plan yet; "
                             "solve before compiling geometry")
        return doc.program, doc.plan
    if plan is None:
        raise ValueError("pass (program, plan) or a BuildingPlan")
    return program_or_doc, plan


def _wall_box(builder, edge, site, floor, z0, z1, along0, along1,
              thickness, semantic_id):
    """One exterior-wall box segment. ``along`` is the Opening
    offset convention: x on north/south walls, y on east/west."""
    t = thickness / 2.0
    if edge is WallEdge.SOUTH:
        box = (along0, -t, z0, along1, t, z1)
    elif edge is WallEdge.NORTH:
        box = (along0, site.depth_m - t, z0, along1,
               site.depth_m + t, z1)
    elif edge is WallEdge.WEST:
        box = (-t, along0, z0, t, along1, z1)
    else:  # EAST
        box = (site.width_m - t, along0, z0, site.width_m + t,
               along1, z1)
    return builder.box("exterior_wall", semantic_id, "primary_wall",
                       *box)


def _opening_box(builder, opening, site, z_base, thickness,
                 kind, slot_name):
    t = thickness / 2.0
    a0 = opening.offset_m
    a1 = opening.offset_m + opening.width_m
    z0 = z_base + opening.sill_m
    z1 = z0 + opening.height_m
    if opening.edge is WallEdge.SOUTH:
        box = (a0, -t, z0, a1, t, z1)
    elif opening.edge is WallEdge.NORTH:
        box = (a0, site.depth_m - t, z0, a1, site.depth_m + t, z1)
    elif opening.edge is WallEdge.WEST:
        box = (-t, a0, z0, t, a1, z1)
    else:
        box = (site.width_m - t, a0, z0, site.width_m + t, a1, z1)
    return builder.box(kind, opening.id, slot_name, *box)


def _compile_exterior_walls(builder, program, plan, openings,
                            params, degradations):
    """Returns (gross_area, net_area, cut_area) in m2 of wall face."""
    site = program.site
    floor_h = site.floor_height_m
    gross = net = cut = 0.0
    by_wall = {}
    for opening in openings:
        by_wall.setdefault((opening.floor, opening.edge),
                           []).append(opening)
    for floor in plan.floors:
        z_base = floor * floor_h
        for edge in (WallEdge.SOUTH, WallEdge.NORTH,
                     WallEdge.WEST, WallEdge.EAST):
            length = site.width_m if edge in (WallEdge.SOUTH,
                                              WallEdge.NORTH) \
                else site.depth_m
            gross += length * floor_h
            wall_id = f"wall:{edge.value}:f{floor}"
            wall_openings = sorted(
                by_wall.get((floor, edge), []),
                key=lambda o: o.offset_m)
            accepted = []
            cursor_end = 0.0
            for opening in wall_openings:
                a0, a1 = opening.offset_m, \
                    opening.offset_m + opening.width_m
                top = opening.sill_m + opening.height_m
                if a0 < -_EPS or a1 > length + _EPS or \
                        opening.sill_m < -_EPS or top > floor_h + _EPS \
                        or opening.width_m <= _EPS \
                        or opening.height_m <= _EPS:
                    degradations.append(Degradation(
                        "capability_gap", opening.id,
                        f"opening {opening.id} does not fit its "
                        f"{edge.value} wall on floor {floor} "
                        f"(along {a0:.2f}..{a1:.2f} of {length:.2f} m, "
                        f"top {top:.2f} of {floor_h:.2f} m); skipped, "
                        "not clamped into place"))
                    continue
                if a0 < cursor_end - _EPS:
                    degradations.append(Degradation(
                        "capability_gap", opening.id,
                        f"opening {opening.id} overlaps the previous "
                        f"opening on the {edge.value} wall floor "
                        f"{floor}; skipped, wall compiled without it"))
                    continue
                cursor_end = a1
                accepted.append(opening)
            # Piers between openings, sill below, header above: the
            # decomposition whose areas sum back to gross - cut.
            along = 0.0
            for opening in accepted:
                a0 = opening.offset_m
                a1 = a0 + opening.width_m
                if a0 > along + _EPS:
                    _wall_box(builder, edge, site, floor, z_base,
                              z_base + floor_h, along, a0,
                              params.wall_thickness_m, wall_id)
                    net += (a0 - along) * floor_h
                if opening.sill_m > _EPS:
                    _wall_box(builder, edge, site, floor, z_base,
                              z_base + opening.sill_m, a0, a1,
                              params.wall_thickness_m, wall_id)
                    net += opening.width_m * opening.sill_m
                header = floor_h - (opening.sill_m + opening.height_m)
                if header > _EPS:
                    _wall_box(builder, edge, site, floor,
                              z_base + opening.sill_m
                              + opening.height_m,
                              z_base + floor_h, a0, a1,
                              params.wall_thickness_m, wall_id)
                    net += opening.width_m * header
                cut += opening.width_m * opening.height_m
                along = a1
                if opening.kind is OpeningKind.WINDOW:
                    _opening_box(builder, opening, site, z_base,
                                 params.glazing_thickness_m,
                                 "glazing", "glass")
                else:
                    _opening_box(builder, opening, site, z_base,
                                 params.door_leaf_thickness_m,
                                 "door_leaf", "trim")
            if along < length - _EPS:
                _wall_box(builder, edge, site, floor, z_base,
                          z_base + floor_h, along, length,
                          params.wall_thickness_m, wall_id)
                net += (length - along) * floor_h
    return gross, net, cut


def _compile_partitions(builder, program, plan, params, doors,
                        degradations):
    """Interior partitions from room edges, unioned per line so a
    shared wall compiles once, cut around interior doorways.
    Returns (total_length_m, gross_area, net_area, cut_area,
    doors_compiled)."""
    site = program.site
    floor_h = site.floor_height_m
    # (floor, orientation, line_coord) -> [(start, end), ...]
    lines = {}
    for room in plan.rooms:
        edges = (
            ("v", room.x, room.y, room.y + room.d),
            ("v", room.x + room.w, room.y, room.y + room.d),
            ("h", room.y, room.x, room.x + room.w),
            ("h", room.y + room.d, room.x, room.x + room.w),
        )
        for orient, coord, start, end in edges:
            on_boundary = (
                (orient == "v" and (coord < _EPS
                                    or coord > site.width_m - _EPS))
                or (orient == "h" and (coord < _EPS
                                       or coord > site.depth_m - _EPS)))
            if on_boundary:
                continue  # exterior wall already compiled
            lines.setdefault((room.floor, orient, round(coord, 6)),
                             []).append((start, end))
    cuts = {}
    for door in doors:
        key = (door.floor, door.orientation, round(door.coord, 6))
        cuts.setdefault(key, []).append(door)
    total_length = gross = net = cut = 0.0
    compiled_doors = 0
    t = params.partition_thickness_m / 2.0
    leaf_t = params.door_leaf_thickness_m / 2.0
    for (floor, orient, coord), intervals in sorted(lines.items()):
        merged = []
        for start, end in sorted(intervals):
            if merged and start <= merged[-1][1] + _EPS:
                merged[-1] = (merged[-1][0], max(merged[-1][1], end))
            else:
                merged.append((start, end))
        z0, z1 = floor * floor_h, (floor + 1) * floor_h
        line_doors = sorted(cuts.pop((floor, orient, coord), []),
                            key=lambda d: d.offset_m)
        matched = set()
        for start, end in merged:
            if end - start <= _EPS:
                continue
            total_length += end - start
            gross += (end - start) * floor_h
            base_id = (f"partition:{orient}{coord:.2f}"
                       f":f{floor}:{start:.2f}-{end:.2f}")
            here = [d for d in line_doors
                    if start - _EPS <= d.offset_m
                    and d.offset_m + d.width_m <= end + _EPS]
            matched.update(d.id for d in here)
            accepted = []
            cursor_end = start
            for door in here:
                if door.offset_m < cursor_end - _EPS or \
                        door.height_m >= floor_h - _EPS or \
                        door.width_m <= _EPS or door.height_m <= _EPS:
                    degradations.append(Degradation(
                        "capability_gap", door.id,
                        f"doorway {door.id} does not fit partition "
                        f"{base_id} (along {door.offset_m:.2f}.."
                        f"{door.offset_m + door.width_m:.2f}, height "
                        f"{door.height_m:.2f} of {floor_h:.2f} m) or "
                        "overlaps the previous doorway; skipped, "
                        "partition compiled solid there"))
                    continue
                cursor_end = door.offset_m + door.width_m
                accepted.append(door)

            def piece(a, b, za, zb, suffix):
                if b - a <= _EPS or zb - za <= _EPS:
                    return 0.0
                if orient == "v":
                    box = (coord - t, a, za, coord + t, b, zb)
                else:
                    box = (a, coord - t, za, b, coord + t, zb)
                if builder.box("partition", base_id + suffix,
                               "primary_wall", *box):
                    return (b - a) * (zb - za)
                return 0.0

            if not accepted:
                net += piece(start, end, z0, z1, "")
                continue
            along = start
            for i, door in enumerate(accepted):
                a0 = door.offset_m
                a1 = a0 + door.width_m
                net += piece(along, a0, z0, z1, f":p{i}")
                net += piece(a0, a1, z0 + door.height_m, z1,
                             f":h{i}")
                cut += door.width_m * door.height_m
                compiled_doors += 1
                if orient == "v":
                    leaf = (coord - leaf_t, a0, z0,
                            coord + leaf_t, a1, z0 + door.height_m)
                else:
                    leaf = (a0, coord - leaf_t, z0,
                            a1, coord + leaf_t, z0 + door.height_m)
                builder.box("interior_door_leaf", door.id, "trim",
                            *leaf)
                along = a1
            net += piece(along, end, z0, z1,
                         f":p{len(accepted)}")
        for door in line_doors:
            if door.id not in matched:
                degradations.append(Degradation(
                    "capability_gap", door.id,
                    f"doorway {door.id} at along "
                    f"{door.offset_m:.2f}.."
                    f"{door.offset_m + door.width_m:.2f} falls "
                    f"outside every partition interval on line "
                    f"{orient}{coord:.2f} floor {floor}; skipped, "
                    "not clamped into place"))
    # Doors whose partition line does not exist in the plan at all
    # (stale/hand-made input) are named, not dropped.
    for key, leftover in sorted(cuts.items()):
        for door in leftover:
            degradations.append(Degradation(
                "capability_gap", door.id,
                f"doorway {door.id} names partition line "
                f"{key[1]}{key[2]:.2f} on floor {key[0]}, which no "
                "placed room edge produces; skipped"))
    return total_length, gross, net, cut, compiled_doors


def _compile_roof(builder, program, plan, params, massing_params):
    """Sloped facets + gable triangles; rise and ridge direction
    follow parti.massing._roof_geometry exactly. Returns the
    compiled sloped roof area m2 (gable triangles excluded — they
    are wall, and massing counts them as wall too)."""
    site = program.site
    w, d = site.width_m, site.depth_m
    floors = max(plan.floors) + 1
    eaves = floors * site.floor_height_m
    if massing_params.roof == "flat":
        builder.box("roof", "roof:flat", "roof_surface",
                    0.0, 0.0, eaves - params.slab_thickness_m,
                    w, d, eaves)
        return w * d
    pitch = math.radians(massing_params.roof_pitch_deg)
    span = min(w, d)
    rise = (span / 2.0) * math.tan(pitch)
    ridge_z = eaves + rise
    area = 0.0

    def facet(semantic_id, points, kind="roof", slot="roof_surface"):
        nonlocal area
        builder.face(kind, semantic_id, slot, points)
        if kind == "roof":
            # Fan triangulation area in metres.
            p0 = points[0]
            for i in range(1, len(points) - 1):
                a = [points[i][k] - p0[k] for k in range(3)]
                b = [points[i + 1][k] - p0[k] for k in range(3)]
                cross = (a[1] * b[2] - a[2] * b[1],
                         a[2] * b[0] - a[0] * b[2],
                         a[0] * b[1] - a[1] * b[0])
                area += 0.5 * math.sqrt(sum(c * c for c in cross))

    if massing_params.roof == "gable":
        if w >= d:  # ridge east-west, gables east/west
            r0, r1 = (0.0, d / 2.0, ridge_z), (w, d / 2.0, ridge_z)
            facet("roof:south", [(0, 0, eaves), (w, 0, eaves), r1, r0])
            facet("roof:north", [(w, d, eaves), (0, d, eaves), r0, r1])
            facet("gable:west", [(0, d, eaves), (0, 0, eaves), r0],
                  kind="gable", slot="primary_wall")
            facet("gable:east", [(w, 0, eaves), (w, d, eaves), r1],
                  kind="gable", slot="primary_wall")
        else:       # ridge north-south, gables north/south
            r0, r1 = (w / 2.0, 0.0, ridge_z), (w / 2.0, d, ridge_z)
            facet("roof:east", [(w, 0, eaves), (w, d, eaves), r1, r0])
            facet("roof:west", [(0, d, eaves), (0, 0, eaves), r0, r1])
            facet("gable:south", [(0, 0, eaves), (w, 0, eaves), r0],
                  kind="gable", slot="primary_wall")
            facet("gable:north", [(w, d, eaves), (0, d, eaves), r1],
                  kind="gable", slot="primary_wall")
        return area
    # Hip: ridge segment inset span/2 from each short end; a square
    # footprint degenerates to a pyramid point, still four facets.
    inset = span / 2.0
    if w >= d:
        r0 = (inset, d / 2.0, ridge_z)
        r1 = (w - inset, d / 2.0, ridge_z)
    else:
        r0 = (w / 2.0, inset, ridge_z)
        r1 = (w / 2.0, d - inset, ridge_z)
    corners = [(0, 0, eaves), (w, 0, eaves), (w, d, eaves),
               (0, d, eaves)]
    # Each eaves edge faces the nearer ridge end(s): long edges get
    # trapezoids, short edges triangles (quad with a repeated ridge
    # point collapses to a triangle when r0 == r1, square plan).
    if w >= d:
        facet("roof:south", [corners[0], corners[1], r1, r0])
        facet("roof:east", [corners[1], corners[2], r1])
        facet("roof:north", [corners[2], corners[3], r0, r1])
        facet("roof:west", [corners[3], corners[0], r0])
    else:
        facet("roof:south", [corners[0], corners[1], r0])
        facet("roof:east", [corners[1], corners[2], r1, r0])
        facet("roof:north", [corners[2], corners[3], r1])
        facet("roof:west", [corners[3], corners[0], r0, r1])
    return area


def _compile_stairs(builder, program, plan, params, stair_params,
                    interior_doors, degradations):
    """Dog-leg flights inside placed stair cores, one per storey
    pair. Returns (flights_by_floor_from, step_count,
    well_rects_by_floor) where well_rects are the core footprints
    the slab above must be cut around. A core with no storey above
    or below, misaligned cores, and flights that do not fit are
    named and skipped — the core still compiles as partitions."""
    site = program.site
    cores = {}
    for room in plan.rooms:
        if room.use.value == "stair":
            cores.setdefault(room.floor, room)
    flights = {}
    wells = {}
    step_count = 0
    guard_count = 0
    for floor in sorted(cores):
        core = cores[floor]
        above = cores.get(floor + 1)
        if above is None:
            if floor - 1 not in cores:
                degradations.append(Degradation(
                    "capability_gap", f"compiled:stair:{core.id}",
                    f"stair core {core.id} on floor {floor} has no "
                    "core on the floor above or below; no flight "
                    "compiled, the reservation stands empty"))
            continue
        if (abs(above.x - core.x) > 1e-6
                or abs(above.y - core.y) > 1e-6
                or abs(above.w - core.w) > 1e-6
                or abs(above.d - core.d) > 1e-6):
            degradations.append(Degradation(
                "capability_gap", f"compiled:stair:{core.id}",
                f"stair cores {core.id} (floor {floor}) and "
                f"{above.id} (floor {floor + 1}) are not aligned; "
                "no flight compiled between them"))
            continue
        flight, findings = plan_stair(core, site.floor_height_m,
                                      stair_params)
        degradations.extend(findings)
        if flight is None:
            continue
        flights[floor] = flight
        wells[floor + 1] = (core.x, core.y,
                            core.x + core.w, core.y + core.d)
        z_base = floor * site.floor_height_m
        thickness = stair_params.step_thickness_m
        for step in flight.steps:
            kind = "stair_landing" if step.flight == 0 \
                else "stair_step"
            semantic = (f"stair:{core.id}:f{floor}"
                        f":flight{step.flight}:{step.index}")
            if builder.box(kind, semantic, "slab",
                           step.x, step.y,
                           z_base + step.z_top_m - thickness,
                           step.x + step.w, step.y + step.d,
                           z_base + step.z_top_m):
                step_count += 1
        # Guard v0 (increment 33): inner-edge handrail + balusters,
        # trim slot, stepped per tread (boxes only in this document).
        segments, guard_findings = plan_stair_guard(
            flight, core, stair_params)
        degradations.extend(guard_findings)
        for seg in segments:
            semantic = (f"stair:{core.id}:f{floor}"
                        f":guard:flight{seg.flight}"
                        f":{seg.kind}:{seg.index}")
            if builder.box(f"stair_{seg.kind}", semantic, "trim",
                           seg.x, seg.y, z_base + seg.z_bottom_m,
                           seg.x + seg.w, seg.y + seg.d,
                           z_base + seg.z_top_m):
                guard_count += 1
    if flights:
        degradations.extend(check_stair_doors(
            cores, flights, interior_doors))
        degradations.append(Degradation(
            "capability_gap", "compiled:stair_detail",
            "stair stringer, wall-side handrail and under-stair "
            "use are not modelled; the inner handrail is stepped "
            "per tread (axis-aligned boxes), not a sloped rail, "
            "and the landing edge carries no guard beyond its "
            "one-riser drop"))
    return flights, step_count, wells, guard_count


def _compile_slab(builder, site, floor, thickness, well):
    """One storey slab, cut around the stair well rect when given.
    Returns the opening area cut (m2). Pieces keep the slab
    semantic id with a piece suffix so provenance survives."""
    z_top = floor * site.floor_height_m
    z0 = z_top - thickness
    w, d = site.width_m, site.depth_m
    if well is None:
        builder.box("slab", f"slab:f{floor}", "slab",
                    0.0, 0.0, z0, w, d, z_top)
        return 0.0
    x0 = min(max(well[0], 0.0), w)
    y0 = min(max(well[1], 0.0), d)
    x1 = min(max(well[2], 0.0), w)
    y1 = min(max(well[3], 0.0), d)
    pieces = [(0.0, 0.0, x0, d), (x1, 0.0, w, d),
              (x0, 0.0, x1, y0), (x0, y1, x1, d)]
    emitted = 0
    for px0, py0, px1, py1 in pieces:
        if builder.box("slab", f"slab:f{floor}:p{emitted}", "slab",
                       px0, py0, z0, px1, py1, z_top):
            emitted += 1
    return max(0.0, x1 - x0) * max(0.0, y1 - y0)



def compile_geometry(program_or_doc, plan=None, openings=None,
                     interior_doors=None,
                     params: CompiledParams = None,
                     massing_params: MassingParams = None,
                     stair_params: StairParams = None,
                     generation: int = 0) -> CompiledGeometry:
    """Compile a solved plan (+ openings and interior doors;
    generated when not given) into the absolute-geometry document. Deterministic: same input,
    byte-identical dict. ``generation`` feeds the compile receipt's
    stale-result guard on the consumer side."""
    program, plan = _resolve(program_or_doc, plan)
    params = params or CompiledParams()
    params.validate()
    # MassingParams validates itself in __post_init__.
    massing_params = massing_params or MassingParams()
    stair_params = stair_params or StairParams()
    stair_params.validate()
    site = program.site
    degradations = []
    if openings is None:
        result = generate_openings(program, plan)
        openings = result.openings
        degradations.extend(result.degradations)
    if not plan.rooms:
        degradations.append(Degradation(
            "capability_gap", "compiled",
            "plan has no placed rooms; envelope/slabs/roof compiled "
            "from the footprint only, no partitions"))

    if interior_doors is None:
        door_result = generate_interior_doors(program, plan)
        interior_doors = door_result.doors
        degradations.extend(door_result.degradations)
    elif not interior_doors and len(plan.rooms) > 1:
        degradations.append(Degradation(
            "capability_gap", "compiled:interior_doors",
            "caller supplied no interior doors; partitions compile "
            "solid (no doorway cuts)"))

    builder = _MeshBuilder()
    gross, net, cut = _compile_exterior_walls(
        builder, program, plan, openings, params, degradations)
    (partition_length, partition_gross, partition_net,
     partition_cut, door_count) = _compile_partitions(
        builder, program, plan, params, interior_doors,
        degradations)
    flights, stair_step_count, wells, guard_count = _compile_stairs(
        builder, program, plan, params, stair_params,
        interior_doors, degradations)
    slab_opening_area = 0.0
    for floor in plan.floors:
        slab_opening_area += _compile_slab(
            builder, site, floor, params.slab_thickness_m,
            wells.get(floor))
    roof_area = _compile_roof(builder, program, plan, params,
                              massing_params)

    if door_count:
        degradations.append(Degradation(
            "capability_gap", "compiled:door_swing",
            "door swing and furniture clearance are not checked, "
            "and open-plan pairs get the same leaf as a bedroom "
            "door; cased openings are not modelled"))
    degradations.append(Degradation(
        "capability_gap", "compiled:finishes",
        "no roof overhang, wall finish layers or collision proxies "
        "in v0; faces are the structural envelope only"))

    vertices_cm = builder.vertices_cm()
    element_counts = {}
    for face in builder.faces:
        element_counts[face.kind] = element_counts.get(face.kind, 0) + 1
    slots_used = tuple(sorted({f.material_slot
                               for f in builder.faces}))
    if vertices_cm:
        bbox_min = tuple(min(v[k] for v in vertices_cm)
                         for k in range(3))
        bbox_max = tuple(max(v[k] for v in vertices_cm)
                         for k in range(3))
    else:
        bbox_min = bbox_max = (0.0, 0.0, 0.0)
    metrics = CompiledMetrics(
        vertex_count=len(vertices_cm),
        face_count=len(builder.faces),
        element_counts=element_counts,
        material_slots_used=slots_used,
        bbox_min_cm=bbox_min, bbox_max_cm=bbox_max,
        exterior_wall_gross_area_m2=gross,
        exterior_wall_net_area_m2=net,
        opening_cut_area_m2=cut,
        partition_length_m=partition_length,
        interior_door_count=door_count,
        stair_flight_count=len(flights),
        stair_step_count=stair_step_count,
        slab_opening_area_m2=slab_opening_area,
        partition_gross_area_m2=partition_gross,
        partition_net_area_m2=partition_net,
        partition_cut_area_m2=partition_cut,
        roof_area_m2=roof_area,
        stair_guard_segment_count=guard_count)
    receipt = CompileReceipt(
        generation=generation,
        degradations=list(degradations),
        element_counts=dict(element_counts),
        material_slots_bound=slots_used,
        data_source="inline")
    return CompiledGeometry(
        schema_version=DOCUMENT_SCHEMA_VERSION,
        frame="ue_cm:x_east,y_south,z_up",
        units="cm",
        vertices_cm=vertices_cm,
        faces=builder.faces,
        metrics=metrics,
        degradations=degradations,
        receipt=receipt)


# Face kinds the compiler can emit. The consumer rejects anything
# else by name instead of guessing a material or dropping the face.
COMPILED_FACE_KINDS = frozenset({
    "exterior_wall", "partition", "slab", "roof", "gable",
    "glazing", "door_leaf", "interior_door_leaf",
    "stair_step", "stair_landing",
    "stair_handrail", "stair_baluster",   # increment 33 guard
})

_FRAME = "ue_cm:x_east,y_south,z_up"


def _is_number(value) -> bool:
    return (isinstance(value, (int, float))
            and not isinstance(value, bool)
            and math.isfinite(value))


def validate_compiled_document(doc) -> list:
    """Consumer-side check of a CompiledGeometry document (plain
    dict, as received over JSON). This is the contract the UE
    PartiCore side implements at S0/S1: every defect is a named
    Degradation, nothing is clamped, dropped or defaulted silently.
    An empty list means the document is exactly what
    compile_geometry promises: stated frame/units, deduplicated
    finite vertices, faces over known kinds/slots with in-range
    non-degenerate polygons, and metrics that recount to the same
    numbers. It does not re-derive design rules (openings, roof,
    style) — that stays Python's single source."""
    findings = []

    def name(element_id, message):
        findings.append(Degradation(
            "invalid_document", element_id, message))

    if not isinstance(doc, dict):
        return [Degradation(
            "invalid_document", "compiled_document",
            f"document is {type(doc).__name__}, not an object")]
    if doc.get("schema_version") != DOCUMENT_SCHEMA_VERSION:
        name("compiled_document:schema_version",
             f"schema_version {doc.get('schema_version')!r} != "
             f"{DOCUMENT_SCHEMA_VERSION!r}; consumer must not guess "
             "at a document version it does not speak")
    if doc.get("frame") != _FRAME:
        name("compiled_document:frame",
             f"frame {doc.get('frame')!r} != {_FRAME!r}; axis "
             "convention unstated or different — converting anyway "
             "would mirror the building silently")
    if doc.get("units") != "cm":
        name("compiled_document:units",
             f"units {doc.get('units')!r} != 'cm'")

    vertices = doc.get("vertices_cm")
    if not isinstance(vertices, list):
        name("compiled_document:vertices_cm",
             "vertices_cm missing or not a list")
        vertices = []
    seen = {}
    clean_vertices = []
    for i, vertex in enumerate(vertices):
        if (not isinstance(vertex, (list, tuple))
                or len(vertex) != 3
                or not all(_is_number(c) for c in vertex)):
            name(f"compiled_document:vertex[{i}]",
                 f"vertex {vertex!r} is not three finite numbers")
            clean_vertices.append(None)
            continue
        key = tuple(vertex)
        if key in seen:
            name(f"compiled_document:vertex[{i}]",
                 f"vertex duplicates vertex[{seen[key]}] "
                 f"{list(key)}; document promises deduplication")
        else:
            seen[key] = i
        clean_vertices.append(key)

    faces = doc.get("faces")
    if not isinstance(faces, list):
        name("compiled_document:faces", "faces missing or not a list")
        faces = []
    element_counts = {}
    slots_used = set()
    for i, face in enumerate(faces):
        where = f"compiled_document:face[{i}]"
        if not isinstance(face, dict):
            name(where, f"face is {type(face).__name__}, not an object")
            continue
        kind = face.get("kind")
        if kind not in COMPILED_FACE_KINDS:
            name(where, f"unknown face kind {kind!r}; consumer "
                        "must not guess its material or drop it")
        else:
            element_counts[kind] = element_counts.get(kind, 0) + 1
        if not isinstance(face.get("semantic_id"), str) \
                or not face["semantic_id"]:
            name(where, "semantic_id missing or empty; face cannot "
                        "be traced back to its IR element")
        slot = face.get("material_slot")
        if slot not in MATERIAL_SLOTS:
            name(where, f"material_slot {slot!r} not in the slot "
                        f"table {sorted(MATERIAL_SLOTS)}")
        else:
            slots_used.add(slot)
        indices = face.get("vertices")
        if not isinstance(indices, list) or len(indices) < 3:
            name(where, "face has fewer than 3 vertex indices")
            continue
        bad = [j for j in indices
               if not isinstance(j, int) or isinstance(j, bool)
               or not 0 <= j < len(vertices)]
        if bad:
            name(where, f"vertex indices out of range: {bad} "
                        f"(vertex_count {len(vertices)})")
            continue
        if len(set(indices)) != len(indices):
            name(where, f"repeated vertex index in {indices}")
            continue
        points = [clean_vertices[j] for j in indices]
        if any(p is None for p in points):
            continue  # already named at the vertex
        # Newell area: zero means collinear/coincident polygon.
        nx = ny = nz = 0.0
        for a, b in zip(points, points[1:] + points[:1]):
            nx += (a[1] - b[1]) * (a[2] + b[2])
            ny += (a[2] - b[2]) * (a[0] + b[0])
            nz += (a[0] - b[0]) * (a[1] + b[1])
        if math.sqrt(nx * nx + ny * ny + nz * nz) / 2.0 <= 1e-6:
            name(where, "degenerate face: polygon area ~0 cm2")

    metrics = doc.get("metrics")
    if not isinstance(metrics, dict):
        name("compiled_document:metrics",
             "metrics missing or not an object; consumer cannot "
             "cross-check what it received")
    else:
        def recount(field, actual):
            stated = metrics.get(field)
            if isinstance(stated, tuple):
                stated = list(stated)
            if stated != actual:
                name(f"compiled_document:metrics.{field}",
                     f"metrics.{field} {metrics.get(field)!r} != "
                     f"recounted {actual!r}")
        recount("vertex_count", len(vertices))
        recount("face_count", len(faces))
        recount("element_counts", element_counts)
        recount("material_slots_used", sorted(slots_used))
        solid = [v for v in clean_vertices if v is not None]
        if solid:
            for field, actual in (
                    ("bbox_min_cm",
                     [min(v[k] for v in solid) for k in range(3)]),
                    ("bbox_max_cm",
                     [max(v[k] for v in solid) for k in range(3)])):
                stated = metrics.get(field)
                if (not isinstance(stated, (list, tuple))
                        or len(stated) != 3
                        or any(not _is_number(s)
                               or abs(s - a) > 1e-6
                               for s, a in zip(stated, actual))):
                    name(f"compiled_document:metrics.{field}",
                         f"metrics.{field} {stated!r} != "
                         f"recounted {actual!r}")
    if not isinstance(doc.get("degradations"), list):
        name("compiled_document:degradations",
             "degradations missing; a compile that cannot state "
             "its shortfalls must not render as clean")
    if not isinstance(doc.get("receipt"), dict):
        name("compiled_document:receipt",
             "receipt missing; generation/data-source provenance "
             "unstated")
    return findings
