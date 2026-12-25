"""Architectural Massing Typologies & Multi-Wing Spatial Solver.

Breaks Parti out of the single-rectangle guillotine-slicing prison while
preserving every core discipline: deterministic solving, typed IR,
separate metrics, and honest named degradations.

A typology defines the organizing spatial idea (*parti*) BEFORE rooms
are subdivided:
- ``bar``             : single rectangular volume (compatible with v1)
- ``l_wing``          : two perpendicular wings framing a corner courtyard
- ``u_courtyard``     : three wings embracing an open courtyard
- ``o_courtyard``     : four wings around an enclosed interior courtyard
                        (四合院 / European perimeter courtyard)
- ``podium_tower``    : wider lower podium + setback upper tower + terrace
- ``stepped_terrace`` : volumes stepping back per storey for views/daylight

Each wing is a typed ``MassingVolume`` with a spatial role (main /
private / service / entry / tower). ``solve_typology`` allocates the
functional ``Program`` across wings by architectural zoning rules,
solves each wing deterministically, and assembles a unified
``TypologyPlan`` carrying real negative spaces (``CourtyardVoid``),
2D polygon-with-holes footprint, and grid-snap metrics.
"""
from __future__ import annotations

import math
from dataclasses import asdict, dataclass, field
from typing import Optional

from .ir import (DOCUMENT_SCHEMA_VERSION, BuildingPlan, Degradation,
                 FloorPlan, PlacedRoom, Program, RoomProgram, RoomUse,
                 Site, Source)
from .solver import score, solve
from .structure import StructureParams

TYPOLOGIES = (
    "bar",
    "l_wing",
    "u_courtyard",
    "o_courtyard",
    "podium_tower",
    "stepped_terrace",
)

_PUBLIC_USES = {
    RoomUse.ENTRY, RoomUse.LIVING, RoomUse.DINING,
    RoomUse.CAFE_SEATING, RoomUse.OFFICE, RoomUse.MEETING,
}
_SERVICE_USES = {
    RoomUse.KITCHEN, RoomUse.BATHROOM, RoomUse.WC,
    RoomUse.UTILITY, RoomUse.STORAGE, RoomUse.COUNTER, RoomUse.PANTRY,
}
_PRIVATE_USES = {RoomUse.BEDROOM, RoomUse.STUDY}


@dataclass(frozen=True)
class MassingVolume:
    """One constituent solid volume (wing/podium/tower) of a parti."""
    id: str
    role: str                    # main | east_wing | west_wing | entry_wing | podium | tower | terrace
    x_m: float
    y_m: float
    w_m: float
    d_m: float
    base_floor: int = 0
    floors: int = 1
    floor_height_m: float = 3.0
    courtyard_edge: str = ""     # north | south | east | west | ""

    @property
    def footprint_area_m2(self) -> float:
        return self.w_m * self.d_m

    @property
    def gfa_m2(self) -> float:
        return self.w_m * self.d_m * self.floors


@dataclass(frozen=True)
class CourtyardVoid:
    """Explicit negative space (courtyard / forecourt / terrace)."""
    id: str
    kind: str                    # interior_courtyard | forecourt | corner_court | terrace
    x_m: float
    y_m: float
    w_m: float
    d_m: float
    elevation_m: float = 0.0

    @property
    def area_m2(self) -> float:
        return self.w_m * self.d_m


@dataclass(frozen=True)
class FootprintPolygon:
    """Ground-level building footprint as outer CCW ring + optional CW holes."""
    outer_m: tuple               # tuple[(x, y), ...]
    holes_m: tuple = ()          # tuple[tuple[(x, y), ...], ...]
    area_m2: float = 0.0
    perimeter_m: float = 0.0


@dataclass
class TypologyMetrics:
    typology: str
    volume_count: int
    courtyard_count: int
    footprint_area_m2: float
    courtyard_area_m2: float
    total_gfa_m2: float
    courtyard_ratio: float       # courtyard / site area
    grid_aligned_walls: int
    total_room_walls: int
    room_area_error_mean: float
    adjacency_satisfied: int
    adjacency_total: int


@dataclass
class TypologyPlan:
    schema_version: str
    typology: str
    site: Site
    volumes: list                # list[MassingVolume]
    courtyards: list             # list[CourtyardVoid]
    footprint: FootprintPolygon
    floor_plan: FloorPlan
    metrics: TypologyMetrics
    degradations: list = field(default_factory=list)

    def to_building_plan(self, program: Program) -> BuildingPlan:
        """Bridge to BuildingPlan IR so existing downstream layers work."""
        return BuildingPlan(
            program=program,
            plan=self.floor_plan,
            degradations=list(self.degradations),
        )

    def to_dict(self) -> dict:
        return asdict(self)


def _snap_to_module(value_m: float, module_m: float, min_m: float) -> float:
    if module_m <= 0:
        return max(min_m, round(value_m, 3))
    snapped = round(value_m / module_m) * module_m
    return round(max(min_m, snapped), 3)


def _rect_poly_ccw(x: float, y: float, w: float, d: float) -> tuple:
    return (
        (round(x, 4), round(y, 4)),
        (round(x + w, 4), round(y, 4)),
        (round(x + w, 4), round(y + d, 4)),
        (round(x, 4), round(y + d, 4)),
    )


def _rect_poly_cw(x: float, y: float, w: float, d: float) -> tuple:
    return tuple(reversed(_rect_poly_ccw(x, y, w, d)))


def generate_typology_massing(
    site: Site,
    typology: str = "bar",
    structure_module_m: float = 0.0,
) -> tuple[list[MassingVolume], list[CourtyardVoid], FootprintPolygon, list[Degradation]]:
    """Derive deterministic massing volumes & negative spaces for a typology."""
    if typology not in TYPOLOGIES:
        raise ValueError(f"unknown typology {typology!r}; choose from {TYPOLOGIES}")

    W, D = site.width_m, site.depth_m
    F, H = site.max_floors, site.floor_height_m
    degs: list[Degradation] = []
    volumes: list[MassingVolume] = []
    courtyards: list[CourtyardVoid] = []

    if typology == "bar":
        volumes.append(MassingVolume("main", "main", 0.0, 0.0, W, D, 0, F, H))
        fp = FootprintPolygon(
            outer_m=_rect_poly_ccw(0.0, 0.0, W, D),
            area_m2=round(W * D, 3),
            perimeter_m=round(2 * (W + D), 3),
        )
        return volumes, courtyards, fp, degs

    if typology == "l_wing":
        # Main north bar + west wing framing a south-east sunny courtyard
        main_d = _snap_to_module(D * 0.52, structure_module_m, min(3.6, D * 0.45))
        wing_w = _snap_to_module(W * 0.44, structure_module_m, min(3.6, W * 0.4))
        wing_d = round(D - main_d, 3)
        if wing_d < 2.8 or (W - wing_w) < 2.8:
            degs.append(Degradation(
                "capability_gap", "typology:l_wing",
                f"site {W:.1f}x{D:.1f}m too tight for generous L-courtyard; "
                f"courtyard {W - wing_w:.1f}x{wing_d:.1f}m"))
        volumes = [
            MassingVolume("main", "main", 0.0, wing_d, W, main_d, 0, F, H, "south"),
            MassingVolume("west_wing", "private", 0.0, 0.0, wing_w, wing_d, 0, max(1, F), H, "east"),
        ]
        courtyards = [
            CourtyardVoid("court_se", "corner_court", wing_w, 0.0, round(W - wing_w, 3), wing_d, 0.0),
        ]
        outer = (
            (0.0, 0.0),
            (round(wing_w, 4), 0.0),
            (round(wing_w, 4), round(wing_d, 4)),
            (round(W, 4), round(wing_d, 4)),
            (round(W, 4), round(D, 4)),
            (0.0, round(D, 4)),
        )
        area = round(W * main_d + wing_w * wing_d, 3)
        perim = round(2 * (W + D), 3)
        return volumes, courtyards, FootprintPolygon(outer, (), area, perim), degs

    if typology == "u_courtyard":
        # North main hall + West & East side wings embracing a south courtyard
        main_d = _snap_to_module(D * 0.44, structure_module_m, min(3.6, D * 0.4))
        wing_w = _snap_to_module(W * 0.28, structure_module_m, min(3.0, W * 0.28))
        wing_d = round(D - main_d, 3)
        court_w = round(W - 2 * wing_w, 3)
        if court_w < 3.0 or wing_d < 2.8:
            degs.append(Degradation(
                "capability_gap", "typology:u_courtyard",
                f"site {W:.1f}x{D:.1f}m yields narrow U-courtyard ({court_w:.1f}x{wing_d:.1f}m)"))
            # Clamp wings so courtyard remains positive
            wing_w = round(min(wing_w, W * 0.35), 3)
            court_w = round(W - 2 * wing_w, 3)
        volumes = [
            MassingVolume("main", "main", 0.0, wing_d, W, main_d, 0, F, H, "south"),
            MassingVolume("west_wing", "private", 0.0, 0.0, wing_w, wing_d, 0, max(1, F), H, "east"),
            MassingVolume("east_wing", "service", round(W - wing_w, 3), 0.0, wing_w, wing_d, 0, max(1, F), H, "west"),
        ]
        courtyards = [
            CourtyardVoid("court_south", "forecourt", wing_w, 0.0, court_w, wing_d, 0.0),
        ]
        outer = (
            (0.0, 0.0), (round(wing_w, 4), 0.0),
            (round(wing_w, 4), round(wing_d, 4)),
            (round(W - wing_w, 4), round(wing_d, 4)),
            (round(W - wing_w, 4), 0.0), (round(W, 4), 0.0),
            (round(W, 4), round(D, 4)), (0.0, round(D, 4)),
        )
        area = round(W * main_d + 2 * wing_w * wing_d, 3)
        perim = round(2 * (W + D) + 2 * wing_d, 3)
        return volumes, courtyards, FootprintPolygon(outer, (), area, perim), degs

    if typology == "o_courtyard":
        # Four wings enclosing a central interior courtyard (四合院 / perimeter block)
        north_d = _snap_to_module(D * 0.32, structure_module_m, min(3.4, D * 0.30))
        south_d = _snap_to_module(D * 0.24, structure_module_m, min(2.8, D * 0.24))
        side_w = _snap_to_module(W * 0.24, structure_module_m, min(2.8, W * 0.25))
        court_w = round(W - 2 * side_w, 3)
        court_d = round(D - north_d - south_d, 3)
        if court_w < 3.0 or court_d < 3.0:
            degs.append(Degradation(
                "capability_gap", "typology:o_courtyard",
                f"site {W:.1f}x{D:.1f}m yields small interior courtyard ({court_w:.1f}x{court_d:.1f}m)"))
            side_w = round(min(side_w, W * 0.32), 3)
            north_d = round(min(north_d, D * 0.34), 3)
            south_d = round(min(south_d, D * 0.26), 3)
            court_w = round(W - 2 * side_w, 3)
            court_d = round(D - north_d - south_d, 3)
        volumes = [
            MassingVolume("main", "main", 0.0, round(D - north_d, 3), W, north_d, 0, F, H, "south"),
            MassingVolume("entry_wing", "entry_wing", 0.0, 0.0, W, south_d, 0, 1, H, "north"),
            MassingVolume("west_wing", "private", 0.0, south_d, side_w, court_d, 0, max(1, F - 1), H, "east"),
            MassingVolume("east_wing", "service", round(W - side_w, 3), south_d, side_w, court_d, 0, max(1, F - 1), H, "west"),
        ]
        courtyards = [
            CourtyardVoid("court_center", "interior_courtyard", side_w, south_d, court_w, court_d, 0.0),
        ]
        outer = _rect_poly_ccw(0.0, 0.0, W, D)
        hole = _rect_poly_cw(side_w, south_d, court_w, court_d)
        area = round(W * D - court_w * court_d, 3)
        perim = round(2 * (W + D) + 2 * (court_w + court_d), 3)
        return volumes, courtyards, FootprintPolygon(outer, (hole,), area, perim), degs

    if typology == "podium_tower":
        podium_floors = 1
        tower_floors = max(1, F - podium_floors)
        if F < 2:
            degs.append(Degradation(
                "capability_gap", "typology:podium_tower",
                "podium_tower needs >= 2 storeys; adding 1 upper setback storey"))
            tower_floors = 1
        inset_x = round(W * 0.16, 3)
        inset_y = round(D * 0.18, 3)
        tw = round(W - 2 * inset_x, 3)
        td = round(D - inset_y, 3)
        volumes = [
            MassingVolume("podium", "podium", 0.0, 0.0, W, D, 0, podium_floors, H),
            MassingVolume("tower", "tower", inset_x, inset_y, tw, td, podium_floors, tower_floors, H),
        ]
        courtyards = [
            CourtyardVoid("terrace_south", "terrace", 0.0, 0.0, W, inset_y, podium_floors * H),
        ]
        fp = FootprintPolygon(_rect_poly_ccw(0.0, 0.0, W, D), (), round(W * D, 3), round(2 * (W + D), 3))
        return volumes, courtyards, fp, degs

    # stepped_terrace
    total_f = max(2, F)
    if F < 2:
        degs.append(Degradation(
            "capability_gap", "typology:stepped_terrace",
            "stepped_terrace needs >= 2 storeys; using 2 stepped tiers"))
    step_d = round(D * 0.22 / max(1, total_f - 1), 3)
    for fl in range(total_f):
        y0 = round(fl * step_d, 3)
        d_fl = round(D - y0, 3)
        volumes.append(MassingVolume(f"tier_{fl}", "main" if fl == 0 else "terrace", 0.0, y0, W, d_fl, fl, 1, H))
        if fl > 0:
            courtyards.append(CourtyardVoid(
                f"terrace_f{fl}", "terrace", 0.0, round((fl - 1) * step_d, 3),
                W, step_d, fl * H))
    fp = FootprintPolygon(_rect_poly_ccw(0.0, 0.0, W, D), (), round(W * D, 3), round(2 * (W + D), 3))
    return volumes, courtyards, fp, degs


def _assign_rooms_to_volumes(
    rooms: list[RoomProgram],
    volumes: list[MassingVolume],
) -> dict[str, list[RoomProgram]]:
    """Architecturally zone rooms into typology wings by role & capacity."""
    by_vol: dict[str, list[RoomProgram]] = {v.id: [] for v in volumes}
    if len(volumes) == 1:
        by_vol[volumes[0].id] = list(rooms)
        return by_vol

    vol_cap = {v.id: v.gfa_m2 for v in volumes}
    vol_used = {v.id: 0.0 for v in volumes}

    def pick_volume(room: RoomProgram) -> str:
        # Filter volumes that cover the room's floor
        eligible = [
            v for v in volumes
            if v.base_floor <= room.floor < v.base_floor + v.floors
        ]
        if not eligible:
            eligible = volumes

        def score_vol(v: MassingVolume) -> float:
            role_bonus = 0.0
            if room.use == RoomUse.ENTRY and v.role == "entry_wing":
                role_bonus = -50.0
            elif room.use in _PUBLIC_USES and v.role in ("main", "podium"):
                role_bonus = -30.0
            elif room.use in _PRIVATE_USES and v.role in ("private", "tower", "terrace"):
                role_bonus = -25.0
            elif room.use in _SERVICE_USES and v.role in ("service", "entry_wing", "podium"):
                role_bonus = -20.0
            fill_ratio = (vol_used[v.id] + room.target_area_m2) / max(1.0, vol_cap[v.id])
            return role_bonus + fill_ratio * 15.0

        best = min(eligible, key=score_vol)
        vol_used[best.id] += room.target_area_m2
        return best.id

    # Sort largest rooms first so anchor spaces claim their preferred wings
    for r in sorted(rooms, key=lambda x: -x.target_area_m2):
        vid = pick_volume(r)
        by_vol[vid].append(r)

    return by_vol


def _count_grid_alignment(rooms: list[PlacedRoom], module_m: float, eps: float = 0.15) -> tuple[int, int]:
    if module_m <= 0:
        return 0, len(rooms) * 4
    aligned = 0
    total = 0
    for r in rooms:
        for coord in (r.x, r.x + r.w, r.y, r.y + r.d):
            total += 1
            rem = abs(coord - round(coord / module_m) * module_m)
            if rem <= eps:
                aligned += 1
    return aligned, total


def solve_typology(
    program: Program,
    typology: str = "l_wing",
    seed: int = 0,
    strategy: str = "balanced",
    structure_params: Optional[StructureParams] = None,
) -> TypologyPlan:
    """Solve a functional program inside an architectural massing typology."""
    module_m = structure_params.target_bay_m if structure_params else 0.0
    volumes, courtyards, footprint, degs = generate_typology_massing(
        program.site, typology=typology, structure_module_m=module_m,
    )

    if typology == "bar":
        fp = solve(program, seed=seed, strategy=strategy)
        metrics_eval = score(program, fp)
        aligned, total_w = _count_grid_alignment(fp.rooms, module_m)
        tm = TypologyMetrics(
            typology=typology,
            volume_count=1,
            courtyard_count=0,
            footprint_area_m2=footprint.area_m2,
            courtyard_area_m2=0.0,
            total_gfa_m2=round(sum(v.gfa_m2 for v in volumes), 2),
            courtyard_ratio=0.0,
            grid_aligned_walls=aligned,
            total_room_walls=total_w,
            room_area_error_mean=round(metrics_eval.get("area_error", 0.0), 4),
            adjacency_satisfied=metrics_eval.get("adjacency_hit", 0),
            adjacency_total=metrics_eval.get("adjacency_total", 0),
        )
        return TypologyPlan(
            schema_version=DOCUMENT_SCHEMA_VERSION,
            typology=typology,
            site=program.site,
            volumes=volumes,
            courtyards=courtyards,
            footprint=footprint,
            floor_plan=fp,
            metrics=tm,
            degradations=list(fp.degradations) + degs,
        )

    assigned = _assign_rooms_to_volumes(program.rooms, volumes)
    placed_all: list[PlacedRoom] = []
    wing_degs: list[Degradation] = list(degs)

    for vol in volumes:
        vol_rooms = assigned[vol.id]
        if not vol_rooms:
            # Reserve an unassigned architectural hall/gallery so the wing is not silent
            wing_degs.append(Degradation(
                "capability_gap", vol.id,
                f"wing {vol.id} ({vol.role}) received no rooms from program; "
                "reserved as open gallery/veranda"))
            placed_all.append(PlacedRoom(
                id=f"{vol.id}_gallery",
                use=RoomUse.CORRIDOR,
                x=vol.x_m, y=vol.y_m, w=vol.w_m, d=vol.d_m,
                floor=vol.base_floor, source=Source.RULE,
            ))
            continue

        local_ids = {r.id for r in vol_rooms}
        local_rooms = [
            RoomProgram(
                id=r.id,
                use=r.use,
                target_area_m2=r.target_area_m2,
                min_width_m=r.min_width_m,
                needs_daylight=r.needs_daylight,
                adjacent_to=tuple(a for a in r.adjacent_to if a in local_ids),
                source=r.source,
                locked=r.locked,
                floor=max(0, min(vol.floors - 1, r.floor - vol.base_floor)),
            )
            for r in vol_rooms
        ]
        sub_site = Site(
            width_m=vol.w_m,
            depth_m=vol.d_m,
            entrance_edge=vol.courtyard_edge or program.site.entrance_edge,
            max_floors=vol.floors,
            floor_height_m=vol.floor_height_m,
        )
        sub_prog = Program(
            building_type=program.building_type,
            rooms=local_rooms,
            site=sub_site,
            corridor_width_m=0.0 if len(local_rooms) <= 3 else min(program.corridor_width_m, 1.2),
        )
        sub_fp = solve(sub_prog, seed=seed, strategy=strategy)
        for pr in sub_fp.rooms:
            rid = pr.id if pr.id != "corridor" else f"{vol.id}_corridor"
            placed_all.append(PlacedRoom(
                id=rid,
                use=pr.use,
                x=round(vol.x_m + pr.x, 4),
                y=round(vol.y_m + pr.y, 4),
                w=round(pr.w, 4),
                d=round(pr.d, 4),
                floor=vol.base_floor + pr.floor,
                source=pr.source,
                locked=pr.locked,
            ))
        wing_degs.extend(sub_fp.degradations)

    # Check cross-wing requested adjacencies honestly
    by_id = {r.id: r for r in placed_all}
    adj_total = 0
    adj_hit = 0
    seen_pairs = set()
    for r in program.rooms:
        for a in r.adjacent_to:
            pair = tuple(sorted((r.id, a)))
            if pair in seen_pairs:
                continue
            seen_pairs.add(pair)
            adj_total += 1
            ra, rb = by_id.get(pair[0]), by_id.get(pair[1])
            if ra and rb and ra.touches(rb, eps=0.05):
                adj_hit += 1
            else:
                wing_degs.append(Degradation(
                    "adjacency_missed", pair[0],
                    f"{pair[0]} and {pair[1]} separated across wings in {typology}"))

    area_errs = []
    for r in program.rooms:
        pr = by_id.get(r.id)
        if pr:
            area_errs.append(abs(pr.area_m2 - r.target_area_m2) / max(0.1, r.target_area_m2))

    unified_fp = FloorPlan(rooms=placed_all, site=program.site, degradations=wing_degs)
    aligned, total_w = _count_grid_alignment(placed_all, module_m)
    court_area = round(sum(c.area_m2 for c in courtyards), 3)
    tm = TypologyMetrics(
        typology=typology,
        volume_count=len(volumes),
        courtyard_count=len(courtyards),
        footprint_area_m2=footprint.area_m2,
        courtyard_area_m2=court_area,
        total_gfa_m2=round(sum(v.gfa_m2 for v in volumes), 2),
        courtyard_ratio=round(court_area / max(1.0, program.site.area_m2), 4),
        grid_aligned_walls=aligned,
        total_room_walls=total_w,
        room_area_error_mean=round(sum(area_errs) / max(1, len(area_errs)), 4),
        adjacency_satisfied=adj_hit,
        adjacency_total=adj_total,
    )
    return TypologyPlan(
        schema_version=DOCUMENT_SCHEMA_VERSION,
        typology=typology,
        site=program.site,
        volumes=volumes,
        courtyards=courtyards,
        footprint=footprint,
        floor_plan=unified_fp,
        metrics=tm,
        degradations=wing_degs,
    )


def typology_candidates(
    program: Program,
    typologies: tuple = ("bar", "l_wing", "u_courtyard"),
    seed: int = 0,
    structure_params: Optional[StructureParams] = None,
) -> list[TypologyPlan]:
    """Generate genuinely distinct architectural parti candidates."""
    return [
        solve_typology(program, typology=t, seed=seed, structure_params=structure_params)
        for t in typologies
    ]
