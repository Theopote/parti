"""Multi-box massing v0 — podium/tower, setback, cantilever, atrium.

Massing v0 (``parti.massing``) derives one box from the solved plan.
This layer represents the volume as a stack of axis-aligned boxes
minus axis-aligned voids, which is enough to state the three moves
the queue named:

- **setback / podium-tower**: an upper box inset from the one below
  (the exposed ring is measured as terrace area);
- **cantilever**: an upper box shifted so part of its underside has
  nothing under it (unsupported area and support ratio per box);
- **atrium**: a void carved through boxes (removed volume, atrium
  floor and walls in the envelope; a void roofed over by solid
  above is named ``enclosed_void``, not sold as a daylit atrium).

Metrics are exact for rectilinear geometry, not sampled: all box and
void edges form a coordinate-compression grid, each cell is solid
iff it lies in some solid box and in no void, and volume / floor
plates / exposed faces are summed over cells. Overlapping solid
boxes therefore never double-count volume — but the overlap is
still named (``box_overlap``), because two boxes claiming the same
space is a modelling error even when the union is well-defined.

Degradation speaks, as everywhere in Parti: floating or disconnected
mass, voids that remove nothing, boxes reaching beyond an optional
footprint limit, support below an opt-in minimum. Support itself is
always reported per box in the metrics; a cantilever is a design
move, not a defect, so it is only a degradation when it crosses a
limit the caller set (Parti ships no structural defaults — the
structure layer's back-span ratio check stays the coordination
tool, and it still does not reshape the plan).

Honest limits (v0): axis-aligned boxes only (no L/T plans beyond
what box unions make, no rotated or sloped volumes, flat tops — a
pitched roof over a multi-box stack is not composed yet); uniform
floor height; wall thickness ignored, as in massing v0. This layer
evaluates a stated stack; it does not reshape solved rooms to fit
the boxes, and the receipt must not be read as claiming it does.
Envelope excludes ground-contact faces at z=0 (same convention as
massing v0) but includes terraces, cantilever soffits and atrium
walls/floor. Form factor is a geometry proxy, not energy simulation.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Optional

from .ir import Degradation

_EPS = 1e-9
_AREA_EPS = 0.01        # m2, below this an overlap/gap is rounding


def _check_rect(owner: str, x, y, w, d, base_floor, floors):
    for name, v in (("x_m", x), ("y_m", y), ("w_m", w), ("d_m", d)):
        if isinstance(v, bool) or not isinstance(v, (int, float)) \
                or not math.isfinite(v):
            raise ValueError(f"{owner} {name} must be a finite number, "
                             f"got {v!r}")
    if w <= 0 or d <= 0:
        raise ValueError(f"{owner} w_m/d_m must be > 0, got {w} x {d}")
    for name, v, lo in (("base_floor", base_floor, 0),
                        ("floors", floors, 1)):
        if not isinstance(v, int) or isinstance(v, bool) or v < lo:
            raise ValueError(f"{owner} {name} must be an int >= {lo}, "
                             f"got {v!r}")


@dataclass(frozen=True)
class BoxSpec:
    """One solid box. ``x_m``/``y_m`` is the south-west corner in
    plan coordinates (x east, y north, as rooms); the box occupies
    floors ``base_floor .. base_floor + floors - 1``."""
    id: str
    x_m: float
    y_m: float
    w_m: float
    d_m: float
    base_floor: int = 0
    floors: int = 1

    def __post_init__(self):
        if not isinstance(self.id, str) or not self.id:
            raise ValueError("box id must be a non-empty string")
        _check_rect(f"box {self.id!r}", self.x_m, self.y_m, self.w_m,
                    self.d_m, self.base_floor, self.floors)

    @property
    def top_floor(self) -> int:
        """First floor above the box."""
        return self.base_floor + self.floors

    @property
    def plate_area_m2(self) -> float:
        return self.w_m * self.d_m


@dataclass(frozen=True)
class VoidSpec:
    """One carved void (atrium, light well, double-height space)."""
    id: str
    x_m: float
    y_m: float
    w_m: float
    d_m: float
    base_floor: int = 0
    floors: int = 1

    def __post_init__(self):
        if not isinstance(self.id, str) or not self.id:
            raise ValueError("void id must be a non-empty string")
        _check_rect(f"void {self.id!r}", self.x_m, self.y_m, self.w_m,
                    self.d_m, self.base_floor, self.floors)

    @property
    def top_floor(self) -> int:
        return self.base_floor + self.floors

    @property
    def plate_area_m2(self) -> float:
        return self.w_m * self.d_m


@dataclass
class MultiBoxParams:
    """Uniform floor height plus opt-in limits. Limits default to
    None = not checked; Parti ships no zoning/structural defaults."""
    floor_height_m: float = 3.0
    # (w, d) plan rectangle boxes should stay inside, origin (0, 0).
    footprint_limit_m: Optional[tuple] = None
    min_support_ratio: Optional[float] = None   # per upper box, [0, 1]

    def __post_init__(self):
        if not math.isfinite(self.floor_height_m) \
                or self.floor_height_m <= 0:
            raise ValueError("floor_height_m must be > 0")
        if self.footprint_limit_m is not None:
            w, d = self.footprint_limit_m
            if not (math.isfinite(w) and math.isfinite(d)
                    and w > 0 and d > 0):
                raise ValueError("footprint_limit_m must be (w, d) > 0")
        if self.min_support_ratio is not None and not \
                0 <= self.min_support_ratio <= 1:
            raise ValueError("min_support_ratio must lie in [0, 1]")


@dataclass
class BoxMetrics:
    id: str
    plate_area_m2: float
    gross_volume_m3: float        # the box alone, before voids/overlap
    support_ratio: float          # underside over solid below (1 = ground)
    unsupported_area_m2: float    # cantilever soffit area of this box


@dataclass
class VoidMetrics:
    id: str
    removed_volume_m3: float      # solid actually carved away
    open_to_sky: bool             # no solid above the void footprint


@dataclass
class MultiBoxMetrics:
    floors: int                   # topmost occupied floor + 1
    height_m: float
    ground_footprint_area_m2: float
    projection_area_m2: float     # union footprint over all floors
    gross_floor_area_m2: float    # sum of per-floor plate areas
    floor_plate_area_m2: dict     # floor -> solid plate area
    volume_m3: float
    wall_area_m2: float           # exposed vertical faces (incl. atrium)
    roof_area_m2: float           # upward faces at the topmost level
    terrace_area_m2: float        # upward faces below top, open air above
    atrium_floor_area_m2: float   # upward faces with a void above
    soffit_area_m2: float         # exposed downward faces above ground
    envelope_area_m2: float       # walls + roof + terrace + atrium + soffit
    form_factor: float            # envelope / volume (1/m)
    bbox_w_m: float               # bounding box of the solid stack
    bbox_d_m: float
    volume_vs_bbox: float         # volume / bounding-box volume
    envelope_vs_bbox: float       # envelope / flat-roof bbox envelope
    boxes: tuple = ()             # BoxMetrics per BoxSpec, input order
    voids: tuple = ()             # VoidMetrics per VoidSpec, input order


@dataclass
class MultiBoxResult:
    metrics: MultiBoxMetrics
    degradations: list = field(default_factory=list)


def podium_tower_boxes(width_m, depth_m, podium_floors, total_floors,
                       inset_m=0.0, insets_m=None):
    """Podium (full footprint) + tower (inset per edge) box pair.

    ``inset_m`` applies to all edges; ``insets_m`` may override per
    edge (``south``/``north``/``east``/``west``). A tower inset on
    one edge only is a setback terrace on that side. Negative
    insets are refused: an upper box growing past the podium is a
    cantilever and should be stated as an explicit ``BoxSpec`` so
    its support ratio is read as one."""
    if not (math.isfinite(width_m) and math.isfinite(depth_m)
            and width_m > 0 and depth_m > 0):
        raise ValueError("width_m/depth_m must be > 0")
    for name, v, lo in (("podium_floors", podium_floors, 1),
                        ("total_floors", total_floors, 1)):
        if not isinstance(v, int) or isinstance(v, bool) or v < lo:
            raise ValueError(f"{name} must be an int >= {lo}, got {v!r}")
    if total_floors <= podium_floors:
        raise ValueError("total_floors must exceed podium_floors "
                         f"({total_floors} <= {podium_floors}); a "
                         "single-tier stack is one BoxSpec")
    insets = {e: float(inset_m)
              for e in ("south", "north", "east", "west")}
    for edge, v in (insets_m or {}).items():
        if edge not in insets:
            raise ValueError(f"unknown inset edge {edge!r}")
        insets[edge] = float(v)
    for edge, v in insets.items():
        if not math.isfinite(v) or v < 0:
            raise ValueError(f"inset {edge} must be >= 0, got {v}; "
                             "state a cantilever as an explicit BoxSpec")
    tower_w = width_m - insets["west"] - insets["east"]
    tower_d = depth_m - insets["south"] - insets["north"]
    if tower_w <= 0 or tower_d <= 0:
        raise ValueError(f"insets consume the footprint: tower would "
                         f"be {tower_w:.2f} x {tower_d:.2f} m")
    return (
        BoxSpec("podium", 0.0, 0.0, width_m, depth_m,
                base_floor=0, floors=podium_floors),
        BoxSpec("tower", insets["west"], insets["south"],
                tower_w, tower_d, base_floor=podium_floors,
                floors=total_floors - podium_floors),
    )


def centered_atrium_void(void_id, footprint_w_m, footprint_d_m,
                         atrium_w_m, atrium_d_m,
                         base_floor=0, floors=1):
    """A void centred in a footprint rectangle at the origin."""
    if atrium_w_m > footprint_w_m or atrium_d_m > footprint_d_m:
        raise ValueError("atrium must fit inside the footprint")
    return VoidSpec(void_id,
                    (footprint_w_m - atrium_w_m) / 2.0,
                    (footprint_d_m - atrium_d_m) / 2.0,
                    atrium_w_m, atrium_d_m,
                    base_floor=base_floor, floors=floors)


def _contains(spec, cx, cy, floor):
    return (spec.x_m - _EPS <= cx <= spec.x_m + spec.w_m + _EPS
            and spec.y_m - _EPS <= cy <= spec.y_m + spec.d_m + _EPS
            and spec.base_floor <= floor < spec.top_floor)


def evaluate_multibox(boxes, voids=(), params=None) -> MultiBoxResult:
    """Evaluate a stated box stack. Pure: same specs, same result."""
    boxes = tuple(boxes)
    voids = tuple(voids)
    params = params or MultiBoxParams()
    if not boxes:
        raise ValueError("at least one BoxSpec is required")
    for spec in boxes:
        if not isinstance(spec, BoxSpec):
            raise ValueError(f"boxes must be BoxSpec, got {spec!r}")
    for spec in voids:
        if not isinstance(spec, VoidSpec):
            raise ValueError(f"voids must be VoidSpec, got {spec!r}")
    ids = [b.id for b in boxes] + [v.id for v in voids]
    if len(set(ids)) != len(ids):
        raise ValueError(f"box/void ids must be unique, got {ids}")

    fh = params.floor_height_m
    degradations = []

    # Pairwise solid overlap: union metrics stay exact, but the
    # double claim is named.
    for i, a in enumerate(boxes):
        for b in boxes[i + 1:]:
            ox = min(a.x_m + a.w_m, b.x_m + b.w_m) - max(a.x_m, b.x_m)
            oy = min(a.y_m + a.d_m, b.y_m + b.d_m) - max(a.y_m, b.y_m)
            of = min(a.top_floor, b.top_floor) \
                - max(a.base_floor, b.base_floor)
            if ox > _EPS and oy > _EPS and of > 0:
                degradations.append(Degradation(
                    "box_overlap", f"{a.id}+{b.id}",
                    f"boxes {a.id!r} and {b.id!r} overlap by "
                    f"{ox * oy * of * fh:.1f} m3; metrics count the "
                    "union once, but the stack double-claims that "
                    "space — merge or trim one box"))

    if params.footprint_limit_m is not None:
        lw, ld = params.footprint_limit_m
        for b in boxes:
            if b.x_m < -_EPS or b.y_m < -_EPS \
                    or b.x_m + b.w_m > lw + _EPS \
                    or b.y_m + b.d_m > ld + _EPS:
                degradations.append(Degradation(
                    "footprint_overflow", b.id,
                    f"box reaches x {b.x_m:.2f}..{b.x_m + b.w_m:.2f}, "
                    f"y {b.y_m:.2f}..{b.y_m + b.d_m:.2f} m, beyond "
                    f"the {lw:.2f} x {ld:.2f} m footprint limit "
                    "(a cantilever past the limit is allowed only "
                    "as a stated, checked move)"))

    # Coordinate-compression cells.
    xs = sorted({v for s in boxes + voids
                 for v in (s.x_m, s.x_m + s.w_m)})
    ys = sorted({v for s in boxes + voids
                 for v in (s.y_m, s.y_m + s.d_m)})
    top = max(b.top_floor for b in boxes)
    # solid[floor][iy][ix], void_above likewise for face labelling.
    solid = []
    in_void = []
    for floor in range(top):
        s_rows, v_rows = [], []
        for iy in range(len(ys) - 1):
            cy = (ys[iy] + ys[iy + 1]) / 2.0
            s_row, v_row = [], []
            for ix in range(len(xs) - 1):
                cx = (xs[ix] + xs[ix + 1]) / 2.0
                v_row.append(any(_contains(v, cx, cy, floor)
                                 for v in voids))
                s_row.append(
                    any(_contains(b, cx, cy, floor) for b in boxes)
                    and not v_row[-1])
            s_rows.append(s_row)
            v_rows.append(v_row)
        solid.append(s_rows)
        in_void.append(v_rows)

    def is_solid(floor, iy, ix):
        return 0 <= floor < top and 0 <= iy < len(ys) - 1 \
            and 0 <= ix < len(xs) - 1 and solid[floor][iy][ix]

    volume = gfa = 0.0
    floor_plate = {}
    projection = set()
    wall = roof = terrace = atrium_floor = soffit = 0.0
    occupied_top = 0
    for floor in range(top):
        plate = 0.0
        for iy in range(len(ys) - 1):
            dy = ys[iy + 1] - ys[iy]
            for ix in range(len(xs) - 1):
                if not solid[floor][iy][ix]:
                    continue
                dx = xs[ix + 1] - xs[ix]
                area = dx * dy
                plate += area
                projection.add((ix, iy))
                occupied_top = max(occupied_top, floor + 1)
                # Vertical faces.
                if not is_solid(floor, iy - 1, ix):
                    wall += dx * fh
                if not is_solid(floor, iy + 1, ix):
                    wall += dx * fh
                if not is_solid(floor, iy, ix - 1):
                    wall += dy * fh
                if not is_solid(floor, iy, ix + 1):
                    wall += dy * fh
                # Upward face.
                if not is_solid(floor + 1, iy, ix):
                    if floor + 1 >= top:
                        roof += area
                    elif floor + 1 < top and in_void[floor + 1][iy][ix]:
                        atrium_floor += area
                    else:
                        terrace += area
                # Downward face; ground contact (floor 0) excluded,
                # matching massing v0's envelope convention.
                if floor > 0 and not is_solid(floor - 1, iy, ix):
                    soffit += area
        if plate > _EPS:
            floor_plate[floor] = plate
            gfa += plate
            volume += plate * fh
    ground = floor_plate.get(0, 0.0)
    projection_area = sum((xs[ix + 1] - xs[ix]) * (ys[iy + 1] - ys[iy])
                          for ix, iy in projection)
    envelope = wall + roof + terrace + atrium_floor + soffit
    height = occupied_top * fh
    solid_boxes = [b for b in boxes]
    bbox_w = max(b.x_m + b.w_m for b in solid_boxes) \
        - min(b.x_m for b in solid_boxes)
    bbox_d = max(b.y_m + b.d_m for b in solid_boxes) \
        - min(b.y_m for b in solid_boxes)
    bbox_volume = bbox_w * bbox_d * height
    bbox_envelope = 2.0 * (bbox_w + bbox_d) * height + bbox_w * bbox_d

    # Per-box support: underside cells with solid directly below.
    box_metrics = []
    for b in boxes:
        if b.base_floor == 0:
            support, unsupported = 1.0, 0.0
        else:
            supported = 0.0
            for iy in range(len(ys) - 1):
                cy = (ys[iy] + ys[iy + 1]) / 2.0
                if not (b.y_m - _EPS <= cy <= b.y_m + b.d_m + _EPS):
                    continue
                for ix in range(len(xs) - 1):
                    cx = (xs[ix] + xs[ix + 1]) / 2.0
                    if b.x_m - _EPS <= cx <= b.x_m + b.w_m + _EPS \
                            and is_solid(b.base_floor - 1, iy, ix):
                        supported += (xs[ix + 1] - xs[ix]) \
                            * (ys[iy + 1] - ys[iy])
            unsupported = max(0.0, b.plate_area_m2 - supported)
            support = supported / b.plate_area_m2
            if support <= _EPS:
                degradations.append(Degradation(
                    "floating_box", b.id,
                    f"box {b.id!r} starts at floor {b.base_floor} "
                    "with no solid beneath any of its "
                    f"{b.plate_area_m2:.1f} m2 underside; it is "
                    "disconnected from the stack, not a cantilever"))
            elif params.min_support_ratio is not None \
                    and support < params.min_support_ratio - _EPS:
                degradations.append(Degradation(
                    "support_below_minimum", b.id,
                    f"box {b.id!r} support ratio {support:.2f} "
                    f"({unsupported:.1f} m2 cantilevered) is below "
                    f"min_support_ratio {params.min_support_ratio:.2f}"))
        box_metrics.append(BoxMetrics(
            id=b.id, plate_area_m2=b.plate_area_m2,
            gross_volume_m3=b.plate_area_m2 * b.floors * fh,
            support_ratio=support, unsupported_area_m2=unsupported))

    # Per-void: removed volume and openness.
    void_metrics = []
    for v in voids:
        removed = 0.0
        for floor in range(v.base_floor, min(v.top_floor, top)):
            for iy in range(len(ys) - 1):
                cy = (ys[iy] + ys[iy + 1]) / 2.0
                if not (v.y_m - _EPS <= cy <= v.y_m + v.d_m + _EPS):
                    continue
                for ix in range(len(xs) - 1):
                    cx = (xs[ix] + xs[ix + 1]) / 2.0
                    if v.x_m - _EPS <= cx <= v.x_m + v.w_m + _EPS \
                            and any(_contains(b, cx, cy, floor)
                                    for b in boxes):
                        removed += (xs[ix + 1] - xs[ix]) \
                            * (ys[iy + 1] - ys[iy]) * fh
        # Open to sky iff no solid cell sits above the void footprint
        # at or above its top floor.
        open_to_sky = True
        for floor in range(v.top_floor, top):
            for iy in range(len(ys) - 1):
                cy = (ys[iy] + ys[iy + 1]) / 2.0
                if not (v.y_m - _EPS <= cy <= v.y_m + v.d_m + _EPS):
                    continue
                for ix in range(len(xs) - 1):
                    cx = (xs[ix] + xs[ix + 1]) / 2.0
                    if v.x_m - _EPS <= cx <= v.x_m + v.w_m + _EPS \
                            and solid[floor][iy][ix]:
                        open_to_sky = False
        if removed <= _AREA_EPS:
            degradations.append(Degradation(
                "void_no_effect", v.id,
                f"void {v.id!r} removes no solid volume; it is "
                "outside the stack or already empty — check its "
                "placement instead of counting an atrium"))
        elif not open_to_sky:
            degradations.append(Degradation(
                "enclosed_void", v.id,
                f"void {v.id!r} is roofed over by solid above "
                f"floor {v.top_floor}; it is an enclosed void, "
                "not an open atrium — no daylight claim follows"))
        void_metrics.append(VoidMetrics(
            id=v.id, removed_volume_m3=removed,
            open_to_sky=open_to_sky))

    if volume <= _EPS:
        degradations.append(Degradation(
            "empty_massing", "multibox",
            "the stack has no solid volume left (voids carve "
            "everything); metrics are zero, not a building"))
    else:
        # Connectivity: every solid cell should reach the ground
        # component through face adjacency.
        seen = set()
        stack = [(0, iy, ix)
                 for iy in range(len(ys) - 1)
                 for ix in range(len(xs) - 1)
                 if top and solid[0][iy][ix]]
        seen.update(stack)
        while stack:
            f, iy, ix = stack.pop()
            for nb in ((f + 1, iy, ix), (f - 1, iy, ix),
                       (f, iy + 1, ix), (f, iy - 1, ix),
                       (f, iy, ix + 1), (f, iy, ix - 1)):
                if nb not in seen and is_solid(*nb):
                    seen.add(nb)
                    stack.append(nb)
        stray = [(f, iy, ix) for f in range(top)
                 for iy in range(len(ys) - 1)
                 for ix in range(len(xs) - 1)
                 if solid[f][iy][ix] and (f, iy, ix) not in seen]
        if stray:
            stray_volume = sum(
                (xs[ix + 1] - xs[ix]) * (ys[iy + 1] - ys[iy]) * fh
                for _f, iy, ix in stray)
            degradations.append(Degradation(
                "disconnected_mass", "multibox",
                f"{stray_volume:.1f} m3 of solid never reaches the "
                "ground through face-connected mass (floating or "
                "detached boxes); it is counted in volume but is "
                "not one building"))

    metrics = MultiBoxMetrics(
        floors=occupied_top, height_m=height,
        ground_footprint_area_m2=ground,
        projection_area_m2=projection_area,
        gross_floor_area_m2=gfa, floor_plate_area_m2=floor_plate,
        volume_m3=volume, wall_area_m2=wall, roof_area_m2=roof,
        terrace_area_m2=terrace, atrium_floor_area_m2=atrium_floor,
        soffit_area_m2=soffit, envelope_area_m2=envelope,
        form_factor=envelope / volume if volume else 0.0,
        bbox_w_m=bbox_w, bbox_d_m=bbox_d,
        volume_vs_bbox=volume / bbox_volume if bbox_volume else 0.0,
        envelope_vs_bbox=envelope / bbox_envelope
        if bbox_envelope else 0.0,
        boxes=tuple(box_metrics), voids=tuple(void_metrics))
    return MultiBoxResult(metrics=metrics, degradations=degradations)
