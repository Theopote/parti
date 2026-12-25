"""Structure layer v0 — regular column-grid overlay + span checks.

Until now Parti had two unrelated notions of "grid": the semantic
skeleton's coordination axes (room boundaries, perimeter columns
only, explicitly "not a structural design") and nothing at all
that could say whether a solved plan spans plausibly, where a
column would land inside a room, or whether a facade window
collides with a column line. This layer is that check, kept in
its place:

- a *regular* bay grid is overlaid on the footprint: bay counts
  per axis are chosen deterministically so each bay sits as close
  as possible to ``target_bay_m`` inside [``min_bay_m``,
  ``max_span_m``]; when no count satisfies both bounds the
  closest grid is still returned and the violation is named
  (``span_exceeded`` / ``bay_below_minimum``), never clamped;
- columns sit at every grid intersection, same grid on every
  floor (no transfer structure is modelled, so none is implied);
- a column landing strictly inside a room is named per room
  (``column_intrudes_room``; stair core and corridor get their
  own kinds, because a column in a 1.2 m corridor or in the
  stair flight is an obstruction, not a furnishing decision).
  A column on a partition line is coordination, not intrusion;
- facade rhythm: when openings are supplied, any opening whose
  jamb comes within ``min_opening_clearance_m`` of a column face
  on its wall is named (``opening_column_conflict``). When no
  openings are supplied the receipt says the rhythm was not
  checked (``opening_rhythm_not_checked``) instead of implying
  a pass;
- cantilever *requests* are ratio-checked against the adjacent
  bay (``cantilever_ratio_exceeded``) but geometry is not
  generated — multi-box massing (increment 16) can state
  and measure the volume, but this layer does not reshape
  the plan or slabs to it — so every request also carries a named
  ``capability_gap``. Checking a ratio is not modelling a
  cantilever, and the receipt keeps those apart.

Honest limits (v0): this is a coordination overlay, not
structural design. No loads, no member sizing, no foundations,
no lateral system, no code claim. The bay/span defaults are
experience values for everyday concrete/steel frames, stated in
``StructureParams`` so they can be argued with; the indicative
beam depth (span/12) is a ceiling-coordination rule of thumb,
and a clear-height finding is only raised against an opt-in
``min_clear_height_m`` the caller states. The solver does not
yet move rooms to avoid columns; this layer reports where the
grid and the plan disagree so the next solver round can.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Optional

from .ir import BuildingPlan, Degradation, FloorPlan, RoomUse

EDGES = ("south", "north", "east", "west")
_EPS = 0.01          # m, extent tolerance (matches PlacedRoom.touches)


@dataclass
class StructureParams:
    """Configurable coordination rules of thumb, not code values:

    - target bay 4.5 m, acceptable bays 2.4-7.5 m (beyond 7.5 m a
      flat slab / ordinary beam stops being the cheap default for
      the house / cafe / small-office types Parti targets);
    - column 0.4 m square, for intrusion/clearance geometry only;
    - 0.3 m of wall kept between an opening jamb and a column
      face, so a window does not die into a column;
    - cantilever depth at most 0.4x the adjacent back-span bay
      before it stops being a simple overhang;
    - ``min_clear_height_m`` opt-in: no default ceiling claim.
    """
    target_bay_m: float = 4.5
    min_bay_m: float = 2.4
    max_span_m: float = 7.5
    column_size_m: float = 0.4
    min_opening_clearance_m: float = 0.3
    max_cantilever_ratio: float = 0.4
    min_clear_height_m: Optional[float] = None

    def __post_init__(self):
        for name in ("target_bay_m", "min_bay_m", "max_span_m",
                     "column_size_m"):
            v = getattr(self, name)
            if not math.isfinite(v) or v <= 0:
                raise ValueError(f"{name} must be > 0, got {v!r}")
        if not self.min_bay_m <= self.target_bay_m <= self.max_span_m:
            raise ValueError(
                "require min_bay_m <= target_bay_m <= max_span_m, "
                f"got {self.min_bay_m} / {self.target_bay_m} / "
                f"{self.max_span_m}")
        if not math.isfinite(self.min_opening_clearance_m) \
                or self.min_opening_clearance_m < 0:
            raise ValueError("min_opening_clearance_m must be >= 0")
        if not math.isfinite(self.max_cantilever_ratio) \
                or self.max_cantilever_ratio <= 0:
            raise ValueError("max_cantilever_ratio must be > 0")
        if self.min_clear_height_m is not None and (
                not math.isfinite(self.min_clear_height_m)
                or self.min_clear_height_m <= 0):
            raise ValueError("min_clear_height_m must be > 0 or None")


@dataclass(frozen=True)
class CantileverSpec:
    """A requested overhang on one edge, above ground floor.
    Ratio-checked by this layer; geometry is a named gap (see
    module docstring), so stating a spec never implies a slab
    was drawn."""
    edge: str                        # south|north|east|west
    depth_m: float
    floor: int = 1

    def __post_init__(self):
        if self.edge not in EDGES:
            raise ValueError(f"cantilever edge must be one of "
                             f"{EDGES}, got {self.edge!r}")
        if not math.isfinite(self.depth_m) or self.depth_m <= 0:
            raise ValueError("cantilever depth_m must be > 0, "
                             f"got {self.depth_m!r}")
        if not isinstance(self.floor, int) \
                or isinstance(self.floor, bool) or self.floor < 1:
            raise ValueError("cantilever floor must be an int >= 1 "
                             "(a ground-floor overhang is a bigger "
                             "footprint, not a cantilever)")


@dataclass(frozen=True)
class StructureColumn:
    id: str                          # col_x{i}y{j}, skeleton grid_ref form
    grid_ref: str
    x_m: float
    y_m: float
    position: str                    # corner | perimeter | interior
    size_m: float
    floors: tuple                    # same grid every floor (v0)


@dataclass(frozen=True)
class Bay:
    axis: str                        # x | y (direction the bay spans)
    index: int
    start_m: float
    end_m: float

    @property
    def span_m(self) -> float:
        return self.end_m - self.start_m


@dataclass
class StructureMetrics:
    grid_x_m: tuple
    grid_y_m: tuple
    bays_x_m: tuple
    bays_y_m: tuple
    column_count: int
    interior_column_count: int
    max_span_x_m: float
    max_span_y_m: float
    max_span_m: float
    # Shorter of the two governing bays: the span a one-way slab
    # would actually work over. Named separately so max_span is
    # never read as a slab claim.
    slab_span_m: float
    indicative_beam_depth_m: float   # max_span / 12, coordination only
    clear_height_below_beam_m: float
    column_intrusions: dict          # room id -> tuple[column id]
    # None = openings not supplied, rhythm not checked (named in
    # degradations), never a fake 0.
    opening_conflict_count: Optional[int]
    cantilever_ratios: dict          # "edge_f{floor}" -> depth/back-span


@dataclass
class StructureResult:
    params: StructureParams
    columns: list                    # list[StructureColumn]
    bays: list                       # list[Bay], x bays then y bays
    metrics: StructureMetrics
    degradations: list = field(default_factory=list)

    def column(self, column_id: str):
        return next((c for c in self.columns
                     if c.id == column_id), None)


def choose_bay_count(length_m: float,
                     params: StructureParams) -> int:
    """Bay count for one axis: the count whose bay is closest to
    target while inside [min_bay, max_span]; if no count is
    inside, the count minimising the bound violation, then
    target distance. Ties go to fewer bays (fewer columns).
    Deterministic; the caller names any bound violation."""
    if not math.isfinite(length_m) or length_m <= 0:
        raise ValueError(f"length_m must be > 0, got {length_m!r}")
    # Counts beyond length/min_bay only shrink bays further below
    # the minimum, so they can never win; +1 keeps the first
    # below-minimum count in contention for tiny lengths.
    max_n = max(1, math.ceil(length_m / params.min_bay_m) + 1)
    best = None
    for n in range(1, max_n + 1):
        bay = length_m / n
        violation = max(params.min_bay_m - bay, 0.0) \
            + max(bay - params.max_span_m, 0.0)
        key = (round(violation, 9),
               round(abs(bay - params.target_bay_m), 9), n)
        if best is None or key < best[0]:
            best = (key, n)
    return best[1]


def _axis_grid(length_m: float, axis: str,
               params: StructureParams, degradations: list):
    n = choose_bay_count(length_m, params)
    bay = length_m / n
    if bay > params.max_span_m + 1e-9:
        degradations.append(Degradation(
            "span_exceeded", f"grid_{axis}",
            f"{axis} bays span {bay:.2f} m ({n} bay(s) over "
            f"{length_m:.2f} m), beyond max_span_m "
            f"{params.max_span_m:.2f} m; no bay count satisfies "
            f"both min_bay_m {params.min_bay_m:.2f} m and the "
            "span limit, so the least-violating grid is shown"))
    elif bay < params.min_bay_m - 1e-9:
        degradations.append(Degradation(
            "bay_below_minimum", f"grid_{axis}",
            f"{axis} bays are {bay:.2f} m ({n} bay(s) over "
            f"{length_m:.2f} m), below min_bay_m "
            f"{params.min_bay_m:.2f} m; the footprint is too "
            "small for the stated bay discipline"))
    axes = tuple(round(i * bay, 6) for i in range(n + 1))
    bays = [Bay(axis=axis, index=i, start_m=axes[i],
                end_m=axes[i + 1]) for i in range(n)]
    return axes, bays


def _resolve(program_or_doc, plan):
    if isinstance(program_or_doc, BuildingPlan):
        doc = program_or_doc
        if doc.plan is None:
            raise ValueError("BuildingPlan has no floor plan yet; "
                             "solve before overlaying structure")
        return doc.program, doc.plan
    if plan is None:
        raise ValueError("pass (program, plan) or a BuildingPlan")
    return program_or_doc, plan


def evaluate_structure(program_or_doc, plan: FloorPlan = None,
                       params: StructureParams = None,
                       openings: list = None,
                       cantilevers: tuple = ()) -> StructureResult:
    """Overlay the regular grid on a solved plan and report where
    grid, rooms, openings and cantilever requests disagree.
    Pure: same plan/params/openings, same result; moves nothing.
    """
    program, plan = _resolve(program_or_doc, plan)
    params = params or StructureParams()
    site = program.site
    degradations = []

    grid_x, bays_x = _axis_grid(site.width_m, "x", params,
                                degradations)
    grid_y, bays_y = _axis_grid(site.depth_m, "y", params,
                                degradations)
    floors = tuple(plan.floors)

    columns = []
    for i, x in enumerate(grid_x):
        for j, y in enumerate(grid_y):
            on_x_edge = i in (0, len(grid_x) - 1)
            on_y_edge = j in (0, len(grid_y) - 1)
            position = ("corner" if on_x_edge and on_y_edge else
                        "perimeter" if on_x_edge or on_y_edge else
                        "interior")
            ref = f"x{i}y{j}"
            columns.append(StructureColumn(
                id=f"col_{ref}", grid_ref=ref, x_m=x, y_m=y,
                position=position, size_m=params.column_size_m,
                floors=floors))

    # Intrusion: column centre strictly inside the room, clear of
    # every wall by more than half the column. On/near a partition
    # line the column is absorbed by the wall zone (coordination);
    # strictly inside it stands in the room and must be named.
    half = params.column_size_m / 2.0
    intrusions = {}
    for room in plan.rooms:
        inside = [c for c in columns
                  if room.x + half + _EPS < c.x_m
                  < room.x + room.w - half - _EPS
                  and room.y + half + _EPS < c.y_m
                  < room.y + room.d - half - _EPS]
        if not inside:
            continue
        # Merge, never overwrite: a hand-built plan may reuse an
        # id across floors, and a lost intrusion is a silent one.
        intrusions[room.id] = intrusions.get(room.id, ()) \
            + tuple(c.id for c in inside)
        where = ", ".join(
            f"{c.id} at ({c.x_m:.2f}, {c.y_m:.2f})" for c in inside)
        if room.use is RoomUse.STAIR:
            kind, why = ("column_in_stair_core",
                         "inside the stair core, where the flight "
                         "and landing need the full footprint")
        elif room.use is RoomUse.CORRIDOR:
            kind, why = ("column_in_corridor",
                         f"inside a {min(room.w, room.d):.2f} m "
                         "corridor, obstructing circulation")
        else:
            kind, why = ("column_intrudes_room",
                         "standing free inside the room, not on a "
                         "partition line")
        degradations.append(Degradation(
            kind, room.id,
            f"{len(inside)} column(s) {where} on floor "
            f"{room.floor}, {why}; the solver does not move rooms "
            "to avoid the grid yet"))

    # Facade rhythm: opening jamb vs column face on the same wall.
    if openings is None:
        opening_conflicts = None
        degradations.append(Degradation(
            "opening_rhythm_not_checked", "structure",
            "no openings supplied; window/door positions were not "
            "checked against column lines, so facade rhythm is "
            "unverified, not passed"))
    else:
        opening_conflicts = 0
        for opening in openings:
            axis_values = grid_x if opening.edge.value in (
                "south", "north") else grid_y
            hit = [v for v in axis_values
                   if opening.offset_m
                   < v + half + params.min_opening_clearance_m - 1e-9
                   and opening.end_m
                   > v - half - params.min_opening_clearance_m + 1e-9]
            if hit:
                opening_conflicts += 1
                degradations.append(Degradation(
                    "opening_column_conflict", opening.id,
                    f"{opening.kind.value} on the "
                    f"{opening.edge.value} wall at "
                    f"{opening.offset_m:.2f}-{opening.end_m:.2f} m "
                    f"(floor {opening.floor}) comes within "
                    f"{params.min_opening_clearance_m:.2f} m of "
                    "column line(s) at "
                    + ", ".join(f"{v:.2f} m" for v in hit)
                    + "; shift the opening into its bay or accept "
                    "a column in the glazing"))

    # Cantilever requests: ratio check + named geometry gap.
    ratios = {}
    for spec in cantilevers:
        if not isinstance(spec, CantileverSpec):
            raise ValueError("cantilevers must be CantileverSpec, "
                             f"got {spec!r}")
        # Back-span bay adjacent to the cantilevered edge: y bays
        # for south/north overhangs, x bays for east/west.
        if spec.edge in ("south", "north"):
            back_span = (bays_y[0] if spec.edge == "south"
                         else bays_y[-1]).span_m
        else:
            back_span = (bays_x[0] if spec.edge == "west"
                         else bays_x[-1]).span_m
        ratio = spec.depth_m / back_span
        key = f"{spec.edge}_f{spec.floor}"
        ratios[key] = ratio
        if spec.floor not in floors:
            degradations.append(Degradation(
                "cantilever_floor_missing", key,
                f"cantilever requested on floor {spec.floor}, "
                f"but the plan has floor(s) {list(floors)}"))
        if ratio > params.max_cantilever_ratio + 1e-9:
            degradations.append(Degradation(
                "cantilever_ratio_exceeded", key,
                f"{spec.edge} cantilever {spec.depth_m:.2f} m is "
                f"{ratio:.2f}x the adjacent {back_span:.2f} m "
                f"back-span bay, beyond max_cantilever_ratio "
                f"{params.max_cantilever_ratio:.2f}; it needs "
                "expressed support or a deeper structure, not a "
                "simple overhang"))
        degradations.append(Degradation(
            "capability_gap", key,
            f"{spec.edge} cantilever {spec.depth_m:.2f} m on floor "
            f"{spec.floor} ratio-checked only ({ratio:.2f}x "
            "back-span); multi-box massing can measure the volume, "
            "but no cantilever geometry is generated into the "
            "plan or slabs by this layer"))

    max_span_x = max(b.span_m for b in bays_x)
    max_span_y = max(b.span_m for b in bays_y)
    max_span = max(max_span_x, max_span_y)
    beam_depth = max_span / 12.0
    clear_height = site.floor_height_m - beam_depth
    if params.min_clear_height_m is not None \
            and clear_height < params.min_clear_height_m - 1e-9:
        degradations.append(Degradation(
            "clear_height_below_minimum", "structure",
            f"indicative beam depth {beam_depth:.2f} m "
            f"(max span {max_span:.2f} m / 12) leaves "
            f"{clear_height:.2f} m clear under a "
            f"{site.floor_height_m:.2f} m floor height, below "
            f"the stated min_clear_height_m "
            f"{params.min_clear_height_m:.2f} m"))

    metrics = StructureMetrics(
        grid_x_m=grid_x, grid_y_m=grid_y,
        bays_x_m=tuple(b.span_m for b in bays_x),
        bays_y_m=tuple(b.span_m for b in bays_y),
        column_count=len(columns),
        interior_column_count=sum(
            1 for c in columns if c.position == "interior"),
        max_span_x_m=max_span_x, max_span_y_m=max_span_y,
        max_span_m=max_span,
        slab_span_m=min(max_span_x, max_span_y),
        indicative_beam_depth_m=beam_depth,
        clear_height_below_beam_m=clear_height,
        column_intrusions=intrusions,
        opening_conflict_count=opening_conflicts,
        cantilever_ratios=ratios)
    return StructureResult(params=params, columns=columns,
                           bays=bays_x + bays_y, metrics=metrics,
                           degradations=degradations)
