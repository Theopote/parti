"""Stair flight layer v0 (increment 20).

Until now the stair core was a footprint reservation: the solver
reserves the strip, CompiledGeometry compiled its partitions and
slabs, and the flight itself was a named capability gap. This
module plans the actual dog-leg stair inside a placed stair room
and checks the doors that serve it. It is pure planning — boxes in
plan coordinates — parti.compiled emits the faces.

Layout convention (stated, not inferred): flights run along the
core's longer axis, entry at the low end of that axis (south for a
depth-running core, which is what the solver produces: core at the
north end, landing strip south of it). Flight 1 takes the first
half across the core (west half for a depth-running core), rises
away from the entry to a half landing at the far end; flight 2
returns on the second half and arrives flush with the entry edge
one storey up, beside where flight 1 started. If a project's
doors say the entry should be the other half, that is an architect
call against this convention — the door check below names the
mismatch instead of the planner silently flipping.

Sizing rules (all here, none on the UE side):

- Riser count is the smallest count keeping riser <=
  ``max_riser_m``; risers split as evenly as possible between the
  flights. An odd count makes the landing L-shaped (one half a
  tread deeper) rather than leaving a two-riser step.
- Tread aims at the Blondel relation ``2*riser + tread =
  blondel_m``, clamped to [min_tread_m, max_tread_m]. If the core
  run is too short for that tread plus a minimum landing (one
  flight width deep), the tread shrinks toward the minimum and
  the tightening is named; below the minimum the flight does not
  fit and is skipped by name, never clamped into a steep stair.
- Surplus run becomes landing depth (flights stay anchored at the
  entry edge so arrival is flush with the upper slab opening).
  A landing much deeper than a flight width means the core is
  deeper than the stair needs — named as a finding, because the
  reserved footprint is program area someone is paying for.
- Steps and landing are tread slabs of ``step_thickness_m``, not
  solid mass, so identical flights stack storey over storey with
  headroom ``floor_height - step_thickness``. Stringer, handrail,
  balustrade and under-stair use are not modelled; the compiled
  layer names them wherever a flight is emitted.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from .ir import Degradation

_EPS = 1e-9


@dataclass
class StairParams:
    """Stated comfort bounds (metres). Defaults are common
    residential/office values, argued here rather than buried."""
    max_riser_m: float = 0.175
    min_tread_m: float = 0.25
    max_tread_m: float = 0.32
    blondel_m: float = 0.63        # 2*riser + tread target
    min_flight_width_m: float = 0.9
    min_headroom_m: float = 2.0
    step_thickness_m: float = 0.15
    # Landing deeper than this multiple of the flight width is
    # reported as core surplus, not silently absorbed.
    landing_surplus_factor: float = 1.5

    def validate(self) -> None:
        for name in ("max_riser_m", "min_tread_m", "max_tread_m",
                     "blondel_m", "min_flight_width_m",
                     "min_headroom_m", "step_thickness_m",
                     "landing_surplus_factor"):
            if getattr(self, name) <= 0:
                raise ValueError(f"{name} must be > 0, "
                                 f"got {getattr(self, name)}")
        if self.min_tread_m > self.max_tread_m:
            raise ValueError("min_tread_m must be <= max_tread_m")


@dataclass
class StairStep:
    """One tread slab (or landing piece) in plan coordinates.
    ``z_top_m`` is relative to the lower floor level; the compiler
    adds the storey base. ``flight`` is 1, 2, or 0 for landing."""
    flight: int
    index: int            # tread number within the flight, 0-based
    x: float
    y: float
    w: float
    d: float
    z_top_m: float


@dataclass
class StairFlightPlan:
    core_id: str                 # lower-floor stair room id
    floor_from: int
    run_axis: str                # "y" (depth) | "x" (width)
    riser_count: int
    riser_m: float
    tread_m: float
    flight_width_m: float
    landing_depth_m: float       # main landing, along the run axis
    headroom_m: float            # under an identical flight above
    steps: list = field(default_factory=list)   # list[StairStep]
    # Across-axis intervals (plan coordinate along the entry edge)
    # a door must fall inside to serve entry / arrival.
    entry_span: tuple = (0.0, 0.0)
    arrival_span: tuple = (0.0, 0.0)
    degradations: list = field(default_factory=list)


def plan_stair(core, floor_height_m: float,
               params: StairParams = None):
    """Plan one dog-leg flight inside placed stair room ``core``
    rising ``floor_height_m``. Returns (plan | None, degradations):
    None means the flight does not fit and was skipped by name —
    the caller compiles the core without it and says so."""
    params = params or StairParams()
    params.validate()
    degradations = []
    if floor_height_m <= _EPS:
        degradations.append(Degradation(
            "stair_fit", core.id,
            f"floor height {floor_height_m:.2f} m leaves nothing "
            "to climb; no flight planned"))
        return None, degradations
    run_axis = "y" if core.d >= core.w else "x"
    run_len = core.d if run_axis == "y" else core.w
    across = core.w if run_axis == "y" else core.d
    flight_width = across / 2.0
    if flight_width < params.min_flight_width_m - _EPS:
        degradations.append(Degradation(
            "stair_fit", core.id,
            f"core {core.w:.2f} x {core.d:.2f} m gives flight "
            f"width {flight_width:.2f} m, below the stated "
            f"minimum {params.min_flight_width_m:.2f} m; flight "
            "skipped, core not widened silently"))
        return None, degradations

    risers = math.ceil(floor_height_m / params.max_riser_m - _EPS)
    riser = floor_height_m / risers
    risers_1 = (risers + 1) // 2
    risers_2 = risers - risers_1
    treads_1, treads_2 = risers_1 - 1, risers_2 - 1
    max_treads = max(treads_1, treads_2)
    ideal_tread = min(max(params.blondel_m - 2.0 * riser,
                          params.min_tread_m), params.max_tread_m)
    tread = ideal_tread
    min_landing = flight_width
    if max_treads * tread + min_landing > run_len + _EPS:
        tread = (run_len - min_landing) / max_treads \
            if max_treads else ideal_tread
        if tread < params.min_tread_m - _EPS:
            degradations.append(Degradation(
                "stair_fit", core.id,
                f"core run {run_len:.2f} m cannot hold "
                f"{max_treads} treads at the minimum "
                f"{params.min_tread_m:.2f} m plus a "
                f"{min_landing:.2f} m landing for a "
                f"{floor_height_m:.2f} m rise ({risers} risers "
                f"of {riser:.3f} m); flight skipped, not steepened "
                "past the stated bounds"))
            return None, degradations
        degradations.append(Degradation(
            "stair_fit", core.id,
            f"tread tightened to {tread:.3f} m from the Blondel "
            f"target {ideal_tread:.3f} m (2*{riser:.3f} + tread "
            f"= {2.0 * riser + tread:.3f} vs {params.blondel_m:.2f}) "
            f"to fit the {run_len:.2f} m core run"))
    landing_depth = run_len - max_treads * tread
    if landing_depth > params.landing_surplus_factor * flight_width:
        degradations.append(Degradation(
            "stair_fit", core.id,
            f"half landing is {landing_depth:.2f} m deep for a "
            f"{flight_width:.2f} m flight: the {run_len:.2f} m core "
            f"run is about {landing_depth - flight_width:.2f} m "
            "deeper than this stair needs at a comfort tread; "
            "surplus kept as landing, footprint not shrunk "
            "silently"))

    headroom = floor_height_m - params.step_thickness_m
    if headroom < params.min_headroom_m - _EPS:
        degradations.append(Degradation(
            "stair_fit", core.id,
            f"headroom under an identical flight above would be "
            f"{headroom:.2f} m (floor height "
            f"{floor_height_m:.2f} m less step thickness), below "
            f"the stated minimum {params.min_headroom_m:.2f} m"))

    # Plan-coordinate helpers: u along the run from the entry edge,
    # v across from the flight-1 side.
    def rect(u0, u1, v0, v1):
        if run_axis == "y":
            return core.x + v0, core.y + u0, v1 - v0, u1 - u0
        return core.x + u0, core.y + v0, u1 - u0, v1 - v0

    steps = []
    for i in range(treads_1):
        x, y, w, d = rect(i * tread, (i + 1) * tread,
                          0.0, flight_width)
        steps.append(StairStep(1, i, x, y, w, d, (i + 1) * riser))
    landing_z = risers_1 * riser
    x, y, w, d = rect(max_treads * tread, run_len, 0.0, across)
    steps.append(StairStep(0, 0, x, y, w, d, landing_z))
    if treads_1 < max_treads:
        # L-shaped landing: flight-1 half runs one tread deeper so
        # the step onto it is one riser, not two.
        x, y, w, d = rect(treads_1 * tread, max_treads * tread,
                          0.0, flight_width)
        steps.append(StairStep(0, 1, x, y, w, d, landing_z))
    if treads_2 < max_treads:
        x, y, w, d = rect(treads_2 * tread, max_treads * tread,
                          flight_width, across)
        steps.append(StairStep(0, 1, x, y, w, d, landing_z))
    for i in range(treads_2):
        # Flight 2 rises toward the entry edge: tread i counted
        # from the landing sits at u = (treads_2-1-i)*tread, its
        # top one riser above the previous surface.
        u0 = (treads_2 - 1 - i) * tread
        x, y, w, d = rect(u0, u0 + tread, flight_width, across)
        steps.append(StairStep(2, i, x, y, w, d,
                               landing_z + (i + 1) * riser))

    across_origin = core.x if run_axis == "y" else core.y
    plan = StairFlightPlan(
        core_id=core.id, floor_from=core.floor, run_axis=run_axis,
        riser_count=risers, riser_m=riser, tread_m=tread,
        flight_width_m=flight_width, landing_depth_m=landing_depth,
        headroom_m=headroom, steps=steps,
        entry_span=(across_origin, across_origin + flight_width),
        arrival_span=(across_origin + flight_width,
                      across_origin + across),
        degradations=degradations)
    return plan, degradations


def check_stair_doors(cores_by_floor: dict, flights: dict,
                      doors) -> list:
    """Name doors serving a stair core that do not land on the
    flight they serve. ``cores_by_floor``: floor -> stair room;
    ``flights``: floor_from -> StairFlightPlan. A lower-floor door
    must sit on the entry edge inside the entry (flight 1) span;
    an upper-floor door on the entry edge inside the arrival
    (flight 2) span. Anything else opens onto the wrong flight or
    over the well — the door layer owns placement, this layer only
    refuses to stay silent about it."""
    findings = []
    stair_ids = {room.id: floor
                 for floor, room in cores_by_floor.items()}
    for door in doors:
        served = [rid for rid in (door.room_a, door.room_b)
                  if rid in stair_ids]
        if not served:
            continue
        floor = stair_ids[served[0]]
        core = cores_by_floor[floor]
        flight = flights.get(floor) or flights.get(floor - 1)
        if flight is None:
            continue  # no flight: fit findings already named it
        arriving = floor > flight.floor_from
        span = flight.arrival_span if arriving \
            else flight.entry_span
        role = "arrival" if arriving else "entry"
        if flight.run_axis == "y":
            on_entry_edge = door.orientation == "h" and \
                abs(door.coord - core.y) < 1e-6
            edge_name = "south (entry) edge"
        else:
            on_entry_edge = door.orientation == "v" and \
                abs(door.coord - core.x) < 1e-6
            edge_name = "west (entry) edge"
        lo, hi = door.offset_m, door.offset_m + door.width_m
        if not on_entry_edge:
            findings.append(Degradation(
                "stair_fit", door.id,
                f"door {door.id} serves stair core {core.id} from "
                f"a wall that is not its {edge_name}; it opens "
                f"over the flight/well, not onto the {role} "
                "flight — door placement is the door layer's, "
                "named here so the flight is not blamed for it"))
        elif lo < span[0] - 1e-6 or hi > span[1] + 1e-6:
            findings.append(Degradation(
                "stair_fit", door.id,
                f"door {door.id} at {lo:.2f}..{hi:.2f} m does not "
                f"fall inside the stair {role} span "
                f"{span[0]:.2f}..{span[1]:.2f} m of core "
                f"{core.id}; it straddles or misses the {role} "
                "flight"))
    return findings
