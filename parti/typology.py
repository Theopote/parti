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
from .solver import STRATEGIES, score, solve
from .structure import StructureParams

TYPOLOGIES = (
    "bar",
    "l_wing",
    "u_courtyard",
    "o_courtyard",
    "podium_tower",
    "stepped_terrace",
)

# Increment 178: catalogue knowledge for the LLM typology choice.
# Until now both LLM calls that choose a typology (single-building
# parti_decision, increment 169; masterplan composition) carried
# only the bare id list, so the model chose a spatial parti from
# the name alone -- the same blind spot increments 176/177 closed
# for styles. Each entry states the spatial idea, the volumes and
# open space the solver actually builds, and the engine limits
# _generate_typology_massing enforces or names (tight-site
# capability_gaps, forced extra storeys). Proportions are fixed
# solver fractions, not LLM-controlled; the catalogue informs the
# choice, it does not widen what the solver can build.
TYPOLOGY_CATALOGUE = {
    "bar": {
        "spatial_idea": "single rectangular volume filling the site",
        "volumes": "one main volume, all floors",
        "open_space": "none -- no courtyard or terrace",
        "engine_limits": "none named; the plain default parti",
    },
    "l_wing": {
        "spatial_idea": "two perpendicular wings framing a corner "
                        "courtyard",
        "volumes": "north main bar (52% of depth) + west private "
                   "wing (44% of width)",
        "open_space": "south-east corner court",
        "engine_limits": "court under 2.8m in either dimension is "
                         "named too tight (capability_gap); wing "
                         "proportions are fixed fractions",
    },
    "u_courtyard": {
        "spatial_idea": "three wings embracing an open south "
                        "courtyard",
        "volumes": "north main hall + west private wing + east "
                   "service wing (each 28% of width)",
        "open_space": "south forecourt open to the street side",
        "engine_limits": "courtyard under 3.0m wide or wings under "
                         "2.8m deep named narrow and wings clamped "
                         "(capability_gap)",
    },
    "o_courtyard": {
        "spatial_idea": "four wings around an enclosed interior "
                        "courtyard (siheyuan / perimeter block)",
        "volumes": "north main + south entry wing (1 floor only) + "
                   "west private / east service wings (one floor "
                   "below the main cap)",
        "open_space": "enclosed central courtyard, footprint has a "
                      "real hole",
        "engine_limits": "courtyard under 3.0x3.0m named small "
                         "(capability_gap); needs a site large "
                         "enough for four wings plus court",
    },
    "podium_tower": {
        "spatial_idea": "wide lower podium with a setback upper "
                        "tower and terrace",
        "volumes": "1-floor podium over the full site + tower inset "
                   "16% of width / 18% of depth above it",
        "open_space": "south podium terrace at first-floor level",
        "engine_limits": "needs >= 2 storeys; a 1-storey brief gets "
                         "an added upper storey, named "
                         "(capability_gap)",
    },
    "stepped_terrace": {
        "spatial_idea": "volumes stepping back per storey for "
                        "views and daylight",
        "volumes": "one full-width tier per floor, each set back "
                   "from the south edge",
        "open_space": "a south terrace strip on every upper floor",
        "engine_limits": "needs >= 2 storeys; a 1-storey brief is "
                         "built as 2 tiers, named (capability_gap)",
    },
}


def typology_catalogue():
    """(catalogue_text, receipt) for an LLM typology choice
    (increment 178): every typology with its spatial idea, the
    volumes/open space the solver builds, and the engine limits
    it enforces or names. Single source for the single-building
    parti_decision context and the masterplan composition prompt,
    so the two choosers cannot drift apart. The receipt names the
    basis; proportions stay fixed solver fractions and tight-site
    degradations stay solver-named after the choice."""
    lines = ["Typologies (typology: spatial idea; volumes; open "
             "space; engine limits -- proportions are fixed solver "
             "fractions, not yours to set; a limit hit is named "
             "as a capability_gap, never silently absorbed):"]
    for tid in TYPOLOGIES:
        entry = TYPOLOGY_CATALOGUE[tid]
        lines.append(
            f"- {tid}: {entry['spatial_idea']}; "
            f"{entry['volumes']}; open space: "
            f"{entry['open_space']}; limits: "
            f"{entry['engine_limits']}")
    text = "\n".join(lines)
    receipt = {
        "supplied_to_llm_prompt": True,
        "basis": "spatial_idea_and_engine_limits_from_solver_code",
        "typologies": list(TYPOLOGIES),
        "chars": len(text),
        "note": ("catalogue informs the choice only; wing "
                 "proportions are fixed solver fractions and "
                 "tight-site or forced-storey degradations are "
                 "still named by the solver after the choice"),
    }
    return text, receipt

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


def _require_finite(name: str, value) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) \
            or not math.isfinite(value):
        raise ValueError(f"{name} must be a finite number, got {value!r}")
    return float(value)


def _validate_massing_inputs(site: Site, structure_module_m: float) -> None:
    # Site.validate() is NaN-blind (NaN comparisons are False), so scan
    # finiteness first, then reuse its named errors.
    _require_finite("site.width_m", site.width_m)
    _require_finite("site.depth_m", site.depth_m)
    _require_finite("site.floor_height_m", site.floor_height_m)
    if isinstance(site.max_floors, bool) \
            or not isinstance(site.max_floors, int):
        raise ValueError(
            f"site.max_floors must be an int >= 1, got {site.max_floors!r}")
    errs = site.validate()
    if errs:
        raise ValueError("; ".join(errs))
    _require_finite("structure_module_m", structure_module_m)
    if structure_module_m < 0:
        raise ValueError(
            f"structure_module_m must be >= 0 (0 = no grid snap), "
            f"got {structure_module_m!r}")


def generate_typology_massing(
    site: Site,
    typology: str = "bar",
    structure_module_m: float = 0.0,
) -> tuple[list[MassingVolume], list[CourtyardVoid], FootprintPolygon, list[Degradation]]:
    """Derive deterministic massing volumes & negative spaces for a typology."""
    if typology not in TYPOLOGIES:
        raise ValueError(f"unknown typology {typology!r}; choose from {TYPOLOGIES}")
    _validate_massing_inputs(site, structure_module_m)
    volumes, courtyards, footprint, degs = _generate_typology_massing(
        site, typology, structure_module_m)
    bad = [v.id for v in volumes if v.w_m <= 0 or v.d_m <= 0] + \
        [c.id for c in courtyards if c.w_m <= 0 or c.d_m <= 0]
    if bad and structure_module_m > 0:
        # A module larger than the site can snap a wing past the far
        # edge, yielding negative wing/courtyard depths. Fall back to
        # unsnapped proportions and say so, never emit invalid solids.
        volumes, courtyards, footprint, degs = _generate_typology_massing(
            site, typology, 0.0)
        degs = [Degradation(
            "capability_gap", f"typology:{typology}",
            f"structure module {structure_module_m}m too large for "
            f"{site.width_m:.1f}x{site.depth_m:.1f}m site (snapped "
            f"{', '.join(bad)} to non-positive size); used unsnapped "
            "proportions")] + degs
        bad = [v.id for v in volumes if v.w_m <= 0 or v.d_m <= 0] + \
            [c.id for c in courtyards if c.w_m <= 0 or c.d_m <= 0]
    if bad:
        raise ValueError(
            f"typology {typology!r} on {site.width_m}x{site.depth_m}m "
            f"site yields non-positive volumes/courtyards: {bad}")
    return volumes, courtyards, footprint, degs


def _generate_typology_massing(
    site: Site,
    typology: str = "bar",
    structure_module_m: float = 0.0,
) -> tuple[list[MassingVolume], list[CourtyardVoid], FootprintPolygon, list[Degradation]]:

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
) -> tuple[dict[str, list[RoomProgram]], list[Degradation]]:
    """Architecturally zone rooms into typology wings by role & capacity."""
    by_vol: dict[str, list[RoomProgram]] = {v.id: [] for v in volumes}
    degs: list[Degradation] = []
    if len(volumes) == 1:
        by_vol[volumes[0].id] = list(rooms)
        return by_vol, degs

    vol_cap = {v.id: v.gfa_m2 for v in volumes}
    vol_used = {v.id: 0.0 for v in volumes}

    def pick_volume(room: RoomProgram) -> str:
        # Filter volumes that cover the room's floor
        eligible = [
            v for v in volumes
            if v.base_floor <= room.floor < v.base_floor + v.floors
        ]
        if not eligible:
            # No wing covers this storey: placement will clamp the
            # floor, so name it instead of silently re-homing the room.
            degs.append(Degradation(
                "floor_overflow", room.id,
                f"room {room.id} is on floor {room.floor} but no wing "
                f"covers that storey (wings span floors "
                f"{min(v.base_floor for v in volumes)}-"
                f"{max(v.base_floor + v.floors for v in volumes) - 1}); "
                "placed in the best-scoring wing with floor clamped"))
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

    return by_vol, degs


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
    interior_fitout: bool = True,
) -> TypologyPlan:
    """Solve a functional program inside an architectural massing typology."""
    if strategy not in STRATEGIES:
        raise ValueError(f"unknown strategy {strategy!r}; "
                         f"expected one of {STRATEGIES}")
    # Same gate the bar path gets from solver.solve(): an invalid
    # program (duplicate ids, unknown/cross-floor adjacency, room floor
    # past max_floors) must be rejected by name in every typology, not
    # silently clamped or misreported as cross-wing separation. The
    # finite scan covers what validate() cannot see (NaN).
    _require_finite("program.corridor_width_m", program.corridor_width_m)
    if program.corridor_width_m < 0:
        raise ValueError("program.corridor_width_m must be >= 0, "
                         f"got {program.corridor_width_m!r}")
    for r in program.rooms:
        _require_finite(f"room {r.id} target_area_m2", r.target_area_m2)
        _require_finite(f"room {r.id} min_width_m", r.min_width_m)
    errs = program.validate()
    if errs:
        raise ValueError("; ".join(errs))
    module_m = structure_params.target_bay_m if structure_params else 0.0
    volumes, courtyards, footprint, degs = generate_typology_massing(
        program.site, typology=typology, structure_module_m=module_m,
    )

    if not interior_fitout:
        shell_degs = list(degs)
        if program.rooms:
            shell_degs.append(Degradation(
                "capability_gap",
                f"typology:{typology}:interior_fitout",
                f"interior room fit-out deferred ({len(program.rooms)} program "
                "rooms skipped in shell-only massing mode; set "
                "interior_fitout=True to solve interior partitions)",
            ))
        court_area = round(sum(c.area_m2 for c in courtyards), 3)
        adj_pairs = {
            tuple(sorted((r.id, a)))
            for r in program.rooms
            for a in r.adjacent_to
        }
        empty_fp = FloorPlan(rooms=[], site=program.site, degradations=shell_degs)
        tm = TypologyMetrics(
            typology=typology,
            volume_count=len(volumes),
            courtyard_count=len(courtyards),
            footprint_area_m2=footprint.area_m2,
            courtyard_area_m2=court_area,
            total_gfa_m2=round(sum(v.gfa_m2 for v in volumes), 2),
            courtyard_ratio=round(court_area / max(1.0, program.site.area_m2), 4),
            grid_aligned_walls=0,
            total_room_walls=0,
            room_area_error_mean=0.0,
            adjacency_satisfied=0,
            adjacency_total=len(adj_pairs),
        )
        return TypologyPlan(
            schema_version=DOCUMENT_SCHEMA_VERSION,
            typology=typology,
            site=program.site,
            volumes=volumes,
            courtyards=courtyards,
            footprint=footprint,
            floor_plan=empty_fp,
            metrics=tm,
            degradations=shell_degs,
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

    assigned, assign_degs = _assign_rooms_to_volumes(program.rooms, volumes)
    placed_all: list[PlacedRoom] = []
    wing_degs: list[Degradation] = list(degs) + assign_degs
    program_ids = {r.id for r in program.rooms}
    used_ids: set = set()

    def synthetic_id(candidate: str, vol_id: str) -> str:
        """Unique id for solver/gallery rooms; program ids win."""
        if candidate not in used_ids and candidate not in program_ids:
            used_ids.add(candidate)
            return candidate
        n = 2
        while f"{candidate}_{n}" in used_ids \
                or f"{candidate}_{n}" in program_ids:
            n += 1
        renamed = f"{candidate}_{n}"
        wing_degs.append(Degradation(
            "capability_gap", vol_id,
            f"synthetic room id {candidate!r} in wing {vol_id} "
            f"collides with an existing room id; renamed {renamed!r}"))
        used_ids.add(renamed)
        return renamed

    for vol in volumes:
        vol_rooms = assigned[vol.id]
        if not vol_rooms:
            # Reserve an unassigned architectural hall/gallery so the wing is not silent
            wing_degs.append(Degradation(
                "capability_gap", vol.id,
                f"wing {vol.id} ({vol.role}) received no rooms from program; "
                "reserved as open gallery/veranda"))
            placed_all.append(PlacedRoom(
                id=synthetic_id(f"{vol.id}_gallery", vol.id),
                use=RoomUse.CORRIDOR,
                x=vol.x_m, y=vol.y_m, w=vol.w_m, d=vol.d_m,
                floor=vol.base_floor, source=Source.RULE,
            ))
            continue

        local_ids = {r.id for r in vol_rooms}
        local_rooms = []
        for r in vol_rooms:
            local_floor = max(0, min(vol.floors - 1, r.floor - vol.base_floor))
            if vol.base_floor + local_floor != r.floor:
                wing_degs.append(Degradation(
                    "floor_mismatch", r.id,
                    f"room {r.id} asked for floor {r.floor} but wing "
                    f"{vol.id} spans floors {vol.base_floor}-"
                    f"{vol.base_floor + vol.floors - 1}; placed on "
                    f"floor {vol.base_floor + local_floor}"))
            local_rooms.append(RoomProgram(
                id=r.id,
                use=r.use,
                target_area_m2=r.target_area_m2,
                min_width_m=r.min_width_m,
                needs_daylight=r.needs_daylight,
                adjacent_to=tuple(a for a in r.adjacent_to if a in local_ids),
                source=r.source,
                locked=r.locked,
                floor=local_floor,
            ))
        sub_site = Site(
            width_m=vol.w_m,
            depth_m=vol.d_m,
            entrance_edge=vol.courtyard_edge or program.site.entrance_edge,
            max_floors=vol.floors,
            floor_height_m=vol.floor_height_m,
        )
        wing_corridor = 0.0 if len(local_rooms) <= 3 \
            else min(program.corridor_width_m, 1.2)
        if program.corridor_width_m > 1.2 and wing_corridor < program.corridor_width_m:
            wing_degs.append(Degradation(
                "capability_gap", vol.id,
                f"wing {vol.id}: corridor width "
                f"{program.corridor_width_m}m "
                + ("dropped (wing has <= 3 rooms)"
                   if wing_corridor == 0.0 else "capped at 1.2m")
                + " inside typology wings"))
        sub_prog = Program(
            building_type=program.building_type,
            rooms=local_rooms,
            site=sub_site,
            corridor_width_m=wing_corridor,
        )
        sub_fp = solve(sub_prog, seed=seed, strategy=strategy)
        # Solver-synthesised rooms (corridor/stair_*/landing_*/open_floor_*)
        # repeat identical ids in every wing; namespace them per wing so
        # placed ids stay unique, and remap degradation element ids.
        rename: dict[str, str] = {}
        for pr in sub_fp.rooms:
            if pr.id in local_ids:
                rid = pr.id
                used_ids.add(rid)
            else:
                rid = synthetic_id(f"{vol.id}_{pr.id}", vol.id)
                rename[pr.id] = rid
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
        for d in sub_fp.degradations:
            if d.element_id in rename:
                d = Degradation(d.kind, rename[d.element_id], d.detail)
            wing_degs.append(d)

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
            if pair[0] == pair[1]:
                wing_degs.append(Degradation(
                    "adjacency_missed", pair[0],
                    f"{pair[0]} lists itself in adjacent_to; "
                    "self-adjacency is not a shared wall"))
                continue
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
        else:
            wing_degs.append(Degradation(
                "room_missing", r.id,
                f"room {r.id} was not placed by {typology} solving; "
                "counted as 100% area error"))
            area_errs.append(1.0)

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
    strategy: str = "balanced",
    structure_params: Optional[StructureParams] = None,
) -> list[TypologyPlan]:
    """Generate genuinely distinct architectural parti candidates."""
    if not typologies:
        raise ValueError("typology_candidates needs at least one typology")
    if len(set(typologies)) != len(typologies):
        raise ValueError(
            f"duplicate typologies in candidates request: {typologies}")
    return [
        solve_typology(program, typology=t, seed=seed, strategy=strategy,
                       structure_params=structure_params)
        for t in typologies
    ]
