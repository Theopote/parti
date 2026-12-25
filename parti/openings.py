"""Door/window openings layer v0 — generation, evaluation, elevation.

Self-contained on purpose: this module reads the IR (``Program`` /
``FloorPlan`` / ``Facade``) and produces ``Opening`` objects plus
``Degradation`` receipts. It does not change ``solver.evaluate``; the
finer daylight check (a window of sufficient area, not merely a room
touching an external wall) lives in :func:`evaluate_openings` here.

Rules of the layer, same iron law as the rest of Parti: degradation
speaks. A daylight room that touches no external wall gets no window
*and* a named degradation; a facade window ratio that misses its
target is reported, never massaged. Generation aims at the daylight
minimum first and treats orientation factors / the facade target as
aspirations above that minimum — it never knowingly sizes a window
below the daylight threshold to satisfy an orientation preference.

Bay rhythm (increment 18, opt-in via ``structure_params``):
openings are laid out inside the structural bays — column lines
plus ``min_opening_clearance_m`` become keep-out intervals at
generation time, repairing the increment-15
``opening_column_conflict`` findings instead of only reporting
them. Priority is explicit: the daylight minimum (when
achievable at all) outranks bay clearance, which outranks the
desired glazed area. A room whose segment geometry makes both
impossible keeps its daylight and carries a named
``opening_bay_rhythm_unmet``; a room that trades desired area
for a clean bay carries ``window_area_reduced_for_bay_rhythm``.
The entrance door is scored jointly with the windows (centred
vs bay-clean candidates), so moving the door never silently
starves a room's daylight. Without ``structure_params`` the v0
behaviour is unchanged and the result says the rhythm was not
checked (``opening_column_conflicts is None``).

Honest limits (v0): rectangular rooms on a rectangular site, one
primary facade per room (corner rooms do not yet get windows on both
sides), no interior doors, no shading / glazing transmittance / view
analysis, no code-compliance claim. The daylight threshold is an
experience rule of thumb (window area >= 1/7 of floor area for
habitable rooms), configurable, not a building-code citation.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from itertools import combinations_with_replacement

from .ir import (BuildingPlan, Degradation, Facade, FloorPlan, PlacedRoom,
                 Program, RoomUse, Site, Source)
from .structure import StructureParams, choose_bay_count

_EPS = 0.01


class OpeningKind(str, Enum):
    WINDOW = "window"
    DOOR = "door"


class WallEdge(str, Enum):
    """Exterior wall a opening sits in. Values match ``Site.entrance_edge``
    / ``Facade.entrance_edge`` strings so the vocabularies cannot drift."""
    NORTH = "north"
    SOUTH = "south"
    EAST = "east"
    WEST = "west"


# Deterministic tie-break when a room could take windows on two edges.
_EDGE_PREFERENCE = (WallEdge.SOUTH, WallEdge.EAST, WallEdge.WEST,
                    WallEdge.NORTH)


@dataclass(frozen=True)
class Opening:
    """One door or window in an exterior wall.

    ``offset_m`` is measured along the wall from the site's south-west
    origin: the x coordinate of the opening's west jamb on north/south
    walls, the y coordinate of its south jamb on east/west walls.
    ``sill_m`` is the height of the opening's bottom above its floor
    (0 for doors).
    """
    id: str
    kind: OpeningKind
    edge: WallEdge
    offset_m: float
    width_m: float
    height_m: float
    sill_m: float
    room_id: str
    floor: int = 0
    source: Source = Source.RULE

    @property
    def area_m2(self) -> float:
        return self.width_m * self.height_m

    @property
    def end_m(self) -> float:
        return self.offset_m + self.width_m

    def validate(self, floor_height_m: float,
                 wall_length_m: float = None) -> list:
        """Structural validity only (sizes, sill, position on the wall).
        Whether the opening belongs to its room's wall segment is an
        evaluation check, because that needs the plan."""
        errs = []
        if self.width_m <= 0:
            errs.append(f"opening {self.id}: width_m must be > 0")
        if self.height_m <= 0:
            errs.append(f"opening {self.id}: height_m must be > 0")
        if self.sill_m < 0:
            errs.append(f"opening {self.id}: sill_m must be >= 0")
        if self.sill_m + self.height_m > floor_height_m + 1e-9:
            errs.append(
                f"opening {self.id}: sill {self.sill_m:.2f} + height "
                f"{self.height_m:.2f} exceeds floor height "
                f"{floor_height_m:.2f}")
        if self.kind == OpeningKind.DOOR and self.sill_m > _EPS:
            errs.append(f"opening {self.id}: a door sill must be 0")
        if self.offset_m < -1e-9:
            errs.append(f"opening {self.id}: offset_m must be >= 0")
        if wall_length_m is not None \
                and self.end_m > wall_length_m + 1e-9:
            errs.append(
                f"opening {self.id}: ends at {self.end_m:.2f} m, beyond "
                f"the {self.edge.value} wall length {wall_length_m:.2f} m")
        if self.floor < 0:
            errs.append(f"opening {self.id}: floor must be >= 0")
        return errs


@dataclass
class OpeningParams:
    """Configurable architectural rules of thumb. Defaults are common
    residential values, stated here so they can be argued with:

    - window modules 0.9 / 1.5 / 1.8 m wide, sill 0.9 m, height 1.5 m;
    - orientation factors scale the *desired* glazed area above the
      daylight minimum (south most, north least, in the northern
      hemisphere convention the IR axes imply);
    - daylight minimum: window area >= 1/7 of floor area (experience
      value for habitable rooms, not a code claim);
    - entrance door 1.2 m wide (allowed range 1.0-1.5), 2.1 m high;
    - bathroom/WC small high window (0.6 x 0.6 m, sill 1.8 m) is opt-in
      and off by default: rooms that do not need daylight get no window
      unless this is switched on for wet rooms specifically.
    """
    window_widths_m: tuple = (0.9, 1.5, 1.8)
    window_sill_m: float = 0.9
    window_height_m: float = 1.5
    orientation_factors: dict = field(default_factory=lambda: {
        WallEdge.SOUTH: 1.30, WallEdge.EAST: 1.15,
        WallEdge.WEST: 1.15, WallEdge.NORTH: 1.00})
    daylight_min_window_floor_ratio: float = 1.0 / 7.0
    edge_margin_m: float = 0.3      # pier kept at each end of a segment
    min_pier_m: float = 0.45        # wall kept between two windows
    door_clearance_m: float = 0.3   # wall kept beside the entrance door
    entrance_door_width_m: float = 1.2
    entrance_door_min_width_m: float = 1.0
    entrance_door_max_width_m: float = 1.5
    entrance_door_height_m: float = 2.1
    bathroom_high_window: bool = False
    bathroom_window_width_m: float = 0.6
    bathroom_window_height_m: float = 0.6
    bathroom_window_sill_m: float = 1.8
    facade_ratio_tolerance: float = 0.05   # absolute, vs target
    # Style DNA v1: per-orientation window/wall target (edge value ->
    # ratio in [0, 0.9]). When set for an edge, desired glazed area
    # for a room segment is at least segment wall area x ratio, still
    # never below the daylight minimum. Empty = v0 behaviour.
    target_wwr_by_edge: dict = field(default_factory=dict)

    def __post_init__(self):
        if not self.window_widths_m or any(w <= 0 for w in
                                           self.window_widths_m):
            raise ValueError("window_widths_m must be positive widths")
        self.window_widths_m = tuple(sorted(self.window_widths_m))
        if self.window_sill_m < 0 or self.window_height_m <= 0:
            raise ValueError("window sill/height are not plausible")
        for edge in WallEdge:
            if self.orientation_factors.get(edge, 0) <= 0:
                raise ValueError(f"orientation factor for {edge.value} "
                                 "must be > 0")
        if not 0 < self.daylight_min_window_floor_ratio < 1:
            raise ValueError("daylight ratio threshold must be in (0, 1)")
        if self.edge_margin_m < 0 or self.min_pier_m < 0 \
                or self.door_clearance_m < 0:
            raise ValueError("margins/piers must be >= 0")
        if not (self.entrance_door_min_width_m
                <= self.entrance_door_width_m
                <= self.entrance_door_max_width_m):
            raise ValueError(
                "entrance door width must lie within its min/max range")
        if self.entrance_door_height_m <= 0:
            raise ValueError("entrance door height must be > 0")
        if self.facade_ratio_tolerance < 0:
            raise ValueError("facade ratio tolerance must be >= 0")
        for edge, ratio in self.target_wwr_by_edge.items():
            if edge not in ("north", "south", "east", "west"):
                raise ValueError(f"target_wwr_by_edge: bad edge {edge!r}")
            if not 0.0 <= ratio <= 0.9:
                raise ValueError(
                    f"target_wwr_by_edge[{edge!r}] must lie in [0, 0.9]")


@dataclass
class OpeningResult:
    openings: list                  # list[Opening]
    degradations: list = field(default_factory=list)
    # Increment 18: True when generation laid openings out on the
    # structural bay rhythm; the conflict count is then the number
    # of openings still within clearance of a column line (each
    # named in degradations). None = rhythm not checked, never a
    # fake 0 (same discipline as StructureMetrics).
    bay_rhythm_applied: bool = False
    opening_column_conflicts: int = None


@dataclass
class RoomOpeningMetrics:
    room_id: str
    needs_daylight: bool
    window_count: int
    window_area_m2: float
    floor_area_m2: float
    window_floor_ratio: float       # window area / floor area
    # window area / this room's exterior wall area; None if the room
    # touches no exterior wall (ratio undefined, not zero).
    window_wall_ratio: float = None
    # True/False for daylight rooms; None when daylight is not required
    # (not applicable, rather than a free pass).
    daylight_satisfied: bool = None


@dataclass
class OpeningEvaluation:
    per_room: dict                  # room id -> RoomOpeningMetrics
    building_window_wall_ratio: float
    facade_target: float
    facade_deviation: float         # actual - target (signed)
    degradations: list = field(default_factory=list)


def _resolve(program_or_plan, plan, facade):
    """Accept either (Program, FloorPlan) or a BuildingPlan carrying
    both, so callers are not forced to assemble a document first."""
    if isinstance(program_or_plan, BuildingPlan):
        doc = program_or_plan
        if doc.plan is None:
            raise ValueError("BuildingPlan has no floor plan yet; "
                             "solve before placing openings")
        return doc.program, doc.plan, facade or doc.facade
    if plan is None:
        raise ValueError("pass (program, plan) or a BuildingPlan")
    return program_or_plan, plan, facade or Facade()


def exterior_segments(room: PlacedRoom, site: Site) -> list:
    """(edge, start, end) for each exterior wall segment of a room.
    Start/end use the Opening offset convention (x on N/S walls, y on
    E/W walls)."""
    segs = []
    if room.y < _EPS:
        segs.append((WallEdge.SOUTH, room.x, room.x + room.w))
    if room.y + room.d > site.depth_m - _EPS:
        segs.append((WallEdge.NORTH, room.x, room.x + room.w))
    if room.x < _EPS:
        segs.append((WallEdge.WEST, room.y, room.y + room.d))
    if room.x + room.w > site.width_m - _EPS:
        segs.append((WallEdge.EAST, room.y, room.y + room.d))
    return segs


def _wall_length(edge: WallEdge, site: Site) -> float:
    return site.width_m if edge in (WallEdge.NORTH, WallEdge.SOUTH) \
        else site.depth_m


def _free_intervals(seg_start: float, seg_end: float, reserved: list,
                    margin: float) -> list:
    """Usable intervals inside a wall segment after subtracting reserved
    intervals (already clearance-expanded by the caller). The pier
    margin applies at the segment's own ends; ends created by a
    reserved interval already carry their clearance."""
    intervals = [(seg_start, seg_end)]
    for r_start, r_end in reserved:
        nxt = []
        for start, end in intervals:
            if r_end <= start or r_start >= end:
                nxt.append((start, end))
                continue
            if r_start > start:
                nxt.append((start, min(r_start, end)))
            if r_end < end:
                nxt.append((max(r_end, start), end))
        intervals = nxt
    usable = []
    for start, end in intervals:
        if abs(start - seg_start) < 1e-9:
            start += margin
        if abs(end - seg_end) < 1e-9:
            end -= margin
        if end - start > 1e-9:
            usable.append((start, end))
    return usable


def _place_widths(widths: tuple, usable: list, pier: float):
    """Assign window widths to usable intervals (backtracking, widths
    descending). Returns list of offsets, or None if they do not fit.
    Windows sharing an interval are centred as a group with ``pier``
    of wall between them."""
    order = sorted(widths, reverse=True)
    groups = [[] for _ in usable]   # widths per interval

    def fits(idx, width):
        used = sum(groups[idx]) + pier * len(groups[idx])
        return used + width <= usable[idx][1] - usable[idx][0] + 1e-9

    def assign(i):
        if i == len(order):
            return True
        # Empty intervals are interchangeable only at equal
        # length: bay keep-outs (increment 18) split a segment
        # into unequal intervals, and skipping a longer empty
        # interval because a shorter one failed would silently
        # lose placeable windows.
        tried_empty_lengths = set()
        for idx in range(len(usable)):
            if not groups[idx]:
                length = round(usable[idx][1] - usable[idx][0], 9)
                if length in tried_empty_lengths:
                    continue
                tried_empty_lengths.add(length)
            if fits(idx, order[i]):
                groups[idx].append(order[i])
                if assign(i + 1):
                    return True
                groups[idx].pop()
        return False

    if not assign(0):
        return None
    offsets = []
    for (start, end), group in zip(usable, groups):
        if not group:
            continue
        span = sum(group) + pier * (len(group) - 1)
        cursor = start + (end - start - span) / 2.0
        for width in group:
            offsets.append((cursor, width))
            cursor += width + pier
    return sorted(offsets)


def _choose_windows(desired_width: float, usable: list,
                    params: OpeningParams):
    """Pick a module combination: at least the desired total width with
    minimal excess (then fewest windows) if placeable; otherwise the
    widest placeable combination. Returns [(offset, width), ...]."""
    total_usable = sum(end - start for start, end in usable)
    smallest = params.window_widths_m[0]
    max_n = 0
    while max_n < 16 and (max_n + 1) * smallest \
            + params.min_pier_m * max_n <= total_usable + 1e-9:
        max_n += 1
    combos = []
    for n in range(1, max_n + 1):
        for combo in combinations_with_replacement(
                params.window_widths_m, n):
            total = sum(combo)
            if total >= desired_width - 1e-9:
                key = (0, total - desired_width, n)
            else:
                key = (1, -total, n)
            combos.append((key, combo))
    for _key, combo in sorted(combos):
        placed = _place_widths(combo, usable, params.min_pier_m)
        if placed is not None:
            return placed
    return []

def _bay_keepouts(edge: WallEdge, site: Site,
                  sp: StructureParams) -> list:
    """Column-line keep-out intervals along one wall: each grid
    line on the wall's axis, expanded by half the column plus
    the opening clearance. An opening jamb exactly on a keep-out
    boundary is clean, matching evaluate_structure's conflict
    test. Corner lines are included, so the effective pier at a
    building corner is half-column + clearance."""
    length = _wall_length(edge, site)
    n = choose_bay_count(length, sp)
    half = sp.column_size_m / 2.0 + sp.min_opening_clearance_m
    return [(i * length / n - half, i * length / n + half)
            for i in range(n + 1)]


def _bay_conflicts(edge: WallEdge, offset: float, width: float,
                   site: Site, sp: StructureParams) -> list:
    """Grid-line positions an opening at offset/width comes
    within clearance of (empty = bay-clean)."""
    length = _wall_length(edge, site)
    n = choose_bay_count(length, sp)
    half = sp.column_size_m / 2.0 + sp.min_opening_clearance_m
    return [round(i * length / n, 6) for i in range(n + 1)
            if offset < i * length / n + half - 1e-9
            and offset + width > i * length / n - half + 1e-9]


def _entrance_door(program: Program, plan: FloorPlan, edge: WallEdge,
                   params: OpeningParams, degradations: list):
    """Place the entrance door on the entrance edge. Preference: entry
    room, then corridor (door aligned with the entry room's projection
    so you enter facing it), then a public room, then any room on the
    edge. Returns (opening, seg_start, seg_end, preferred_centre);
    opening is None (with a degradation saying why) when no door
    fits, and the segment/centre are then None. The segment and
    preferred centre let bay-rhythm generation score bay-clean
    door candidates against this centred one."""
    site = plan.site
    on_edge = []
    for room in plan.rooms:
        for seg_edge, start, end in exterior_segments(room, site):
            if seg_edge == edge:
                on_edge.append((room, start, end))
    if not on_edge:
        degradations.append(Degradation(
            "entrance_door_no_wall", "entrance",
            f"no room touches the {edge.value} entrance edge; "
            "no entrance door placed"))
        return None, None, None, None

    def rank(item):
        room = item[0]
        if room.use == RoomUse.ENTRY:
            return 0
        if room.id == "corridor":
            return 1
        if room.use in (RoomUse.LIVING, RoomUse.CAFE_SEATING,
                        RoomUse.OFFICE):
            return 2
        return 3

    room, seg_start, seg_end = min(on_edge, key=lambda it: (rank(it),
                                                            it[1]))
    width = params.entrance_door_width_m
    available = (seg_end - seg_start) - 2 * params.edge_margin_m
    if available < params.entrance_door_min_width_m:
        degradations.append(Degradation(
            "entrance_door_segment_too_short", room.id,
            f"{edge.value} wall segment of {room.id} is "
            f"{seg_end - seg_start:.2f} m; a "
            f"{params.entrance_door_min_width_m:.2f} m entrance door "
            "with piers does not fit"))
        return None, seg_start, seg_end, (seg_start + seg_end) / 2.0
    if available < width:
        width = available
        degradations.append(Degradation(
            "entrance_door_narrowed", room.id,
            f"entrance door narrowed to {width:.2f} m to fit the "
            f"{seg_end - seg_start:.2f} m {edge.value} segment of "
            f"{room.id}"))
    centre = (seg_start + seg_end) / 2.0
    if room.id == "corridor":
        entry = next((r for r in plan.rooms
                      if r.use == RoomUse.ENTRY), None)
        if entry is not None:
            # Project the entry room onto the entrance wall.
            if edge in (WallEdge.NORTH, WallEdge.SOUTH):
                centre = entry.x + entry.w / 2.0
            else:
                centre = entry.y + entry.d / 2.0
    offset = min(max(centre - width / 2.0, seg_start + params.edge_margin_m),
                 seg_end - params.edge_margin_m - width)
    door = Opening(id="entrance_door", kind=OpeningKind.DOOR, edge=edge,
                   offset_m=offset, width_m=width,
                   height_m=params.entrance_door_height_m, sill_m=0.0,
                   room_id=room.id, floor=room.floor)
    return door, seg_start, seg_end, centre


def _generate_with_door(program, plan, facade, params, sp, door,
                        base_degradations) -> OpeningResult:
    """One full generation pass for a fixed entrance-door choice.
    Bay-rhythm door candidates are scored by running this pass
    per candidate, so door/window trade-offs are measured on the
    whole result, not guessed locally."""
    site = plan.site
    floor_height = site.floor_height_m
    degradations = list(base_degradations)
    openings: list = []
    reserved: dict = {}

    def reserve(opening: Opening, clearance: float = 0.0):
        key = (opening.edge, opening.floor)
        reserved.setdefault(key, []).append(
            (opening.offset_m - clearance, opening.end_m + clearance))

    if door is not None:
        openings.append(door)
        reserve(door, params.door_clearance_m)

    placed_by_id = {r.id: r for r in plan.rooms}
    for req in program.rooms:
        room = placed_by_id.get(req.id)
        if room is None:
            degradations.append(Degradation(
                "room_not_placed", req.id,
                "program room has no placed room; no openings generated"))
            continue
        segments = exterior_segments(room, site)
        wet_room = req.use in (RoomUse.BATHROOM, RoomUse.WC)
        if not req.needs_daylight and not (wet_room
                                           and params.bathroom_high_window):
            continue    # no daylight requirement -> no window, by rule
        if not segments:
            if req.needs_daylight:
                degradations.append(Degradation(
                    "no_exterior_wall_for_window", req.id,
                    "room needs daylight but touches no external wall; "
                    "no window placed"))
            else:
                degradations.append(Degradation(
                    "bathroom_window_no_wall", req.id,
                    "bathroom high window requested but the room "
                    "touches no external wall; none placed"))
            continue
        # Primary facade: longest orientation-weighted segment.
        edge, seg_start, seg_end = max(
            segments,
            key=lambda s: ((s[2] - s[1])
                           * params.orientation_factors[s[0]],
                           -_EDGE_PREFERENCE.index(s[0])))
        usable = _free_intervals(
            seg_start, seg_end,
            reserved.get((edge, room.floor), []), params.edge_margin_m)
        usable_bay = None
        if sp is not None:
            usable_bay = _free_intervals(
                seg_start, seg_end,
                reserved.get((edge, room.floor), [])
                + _bay_keepouts(edge, site, sp), params.edge_margin_m)

        def bay_note(placed, plain_width, bay_width, required_area):
            """Name the bay trade-off for the chosen placement, if
            any: unmet when a chosen opening still sits within
            clearance of a column line, reduced when a bay-clean
            placement gave up desired width. Silence here would
            hide exactly the decision this layer exists to show."""
            if sp is None or not placed:
                return
            lines = sorted({v for offset, width in placed
                            for v in _bay_conflicts(
                                edge, offset, width, site, sp)})
            if lines:
                degradations.append(Degradation(
                    "opening_bay_rhythm_unmet", req.id,
                    f"{edge.value} segment {seg_start:.2f}-"
                    f"{seg_end:.2f} m cannot meet the daylight "
                    f"minimum ({required_area:.2f} m2) inside the "
                    "structural bays; window(s) kept within "
                    f"{sp.min_opening_clearance_m:.2f} m of column "
                    "line(s) at "
                    + ", ".join(f"{v:.2f} m" for v in lines)
                    + " — daylight outranks bay clearance, shift "
                    "the grid or the room boundary to repair"))
            elif bay_width < plain_width - 1e-9:
                degradations.append(Degradation(
                    "window_area_reduced_for_bay_rhythm", req.id,
                    f"{edge.value} windows laid out inside the "
                    f"structural bays total {bay_width:.2f} m wide "
                    f"instead of {plain_width:.2f} m ignoring "
                    "column lines; daylight minimum still met, "
                    "desired glazed area traded for a clean bay"))

        if not req.needs_daylight:
            # Opt-in wet-room high window: one small window, centred.
            width = params.bathroom_window_width_m
            placed = _place_widths((width,), usable, params.min_pier_m)
            if usable_bay is not None:
                placed_bay = _place_widths((width,), usable_bay,
                                           params.min_pier_m)
                if placed_bay:
                    placed = placed_bay
            if not placed:
                degradations.append(Degradation(
                    "window_segment_too_short", req.id,
                    f"{edge.value} segment {seg_end - seg_start:.2f} m "
                    f"cannot fit a {width:.2f} m bathroom window"))
                continue
            bay_note(placed, width, width, 0.0)
            offset, width = placed[0]
            opening = Opening(
                id=f"{req.id}_win_1", kind=OpeningKind.WINDOW, edge=edge,
                offset_m=offset, width_m=width,
                height_m=params.bathroom_window_height_m,
                sill_m=params.bathroom_window_sill_m, room_id=req.id,
                floor=room.floor)
            openings.append(opening)
            reserve(opening)
            continue

        required_area = room.area_m2 \
            * params.daylight_min_window_floor_ratio
        desired_area = required_area * params.orientation_factors[edge]
        wwr = params.target_wwr_by_edge.get(edge.value)
        if wwr is not None:
            # Style target for this orientation; daylight minimum
            # above still wins when the style asks for less glass.
            desired_area = max(
                desired_area,
                (seg_end - seg_start) * floor_height * wwr)
        desired_width = desired_area / params.window_height_m
        placed = _choose_windows(desired_width, usable, params)
        if usable_bay is not None and placed:
            placed_bay = _choose_windows(desired_width, usable_bay,
                                         params)
            plain_width = sum(w for _o, w in placed)
            bay_width = sum(w for _o, w in placed_bay)
            bay_area = bay_width * params.window_height_m
            # Daylight achievable inside the bays: take the clean
            # placement (desired area is the only casualty, and
            # bay_note names it). Otherwise keep the plain
            # placement — daylight, or the smallest shortfall,
            # outranks clearance — and bay_note names the lines.
            if placed_bay and bay_area >= required_area - 1e-9:
                placed = placed_bay
            bay_note(placed, plain_width, bay_width, required_area)
        if not placed:
            degradations.append(Degradation(
                "window_segment_too_short", req.id,
                f"{edge.value} segment {seg_end - seg_start:.2f} m "
                f"cannot fit the smallest "
                f"{params.window_widths_m[0]:.2f} m window module with "
                "piers; no window placed"))
            continue
        for i, (offset, width) in enumerate(placed, start=1):
            opening = Opening(
                id=f"{req.id}_win_{i}", kind=OpeningKind.WINDOW, edge=edge,
                offset_m=offset, width_m=width,
                height_m=params.window_height_m,
                sill_m=params.window_sill_m, room_id=req.id,
                floor=room.floor)
            openings.append(opening)
            reserve(opening)
        placed_area = sum(w for _o, w in placed) * params.window_height_m
        if placed_area < required_area - 1e-9:
            degradations.append(Degradation(
                "window_area_below_daylight_minimum", req.id,
                f"placed {placed_area:.2f} m2 of window on the "
                f"{edge.value} wall; daylight minimum for "
                f"{room.area_m2:.1f} m2 floor is {required_area:.2f} m2 "
                f"(window/floor >= "
                f"{params.daylight_min_window_floor_ratio:.3f}, "
                "experience threshold)"))
    conflicts = None
    if sp is not None:
        conflicts = sum(
            1 for o in openings
            if _bay_conflicts(o.edge, o.offset_m, o.width_m, site, sp))
    return OpeningResult(openings=openings, degradations=degradations,
                         bay_rhythm_applied=sp is not None,
                         opening_column_conflicts=conflicts)


def generate_openings(program_or_plan, plan: FloorPlan = None,
                      facade: Facade = None,
                      params: OpeningParams = None,
                      structure_params: StructureParams = None
                      ) -> OpeningResult:
    """Generate windows + entrance door for a solved plan.

    Accepts ``(program, plan)`` or a ``BuildingPlan``. Deterministic:
    same inputs -> same openings, in program room order (door first).
    Every shortfall is a degradation in the result; nothing is dropped
    silently.

    With ``structure_params`` the openings are laid out on the
    structural bay rhythm (increment 18; see module docstring for
    the priority order). The entrance door is then chosen among
    the centred placement and the nearest bay-clean placements by
    scoring whole generation passes: daylight shortfall first,
    then remaining column conflicts, then total glazed area, then
    door displacement from its preferred centre. A door that
    stays in conflict because every bay-clean position costs
    daylight (or none fits) is named, never silently kept.
    """
    program, plan, facade = _resolve(program_or_plan, plan, facade)
    params = params or OpeningParams()
    sp = structure_params
    site = plan.site
    floor_height = site.floor_height_m
    if params.window_sill_m + params.window_height_m > floor_height:
        raise ValueError("window sill + height exceeds floor height")
    if params.entrance_door_height_m > floor_height:
        raise ValueError("entrance door height exceeds floor height")

    base_degradations: list = []
    # The site edge is authoritative for geometry (the solver laid the
    # corridor out from it); a facade disagreeing is reported, not obeyed
    # silently and not silently ignored either.
    entrance_edge = WallEdge(site.entrance_edge)
    if facade.entrance_edge != site.entrance_edge:
        base_degradations.append(Degradation(
            "entrance_edge_mismatch", "facade",
            f"facade entrance_edge {facade.entrance_edge!r} disagrees "
            f"with site entrance_edge {site.entrance_edge!r}; door "
            "placed on the site edge"))
    door, seg_start, seg_end, centre = _entrance_door(
        program, plan, entrance_edge, params, base_degradations)

    candidates = [door]
    if sp is not None and door is not None and _bay_conflicts(
            door.edge, door.offset_m, door.width_m, site, sp):
        # Nearest bay-clean door placements, one per free interval
        # inside the door's segment that fits the minimum width.
        usable = _free_intervals(
            seg_start, seg_end, _bay_keepouts(door.edge, site, sp),
            params.edge_margin_m)
        clean = []
        for start, end in usable:
            if end - start < params.entrance_door_min_width_m - 1e-9:
                continue
            width = min(door.width_m, end - start)
            offset = min(max(centre - width / 2.0, start), end - width)
            clean.append((abs(offset + width / 2.0 - centre),
                          Opening(id=door.id, kind=door.kind,
                                  edge=door.edge, offset_m=offset,
                                  width_m=width,
                                  height_m=door.height_m, sill_m=0.0,
                                  room_id=door.room_id,
                                  floor=door.floor)))
        candidates += [d for _disp, d in sorted(
            clean, key=lambda c: (round(c[0], 9), c[1].offset_m))[:2]]

    if len(candidates) == 1:
        result = _generate_with_door(program, plan, facade, params,
                                     sp, door, base_degradations)
    else:
        placed_by_id = {r.id: r for r in plan.rooms}

        def score(result):
            shortfall = 0.0
            for req in program.rooms:
                room = placed_by_id.get(req.id)
                if room is None or not req.needs_daylight:
                    continue
                required = room.area_m2 \
                    * params.daylight_min_window_floor_ratio
                placed_area = sum(
                    o.area_m2 for o in result.openings
                    if o.room_id == req.id
                    and o.kind == OpeningKind.WINDOW)
                shortfall += max(0.0, required - placed_area)
            chosen_door = next(
                (o for o in result.openings
                 if o.kind == OpeningKind.DOOR), None)
            displacement = abs(chosen_door.offset_m
                               + chosen_door.width_m / 2.0 - centre) \
                if chosen_door is not None else 0.0
            return (round(shortfall, 6),
                    result.opening_column_conflicts,
                    -round(sum(o.area_m2 for o in result.openings
                               if o.kind == OpeningKind.WINDOW), 6),
                    round(displacement, 9))

        result = min(
            (_generate_with_door(program, plan, facade, params, sp,
                                 cand, base_degradations)
             for cand in candidates),
            key=score)

    if sp is not None and door is not None:
        chosen_door = next((o for o in result.openings
                            if o.kind == OpeningKind.DOOR), None)
        if chosen_door is not None:
            lines = _bay_conflicts(chosen_door.edge,
                                   chosen_door.offset_m,
                                   chosen_door.width_m, site, sp)
            if lines:
                why = ("every bay-clean door position costs a "
                       "room its daylight minimum"
                       if len(candidates) > 1 else
                       "no bay-clean interval in its segment fits "
                       "the minimum door width")
                result.degradations.append(Degradation(
                    "opening_bay_rhythm_unmet", chosen_door.id,
                    f"entrance door on the {chosen_door.edge.value} "
                    f"wall at {chosen_door.offset_m:.2f}-"
                    f"{chosen_door.end_m:.2f} m stays within "
                    f"{sp.min_opening_clearance_m:.2f} m of column "
                    "line(s) at "
                    + ", ".join(f"{v:.2f} m" for v in lines)
                    + f"; {why} — daylight outranks bay clearance"))
    return result


def evaluate_openings(program_or_plan, plan: FloorPlan = None,
                      openings: list = None, facade: Facade = None,
                      params: OpeningParams = None) -> OpeningEvaluation:
    """Re-check any opening set (generated or hand-edited) against the
    plan: per-room window/floor and window/wall ratios, refined
    daylight verdict, building window/wall ratio vs the facade target,
    plus structural faults (invalid, overlapping, outside the room's
    wall segment, missing/wrong-edge entrance door)."""
    if openings is None and isinstance(plan, list):
        openings, plan = plan, None     # (BuildingPlan, openings) form
    if openings is None:
        raise ValueError("openings are required")
    program, plan, facade = _resolve(program_or_plan, plan, facade)
    params = params or OpeningParams()
    site = plan.site
    floor_height = site.floor_height_m
    degradations: list = []
    placed_by_id = {r.id: r for r in plan.rooms}
    req_by_id = {r.id: r for r in program.rooms}

    for opening in openings:
        for err in opening.validate(floor_height,
                                    _wall_length(opening.edge, site)):
            degradations.append(Degradation("invalid_opening",
                                            opening.id, err))
        room = placed_by_id.get(opening.room_id)
        if room is None:
            degradations.append(Degradation(
                "opening_unknown_room", opening.id,
                f"room {opening.room_id!r} is not in the plan"))
            continue
        inside = any(edge == opening.edge
                     and start - _EPS <= opening.offset_m
                     and opening.end_m <= end + _EPS
                     for edge, start, end in exterior_segments(room, site))
        if not inside:
            degradations.append(Degradation(
                "opening_outside_room_segment", opening.id,
                f"{opening.edge.value} opening at "
                f"{opening.offset_m:.2f}-{opening.end_m:.2f} m is not "
                f"within an exterior wall segment of {opening.room_id}"))

    by_wall: dict = {}
    for opening in openings:
        by_wall.setdefault((opening.edge, opening.floor), []).append(opening)
    for (edge, _floor), wall_openings in sorted(
            by_wall.items(), key=lambda kv: kv[0][0].value):
        ordered = sorted(wall_openings, key=lambda o: o.offset_m)
        for a, b in zip(ordered, ordered[1:]):
            if b.offset_m < a.end_m - 1e-9:
                degradations.append(Degradation(
                    "opening_overlap", b.id,
                    f"{a.id} and {b.id} overlap on the {edge.value} "
                    f"wall ({a.offset_m:.2f}-{a.end_m:.2f} m vs "
                    f"{b.offset_m:.2f}-{b.end_m:.2f} m)"))

    per_room: dict = {}
    for room in plan.rooms:
        req = req_by_id.get(room.id)
        needs = bool(req and req.needs_daylight)
        windows = [o for o in openings
                   if o.room_id == room.id
                   and o.kind == OpeningKind.WINDOW]
        window_area = sum(o.area_m2 for o in windows)
        exterior_len = sum(end - start for _e, start, end
                           in exterior_segments(room, site))
        ratio = window_area / room.area_m2 if room.area_m2 else 0.0
        metrics = RoomOpeningMetrics(
            room_id=room.id, needs_daylight=needs,
            window_count=len(windows), window_area_m2=window_area,
            floor_area_m2=room.area_m2, window_floor_ratio=ratio,
            window_wall_ratio=(window_area / (exterior_len * floor_height)
                               if exterior_len > 0 else None),
            daylight_satisfied=None)
        if needs:
            metrics.daylight_satisfied = bool(windows) and ratio \
                >= params.daylight_min_window_floor_ratio - 1e-9
            if not windows:
                degradations.append(Degradation(
                    "daylight_window_missing", room.id,
                    "room needs daylight but has no window"))
            elif not metrics.daylight_satisfied:
                degradations.append(Degradation(
                    "daylight_ratio_below_threshold", room.id,
                    f"window/floor ratio {ratio:.3f} "
                    f"({window_area:.2f} m2 window / "
                    f"{room.area_m2:.1f} m2 floor) below the "
                    f"{params.daylight_min_window_floor_ratio:.3f} "
                    "experience threshold"))
        per_room[room.id] = metrics

    floors = len({r.floor for r in plan.rooms}) or 1
    wall_area = 2 * (site.width_m + site.depth_m) * floor_height * floors
    total_window_area = sum(o.area_m2 for o in openings
                            if o.kind == OpeningKind.WINDOW)
    building_ratio = total_window_area / wall_area if wall_area else 0.0
    deviation = building_ratio - facade.window_ratio_target
    if abs(deviation) > params.facade_ratio_tolerance:
        degradations.append(Degradation(
            "facade_window_ratio_deviation", "facade",
            f"building window/wall ratio {building_ratio:.3f} vs "
            f"facade target {facade.window_ratio_target:.3f} "
            f"(deviation {deviation:+.3f}, tolerance "
            f"{params.facade_ratio_tolerance:.3f})"))

    doors = [o for o in openings if o.kind == OpeningKind.DOOR]
    if not doors:
        degradations.append(Degradation(
            "entrance_door_missing", "entrance",
            "no entrance door in the opening set"))
    elif not any(o.edge == WallEdge(site.entrance_edge) for o in doors):
        degradations.append(Degradation(
            "entrance_door_wrong_edge", "entrance",
            f"no door on the {site.entrance_edge} entrance edge"))
    return OpeningEvaluation(
        per_room=per_room, building_window_wall_ratio=building_ratio,
        facade_target=facade.window_ratio_target,
        facade_deviation=deviation, degradations=degradations)


def render_elevation(plan_or_doc, openings: list, edge,
                     floor: int = 0, rows: int = 12) -> str:
    """ASCII elevation of one facade, viewed from outside.

    ``W`` window, ``D`` door, ``.`` wall. Left-to-right follows the
    outside view: on the south elevation west is left; on the north
    elevation east is left; on the east elevation north is right; on
    the west elevation north is left. A legend lists each opening's
    room, offset (IR convention) and size.
    """
    if isinstance(plan_or_doc, BuildingPlan):
        if plan_or_doc.plan is None:
            raise ValueError("BuildingPlan has no floor plan yet")
        plan = plan_or_doc.plan
    else:
        plan = plan_or_doc
    edge = WallEdge(edge)
    site = plan.site
    length = _wall_length(edge, site)
    height = site.floor_height_m
    cols = max(24, min(96, round(length * 6)))
    wall = [o for o in openings if o.edge == edge and o.floor == floor]

    def display_start(opening):
        if edge in (WallEdge.SOUTH, WallEdge.EAST):
            return opening.offset_m
        return length - opening.end_m

    grid = [["."] * cols for _ in range(rows)]
    for opening in wall:
        char = "W" if opening.kind == OpeningKind.WINDOW else "D"
        c0 = int(display_start(opening) / length * cols)
        c1 = max(c0 + 1, round((display_start(opening) + opening.width_m)
                               / length * cols))
        for row in range(rows):
            # Row 0 is the ceiling; test the cell centre height.
            centre_h = height - (row + 0.5) * height / rows
            if opening.sill_m - 1e-9 <= centre_h \
                    < opening.sill_m + opening.height_m - 1e-9 \
                    or (opening.sill_m == 0 and row == rows - 1):
                for col in range(max(0, c0), min(cols, c1)):
                    grid[row][col] = char
    lines = [f"{edge.value} elevation, floor {floor} "
             f"({length:.1f} m x {height:.1f} m) — W window, D door"]
    lines += ["#" + "".join(row) + "#" for row in grid]
    lines.append("#" + "=" * cols + "#")
    for opening in sorted(wall, key=display_start):
        lines.append(
            f"  {opening.id}: {opening.kind.value} room="
            f"{opening.room_id} offset={opening.offset_m:.2f} m "
            f"{opening.width_m:.2f} x {opening.height_m:.2f} m "
            f"sill={opening.sill_m:.2f} m")
    if not wall:
        lines.append("  (no openings on this facade)")
    return "\n".join(lines)
