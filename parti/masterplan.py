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
    building_programs: list = field(default_factory=list)  # list[tuple[name, Program, typology, style_id]]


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

    fitted_site = Site(
        width_m=round(w, 3),
        depth_m=round(d, 3),
        entrance_edge=prog.site.entrance_edge,
        max_floors=prog.site.max_floors,
        floor_height_m=prog.site.floor_height_m,
    )
    fitted_prog = Program(
        building_type=prog.building_type,
        rooms=list(prog.rooms),
        site=fitted_site,
        corridor_width_m=prog.corridor_width_m,
        stair_core=prog.stair_core,
    )
    tp = solve_typology(fitted_prog, typology=typology, seed=seed)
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


def solve_masterplan(spec: MasterplanSpec, seed: int = 0) -> MasterplanResult:
    """Deterministically lay out axes, public spaces, and buildings on a site."""
    if spec.layout not in MASTERPLAN_LAYOUTS:
        raise ValueError(f"unknown masterplan layout {spec.layout!r}")
    if not spec.building_programs:
        raise ValueError("MasterplanSpec requires at least one building program")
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
    axes: list[UrbanAxis] = []
    public_spaces: list[PublicSpace] = []
    slots: list[BuildingSlot] = []

    if spec.layout == "single_plot":
        name, prog, typ, sid = spec.building_programs[0]
        bw = min(prog.site.width_m, W - 4.0)
        bd = min(prog.site.depth_m, D - 4.0)
        bx = round((W - bw) / 2.0, 3)
        by = round(D - bd - 2.0, 3)
        axes.append(UrbanAxis("axis_entry", "pedestrian", (W / 2.0, 0.0), (W / 2.0, by)))
        public_spaces.append(_public_space(
            spec, degs, "front_garden", "garden",
            2.0, 0.0, max(2.0, W - 4.0), max(2.0, by)))
        slots.append(_place_slot(spec, "bldg_0", name, bx, by, bw, bd, prog, typ, sid, seed, degs))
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
        public_spaces.append(_public_space(
            spec, degs, "central_plaza", "plaza",
            px, py, plaza_w, plaza_d))
        anchors = [
            # North main building
            (round(W * 0.22, 3), round(py + plaza_d + gap, 3),
             round(W * 0.56, 3), round(max(5.0, D - (py + plaza_d + gap) - 2.0), 3)),
            # West wing building
            (2.0, py, round(max(5.0, px - gap - 2.0), 3), plaza_d),
            # East wing building
            (round(px + plaza_w + gap, 3), py,
             round(max(5.0, W - (px + plaza_w + gap) - 2.0), 3), plaza_d),
            # South gate / reception building
            (round(W * 0.26, 3), 2.0,
             round(W * 0.48, 3), round(max(4.5, py - gap - 2.0), 3)),
        ]
        for i, entry in enumerate(spec.building_programs[:len(anchors)]):
            name, prog, typ, sid = entry
            ax, ay, aw, ad = anchors[i]
            slots.append(_place_slot(spec, f"bldg_{i}", name, ax, ay, aw, ad, prog, typ, sid, seed + i, degs))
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
        rear_y = round(street_d + slot_d + 2.0, 3)
        if D - rear_y > 2.0:
            public_spaces.append(_public_space(
                spec, degs, "rear_garden", "garden",
                2.0, rear_y, W - 4.0, D - rear_y - 1.0))
        for i, (name, prog, typ, sid) in enumerate(spec.building_programs):
            bx = round(2.0 + i * (slot_w + gap), 3)
            slots.append(_place_slot(spec, f"bldg_{i}", name, bx, street_d + 1.0, slot_w, slot_d, prog, typ, sid, seed + i, degs))

    elif spec.layout == "hillside_cluster":
        # Staggered contour terraces preserving south view corridors
        axes.append(UrbanAxis("axis_view", "view_corridor", (W / 2.0, D), (W / 2.0, 0.0)))
        n = len(spec.building_programs)
        rows = max(1, math.ceil(n / 2))
        row_step = round((D - 4.0) / rows, 3)
        public_spaces.append(_public_space(
            spec, degs, "view_spine", "plaza",
            round(W * 0.44, 3), 2.0, round(W * 0.12, 3), D - 4.0))
        for i, (name, prog, typ, sid) in enumerate(spec.building_programs):
            row = i // 2
            col = i % 2
            bw = round(W * 0.36, 3)
            bd = round(max(5.5, row_step - gap), 3)
            bx = round(2.0 if col == 0 else W - bw - 2.0, 3)
            by = round(2.0 + row * row_step + (1.5 if col == 1 else 0.0), 3)
            slots.append(_place_slot(spec, f"bldg_{i}", name, bx, by, bw, bd, prog, typ, sid, seed + i, degs))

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
