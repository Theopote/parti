"""Masterplan & Building Complex IR + Deterministic Site Solver.

Elevates Parti from single-building generation to site-responsive
building complexes (campus, traditional courtyard compound, street
block, hillside terraced village) while unifying a single building +
garden as a 1-slot masterplan.

Architects design negative space (axes, plazas, courtyards, view
corridors, topography) BEFORE placing buildings. Every spacing
shortfall, excessive terrain slope, or coverage overrun is reported
as a named ``Degradation``.
"""
from __future__ import annotations

import math
from dataclasses import asdict, dataclass, field
from typing import Optional

from .ir import DOCUMENT_SCHEMA_VERSION, Degradation, Program, Site
from .typology import TypologyPlan, solve_typology

MASTERPLAN_LAYOUTS = (
    "single_plot",
    "courtyard_complex",
    "street_block",
    "hillside_cluster",
)


@dataclass(frozen=True)
class TerrainGrid:
    """2.5D terrain elevation sample grid (metres, origin at site SW).

    The grid must be rectangular with finite heights and a positive cell
    size; malformed input raises instead of crashing mid-solve or being
    silently read as flat ground. Samples outside the grid extent are
    edge-clamped by :meth:`elevation_at` — ``solve_masterplan`` names
    that clamping as a degradation whenever the terrain is non-flat.
    """
    origin_x_m: float = 0.0
    origin_y_m: float = 0.0
    cell_size_m: float = 10.0
    heights_m: tuple = ((0.0, 0.0), (0.0, 0.0))  # rows along +y, cols along +x

    def __post_init__(self) -> None:
        if not math.isfinite(self.cell_size_m) or self.cell_size_m <= 0:
            raise ValueError(
                f"terrain cell_size_m must be finite and > 0, got {self.cell_size_m!r}")
        for name, value in (("origin_x_m", self.origin_x_m),
                            ("origin_y_m", self.origin_y_m)):
            if not math.isfinite(value):
                raise ValueError(f"terrain {name} must be finite, got {value!r}")
        rows = [tuple(row) for row in self.heights_m]
        if not rows or not rows[0]:
            raise ValueError("terrain heights_m must be a non-empty grid")
        cols = len(rows[0])
        for row in rows:
            if len(row) != cols:
                raise ValueError(
                    f"terrain heights_m must be rectangular, row lengths "
                    f"{[len(r) for r in rows]}")
            for z in row:
                if not isinstance(z, (int, float)) or not math.isfinite(z):
                    raise ValueError(f"terrain heights must be finite numbers, got {z!r}")
        object.__setattr__(self, "heights_m", tuple(rows))

    @property
    def is_flat(self) -> bool:
        return all(z == self.heights_m[0][0] for row in self.heights_m for z in row)

    @property
    def extent_m(self) -> tuple[float, float, float, float]:
        """(min_x, min_y, max_x, max_y) covered by the sample grid."""
        rows = len(self.heights_m)
        cols = len(self.heights_m[0])
        return (self.origin_x_m, self.origin_y_m,
                self.origin_x_m + (cols - 1) * self.cell_size_m,
                self.origin_y_m + (rows - 1) * self.cell_size_m)

    def elevation_at(self, x_m: float, y_m: float) -> float:
        rows = len(self.heights_m)
        cols = len(self.heights_m[0])
        gx = (x_m - self.origin_x_m) / max(1e-6, self.cell_size_m)
        gy = (y_m - self.origin_y_m) / max(1e-6, self.cell_size_m)
        ix = max(0, min(cols - 2, int(math.floor(gx))))
        iy = max(0, min(rows - 2, int(math.floor(gy))))
        tx = max(0.0, min(1.0, gx - ix))
        ty = max(0.0, min(1.0, gy - iy))
        z00 = self.heights_m[iy][ix]
        z10 = self.heights_m[iy][min(cols - 1, ix + 1)]
        z01 = self.heights_m[min(rows - 1, iy + 1)][ix]
        z11 = self.heights_m[min(rows - 1, iy + 1)][min(cols - 1, ix + 1)]
        z0 = z00 * (1.0 - tx) + z10 * tx
        z1 = z01 * (1.0 - tx) + z11 * tx
        return round(z0 * (1.0 - ty) + z1 * ty, 4)

    def footprint_elevation_range(self, x_m: float, y_m: float, w_m: float, d_m: float) -> tuple[float, float]:
        # Corners plus every grid sample inside the footprint: a peak
        # or pit in the interior must not hide behind level corners
        # (corner-only sampling understated slope/plinth silently).
        points = [
            self.elevation_at(x_m, y_m),
            self.elevation_at(x_m + w_m, y_m),
            self.elevation_at(x_m + w_m, y_m + d_m),
            self.elevation_at(x_m, y_m + d_m),
        ]
        for row_i, row in enumerate(self.heights_m):
            gy = self.origin_y_m + row_i * self.cell_size_m
            if not y_m - 1e-9 <= gy <= y_m + d_m + 1e-9:
                continue
            for col_i, z in enumerate(row):
                gx = self.origin_x_m + col_i * self.cell_size_m
                if x_m - 1e-9 <= gx <= x_m + w_m + 1e-9:
                    points.append(float(z))
        return min(points), max(points)


@dataclass(frozen=True)
class UrbanAxis:
    id: str
    role: str                    # ceremonial | street | view_corridor | pedestrian
    start_m: tuple               # (x, y)
    end_m: tuple                 # (x, y)


@dataclass(frozen=True)
class PublicSpace:
    id: str
    kind: str                    # plaza | courtyard | street | garden
    x_m: float
    y_m: float
    w_m: float
    d_m: float
    elevation_m: float = 0.0

    @property
    def area_m2(self) -> float:
        return self.w_m * self.d_m


@dataclass
class BuildingSlot:
    id: str
    name: str
    x_m: float
    y_m: float
    w_m: float
    d_m: float
    rotation_deg: float = 0.0
    base_elevation_m: float = 0.0
    plinth_height_m: float = 0.0
    typology: str = "bar"
    style_id: str = "modern_minimal"
    max_floors: int = 1
    typology_plan: Optional[TypologyPlan] = None
    # WP-2 skyline role: principal | secondary | tertiary. Assigned by
    # layout position (courtyard north hall, hillside top row, ...);
    # descriptive until spec.skyline_gradient caps floors by role.
    role: str = "secondary"
    # Absolute eave elevation: base + plinth + floors * floor height.
    # 0.0 only for hand-built slots that never went through _place_slot.
    eave_height_m: float = 0.0


@dataclass
class MasterplanSpec:
    name: str
    layout: str                  # single_plot | courtyard_complex | street_block | hillside_cluster
    site_width_m: float
    site_depth_m: float
    street_edge: str = "south"
    north_offset_deg: float = 0.0
    style_family: str = "neo_chinese"
    min_building_spacing_m: float = 4.0
    max_coverage_ratio: float = 0.55
    terrain: TerrainGrid = field(default_factory=TerrainGrid)
    # WP-2 opt-ins. Gradient off by default: capping a program's floors
    # is a design decision, never a silent default. The setback factor
    # has no default either — Parti does not invent a code ratio;
    # None means only min_building_spacing_m is coordinated.
    skyline_gradient: bool = False
    principal_lead_m: float = 1.5
    corridor_half_width_m: float = 3.0
    setback_height_factor: Optional[float] = None
    # Masterplan defaults to fast shell-only massing (form & urban negative
    # space first; interior room slicing deferred unless explicitly enabled).
    interior_fitout: bool = False
    building_programs: list = field(default_factory=list)  # list[tuple[name, Program, typology, style_id]]
    # Increment 229: names whose program site width/depth are a
    # declared footprint (LLM bespoke program), not an example
    # template's placeholder size. _place_slot refits every program
    # to its layout slot; for these buildings a refit that changes
    # the declared footprint is named as a degradation instead of
    # silently overwriting the model's stated size. Template
    # programs stay unlisted: their site size is a stand-in, and
    # naming its refit would report a decision nobody made.
    bespoke_program_buildings: tuple = ()
    # Increment 252: per-building footprint declarations from
    # the LLM composition, as (name, width_m, depth_m) triples.
    # The layout formulas still own each building's anchor
    # envelope (where it may sit); a declared footprint is
    # honoured exactly inside that envelope, and a declaration
    # larger than the envelope is capped to it with a named
    # degradation -- never silently enlarged into a neighbour's
    # anchor, never silently shrunk. Buildings absent here keep
    # the layout formula's slot size.
    declared_footprints: tuple = ()


@dataclass
class MasterplanMetrics:
    layout: str
    site_area_m2: float
    building_count: int
    total_footprint_m2: float
    total_gfa_m2: float
    coverage_ratio: float
    far: float                   # floor area ratio (容积率)
    public_space_area_m2: float
    min_actual_spacing_m: float
    max_plinth_height_m: float
    max_eave_height_m: float = 0.0
    principal_eave_height_m: float = 0.0
    corridor_obstruction_count: int = 0


@dataclass
class MasterplanResult:
    schema_version: str
    name: str
    layout: str
    site_width_m: float
    site_depth_m: float
    axes: list                   # list[UrbanAxis]
    public_spaces: list          # list[PublicSpace]
    buildings: list              # list[BuildingSlot]
    metrics: MasterplanMetrics
    degradations: list = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)


def _rect_distance(a: BuildingSlot, b: BuildingSlot) -> float:
    dx = max(0.0, max(a.x_m - (b.x_m + b.w_m), b.x_m - (a.x_m + a.w_m)))
    dy = max(0.0, max(a.y_m - (b.y_m + b.d_m), b.y_m - (a.y_m + a.d_m)))
    return round(math.hypot(dx, dy), 3)


def _place_slot(
    spec: MasterplanSpec,
    slot_id: str,
    name: str,
    x: float, y: float, w: float, d: float,
    prog: Program,
    typology: str,
    style_id: str,
    seed: int,
    degs: list[Degradation],
    role: str = "secondary",
    floor_cap: Optional[int] = None,
) -> BuildingSlot:
    if not spec.terrain.is_flat:
        gx0, gy0, gx1, gy1 = spec.terrain.extent_m
        if x < gx0 or y < gy0 or x + w > gx1 or y + d > gy1:
            degs.append(Degradation(
                "capability_gap", slot_id,
                f"{name} footprint ({x:.2f},{y:.2f})-({x + w:.2f},{y + d:.2f}) extends "
                f"beyond terrain grid extent ({gx0:.2f},{gy0:.2f})-({gx1:.2f},{gy1:.2f}); "
                f"elevations outside the grid are edge-clamped, not surveyed"))
    z_min, z_max = spec.terrain.footprint_elevation_range(x, y, w, d)
    slope_delta = round(z_max - z_min, 3)
    # Level the building on a masonry/concrete plinth at z_max so it never floats
    plinth_h = round(max(0.3, slope_delta), 3)
    if slope_delta > 2.5:
        degs.append(Degradation(
            "capability_gap", slot_id,
            f"terrain drop {slope_delta:.2f}m across {name} exceeds 2.5m; "
            f"auto-generated {plinth_h:.2f}m stepped plinth"))

    floors = prog.site.max_floors
    rooms_in = list(prog.rooms)
    if floor_cap is not None and floors > floor_cap:
        degs.append(Degradation(
            "capability_gap", slot_id,
            f"skyline gradient caps {name} ({role}) floors "
            f"{floors} -> {floor_cap} so the principal building "
            f"leads the skyline; program GFA shrinks accordingly"))
        floors = floor_cap
        upper_dropped = [r.id for r in rooms_in if r.floor >= floors]
        if upper_dropped:
            from dataclasses import replace as _dc_replace
            kept = [r for r in rooms_in if r.floor < floors]
            if kept:
                kept_ids = {r.id for r in kept}
                rooms_in = [
                    _dc_replace(
                        r,
                        adjacent_to=tuple(a for a in r.adjacent_to if a in kept_ids),
                    )
                    for r in kept
                ]
                degs[-1] = Degradation(
                    degs[-1].kind,
                    degs[-1].element_id,
                    degs[-1].detail
                    + f" (dropped upper-floor rooms: {', '.join(upper_dropped)})",
                )
            else:
                rooms_in = [_dc_replace(r, floor=floors - 1) for r in rooms_in]
                degs[-1] = Degradation(
                    degs[-1].kind,
                    degs[-1].element_id,
                    degs[-1].detail
                    + f" (remapped all rooms onto floor {floors - 1})",
                )
    # Increment 229: a bespoke program's declared footprint is
    # refit to the layout slot (the composition never promised the
    # model a slot size); name the change per building so the
    # receipt never presents the slot as the declared size.
    # Tolerance 0.01m absorbs slot rounding only.
    if name in spec.bespoke_program_buildings and (
            abs(prog.site.width_m - w) > 0.01
            or abs(prog.site.depth_m - d) > 0.01):
        degs.append(Degradation(
            "capability_gap", slot_id,
            f"{name} bespoke program declared footprint "
            f"{prog.site.width_m:.2f}x{prog.site.depth_m:.2f}m "
            f"refit to masterplan slot {w:.2f}x{d:.2f}m; rooms "
            f"and areas are solved in the slot, the declared "
            f"footprint is not honored as placed"))
    fitted_site = Site(
        width_m=round(w, 3),
        depth_m=round(d, 3),
        entrance_edge=prog.site.entrance_edge,
        max_floors=floors,
        floor_height_m=prog.site.floor_height_m,
    )
    # Increment 247: the slot refit above can shrink a program
    # below its declared stair core (channel-probe real run:
    # bespoke core depth 5.4 m, courtyard slot depth 5.0 m); the
    # unchanged core then failed IR validation inside
    # solve_typology and the ValueError sank the whole design --
    # a system-created mismatch crashing instead of degrading by
    # name. Fit the core to the slot and name every shrink per
    # building; the anchor (the model's actual decision) is kept.
    fitted_core = prog.stair_core
    if fitted_core is not None:
        fitted_core, core_adjustments = fitted_core.fitted_to(
            fitted_site)
        for adjustment in core_adjustments:
            degs.append(Degradation(
                "capability_gap", slot_id,
                f"{name} {adjustment}"))
    fitted_prog = Program(
        building_type=prog.building_type,
        rooms=rooms_in,
        site=fitted_site,
        corridor_width_m=prog.corridor_width_m,
        stair_core=fitted_core,
    )
    tp = solve_typology(
        fitted_prog,
        typology=typology,
        seed=seed,
        interior_fitout=spec.interior_fitout,
    )
    return BuildingSlot(
        id=slot_id,
        name=name,
        x_m=round(x, 3),
        y_m=round(y, 3),
        w_m=round(w, 3),
        d_m=round(d, 3),
        rotation_deg=0.0,
        base_elevation_m=round(z_min, 3),
        plinth_height_m=plinth_h,
        typology=typology,
        style_id=style_id or spec.style_family,
        max_floors=fitted_site.max_floors,
        typology_plan=tp,
        role=role,
        eave_height_m=round(z_min + plinth_h
                            + floors * prog.site.floor_height_m, 3),
    )


def _public_space(spec: MasterplanSpec, degs: list, space_id: str,
                  kind: str, x: float, y: float, w: float,
                  d: float) -> PublicSpace:
    """Public space with terrain-honest elevation.

    Elevation is the terrain sample at the centre — never a hardcoded
    0.0 that ignores the supplied terrain. On non-flat terrain, a rect
    reaching past the grid (edge-clamped samples) and a rect whose
    terrain varies materially under one flat paving elevation are
    both named as degradations."""
    elevation = spec.terrain.elevation_at(x + w / 2.0, y + d / 2.0)
    if not spec.terrain.is_flat:
        gx0, gy0, gx1, gy1 = spec.terrain.extent_m
        if x < gx0 or y < gy0 or x + w > gx1 or y + d > gy1:
            degs.append(Degradation(
                "capability_gap", space_id,
                f"{space_id} ({x:.2f},{y:.2f})-({x + w:.2f},{y + d:.2f}) "
                f"extends beyond terrain grid extent "
                f"({gx0:.2f},{gy0:.2f})-({gx1:.2f},{gy1:.2f}); "
                f"elevations outside the grid are edge-clamped, "
                f"not surveyed"))
        z_min, z_max = spec.terrain.footprint_elevation_range(x, y, w, d)
        if z_max - z_min > 0.5:
            degs.append(Degradation(
                "capability_gap", space_id,
                f"terrain varies {z_min:.2f}m..{z_max:.2f}m across "
                f"{space_id}; single elevation_m {elevation:.2f}m is "
                f"the centre sample and paving is emitted flat — "
                f"terraced/graded public space is not modelled"))
    return PublicSpace(space_id, kind, x, y, w, d, elevation)


def _point_segment_distance(px, py, ax, ay, bx, by) -> float:
    dx, dy = bx - ax, by - ay
    length2 = dx * dx + dy * dy
    if length2 <= 1e-12:
        return math.hypot(px - ax, py - ay)
    t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / length2))
    return math.hypot(px - (ax + t * dx), py - (ay + t * dy))


def _segments_cross(ax, ay, bx, by, cx, cy, dx, dy) -> bool:
    def orient(px, py, qx, qy, rx, ry):
        return (qx - px) * (ry - py) - (qy - py) * (rx - px)
    o1, o2 = orient(ax, ay, bx, by, cx, cy), orient(ax, ay, bx, by, dx, dy)
    o3, o4 = orient(cx, cy, dx, dy, ax, ay), orient(cx, cy, dx, dy, bx, by)
    return ((o1 > 0) != (o2 > 0)) and ((o3 > 0) != (o4 > 0))


def _segment_rect_distance(ax, ay, bx, by, slot: BuildingSlot) -> float:
    """Distance from an axis segment to a slot footprint (0 = crosses)."""
    x0, y0, x1, y1 = slot.x_m, slot.y_m, slot.x_m + slot.w_m, slot.y_m + slot.d_m
    if x0 <= ax <= x1 and y0 <= ay <= y1:
        return 0.0
    if x0 <= bx <= x1 and y0 <= by <= y1:
        return 0.0
    corners = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    best = float("inf")
    for i in range(4):
        cx, cy = corners[i]
        dx, dy = corners[(i + 1) % 4]
        if _segments_cross(ax, ay, bx, by, cx, cy, dx, dy):
            return 0.0
        best = min(best,
                   _point_segment_distance(cx, cy, ax, ay, bx, by),
                   _point_segment_distance(ax, ay, cx, cy, dx, dy),
                   _point_segment_distance(bx, by, cx, cy, dx, dy))
    return best


def check_view_corridors(slots: list, axes: list,
                         half_width_m: float = 3.0,
                         exempt_ids: tuple = ()) -> list:
    """Named degradations for buildings intruding on a view corridor.

    Only ``view_corridor`` axes are checked: a ceremonial axis is
    *meant* to terminate at (and pass the gate of) the principal
    building, so flagging it would be a false alarm by construction.
    Callers who want a ceremonial axis kept clear can pass it with
    role ``view_corridor`` and exempt the terminus via ``exempt_ids``.
    Intrusion depth is half_width minus centreline distance, so a
    building merely clipping the corridor edge is distinguished from
    one standing on the centreline."""
    if not math.isfinite(half_width_m) or half_width_m <= 0:
        raise ValueError(
            f"corridor half_width_m must be finite and > 0, got {half_width_m!r}")
    degs: list[Degradation] = []
    for axis in axes:
        if axis.role != "view_corridor":
            continue
        (ax, ay), (bx, by) = axis.start_m, axis.end_m
        for s in slots:
            if s.id in exempt_ids:
                continue
            dist = _segment_rect_distance(ax, ay, bx, by, s)
            if dist < half_width_m - 1e-3:
                degs.append(Degradation(
                    "site_overflow", f"{axis.id}:{s.id}",
                    f"{s.name} intrudes {half_width_m - dist:.2f}m into "
                    f"view corridor {axis.id} (centreline distance "
                    f"{dist:.2f}m < half width {half_width_m:.2f}m); "
                    f"the protected sightline is obstructed"))
    return degs


def check_setback_coordination(slots: list, min_spacing_m: float,
                               height_factor: Optional[float]) -> list:
    """Height-aware spacing: required gap grows with the taller eave.

    ``height_factor=None`` returns no findings — Parti ships no
    invented code ratio; the caller states the rule (e.g. 0.5 for
    gap >= half the taller building height above its base). Pairs
    already failing plain ``min_spacing_m`` are reported by
    solve_masterplan itself and are not duplicated here."""
    if height_factor is None:
        return []
    if not math.isfinite(height_factor) or height_factor < 0:
        raise ValueError(
            f"setback height_factor must be finite and >= 0, got {height_factor!r}")
    degs: list[Degradation] = []
    for i in range(len(slots)):
        for j in range(i + 1, len(slots)):
            a, b = slots[i], slots[j]
            taller = max(a.eave_height_m - a.base_elevation_m,
                         b.eave_height_m - b.base_elevation_m)
            required = max(min_spacing_m, height_factor * taller)
            dist = _rect_distance(a, b)
            if dist < required - 1e-3 and dist >= min_spacing_m - 1e-3:
                degs.append(Degradation(
                    "site_overflow", f"{a.id}:{b.id}",
                    f"setback coordination: gap {dist:.2f}m < required "
                    f"{required:.2f}m (factor {height_factor} x taller "
                    f"height {taller:.2f}m); daylight/privacy spacing "
                    f"for the taller building is not met"))
    return degs


def check_skyline_gradient(slots: list, lead_m: float = 1.5) -> list:
    """Principal eave must lead every other eave by ``lead_m``.

    Terrain can invert a floor-count gradient (a secondary on high
    ground out-tops the principal), so this checks absolute eave
    elevations, not floors. No principal slot -> named, not passed."""
    if not math.isfinite(lead_m) or lead_m < 0:
        raise ValueError(f"principal lead_m must be finite and >= 0, got {lead_m!r}")
    principals = [s for s in slots if s.role == "principal"]
    if not principals:
        return [Degradation(
            "capability_gap", "masterplan:skyline",
            "skyline gradient requested but no principal building "
            "exists in this layout; hierarchy is undefined")]
    floor_eave = min(s.eave_height_m for s in principals)
    degs: list[Degradation] = []
    for s in slots:
        if s.role == "principal":
            continue
        if s.eave_height_m > floor_eave - lead_m + 1e-3:
            degs.append(Degradation(
                "capability_gap", s.id,
                f"skyline hierarchy inverted: {s.name} ({s.role}) eave "
                f"{s.eave_height_m:.2f}m does not stay {lead_m:.2f}m "
                f"below the principal eave {floor_eave:.2f}m"))
    return degs


def _fit_declared_footprint(spec: MasterplanSpec, name: str,
                            slot_id: str,
                            anchor: tuple, degs: list,
                            align_x: str = "center",
                            align_y: str = "center") -> tuple:
    """Fit a declared footprint (increment 252) into its anchor.

    ``anchor`` is the layout formula's (x, y, w, d) envelope for
    this building. No declaration -> the anchor unchanged. A
    declaration that fits is honoured exactly, positioned by
    the layout's alignment (street frontage, plaza edge, view
    spine) so a smaller building still addresses the public
    space its anchor frames. A declaration larger than the
    envelope is capped per axis and named: the solver does not
    steal a neighbour's anchor to honour it."""
    declared = None
    for entry in spec.declared_footprints:
        if entry[0] == name:
            declared = (float(entry[1]), float(entry[2]))
            break
    if declared is None:
        return anchor
    ax, ay, aw, ad = anchor
    dw, dd = declared
    w = round(min(dw, aw), 3)
    d = round(min(dd, ad), 3)
    if dw > aw + 0.01 or dd > ad + 0.01:
        degs.append(Degradation(
            "capability_gap", slot_id,
            f"{name} declared footprint {dw:.2f}x{dd:.2f}m "
            f"exceeds its layout anchor {aw:.2f}x{ad:.2f}m; "
            f"slot capped to {w:.2f}x{d:.2f}m inside the "
            f"anchor, the declared footprint is not honored "
            f"as declared"))
    if align_x == "west":
        x = ax
    elif align_x == "east":
        x = ax + aw - w
    else:
        x = ax + (aw - w) / 2.0
    if align_y == "south":
        y = ay
    elif align_y == "north":
        y = ay + ad - d
    else:
        y = ay + (ad - d) / 2.0
    return (round(x, 3), round(y, 3), w, d)


def _allocate_declared(needs: list, floors: list,
                       declared: list, total: float) -> list:
    """Split ``total`` among cells whose sizes were declared.

    Increment 256 (street cells / hillside rows, after the
    courtyard reallocation of increment 255): a declared size
    is the architect's decision, a formula cell is not, so
    undeclared cells yield first -- down to their floor --
    before any declared cell is shrunk. Declared cells that
    still do not fit shrink proportionally to their need and
    are then capped-and-named per building by
    _fit_declared_footprint. Surplus ground goes to the
    undeclared cells (or equally when every cell declared)
    so the row still fills its band."""
    alloc = [float(v) for v in needs]
    total = float(total)
    if sum(alloc) <= total + 1e-9:
        surplus = total - sum(alloc)
        targets = [i for i, d in enumerate(declared)
                   if not d] or list(range(len(alloc)))
        for i in targets:
            alloc[i] += surplus / len(targets)
        return [round(v, 3) for v in alloc]
    excess = sum(alloc) - total
    # Phase 1: undeclared cells shrink to their floor.
    shrinkable = [max(0.0, alloc[i] - floors[i])
                  if not declared[i] else 0.0
                  for i in range(len(alloc))]
    pool = sum(shrinkable)
    if pool > 0:
        take = min(excess, pool)
        for i in range(len(alloc)):
            alloc[i] -= take * shrinkable[i] / pool
        excess -= take
    # Phase 2: declared cells shrink proportionally to need.
    if excess > 1e-9:
        pool = sum(alloc[i] for i in range(len(alloc))
                   if declared[i])
        if pool > 0:
            for i in range(len(alloc)):
                if declared[i]:
                    alloc[i] -= excess * alloc[i] / pool
            excess = 0.0
    # Phase 3 (tiny sites): floors themselves overflow --
    # scale everything proportionally rather than overflow.
    if excess > 1e-9 and sum(alloc) > 0:
        scale = total / sum(alloc)
        alloc = [v * scale for v in alloc]
    return [round(max(0.0, v), 3) for v in alloc]


def solve_masterplan(spec: MasterplanSpec, seed: int = 0) -> MasterplanResult:
    """Deterministically lay out axes, public spaces, and buildings on a site."""
    if spec.layout not in MASTERPLAN_LAYOUTS:
        raise ValueError(f"unknown masterplan layout {spec.layout!r}")
    if not spec.building_programs:
        raise ValueError("MasterplanSpec requires at least one building program")
    # Increment 229: bespoke marking must name real buildings --
    # an unknown or duplicate name would silently lose the refit
    # naming it exists to trigger.
    _bespoke = spec.bespoke_program_buildings
    if (not isinstance(_bespoke, (tuple, list))
            or any(not isinstance(n, str) or not n
                   for n in _bespoke)):
        raise ValueError(
            "bespoke_program_buildings must be a tuple of "
            f"building names, got {_bespoke!r}")
    _known_names = [e[0] for e in spec.building_programs]
    _unknown_bespoke = sorted(set(_bespoke) - set(_known_names))
    if _unknown_bespoke:
        raise ValueError(
            f"bespoke_program_buildings names unknown buildings "
            f"{_unknown_bespoke}; building_programs are "
            f"{_known_names}")
    if len(set(_bespoke)) != len(_bespoke):
        raise ValueError(
            f"bespoke_program_buildings has duplicate names: "
            f"{list(_bespoke)}")
    # Increment 252: declared footprints must name real
    # buildings with finite positive sizes -- an unknown,
    # duplicate or malformed declaration would silently lose
    # the placement it exists to govern.
    _declared = spec.declared_footprints
    if not isinstance(_declared, (tuple, list)):
        raise ValueError(
            "declared_footprints must be a tuple of "
            f"(name, width_m, depth_m) triples, got {_declared!r}")
    _declared_names = []
    for _entry in _declared:
        if (not isinstance(_entry, (tuple, list))
                or len(_entry) != 3
                or not isinstance(_entry[0], str) or not _entry[0]
                or any(isinstance(v, bool)
                       or not isinstance(v, (int, float))
                       or not math.isfinite(v) or v <= 0
                       for v in _entry[1:])):
            raise ValueError(
                "declared_footprints entries must be "
                "(name, width_m, depth_m) with a non-empty name "
                f"and finite sizes > 0, got {_entry!r}")
        _declared_names.append(_entry[0])
    _unknown_declared = sorted(
        set(_declared_names) - set(_known_names))
    if _unknown_declared:
        raise ValueError(
            f"declared_footprints names unknown buildings "
            f"{_unknown_declared}; building_programs are "
            f"{_known_names}")
    if len(set(_declared_names)) != len(_declared_names):
        raise ValueError(
            f"declared_footprints has duplicate names: "
            f"{_declared_names}")
    for name, value in (("site_width_m", spec.site_width_m),
                        ("site_depth_m", spec.site_depth_m)):
        if not math.isfinite(value) or value <= 0:
            raise ValueError(f"{name} must be finite and > 0, got {value!r}")
    if not math.isfinite(spec.min_building_spacing_m) or spec.min_building_spacing_m < 0:
        raise ValueError(
            f"min_building_spacing_m must be finite and >= 0, "
            f"got {spec.min_building_spacing_m!r}")
    if not math.isfinite(spec.max_coverage_ratio) or not 0 < spec.max_coverage_ratio <= 1:
        raise ValueError(
            f"max_coverage_ratio must be in (0, 1], got {spec.max_coverage_ratio!r}")
    if spec.street_edge not in ("south", "north", "east", "west"):
        raise ValueError(f"unknown street_edge {spec.street_edge!r}")
    if not math.isfinite(spec.north_offset_deg):
        raise ValueError(f"north_offset_deg must be finite, got {spec.north_offset_deg!r}")
    if not math.isfinite(spec.principal_lead_m) or spec.principal_lead_m < 0:
        raise ValueError(
            f"principal_lead_m must be finite and >= 0, got {spec.principal_lead_m!r}")
    if not math.isfinite(spec.corridor_half_width_m) or spec.corridor_half_width_m <= 0:
        raise ValueError(
            f"corridor_half_width_m must be finite and > 0, "
            f"got {spec.corridor_half_width_m!r}")
    if spec.setback_height_factor is not None and (
            not math.isfinite(spec.setback_height_factor)
            or spec.setback_height_factor < 0):
        raise ValueError(
            f"setback_height_factor must be finite and >= 0 or None, "
            f"got {spec.setback_height_factor!r}")

    W, D = spec.site_width_m, spec.site_depth_m
    gap = spec.min_building_spacing_m
    degs: list[Degradation] = []
    # Spec fields the layouts do not yet honor are named, never silently dropped.
    if spec.street_edge != "south":
        degs.append(Degradation(
            "capability_gap", "masterplan:street_edge",
            f"street_edge={spec.street_edge!r} is not honored yet; "
            f"layout {spec.layout!r} assumes a south street edge"))
    if spec.north_offset_deg != 0.0:
        degs.append(Degradation(
            "capability_gap", "masterplan:north_offset_deg",
            f"north_offset_deg={spec.north_offset_deg} is not applied; "
            f"buildings are placed unrotated (rotation_deg=0)"))
    def floor_cap(role: str, principal_floors: int):
        """Role floor cap under an opt-in skyline gradient (None=off)."""
        if not spec.skyline_gradient or role == "principal":
            return None
        drop = 1 if role == "secondary" else 2
        return max(1, principal_floors - drop)

    axes: list[UrbanAxis] = []
    public_spaces: list[PublicSpace] = []
    slots: list[BuildingSlot] = []

    if spec.layout == "single_plot":
        name, prog, typ, sid = spec.building_programs[0]
        bw = min(prog.site.width_m, W - 4.0)
        bd = min(prog.site.depth_m, D - 4.0)
        bx = round((W - bw) / 2.0, 3)
        by = round(D - bd - 2.0, 3)
        # Increment 252: a declared footprint's anchor is the
        # whole buildable inset; it hugs the north edge so the
        # front garden keeps the south.
        _anchor = (bx, by, bw, bd)
        if any(e[0] == name for e in spec.declared_footprints):
            _anchor = (2.0, 2.0, round(W - 4.0, 3),
                       round(D - 4.0, 3))
        bx, by, bw, bd = _fit_declared_footprint(
            spec, name, "bldg_0", _anchor, degs,
            align_x="center", align_y="north")
        axes.append(UrbanAxis("axis_entry", "pedestrian", (W / 2.0, 0.0), (W / 2.0, by)))
        public_spaces.append(_public_space(
            spec, degs, "front_garden", "garden",
            2.0, 0.0, max(2.0, W - 4.0), max(2.0, by)))
        slots.append(_place_slot(spec, "bldg_0", name, bx, by, bw, bd, prog, typ, sid, seed, degs, role="principal"))
        if len(spec.building_programs) > 1:
            skipped = ", ".join(e[0] for e in spec.building_programs[1:])
            degs.append(Degradation(
                "capability_gap", "masterplan:single_plot",
                f"{len(spec.building_programs) - 1} extra buildings skipped "
                f"(single_plot places one building): {skipped}"))

    elif spec.layout == "courtyard_complex":
        # Central ceremonial axis + central plaza framed by main hall (N), pavilions (E/W), gatehouse (S)
        axes.append(UrbanAxis("axis_central", "ceremonial", (W / 2.0, 0.0), (W / 2.0, D)))
        plaza_w = round(W * 0.44, 3)
        plaza_d = round(D * 0.42, 3)
        px = round((W - plaza_w) / 2.0, 3)
        py = round((D - plaza_d) / 2.0, 3)
        # Increment 255: declared footprints reallocate the
        # courtyard anchors. Audit of the increment-254 real
        # run: on the default 48x42m masterplan site the
        # formula plaza (44% x 42%) leaves the north hall a
        # ~6.2m-deep anchor and each wing ~7.4m wide, so a
        # reasonable declared hall (24x16m) or wing (12x10m)
        # was capped by construction -- 3 of 4 buildings in
        # both probe cases. The plaza is formula, the declared
        # sizes are the architect's decision, so when a
        # declaration exceeds its formula anchor the bands
        # reallocate: north depth first, plaza depth (wing
        # depth) next, gatehouse takes the remainder, plaza
        # width yields to declared wing widths, and hall/gate
        # anchors widen to a declared width. Floors keep a
        # real plaza and gate band; whatever still does not
        # fit is capped-and-named by _fit_declared_footprint
        # as before. No excess declaration -> formula anchors
        # unchanged, byte for byte.
        _declared_by_pos = {}
        for _i, _entry in enumerate(spec.building_programs[:4]):
            for _d in spec.declared_footprints:
                if _d[0] == _entry[0]:
                    _declared_by_pos[_i] = (float(_d[1]),
                                            float(_d[2]))
        _formula_anchors = [
            (W * 0.56, max(5.0, D - (py + plaza_d + gap) - 2.0)),
            (max(5.0, px - gap - 2.0), plaza_d),
            (max(5.0, W - (px + plaza_w + gap) - 2.0), plaza_d),
            (W * 0.48, max(4.5, py - gap - 2.0)),
        ]
        _excess = any(
            _declared_by_pos[_i][0] > _formula_anchors[_i][0] + 0.01
            or _declared_by_pos[_i][1]
            > _formula_anchors[_i][1] + 0.01
            for _i in _declared_by_pos)
        _hall_w = round(W * 0.56, 3)
        _gate_w = round(W * 0.48, 3)
        if _excess:
            _min_plaza_d, _min_plaza_w = 6.0, 8.0
            # A declared gatehouse depth reserves its band
            # (below the formula floor it frees ground, above
            # it the plaza yields); undeclared keeps 4.5m.
            _min_gate_d = (_declared_by_pos[3][1]
                           if 3 in _declared_by_pos else 4.5)
            _avail_d = D - 4.0 - 2.0 * gap
            _north_need = (_declared_by_pos[0][1]
                           if 0 in _declared_by_pos
                           else _formula_anchors[0][1])
            _wing_depth_need = max(
                [_declared_by_pos[_i][1]
                 for _i in (1, 2) if _i in _declared_by_pos]
                or [plaza_d])
            _north_d = min(_north_need,
                           _avail_d - _min_plaza_d - _min_gate_d)
            _plaza_d_new = min(
                max(_wing_depth_need, _min_plaza_d),
                _avail_d - _north_d - _min_gate_d)
            _plaza_d_new = max(_min_plaza_d, _plaza_d_new)
            _south_d = _avail_d - _north_d - _plaza_d_new
            _avail_w = W - 4.0 - 2.0 * gap
            _wing_width_need = max(
                [_declared_by_pos[_i][0]
                 for _i in (1, 2) if _i in _declared_by_pos]
                or [_formula_anchors[1][0]])
            _wing_w = min(_wing_width_need,
                          (_avail_w - _min_plaza_w) / 2.0)
            _wing_w = max(_formula_anchors[1][0]
                          if _wing_width_need
                          <= _formula_anchors[1][0] + 0.01
                          else 0.0, _wing_w)
            _plaza_w_new = _avail_w - 2.0 * _wing_w
            if _plaza_w_new < _min_plaza_w:
                _plaza_w_new = _min_plaza_w
                _wing_w = (_avail_w - _plaza_w_new) / 2.0
            # Increment 260: name the depth-budget arithmetic
            # when the wing/plaza band is the one that yields.
            # The increment-259 rerun declared hall 16m + wing
            # 10m + a spontaneous gatehouse 6m = 32m against
            # 30m available on the default site, and the wings
            # capped to 8m; the receipt named the cap but not
            # that the gatehouse reserve is paid before the
            # wing depth, so the shortfall read as arbitrary.
            _budget_note = ""
            if _plaza_d_new < _wing_depth_need - 0.01:
                _budget_note = (
                    f"; depth budget: hall depth "
                    f"{_north_d:.2f}m + wing depth "
                    f"{_wing_depth_need:.2f}m + gatehouse "
                    f"reserve {_min_gate_d:.2f}m = "
                    f"{_north_d + _wing_depth_need + _min_gate_d:.2f}m "
                    f"against {_avail_d:.2f}m available "
                    f"(site depth less 4m margins and twice "
                    f"the spacing), and the gatehouse reserve "
                    f"is paid before the wing/plaza depth, so "
                    f"the wings take the remainder")
            degs.append(Degradation(
                "capability_gap",
                "masterplan:courtyard_plaza_reallocation",
                f"declared footprints exceed the formula "
                f"courtyard anchors; plaza reallocated from "
                f"{plaza_w:.2f}x{plaza_d:.2f}m to "
                f"{_plaza_w_new:.2f}x{_plaza_d_new:.2f}m so "
                f"declared sizes fit their anchors (plaza "
                f"floors {_min_plaza_w:.0f}x{_min_plaza_d:.0f}m; "
                f"anything still oversize is capped and named "
                f"per building){_budget_note}"))
            plaza_w = round(_plaza_w_new, 3)
            plaza_d = round(_plaza_d_new, 3)
            px = round(2.0 + gap + _wing_w, 3)
            py = round(2.0 + gap + _south_d, 3)
            if 0 in _declared_by_pos:
                _hall_w = round(min(
                    max(_hall_w, _declared_by_pos[0][0]),
                    W - 4.0), 3)
            if 3 in _declared_by_pos:
                _gate_w = round(min(
                    max(_gate_w, _declared_by_pos[3][0]),
                    W - 4.0), 3)
        public_spaces.append(_public_space(
            spec, degs, "central_plaza", "plaza",
            px, py, plaza_w, plaza_d))
        anchors = [
            # North main building
            (round((W - _hall_w) / 2.0, 3),
             round(py + plaza_d + gap, 3),
             _hall_w, round(max(5.0, D - (py + plaza_d + gap) - 2.0), 3)),
            # West wing building
            (2.0, py, round(max(5.0, px - gap - 2.0), 3), plaza_d),
            # East wing building
            (round(px + plaza_w + gap, 3), py,
             round(max(5.0, W - (px + plaza_w + gap) - 2.0), 3), plaza_d),
            # South gate / reception building
            (round((W - _gate_w) / 2.0, 3), 2.0,
             _gate_w, round(max(4.5, py - gap - 2.0), 3)),
        ]
        roles = ["principal", "secondary", "secondary", "tertiary"]
        # Increment 252: a smaller declared footprint hugs the
        # plaza edge its anchor frames (north hall south, west
        # wing east, east wing west, gatehouse north).
        anchor_align = [("center", "south"), ("east", "center"),
                        ("west", "center"), ("center", "north")]
        principal_floors = spec.building_programs[0][1].site.max_floors
        for i, entry in enumerate(spec.building_programs[:len(anchors)]):
            name, prog, typ, sid = entry
            ax, ay, aw, ad = _fit_declared_footprint(
                spec, name, f"bldg_{i}", anchors[i], degs,
                align_x=anchor_align[i][0],
                align_y=anchor_align[i][1])
            slots.append(_place_slot(
                spec, f"bldg_{i}", name, ax, ay, aw, ad, prog, typ, sid,
                seed + i, degs, role=roles[i],
                floor_cap=floor_cap(roles[i], principal_floors)))
        if len(spec.building_programs) > len(anchors):
            degs.append(Degradation(
                "capability_gap", "masterplan:courtyard_complex",
                f"{len(spec.building_programs) - len(anchors)} extra buildings skipped (4-slot courtyard limit)"))

    elif spec.layout == "street_block":
        # Southern street promenade + row of street-facing buildings + shared rear garden
        street_d = 4.0
        public_spaces.append(_public_space(
            spec, degs, "promenade", "street", 0.0, 0.0, W, street_d))
        axes.append(UrbanAxis("axis_street", "street", (0.0, street_d / 2.0), (W, street_d / 2.0)))
        n = len(spec.building_programs)
        usable_w = W - 4.0 - gap * max(0, n - 1)
        slot_w = round(max(6.0, usable_w / max(1, n)), 3)
        slot_d = round(min(D * 0.52, max(6.0, D - street_d - 6.0)), 3)
        # Increment 256: declared footprints reallocate the
        # street cells, as courtyard anchors did in 255.
        # Audit: equal formula cells cap a reasonable wide
        # principal by construction (four buildings on the
        # default 48m site get 8m cells each), and the
        # formula depth (52% of site) caps a deep shop while
        # a formula rear garden holds the rest. Declared
        # widths take frontage from undeclared cells (floor
        # 6m); declared depth expands into the rear garden
        # (floor 6m deep). Whatever still does not fit is
        # capped-and-named per building. No excess
        # declaration -> formula cells unchanged.
        _declared = {e[0]: (float(e[1]), float(e[2]))
                     for e in spec.declared_footprints}
        cell_ws = [slot_w] * n
        if any(name in _declared
               and (_declared[name][0] > slot_w + 0.01
                    or _declared[name][1] > slot_d + 0.01)
               for name, _p, _t, _s in spec.building_programs):
            _needs = [_declared[name][0] if name in _declared
                      else slot_w
                      for name, _p, _t, _s
                      in spec.building_programs]
            _floors = [0.0 if name in _declared
                       else min(6.0, slot_w)
                       for name, _p, _t, _s
                       in spec.building_programs]
            cell_ws = _allocate_declared(
                _needs, _floors,
                [name in _declared
                 for name, _p, _t, _s in spec.building_programs],
                usable_w)
            _need_d = max(d for _w, d in _declared.values())
            _max_d = D - 13.0  # 5m frontage line + 1m + 6m garden + 1m
            _new_d = round(min(max(slot_d, _need_d),
                               max(slot_d, _max_d)), 3)
            degs.append(Degradation(
                "capability_gap",
                "masterplan:street_anchor_reallocation",
                f"declared footprints exceed the formula "
                f"street cells {slot_w:.2f}x{slot_d:.2f}m; "
                f"frontage reallocated to cells "
                f"{[round(v, 2) for v in cell_ws]}m and depth "
                f"to {_new_d:.2f}m (undeclared cell floor "
                f"6m, rear garden floor 6m; anything still "
                f"oversize is capped and named per building)"))
            slot_d = _new_d
        rear_y = round(street_d + slot_d + 2.0, 3)
        if D - rear_y > 2.0:
            public_spaces.append(_public_space(
                spec, degs, "rear_garden", "garden",
                2.0, rear_y, W - 4.0, D - rear_y - 1.0))
        if spec.skyline_gradient:
            degs.append(Degradation(
                "capability_gap", "masterplan:skyline",
                "skyline gradient not applied to street_block: a street "
                "wall reads as equal-height frontage; vary floors in "
                "the programs if a stepped skyline is wanted"))
        _cell_x = 2.0
        for i, (name, prog, typ, sid) in enumerate(spec.building_programs):
            bx = round(_cell_x, 3)
            _cell_x += cell_ws[i] + gap
            # Increment 252: declared footprint centred in its
            # street cell, frontage line (south edge) kept.
            bx, by, bw, bd = _fit_declared_footprint(
                spec, name, f"bldg_{i}",
                (bx, street_d + 1.0, cell_ws[i], slot_d), degs,
                align_x="center", align_y="south")
            slots.append(_place_slot(spec, f"bldg_{i}", name, bx, by, bw, bd, prog, typ, sid, seed + i, degs))

    elif spec.layout == "hillside_cluster":
        # Staggered contour terraces preserving south view corridors
        axes.append(UrbanAxis("axis_view", "view_corridor", (W / 2.0, D), (W / 2.0, 0.0)))
        n = len(spec.building_programs)
        rows = max(1, math.ceil(n / 2))
        row_step = round((D - 4.0) / rows, 3)
        public_spaces.append(_public_space(
            spec, degs, "view_spine", "plaza",
            round(W * 0.44, 3), 2.0, round(W * 0.12, 3), D - 4.0))
        top_row_start = (rows - 1) * 2
        principal_floors = max(
            (e[1].site.max_floors
             for e in spec.building_programs[top_row_start:]), default=1)
        # Increment 256: declared footprints reallocate the
        # hillside anchors, as courtyard did in 255. Audit:
        # the formula width (36% of site) stops short of the
        # view corridor it frames, and equal row steps cap a
        # deep declared building while an undeclared row
        # holds formula depth. A declared width widens its
        # anchor toward the spine, never into the protected
        # corridor (half width honoured); declared row depth
        # takes step from undeclared rows (floor 5.5m deep).
        # Whatever still does not fit is capped-and-named
        # per building. No excess -> formula anchors
        # unchanged.
        _formula_bw = round(W * 0.36, 3)
        _formula_bd = round(max(5.5, row_step - gap), 3)
        _declared = {e[0]: (float(e[1]), float(e[2]))
                     for e in spec.declared_footprints}
        row_steps = [row_step] * rows
        if any(name in _declared
               and (_declared[name][0] > _formula_bw + 0.01
                    or _declared[name][1] > _formula_bd + 0.01)
               for name, _p, _t, _s in spec.building_programs):
            _needs, _floors, _flags = [], [], []
            for _r in range(rows):
                _row_declared = [
                    _declared[e[0]][1]
                    for e in spec.building_programs[_r * 2:_r * 2 + 2]
                    if e[0] in _declared]
                if _row_declared:
                    _needs.append(max(_row_declared) + gap)
                    _floors.append(max(_row_declared) + gap)
                    _flags.append(True)
                else:
                    _needs.append(row_step)
                    _floors.append(min(row_step, 5.5 + gap))
                    _flags.append(False)
            row_steps = _allocate_declared(
                _needs, _floors, _flags, D - 4.0)
            degs.append(Degradation(
                "capability_gap",
                "masterplan:hillside_anchor_reallocation",
                f"declared footprints exceed the formula "
                f"hillside anchors "
                f"{_formula_bw:.2f}x{_formula_bd:.2f}m; row "
                f"steps reallocated from {row_step:.2f}m to "
                f"{[round(v, 2) for v in row_steps]}m and "
                f"declared widths widen toward the view spine "
                f"outside the protected corridor (undeclared "
                f"row floor 5.5m deep; anything still "
                f"oversize is capped and named per building)"))
        _row_y = [2.0]
        for _step in row_steps[:-1]:
            _row_y.append(round(_row_y[-1] + _step, 3))
        _max_bw = max(_formula_bw,
                      W / 2.0 - spec.corridor_half_width_m - 2.0)
        for i, (name, prog, typ, sid) in enumerate(spec.building_programs):
            row = i // 2
            col = i % 2
            role = "principal" if row == rows - 1 else "secondary"
            bw = _formula_bw
            if name in _declared:
                bw = round(min(max(_formula_bw,
                                   _declared[name][0]),
                               _max_bw), 3)
            bd = round(max(5.5, row_steps[row] - gap), 3)
            bx = round(2.0 if col == 0 else W - bw - 2.0, 3)
            by = round(_row_y[row]
                       + (1.5 if col == 1 else 0.0), 3)
            # Increment 252: declared footprint hugs the view
            # spine (west column east edge, east column west).
            bx, by, bw, bd = _fit_declared_footprint(
                spec, name, f"bldg_{i}", (bx, by, bw, bd), degs,
                align_x="east" if col == 0 else "west",
                align_y="center")
            slots.append(_place_slot(
                spec, f"bldg_{i}", name, bx, by, bw, bd, prog, typ, sid,
                seed + i, degs, role=role,
                floor_cap=floor_cap(role, principal_floors)))

    # Slots that spill past the site boundary are named per building;
    # layout formulas use minimum slot sizes that can overflow small sites.
    for s in slots:
        over = []
        if s.x_m < -1e-3:
            over.append(f"west by {-s.x_m:.2f}m")
        if s.y_m < -1e-3:
            over.append(f"south by {-s.y_m:.2f}m")
        if s.x_m + s.w_m > W + 1e-3:
            over.append(f"east by {s.x_m + s.w_m - W:.2f}m")
        if s.y_m + s.d_m > D + 1e-3:
            over.append(f"north by {s.y_m + s.d_m - D:.2f}m")
        if over:
            degs.append(Degradation(
                "site_overflow", s.id,
                f"{s.name} footprint extends beyond the {W:.2f}x{D:.2f}m site: "
                + ", ".join(over)))

    # Per-building degradations join the masterplan receipt (prefixed with
    # the slot id) so top-level consumers — including the hybrid compiler,
    # which reads only this list — never see a clean bill for a building
    # whose own plan degraded.
    for s in slots:
        if s.typology_plan is not None:
            for d in s.typology_plan.degradations:
                degs.append(Degradation(d.kind, f"{s.id}:{d.element_id}", d.detail))

    # Evaluate pairwise spacing & coverage
    min_spacing = float("inf")
    for i in range(len(slots)):
        for j in range(i + 1, len(slots)):
            dist = _rect_distance(slots[i], slots[j])
            min_spacing = min(min_spacing, dist)
            if dist < spec.min_building_spacing_m - 1e-3:
                degs.append(Degradation(
                    "site_overflow", f"{slots[i].id}:{slots[j].id}",
                    f"spacing {dist:.2f}m < min_building_spacing_m {spec.min_building_spacing_m:.2f}m"))
    if min_spacing == float("inf"):
        min_spacing = 0.0

    site_area = round(W * D, 2)
    total_fp = round(sum(s.typology_plan.metrics.footprint_area_m2 for s in slots if s.typology_plan), 2)
    total_gfa = round(sum(s.typology_plan.metrics.total_gfa_m2 for s in slots if s.typology_plan), 2)
    coverage = round(total_fp / max(1.0, site_area), 4)
    if coverage > spec.max_coverage_ratio:
        degs.append(Degradation(
            "site_overflow", "masterplan:coverage",
            f"coverage {coverage:.2%} exceeds max_coverage_ratio {spec.max_coverage_ratio:.2%}"))

    # WP-2 group rules. Corridor/setback checks always run (they only
    # report); the skyline hierarchy is judged only when the gradient
    # was requested, since equal eaves may be the design intent.
    corridor_degs = check_view_corridors(
        slots, axes, spec.corridor_half_width_m)
    degs.extend(corridor_degs)
    degs.extend(check_setback_coordination(
        slots, spec.min_building_spacing_m, spec.setback_height_factor))
    if spec.skyline_gradient and spec.layout != "street_block":
        degs.extend(check_skyline_gradient(slots, spec.principal_lead_m))

    metrics = MasterplanMetrics(
        layout=spec.layout,
        site_area_m2=site_area,
        building_count=len(slots),
        total_footprint_m2=total_fp,
        total_gfa_m2=total_gfa,
        coverage_ratio=coverage,
        far=round(total_gfa / max(1.0, site_area), 4),
        public_space_area_m2=round(sum(p.area_m2 for p in public_spaces), 2),
        min_actual_spacing_m=round(min_spacing, 3),
        max_plinth_height_m=round(max((s.plinth_height_m for s in slots), default=0.0), 3),
        max_eave_height_m=round(max((s.eave_height_m for s in slots), default=0.0), 3),
        principal_eave_height_m=round(min(
            (s.eave_height_m for s in slots if s.role == "principal"),
            default=0.0), 3),
        corridor_obstruction_count=len(corridor_degs),
    )
    return MasterplanResult(
        schema_version=DOCUMENT_SCHEMA_VERSION,
        name=spec.name,
        layout=spec.layout,
        site_width_m=W,
        site_depth_m=D,
        axes=axes,
        public_spaces=public_spaces,
        buildings=slots,
        metrics=metrics,
        degradations=degs,
    )


# ---------------------------------------------------------------------------
# WP-1 -> WP-2 bridge: subdivision parcels become BuildingSlots.
#
# solve_plot_subdivision (plot_polygon.py) partitions a large plot into
# street + plaza + parcels; until now nothing consumed the parcels, so
# the WP-1 output could not reach the hybrid compiler. This bridge
# places one BuildingSlot per parcel (programs assigned in parcel
# order) inside the parcel's setback buildable polygon.
#
# Borrowed idea, critically: CityEngine/CGA block subdivision hands
# each parcel to a building rule (adopted ordering: parcel first, then
# building). Rejected: CGA's implicit "building fills the parcel" —
# the slot keeps the program's own footprint, capped by the largest
# axis-aligned rectangle inscribed in the buildable polygon, and every
# cap, skip, or unbuilt parcel is a named Degradation. Slots stay
# axis-aligned (rotation_deg=0) because the hybrid compiler does not
# apply slot rotation yet; a rotated street therefore costs envelope
# area, which is measured and reported, never hidden.
# ---------------------------------------------------------------------------

def _inscribed_axis_rect(poly):
    """Largest axis-aligned rectangle inside a simple polygon.

    Candidate edges come from vertex coordinates (exact for the
    trapezoid/rectangle parcels subdivision emits; a rotated parcel
    gets a smaller, still-valid rectangle and the caller reports the
    utilisation loss). A candidate counts only if all corners lie in
    the polygon and no polygon edge crosses its interior, so the
    rectangle never overhangs a slanted or notched boundary.
    Returns (x, y, w, d) or None.
    """
    from .plot_polygon import point_in_poly_inclusive, \
        segment_crosses_open_rect
    pts = [(float(p[0]), float(p[1])) for p in poly]
    if len(pts) < 3:
        return None
    xs = sorted({p[0] for p in pts})
    ys = sorted({p[1] for p in pts})
    best = None
    best_area = 0.0
    m = len(pts)
    for i, x0 in enumerate(xs):
        for x1 in xs[i + 1:]:
            for j, y0 in enumerate(ys):
                for y1 in ys[j + 1:]:
                    area = (x1 - x0) * (y1 - y0)
                    if area <= best_area:
                        continue
                    if not all(point_in_poly_inclusive(cx, cy, pts)
                               for cx, cy in ((x0, y0), (x1, y0),
                                              (x1, y1), (x0, y1))):
                        continue
                    if any(segment_crosses_open_rect(
                            pts[k], pts[(k + 1) % m], x0, y0, x1, y1)
                           for k in range(m)):
                        continue
                    best = (x0, y0, x1 - x0, y1 - y0)
                    best_area = area
    return best


def masterplan_from_subdivision(
        subdivision, building_programs, *, name="subdivision",
        terrain=None, style_family="neo_chinese",
        min_building_spacing_m=4.0, max_coverage_ratio=0.55,
        skyline_gradient=False, principal_lead_m=1.5,
        setback_height_factor=None, interior_fitout=False,
        seed=0) -> MasterplanResult:
    """Place one building per subdivision parcel (WP-1 -> masterplan).

    ``building_programs`` is the same list of
    ``(name, Program, typology, style_id)`` tuples MasterplanSpec
    takes, assigned to parcels in subdivision order. Plaza-fronting
    (centre) parcels are principal, street-fronting ones secondary;
    ``skyline_gradient`` caps secondary floors one below the tallest
    principal program, exactly as solve_masterplan does. The result
    layout is ``"subdivision"`` and site_width/depth are the plot
    bounding box (the plot itself may be irregular — site_area_m2 is
    the true plot area, not width x depth). Subdivision degradations
    are carried into the receipt, prefixed ``subdivision:``, so a
    parcel the partition already flagged never reads as clean here.
    """
    if not building_programs:
        raise ValueError("building_programs requires at least one program")
    if not math.isfinite(min_building_spacing_m) \
            or min_building_spacing_m < 0:
        raise ValueError(
            f"min_building_spacing_m must be finite and >= 0, "
            f"got {min_building_spacing_m!r}")
    if not math.isfinite(max_coverage_ratio) \
            or not 0 < max_coverage_ratio <= 1:
        raise ValueError(
            f"max_coverage_ratio must be in (0, 1], "
            f"got {max_coverage_ratio!r}")
    if not math.isfinite(principal_lead_m) or principal_lead_m < 0:
        raise ValueError(
            f"principal_lead_m must be finite and >= 0, "
            f"got {principal_lead_m!r}")
    if setback_height_factor is not None and (
            not math.isfinite(setback_height_factor)
            or setback_height_factor < 0):
        raise ValueError(
            f"setback_height_factor must be finite and >= 0 or None, "
            f"got {setback_height_factor!r}")

    parcels = list(subdivision.parcels)
    all_pts = [pt for p in parcels for pt in p.polygon_m] \
        + [pt for poly in subdivision.street.polygons_m for pt in poly] \
        + [pt for poly in subdivision.plaza.polygons_m for pt in poly]
    if not all_pts:
        raise ValueError("subdivision carries no geometry to place on")
    xs = [pt[0] for pt in all_pts]
    ys = [pt[1] for pt in all_pts]
    width = round(max(xs) - min(xs), 3)
    depth = round(max(ys) - min(ys), 3)

    spec = MasterplanSpec(
        name=name, layout="subdivision", site_width_m=width,
        site_depth_m=depth, style_family=style_family,
        min_building_spacing_m=min_building_spacing_m,
        max_coverage_ratio=max_coverage_ratio,
        terrain=terrain if terrain is not None else TerrainGrid(),
        skyline_gradient=skyline_gradient,
        principal_lead_m=principal_lead_m,
        setback_height_factor=setback_height_factor,
        interior_fitout=interior_fitout,
        building_programs=list(building_programs))

    degs: list[Degradation] = [
        Degradation(d.kind, f"subdivision:{d.element_id}", d.detail)
        for d in subdivision.degradations]

    # Public spaces: PublicSpace is a rectangle, subdivision pieces
    # are polygons. Emit the bounding box and name the overstatement
    # whenever the polygon is not already that rectangle.
    public_spaces: list[PublicSpace] = []
    for space in (subdivision.street, subdivision.plaza):
        for idx, poly in enumerate(space.polygons_m):
            pxs = [pt[0] for pt in poly]
            pys = [pt[1] for pt in poly]
            bx, by = min(pxs), min(pys)
            bw, bd = max(pxs) - bx, max(pys) - by
            space_id = space.id if len(space.polygons_m) == 1 \
                else f"{space.id}_{idx}"
            public_spaces.append(_public_space(
                spec, degs, space_id, space.kind,
                round(bx, 3), round(by, 3), round(bw, 3), round(bd, 3)))
            # Shoelace area of this piece vs its bbox.
            piece_area = abs(sum(
                poly[k][0] * poly[(k + 1) % len(poly)][1]
                - poly[(k + 1) % len(poly)][0] * poly[k][1]
                for k in range(len(poly)))) / 2.0
            if bw * bd - piece_area > 0.01:
                degs.append(Degradation(
                    "capability_gap", space_id,
                    f"{space.kind} polygon area {piece_area:.1f}m2 is "
                    f"represented by its {bw * bd:.1f}m2 bounding box "
                    f"in PublicSpace; the rectangle overstates the "
                    f"paved area and may cover parcel corners — "
                    f"polygon public space is not modelled yet"))

    # Main-street axis through the plaza, along the dominant angle.
    axes: list[UrbanAxis] = []
    if subdivision.plaza.polygons_m:
        plaza_pts = subdivision.plaza.polygons_m[0]
        cx = sum(pt[0] for pt in plaza_pts) / len(plaza_pts)
        cy = sum(pt[1] for pt in plaza_pts) / len(plaza_pts)
        rad = math.radians(subdivision.dominant_angle_deg)
        ux, uy = math.cos(rad), math.sin(rad)
        proj = [(pt[0] - cx) * ux + (pt[1] - cy) * uy for pt in all_pts]
        lo, hi = min(proj), max(proj)
        axes.append(UrbanAxis(
            "axis_main_street", "street",
            (round(cx + lo * ux, 3), round(cy + lo * uy, 3)),
            (round(cx + hi * ux, 3), round(cy + hi * uy, 3))))

    principal_floors = max(
        (entry[1].site.max_floors
         for entry, parcel in zip(building_programs, parcels)
         if parcel.frontage_kind == "plaza"),
        default=0)

    slots: list[BuildingSlot] = []
    for i, parcel in enumerate(parcels):
        if i >= len(building_programs):
            degs.append(Degradation(
                "capability_gap", parcel.id,
                f"parcel {parcel.id} ({parcel.area_m2:.0f}m2, "
                f"{parcel.frontage_kind} frontage) left unbuilt: "
                f"only {len(building_programs)} building programs "
                f"for {len(parcels)} parcels"))
            continue
        bname, prog, typ, sid = building_programs[i]
        role = "principal" if parcel.frontage_kind == "plaza" \
            else "secondary"
        rect = _inscribed_axis_rect(parcel.buildable_polygon_m)
        if rect is None:
            degs.append(Degradation(
                "site_overflow", parcel.id,
                f"{bname} not placed: parcel {parcel.id} buildable "
                f"envelope ({parcel.buildable_area_m2:.1f}m2) holds "
                f"no axis-aligned rectangle — setback collapse or a "
                f"sliver parcel; the program is skipped, not shrunk "
                f"to zero"))
            continue
        rx, ry, rw, rd = rect
        util = (rw * rd) / parcel.buildable_area_m2 \
            if parcel.buildable_area_m2 > 0 else 0.0
        if util < 0.98:
            degs.append(Degradation(
                "capability_gap", parcel.id,
                f"axis-aligned slot envelope uses {util:.1%} of "
                f"parcel {parcel.id} buildable polygon "
                f"({rw * rd:.0f}m2 of {parcel.buildable_area_m2:.0f}m2); "
                f"the remainder is yard/landscape — slots are not "
                f"rotated to the street because the hybrid compiler "
                f"does not apply slot rotation yet"))
        bw = min(prog.site.width_m, rw)
        bd = min(prog.site.depth_m, rd)
        if bw < prog.site.width_m - 1e-9 \
                or bd < prog.site.depth_m - 1e-9:
            degs.append(Degradation(
                "site_overflow", parcel.id,
                f"{bname} footprint {prog.site.width_m:.1f}x"
                f"{prog.site.depth_m:.1f}m exceeds parcel {parcel.id} "
                f"inscribed envelope {rw:.1f}x{rd:.1f}m; slot shrunk "
                f"to {bw:.1f}x{bd:.1f}m and the program re-solved "
                f"at that size"))
        # Hug the frontage edge of the envelope, centred along it:
        # buildings address the street/plaza, rear yard stays behind.
        frad = math.radians(parcel.facing_deg)
        fx, fy = math.cos(frad), math.sin(frad)
        if abs(fy) >= abs(fx):
            bx = rx + (rw - bw) / 2.0
            by = ry if fy < 0 else ry + rd - bd
        else:
            bx = rx if fx < 0 else rx + rw - bw
            by = ry + (rd - bd) / 2.0
        if min(abs(fx), abs(fy)) > 0.02:
            degs.append(Degradation(
                "capability_gap", parcel.id,
                f"parcel {parcel.id} faces {parcel.facing_deg:.1f}deg, "
                f"not axis-aligned; {bname} is placed unrotated "
                f"(rotation_deg=0) against the dominant frontage "
                f"edge — true street alignment awaits slot rotation "
                f"in the hybrid compiler"))
        floor_cap = None
        if skyline_gradient and role != "principal" \
                and principal_floors > 0:
            floor_cap = max(1, principal_floors - 1)
        slots.append(_place_slot(
            spec, f"bldg_{i}", bname, bx, by, bw, bd, prog, typ, sid,
            seed + i, degs, role=role, floor_cap=floor_cap))

    if len(building_programs) > len(parcels):
        skipped = ", ".join(e[0] for e in building_programs[len(parcels):])
        degs.append(Degradation(
            "capability_gap", "masterplan:subdivision",
            f"{len(building_programs) - len(parcels)} extra buildings "
            f"skipped ({len(parcels)} parcels): {skipped}"))

    for s in slots:
        if s.typology_plan is not None:
            for d in s.typology_plan.degradations:
                degs.append(Degradation(
                    d.kind, f"{s.id}:{d.element_id}", d.detail))

    min_spacing = float("inf")
    for i in range(len(slots)):
        for j in range(i + 1, len(slots)):
            dist = _rect_distance(slots[i], slots[j])
            min_spacing = min(min_spacing, dist)
            if dist < min_building_spacing_m - 1e-3:
                degs.append(Degradation(
                    "site_overflow", f"{slots[i].id}:{slots[j].id}",
                    f"spacing {dist:.2f}m < min_building_spacing_m "
                    f"{min_building_spacing_m:.2f}m"))
    if min_spacing == float("inf"):
        min_spacing = 0.0

    site_area = round(subdivision.plot_area_m2, 2)
    total_fp = round(sum(
        s.typology_plan.metrics.footprint_area_m2
        for s in slots if s.typology_plan), 2)
    total_gfa = round(sum(
        s.typology_plan.metrics.total_gfa_m2
        for s in slots if s.typology_plan), 2)
    coverage = round(total_fp / max(1.0, site_area), 4)
    if coverage > max_coverage_ratio:
        degs.append(Degradation(
            "site_overflow", "masterplan:coverage",
            f"coverage {coverage:.2%} exceeds max_coverage_ratio "
            f"{max_coverage_ratio:.2%}"))

    degs.extend(check_setback_coordination(
        slots, min_building_spacing_m, setback_height_factor))
    if skyline_gradient:
        degs.extend(check_skyline_gradient(slots, principal_lead_m))

    metrics = MasterplanMetrics(
        layout="subdivision",
        site_area_m2=site_area,
        building_count=len(slots),
        total_footprint_m2=total_fp,
        total_gfa_m2=total_gfa,
        coverage_ratio=coverage,
        far=round(total_gfa / max(1.0, site_area), 4),
        public_space_area_m2=round(subdivision.public_area_m2, 2),
        min_actual_spacing_m=round(min_spacing, 3),
        max_plinth_height_m=round(max(
            (s.plinth_height_m for s in slots), default=0.0), 3),
        max_eave_height_m=round(max(
            (s.eave_height_m for s in slots), default=0.0), 3),
        principal_eave_height_m=round(min(
            (s.eave_height_m for s in slots if s.role == "principal"),
            default=0.0), 3),
        corridor_obstruction_count=0,
    )
    return MasterplanResult(
        schema_version=DOCUMENT_SCHEMA_VERSION,
        name=name,
        layout="subdivision",
        site_width_m=width,
        site_depth_m=depth,
        axes=axes,
        public_spaces=public_spaces,
        buildings=slots,
        metrics=metrics,
        degradations=degs,
    )
