"""Interior doors v0 (increment 19) — doorway placement between rooms.

Until now partitions compiled solid: the CompiledGeometry receipt
named ``compiled:interior_doors`` as a gap, and the evaluation
layer's "door path" was a fiction over shared walls — a plan could
score reachable while every interior wall was unbroken. This layer
places real doorways, deterministically, and names every room it
cannot connect.

Placement rules (all here, none on the UE side):

- A doorway needs a shared wall segment of at least
  ``width + 2 * clearance`` (default 0.9 + 2x0.15 = 1.2 m). Shorter
  shared walls get no door and are never stretched to fit.
- Requested adjacencies (``RoomProgram.adjacent_to``) get a door
  whenever the shared segment fits: the user asked these rooms to
  work together. A requested pair whose shared wall is too short
  (or absent) is named, not silently dropped.
- Every other room is connected by a spanning tree grown from the
  entrance side (entry, else corridor, else stair, else first
  room; stair cores link storeys without a door). Frontier edges
  prefer circulation rooms (corridor/entry/stair/landing), then
  longer shared walls, then room ids — so a bedroom opens off the
  corridor when it can, and only through another room when the
  plan leaves no choice. That forced case is still a door, with
  reason ``connectivity``, visible in the receipt data.
- One door per room pair. Placement is the segment centre,
  shifted only to avoid overlapping a door already placed on the
  same partition line; if no shift fits, the door is skipped and
  named rather than overlapped.
- Rooms the tree cannot reach (no fitting shared wall to any
  reached room) are named per room with the longest shared wall
  they do have, so the fix (widen the contact / move the room)
  is obvious from the receipt.

Honest limits: door swing and furniture clearance are not checked;
open-plan pairs (living-dining, counter-seating) get the same
0.9 m leaf as a bedroom door — cased openings / wider spans are
not modelled; privacy is not a rule (a bathroom reached only
through a bedroom gets that door, reason named).
"""
from __future__ import annotations

from dataclasses import dataclass, field

from .ir import Degradation, RoomUse

_EPS = 1e-9
_TOUCH_EPS = 0.01  # same wall-contact tolerance as PlacedRoom.touches

_CIRCULATION = (RoomUse.CORRIDOR, RoomUse.ENTRY, RoomUse.STAIR)


@dataclass
class InteriorDoorParams:
    """Stated door dimensions (metres), argued here like the other
    layers' params rather than buried in placement code."""
    width_m: float = 0.9        # clear doorway width
    height_m: float = 2.1       # clear doorway height
    clearance_m: float = 0.15   # wall kept each side of the doorway

    def validate(self) -> None:
        if self.width_m <= 0:
            raise ValueError(f"width_m must be > 0, got {self.width_m}")
        if self.height_m <= 0:
            raise ValueError(
                f"height_m must be > 0, got {self.height_m}")
        if self.clearance_m < 0:
            raise ValueError(
                f"clearance_m must be >= 0, got {self.clearance_m}")

    @property
    def min_segment_m(self) -> float:
        return self.width_m + 2 * self.clearance_m


@dataclass
class InteriorDoor:
    """One doorway in a partition. ``orientation``/``coord`` name
    the partition line exactly as parti.compiled keys it (``v`` =
    vertical line x=coord, offset along y; ``h`` = y=coord, offset
    along x), so compilation is a lookup, not a re-derivation."""
    id: str
    room_a: str
    room_b: str
    floor: int
    orientation: str     # "v" | "h"
    coord: float         # partition line coordinate, metres
    offset_m: float      # doorway start along the line
    width_m: float
    height_m: float
    reason: str          # requested_adjacency | circulation |
                         # connectivity


@dataclass
class InteriorDoorResult:
    doors: list = field(default_factory=list)
    degradations: list = field(default_factory=list)


def _shared_segment(a, b):
    """(orientation, coord, start, end) of the wall a and b share,
    or None. Same floor only; corner contact is not a wall."""
    if a.floor != b.floor:
        return None
    y0 = max(a.y, b.y)
    y1 = min(a.y + a.d, b.y + b.d)
    if y1 - y0 > _TOUCH_EPS:
        if abs(a.x + a.w - b.x) < _TOUCH_EPS:
            return ("v", a.x + a.w, y0, y1)
        if abs(b.x + b.w - a.x) < _TOUCH_EPS:
            return ("v", b.x + b.w, y0, y1)
    x0 = max(a.x, b.x)
    x1 = min(a.x + a.w, b.x + b.w)
    if x1 - x0 > _TOUCH_EPS:
        if abs(a.y + a.d - b.y) < _TOUCH_EPS:
            return ("h", a.y + a.d, x0, x1)
        if abs(b.y + b.d - a.y) < _TOUCH_EPS:
            return ("h", b.y + b.d, x0, x1)
    return None


def generate_interior_doors(program, plan,
                            params: InteriorDoorParams = None
                            ) -> InteriorDoorResult:
    """Place interior doorways for a solved plan. Deterministic:
    same program + plan -> same doors, same order, same findings."""
    params = params or InteriorDoorParams()
    params.validate()
    result = InteriorDoorResult()
    rooms = list(plan.rooms)
    if len(rooms) < 2:
        return result
    floor_h = program.site.floor_height_m
    if params.height_m >= floor_h - _EPS:
        result.degradations.append(Degradation(
            "capability_gap", "interior_doors",
            f"door height {params.height_m:.2f} m leaves no header "
            f"under the {floor_h:.2f} m floor height; no interior "
            "doors placed"))
        return result

    by_id = {r.id: r for r in rooms}
    # Every touching pair, fitting or not: the short ones are the
    # evidence named when a room cannot be connected.
    segments = {}   # (id_a, id_b) sorted -> (orient, coord, s, e)
    for i, a in enumerate(rooms):
        for b in rooms[i + 1:]:
            seg = _shared_segment(a, b)
            if seg is not None:
                segments[tuple(sorted((a.id, b.id)))] = seg
    fitting = {pair: seg for pair, seg in segments.items()
               if seg[3] - seg[2] >= params.min_segment_m - _EPS}

    placed = {}     # pair -> InteriorDoor
    line_cuts = {}  # (floor, orient, coord) -> [(start, end)]

    def place(pair, reason):
        seg = fitting[pair]
        orient, coord, start, end = seg
        floor = by_id[pair[0]].floor
        key = (floor, orient, round(coord, 6))
        centre = (start + end) / 2.0 - params.width_m / 2.0
        candidates = [centre,
                      start + params.clearance_m,
                      end - params.clearance_m - params.width_m]
        offset = None
        for cand in candidates:
            if cand < start + params.clearance_m - _EPS or \
                    cand + params.width_m > \
                    end - params.clearance_m + _EPS:
                continue
            if any(cand < e + 0.05 and s - 0.05 < cand + params.width_m
                   for s, e in line_cuts.get(key, [])):
                continue
            offset = cand
            break
        if offset is None:
            result.degradations.append(Degradation(
                "capability_gap", f"door:{pair[0]}:{pair[1]}",
                f"doorway between {pair[0]} and {pair[1]} would "
                "overlap a door already placed on the same "
                "partition line; skipped, not overlapped"))
            return False
        door = InteriorDoor(
            id=f"door:{pair[0]}:{pair[1]}",
            room_a=pair[0], room_b=pair[1], floor=floor,
            orientation=orient, coord=coord, offset_m=offset,
            width_m=params.width_m, height_m=params.height_m,
            reason=reason)
        placed[pair] = door
        line_cuts.setdefault(key, []).append(
            (offset, offset + params.width_m))
        return True

    # 1. Requested adjacencies first: the user's stated pairs.
    requested = set()
    for req in program.rooms:
        for other in req.adjacent_to:
            if other in by_id and req.id in by_id:
                requested.add(tuple(sorted((req.id, other))))
    for pair in sorted(requested):
        if pair in fitting:
            place(pair, "requested_adjacency")
        elif pair in segments:
            seg = segments[pair]
            result.degradations.append(Degradation(
                "capability_gap", f"door:{pair[0]}:{pair[1]}",
                f"requested adjacency {pair[0]}-{pair[1]} shares "
                f"only {seg[3] - seg[2]:.2f} m of wall, under the "
                f"{params.min_segment_m:.2f} m a doorway needs; "
                "no door placed"))
        else:
            result.degradations.append(Degradation(
                "capability_gap", f"door:{pair[0]}:{pair[1]}",
                f"requested adjacency {pair[0]}-{pair[1]} shares "
                "no wall in the placed plan; no door placed"))

    # 2. Spanning tree from the entrance side. Stair cores link
    # storeys for reachability but take no door between floors.
    ground = [r for r in rooms if r.floor == 0] or rooms
    start = next((r for r in ground if r.use is RoomUse.ENTRY),
                 next((r for r in ground
                       if r.use is RoomUse.CORRIDOR),
                      next((r for r in ground
                            if r.use is RoomUse.STAIR), ground[0])))
    reached = {start.id}

    def propagate():
        """Reach through already-placed doors and stair links:
        a requested door on the far storey connects its rooms as
        soon as either side is reached, no second door needed."""
        changed = True
        while changed:
            changed = False
            for pair in placed:
                if (pair[0] in reached) != (pair[1] in reached):
                    reached.update(pair)
                    changed = True
            for a in rooms:
                if a.id in reached and a.use is RoomUse.STAIR:
                    for b in rooms:
                        if b.use is RoomUse.STAIR \
                                and b.id not in reached \
                                and abs(a.floor - b.floor) == 1:
                            reached.add(b.id)
                            changed = True

    propagate()
    failed = set()
    while len(reached) < len(rooms):
        frontier = []
        for pair, seg in fitting.items():
            if (pair[0] in reached) == (pair[1] in reached):
                continue
            if pair in placed or pair in failed:
                continue
            circ = sum(by_id[i].use in _CIRCULATION for i in pair)
            frontier.append((-circ, -(seg[3] - seg[2]), pair))
        if not frontier:
            break
        frontier.sort()
        pair = frontier[0][2]
        circ = any(by_id[i].use in _CIRCULATION for i in pair)
        if place(pair, "circulation" if circ else "connectivity"):
            reached.update(pair)
            propagate()
        else:
            # Named in place(); do not retry this pair, and do
            # not pretend the room is reached — another frontier
            # edge may still connect it, else step 3 names it.
            failed.add(pair)

    # 3. Whatever the tree could not reach is named per room, with
    # the longest shared wall it does have as the evidence.
    for room in rooms:
        if room.id in reached:
            continue
        best = 0.0
        for pair, seg in segments.items():
            if room.id in pair:
                best = max(best, seg[3] - seg[2])
        if best > 0:
            detail = (f"no doorway reaches {room.id}: longest "
                      f"shared wall is {best:.2f} m, under the "
                      f"{params.min_segment_m:.2f} m a doorway "
                      "needs, or only to rooms themselves cut off; "
                      "partition compiles solid")
        else:
            detail = (f"no doorway reaches {room.id}: it shares "
                      "no wall with any other room; partition "
                      "compiles solid")
        result.degradations.append(Degradation(
            "capability_gap", room.id, detail))

    result.doors = [placed[pair] for pair in sorted(placed)]
    return result
