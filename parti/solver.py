"""Deterministic floor-plan solver v1 + candidate generation v0.

Method: constraint-aware slicing floorplan (recursive bipartition) with a
deterministic multi-start search. Constraints enter the slicing decisions,
not just the post-check:

- Adjacency groups first: rooms linked by requested adjacencies form
  connected groups that are merged into contiguous blocks of the slicing
  order before any cut is made, so neighbours start as neighbours.
- Daylight rooms get the exterior: orderings place daylight-needing rooms
  at the ends of the order (ends of a slicing order land on the boundary)
  and non-daylight rooms in the middle.
- Minimum width enters the split ratio: a cut is clamped so a single-room
  side keeps at least its ``min_width_m`` along the cut axis whenever the
  rectangle allows it.

On top of those structured orderings the solver runs seeded perturbations
(order shuffles that mostly preserve group contiguity, split-point and
cut-direction choices) and keeps the layout with the lowest penalty under
the strategy's weights. Same program + seed + strategy -> same plan,
always. No LLM in here: the LLM only translates language into a Program;
this solver owns geometry.

Strategies (candidate generation): ``balanced`` (default), ``daylight``
(daylight violations cost most), ``adjacency`` (missed adjacencies cost
most, group contiguity never broken), ``compact`` (area fidelity and
room proportions cost most, longer-side cuts preferred). Candidates are
compared on separate metrics, never a single merged grade.

Multi-floor: rooms carry a floor; each storey is sliced separately in
the rectangle left by the stair-core strip (see ir.StairCore), so the
core aligns vertically by construction and rooms cannot overlap it.
Honest limits (v1): rectangular site, rectangular rooms, guillotine
(slicing) layouts only, no wall thickness, no door/window placement,
stair core is a footprint reservation, not a modelled stair. The
search is a bounded heuristic, not a proof of
optimality or unsatisfiability: if it cannot satisfy a requirement the
shortfall is reported as a Degradation, never silently dropped.
"""
from __future__ import annotations

import random
from collections import deque
from dataclasses import dataclass

from .ir import (Degradation, FloorPlan, PlacedRoom, Program, RoomUse,
                 Source, StairCore)

STRATEGIES = ("balanced", "daylight", "adjacency", "compact")

# Penalty weights per strategy. Degradation kinds dominate; soft terms
# (area error, proportions, entrance contact, door-width shared walls)
# only break ties among equally-clean layouts.
_WEIGHTS = {
    "balanced":  dict(adjacency_missed=10.0, no_daylight=10.0,
                      min_width_violated=10.0, area_shortfall=6.0,
                      unreachable=20.0, core_misaligned=20.0, stair_missing=20.0,
                      stair_unreachable=20.0, room_overlap=20.0,
                      room_missing=20.0, floor_overflow=20.0,
                      floor_mismatch=20.0, empty_floor=6.0,
                      stair_core_defaulted=1.0, capability_gap=5.0,
                      area_error=2.0, aspect=0.5,
                      entrance=3.0, door_wall=1.0),
    "daylight":  dict(adjacency_missed=6.0, no_daylight=25.0,
                      min_width_violated=8.0, area_shortfall=6.0,
                      unreachable=20.0, core_misaligned=20.0, stair_missing=20.0,
                      stair_unreachable=20.0, room_overlap=20.0,
                      room_missing=20.0, floor_overflow=20.0,
                      floor_mismatch=20.0, empty_floor=6.0,
                      stair_core_defaulted=1.0, capability_gap=5.0,
                      area_error=2.0, aspect=0.5,
                      entrance=3.0, door_wall=1.0),
    "adjacency": dict(adjacency_missed=25.0, no_daylight=6.0,
                      min_width_violated=8.0, area_shortfall=6.0,
                      unreachable=20.0, core_misaligned=20.0, stair_missing=20.0,
                      stair_unreachable=20.0, room_overlap=20.0,
                      room_missing=20.0, floor_overflow=20.0,
                      floor_mismatch=20.0, empty_floor=6.0,
                      stair_core_defaulted=1.0, capability_gap=5.0,
                      area_error=2.0, aspect=0.5,
                      entrance=3.0, door_wall=2.0),
    "compact":   dict(adjacency_missed=8.0, no_daylight=8.0,
                      min_width_violated=10.0, area_shortfall=10.0,
                      unreachable=20.0, core_misaligned=20.0, stair_missing=20.0,
                      stair_unreachable=20.0, room_overlap=20.0,
                      room_missing=20.0, floor_overflow=20.0,
                      floor_mismatch=20.0, empty_floor=6.0,
                      stair_core_defaulted=1.0, capability_gap=5.0,
                      area_error=6.0, aspect=2.0,
                      entrance=3.0, door_wall=1.0),
}


def _adjacency_map(program: Program) -> dict:
    rooms = {r.id: r for r in program.rooms}
    adj = {rid: [] for rid in rooms}
    for r in program.rooms:
        for a in r.adjacent_to:
            if a in rooms and a not in adj[r.id]:
                adj[r.id].append(a)
                adj[a].append(r.id)
    return adj


def _room_order(program: Program) -> list:
    """BFS from entry (or first room) over requested adjacencies."""
    rooms = {r.id: r for r in program.rooms}
    start = next((r.id for r in program.rooms if r.use == RoomUse.ENTRY),
                 program.rooms[0].id)
    adj = _adjacency_map(program)
    order, seen, queue = [], {start}, deque([start])
    while queue:
        rid = queue.popleft()
        order.append(rooms[rid])
        for nxt in adj[rid]:
            if nxt not in seen:
                seen.add(nxt)
                queue.append(nxt)
    for r in program.rooms:
        if r.id not in seen:
            order.append(r)
    return order


def _adjacency_groups(program: Program) -> list:
    """Connected components of the requested-adjacency graph, each in BFS
    order from its first room. Groups are the merged units that enter the
    slicing order contiguously. Deterministic: program order throughout."""
    rooms = {r.id: r for r in program.rooms}
    adj = _adjacency_map(program)
    groups, seen = [], set()
    for r in program.rooms:
        if r.id in seen:
            continue
        group, queue = [], deque([r.id])
        seen.add(r.id)
        while queue:
            rid = queue.popleft()
            group.append(rooms[rid])
            for nxt in adj[rid]:
                if nxt not in seen:
                    seen.add(nxt)
                    queue.append(nxt)
        groups.append(group)
    return groups


def _daylight_ends_order(rooms: list) -> list:
    """Daylight-needing rooms to both ends of the order (slicing ends land
    on the exterior), non-daylight rooms in the middle."""
    day = [r for r in rooms if r.needs_daylight]
    dark = [r for r in rooms if not r.needs_daylight]
    half = (len(day) + 1) // 2
    return day[:half] + dark + day[half:]


def _base_orders(program: Program, strategy: str) -> list:
    """Structured (unshuffled) orderings tried before perturbations."""
    groups = _adjacency_groups(program)
    grouped = [r for g in groups for r in g]
    orders = [grouped, _room_order(program),
              _daylight_ends_order(grouped),
              sorted(program.rooms, key=lambda r: -r.target_area_m2),
              list(program.rooms)]
    if strategy == "daylight":
        orders.insert(0, _daylight_ends_order(
            sorted(program.rooms, key=lambda r: -r.target_area_m2)))
    # Deduplicate identical orderings, keep first occurrence.
    uniq, seen = [], set()
    for o in orders:
        key = tuple(r.id for r in o)
        if key not in seen:
            seen.add(key)
            uniq.append(o)
    return uniq


def _perturbed_order(program: Program, strategy: str,
                     rng: random.Random) -> list:
    """Seeded ordering variant. Adjacency strategy never breaks group
    contiguity; others break it only sometimes, so the search explores
    around the structured orders instead of pure noise."""
    groups = [list(g) for g in _adjacency_groups(program)]
    mode = rng.random()
    if strategy == "adjacency" or mode < 0.45:
        # Shuffle groups and within groups; contiguity preserved.
        for g in groups:
            rng.shuffle(g)
        rng.shuffle(groups)
        order = [r for g in groups for r in g]
    elif mode < 0.7:
        order = _daylight_ends_order(list(program.rooms))
        # A few seeded swaps keep daylight bias without freezing it.
        for _ in range(rng.randint(1, 3)):
            i, j = rng.randrange(len(order)), rng.randrange(len(order))
            order[i], order[j] = order[j], order[i]
    else:
        order = list(program.rooms)
        rng.shuffle(order)
    if rng.random() < 0.5:
        order.reverse()
    return order


def _clamp_frac(frac: float, left: list, right: list,
                length: float, perp: float) -> float:
    """Minimum width into the split ratio: a single-room side keeps at
    least its min_width along the cut axis when geometry allows (the
    perpendicular side must already clear min_width, else the narrow
    side is decided elsewhere and clamping cannot help)."""
    lo, hi = 0.0, 1.0
    if len(left) == 1 and perp >= left[0].min_width_m:
        lo = max(lo, left[0].min_width_m / length)
    if len(right) == 1 and perp >= right[0].min_width_m:
        hi = min(hi, 1.0 - right[0].min_width_m / length)
    if lo <= hi:
        frac = min(max(frac, lo), hi)
    return min(max(frac, 0.02), 0.98)


def _slice(rooms: list, x: float, y: float, w: float, d: float,
           out: list, rng: random.Random = None,
           strategy: str = "balanced", floor: int = 0) -> None:
    """Recursively bipartition rectangle (x,y,w,d) among rooms in
    proportion to target areas. Without rng: split near half area along
    the longer side (v0 behaviour). With rng: seeded split point and
    cut direction (compact strategy biases to the longer side)."""
    if len(rooms) == 1:
        r = rooms[0]
        out.append(PlacedRoom(id=r.id, use=r.use, x=x, y=y, w=w, d=d,
                              floor=floor, source=Source.RULE,
                              locked=r.locked))
        return
    total = sum(r.target_area_m2 for r in rooms)
    if rng is None:
        acc, k = 0.0, 1
        for i, r in enumerate(rooms[:-1]):
            acc += r.target_area_m2
            k = i + 1
            if acc >= total / 2:
                break
        vertical = w >= d
    else:
        # Split points near the area half are likelier; ends still occur.
        ks = list(range(1, len(rooms)))
        weights = []
        acc = 0.0
        for r in rooms[:-1]:
            acc += r.target_area_m2
            weights.append(1.0 / (0.15 + abs(acc / total - 0.5)))
        k = rng.choices(ks, weights=weights)[0]
        p_vertical = 0.85 if strategy == "compact" else 0.5
        vertical = (w >= d) if rng.random() < p_vertical else (w < d)
    left, right = rooms[:k], rooms[k:]
    frac = sum(r.target_area_m2 for r in left) / total
    if vertical:
        frac = _clamp_frac(frac, left, right, w, d)
        lw = w * frac
        _slice(left, x, y, lw, d, out, rng, strategy, floor)
        _slice(right, x + lw, y, w - lw, d, out, rng, strategy, floor)
    else:
        frac = _clamp_frac(frac, left, right, d, w)
        ld = d * frac
        _slice(left, x, y, w, ld, out, rng, strategy, floor)
        _slice(right, x, y + ld, w, d - ld, out, rng, strategy, floor)


def _shared_wall(a: PlacedRoom, b: PlacedRoom) -> float:
    """Length of shared wall segment (0 if they do not touch)."""
    if a.floor != b.floor:
        return 0.0
    x_ov = min(a.x + a.w, b.x + b.w) - max(a.x, b.x)
    y_ov = min(a.y + a.d, b.y + b.d) - max(a.y, b.y)
    eps = 0.01
    if (abs(a.x + a.w - b.x) < eps or abs(b.x + b.w - a.x) < eps) \
            and y_ov > eps:
        return y_ov
    if (abs(a.y + a.d - b.y) < eps or abs(b.y + b.d - a.y) < eps) \
            and x_ov > eps:
        return x_ov
    return 0.0


def _penalty(program: Program, plan: FloorPlan, strategy: str) -> float:
    """Internal search objective. Not shown as a grade; the receipt
    shows the separate metrics and the degradation list."""
    wts = _WEIGHTS[strategy]
    by_id = {r.id: r for r in plan.rooms}
    pen = sum(wts.get(d.kind, 5.0) for d in plan.degradations)
    area_err = [abs(by_id[r.id].area_m2 - r.target_area_m2)
                / r.target_area_m2 for r in program.rooms]
    pen += wts["area_error"] * sum(area_err) / len(area_err)
    for r in program.rooms:
        got = by_id[r.id]
        aspect = max(got.w, got.d) / max(min(got.w, got.d), 1e-6)
        pen += wts["aspect"] * max(0.0, aspect - 2.0) / len(program.rooms)
        for a in r.adjacent_to:
            if a in by_id:
                shared = _shared_wall(got, by_id[a])
                if 0 < shared < 0.9:   # touches, but no door fits
                    pen += wts["door_wall"] * (0.9 - shared)
    # Entrance contact: entry room should meet circulation — corridor,
    # landing or stair core (or, with none, the public room should meet
    # the entrance edge).
    site = program.site
    entry = next((by_id[r.id] for r in program.rooms
                  if r.use == RoomUse.ENTRY), None)
    circulation = [r for r in plan.rooms
                   if r.use in (RoomUse.CORRIDOR, RoomUse.STAIR)]
    if entry is not None and circulation:
        if not any(entry.touches(c) for c in circulation):
            pen += wts["entrance"]
    elif entry is None and not circulation:
        public = next((by_id[r.id] for r in program.rooms
                       if r.use in (RoomUse.CAFE_SEATING, RoomUse.LIVING)),
                      None)
        if public is not None:
            edge = site.entrance_edge
            on_edge = {"south": public.y < 0.01,
                       "north": public.y + public.d > site.depth_m - 0.01,
                       "west": public.x < 0.01,
                       "east": public.x + public.w > site.width_m - 0.01}
            if not on_edge[edge]:
                pen += wts["entrance"]
    return pen


def _core_rooms(site, core: StairCore, floor: int) -> list:
    """Stair + landing in the reserved strip. Identical geometry on
    every floor — alignment is by construction, and evaluate() still
    checks it so hand-built plans cannot fake it."""
    strip_x = site.width_m - core.width_m if core.anchor == "east" else 0.0
    placed = [PlacedRoom(id=f"stair_{floor}", use=RoomUse.STAIR,
                         x=strip_x, y=site.depth_m - core.depth_m,
                         w=core.width_m, d=core.depth_m, floor=floor,
                         source=Source.RULE, locked=True)]
    landing_d = site.depth_m - core.depth_m
    if landing_d > 0.01:
        placed.append(PlacedRoom(id=f"landing_{floor}",
                                 use=RoomUse.CORRIDOR, x=strip_x, y=0.0,
                                 w=core.width_m, d=landing_d, floor=floor,
                                 source=Source.RULE, locked=True))
    return placed


def _main_rect(site, core) -> tuple:
    """(x, w) of the rectangle rooms may occupy beside the core strip."""
    if core is None:
        return 0.0, site.width_m
    if core.anchor == "east":
        return 0.0, site.width_m - core.width_m
    return core.width_m, site.width_m - core.width_m


def _layout(program: Program, order: list, rng, strategy: str,
            base_degradations: list, floor: int = 0, core=None,
            corridor_id: str = "corridor") -> FloorPlan:
    site = program.site
    placed: list = []
    mx, mw = _main_rect(site, core)
    if core is not None:
        placed += _core_rooms(site, core, floor)
    cw = program.corridor_width_m
    if cw > 0 and site.entrance_edge in ("south", "north"):
        cy = 0.0 if site.entrance_edge == "south" else site.depth_m - cw
        placed.append(PlacedRoom(id=corridor_id, use=RoomUse.CORRIDOR,
                                 x=mx, y=cy, w=mw, d=cw, floor=floor))
        ry = cw if site.entrance_edge == "south" else 0.0
        rd = site.depth_m - cw
    else:
        ry, rd = 0.0, site.depth_m
    _slice(order, mx, ry, mw, rd, placed, rng, strategy, floor)
    plan = FloorPlan(rooms=placed, site=site,
                     degradations=list(base_degradations))
    plan.degradations += evaluate(program, plan)
    return plan


def solve(program: Program, seed: int = 0, strategy: str = "balanced",
          trials: int = None, avoid: tuple = ()) -> FloorPlan:
    """Solve with one strategy. Deterministic in (program, seed, strategy).

    Single-floor programs without a stair core take the original v1
    path unchanged. Anything with rooms above ground, or an explicit
    stair core, is solved storey by storey beside the core strip."""
    if strategy not in STRATEGIES:
        raise ValueError(f"unknown strategy {strategy!r}; "
                         f"expected one of {STRATEGIES}")
    errs = program.validate()
    if errs:
        raise ValueError("; ".join(errs))
    if max(program.floors) == 0 and program.stair_core is None:
        return _solve_single(program, seed, strategy, trials, avoid)
    return _solve_multi(program, seed, strategy, trials, avoid)


def _corridor_gap(program: Program) -> list:
    if program.corridor_width_m > 0 \
            and program.site.entrance_edge not in ("south", "north"):
        return [Degradation(
            "capability_gap", "corridor",
            f"corridor strip on {program.site.entrance_edge} edge not "
            "in v1; laid out without corridor")]
    return []


def _search_impl(program, seed_key, strategy, trials, avoid, kw):
    """Multi-start search over orderings for one rectangle (one floor).
    seed_key is the full deterministic seed string, so the single-floor
    path keeps its original v1 seed and layouts."""
    if trials is None:
        trials = 6000 if len(program.rooms) <= 10 else 3000
    rng = random.Random(seed_key)
    best, best_pen = None, None
    base = kw.pop("base", [])

    def consider(order, layout_rng):
        nonlocal best, best_pen
        plan = _layout(program, order, layout_rng, strategy, base, **kw)
        pen = _penalty(program, plan, strategy)
        # Novelty: candidates must really differ. Capped below one
        # degradation's weight so diversity never buys a violation.
        for other in avoid:
            pen += 4.0 * max(0.0, 1.5 - layout_distance(plan, other))
        if best_pen is None or pen < best_pen - 1e-12:
            best, best_pen = plan, pen

    for order in _base_orders(program, strategy):
        consider(order, None)                       # structured, v0 cuts
        consider(order, random.Random(rng.random()))  # structured, seeded cuts
    for _ in range(trials):
        order = _perturbed_order(program, strategy, rng)
        consider(order, random.Random(rng.random()))
    return best


def _solve_single(program, seed, strategy, trials, avoid) -> FloorPlan:
    site = program.site
    base: list = []
    target_total = sum(r.target_area_m2 for r in program.rooms)
    if target_total > site.area_m2:
        base.append(Degradation(
            "site_overflow", "site",
            f"program asks {target_total:.1f} m2 on a {site.area_m2:.1f} m2 "
            f"footprint; rooms scaled down proportionally"))
    base += _corridor_gap(program)
    return _search_impl(program, f"parti:{seed}:{strategy}", strategy,
                        trials, avoid, {"base": base})


def _solve_multi(program, seed, strategy, trials, avoid) -> FloorPlan:
    site = program.site
    base: list = _corridor_gap(program)
    core = program.stair_core
    if core is None:
        # Increment 247: the default 2.4 x 5.4 m core on a site
        # shallower than 5.4 m used to be placed overflowing the
        # site (stair y < 0) with only the defaulted note, which
        # claimed the full size was reserved. Fit it and name the
        # shrink in the same degradation.
        core, adjustments = StairCore().fitted_to(site)
        detail = (
            f"multi-floor program gave no stair core; default "
            f"{core.width_m} x {core.depth_m} m core reserved on the "
            f"{core.anchor} strip of every floor — specify stair_core "
            "to choose it explicitly")
        if adjustments:
            detail += "; " + "; ".join(adjustments)
        base.append(Degradation(
            "stair_core_defaulted", "stair", detail))
    mx, mw = _main_rect(site, core)
    cw = program.corridor_width_m \
        if site.entrance_edge in ("south", "north") else 0.0
    usable = mw * (site.depth_m - cw)
    placed: list = []
    for floor in range(max(program.floors) + 1):
        rooms = [r for r in program.rooms if r.floor == floor]
        if not rooms:
            # Empty intermediate storey: core + landing + open plate,
            # and evaluate() reports the empty floor. Never a hole.
            placed += _core_rooms(site, core, floor)
            placed.append(PlacedRoom(
                id=f"open_floor_{floor}", use=RoomUse.CORRIDOR, x=mx,
                y=0.0, w=mw, d=site.depth_m, floor=floor,
                source=Source.RULE))
            continue
        target = sum(r.target_area_m2 for r in rooms)
        floor_base = []
        if target > usable:
            floor_base.append(Degradation(
                "site_overflow", f"site_floor_{floor}",
                f"floor {floor} asks {target:.1f} m2; usable beside "
                f"the core strip is {usable:.1f} m2; rooms scaled "
                "down proportionally"))
            base += floor_base
        sub = Program(building_type=program.building_type, rooms=rooms,
                      site=site, corridor_width_m=program.corridor_width_m)
        plan = _search_impl(
            sub, f"parti:{seed}:{strategy}:floor{floor}", strategy,
            trials, avoid,
            {"base": floor_base, "floor": floor, "core": core,
             "corridor_id": f"corridor_{floor}"})
        placed += plan.rooms
    combined = FloorPlan(rooms=placed, site=site, degradations=list(base))
    combined.degradations += evaluate(program, combined)
    return combined


@dataclass
class Candidate:
    index: int
    strategy: str
    seed: int
    plan: FloorPlan
    metrics: dict


def layout_distance(a: FloorPlan, b: FloorPlan) -> float:
    """Mean room-centroid distance (m) between two layouts of the same
    program. 0 = identical; used to prove candidates really differ."""
    by_b = {r.id: r for r in b.rooms}
    dists = []
    for r in a.rooms:
        if r.use in (RoomUse.CORRIDOR, RoomUse.STAIR) or r.id not in by_b:
            continue
        o = by_b[r.id]
        dists.append(((r.x + r.w / 2 - o.x - o.w / 2) ** 2
                      + (r.y + r.d / 2 - o.y - o.d / 2) ** 2) ** 0.5)
    return sum(dists) / len(dists) if dists else 0.0


def candidates(program: Program, count: int = 3, seed: int = 0) -> list:
    """Generate ``count`` (2-3) genuinely different candidates by running
    different strategies. If two strategies converge to near-identical
    layouts, later ones are re-seeded until they differ measurably or the
    retry budget runs out — and then the similarity is left visible in
    the metrics rather than hidden."""
    if not 2 <= count <= 3:
        raise ValueError("candidates count must be 2 or 3")
    plan_strategies = ["balanced", "daylight", "compact"][:count] \
        if count == 3 else ["balanced", "adjacency"]
    out: list = []
    for i, strategy in enumerate(plan_strategies):
        plan, used_seed = None, seed
        for attempt in range(6):
            used_seed = seed + attempt * 101
            plan = solve(program, seed=used_seed, strategy=strategy,
                         avoid=tuple(c.plan for c in out))
            if all(layout_distance(plan, c.plan) > 0.5 for c in out):
                break
        out.append(Candidate(index=i, strategy=strategy, seed=used_seed,
                             plan=plan, metrics=score(program, plan)))
    return out


def evaluate(program: Program, plan: FloorPlan) -> list:
    """Self-check. Returns degradations; empty list means clean.

    Per room: area, min width, daylight, requested adjacency (same
    floor only — cross-floor wishes are reported, never counted as
    satisfied by footprint overlap), placed on its program floor,
    within site.max_floors. Per plan: no same-floor overlaps, stair
    core present and aligned on every storey, every room can reach
    its floor's stair, and a door path from the entrance (stairs are
    the vertical links)."""
    out: list = []
    by_id = {r.id: r for r in plan.rooms}
    req_by_id = {r.id: r for r in program.rooms}
    site = program.site

    for req in program.rooms:
        got = by_id.get(req.id)
        if got is None:
            out.append(Degradation(
                "room_missing", req.id, "program room was not placed"))
            continue
        if got.floor != req.floor:
            out.append(Degradation(
                "floor_mismatch", req.id,
                f"placed on floor {got.floor}, program floor {req.floor}"))
        if req.floor >= site.max_floors or got.floor >= site.max_floors:
            out.append(Degradation(
                "floor_overflow", req.id,
                f"floor {max(req.floor, got.floor)} exceeds site "
                f"max_floors {site.max_floors}"))
        if got.area_m2 < req.target_area_m2 * 0.85:
            out.append(Degradation(
                "area_shortfall", req.id,
                f"{got.area_m2:.1f} m2 vs target {req.target_area_m2:.1f} m2"))
        if min(got.w, got.d) < req.min_width_m:
            out.append(Degradation(
                "min_width_violated", req.id,
                f"narrow side {min(got.w, got.d):.2f} m < {req.min_width_m} m"))
        if req.needs_daylight:
            on_edge = (got.x < 0.01 or got.y < 0.01 or
                       got.x + got.w > site.width_m - 0.01 or
                       got.y + got.d > site.depth_m - 0.01)
            if not on_edge:
                out.append(Degradation(
                    "no_daylight", req.id, "room touches no external wall"))
        for a in req.adjacent_to:
            if a not in by_id:
                continue
            if a in req_by_id and req_by_id[a].floor != req.floor:
                out.append(Degradation(
                    "adjacency_missed", req.id,
                    f"asked to adjoin {a} on floor "
                    f"{req_by_id[a].floor}; a shared wall cannot span "
                    "storeys"))
            elif not got.touches(by_id[a]):
                out.append(Degradation(
                    "adjacency_missed", req.id,
                    f"asked to adjoin {a}, does not share a wall"))

    # No two rooms may occupy the same area on the same floor.
    for i, a in enumerate(plan.rooms):
        for b in plan.rooms[i + 1:]:
            if a.floor != b.floor:
                continue
            x_ov = min(a.x + a.w, b.x + b.w) - max(a.x, b.x)
            y_ov = min(a.y + a.d, b.y + b.d) - max(a.y, b.y)
            if x_ov > 0.01 and y_ov > 0.01:
                out.append(Degradation(
                    "room_overlap", b.id,
                    f"overlaps {a.id} on floor {a.floor} by "
                    f"{x_ov * y_ov:.2f} m2"))

    # Stair core: presence, alignment, per-floor reachability.
    stairs = [r for r in plan.rooms if r.use == RoomUse.STAIR]
    program_floors = set(program.floors)
    if len(program_floors) > 1:
        expected = set(range(max(program_floors) + 1))
        for f in sorted(expected - program_floors):
            out.append(Degradation(
                "empty_floor", f"floor_{f}",
                f"floor {f} has no program rooms between occupied "
                "storeys"))
    else:
        expected = program_floors | {r.floor for r in plan.rooms}
    if len(expected) > 1 or stairs:
        for f in sorted(expected):
            if not any(r.floor == f for r in stairs):
                out.append(Degradation(
                    "stair_missing", f"floor_{f}",
                    f"floor {f} has no stair core"))
        if stairs:
            ref = min(stairs, key=lambda r: r.floor)
            for r in stairs:
                if (abs(r.x - ref.x) > 0.01 or abs(r.y - ref.y) > 0.01
                        or abs(r.w - ref.w) > 0.01
                        or abs(r.d - ref.d) > 0.01):
                    out.append(Degradation(
                        "core_misaligned", r.id,
                        f"stair on floor {r.floor} at ({r.x:.2f},"
                        f"{r.y:.2f}) {r.w:.2f}x{r.d:.2f} m does not "
                        f"align with floor {ref.floor} at ({ref.x:.2f},"
                        f"{ref.y:.2f}) {ref.w:.2f}x{ref.d:.2f} m"))
        for f in sorted(expected):
            core_here = [r for r in stairs if r.floor == f]
            if not core_here:
                continue
            seen = {core_here[0].id}
            queue = deque(seen)
            floor_rooms = plan.rooms_on_floor(f)
            while queue:
                cur = by_id[queue.popleft()]
                for other in floor_rooms:
                    if other.id not in seen and cur.touches(other):
                        seen.add(other.id)
                        queue.append(other.id)
            for req in program.rooms:
                if req.floor == f and req.id in by_id \
                        and req.id not in seen:
                    out.append(Degradation(
                        "stair_unreachable", req.id,
                        f"no door path to the stair core on floor {f}"))

    # Reachability: door graph = shared walls on a floor, stair cores
    # link adjacent storeys; start at ground circulation or entry.
    if plan.rooms:
        ground = plan.rooms_on_floor(0) or plan.rooms
        start_room = next(
            (r for r in ground if r.use == RoomUse.CORRIDOR),
            next((r for r in ground if r.use == RoomUse.ENTRY),
                 next((r for r in ground if r.use == RoomUse.STAIR),
                      ground[0])))
        seen, queue = {start_room.id}, deque([start_room.id])
        while queue:
            cur = by_id[queue.popleft()]
            for other in plan.rooms:
                if other.id in seen:
                    continue
                vertical = (cur.use == RoomUse.STAIR
                            and other.use == RoomUse.STAIR
                            and abs(cur.floor - other.floor) == 1)
                if vertical or cur.touches(other):
                    seen.add(other.id)
                    queue.append(other.id)
        for r in plan.rooms:
            if r.id not in seen:
                out.append(Degradation(
                    "unreachable", r.id, "no door path from entrance"))
    return out


def _core_aligned(plan: FloorPlan) -> str:
    stairs = [r for r in plan.rooms if r.use == RoomUse.STAIR]
    if not stairs:
        return "no core"
    ref = stairs[0]
    ok = sum(1 for r in stairs
             if abs(r.x - ref.x) < 0.01 and abs(r.y - ref.y) < 0.01
             and abs(r.w - ref.w) < 0.01 and abs(r.d - ref.d) < 0.01)
    return f"{ok}/{len(stairs)}"


def score(program: Program, plan: FloorPlan) -> dict:
    """Separate quality metrics for candidate comparison. Deliberately
    no merged total: a candidate that trades daylight for area must show
    that trade, not hide it inside one number."""
    by_id = {r.id: r for r in plan.rooms}
    site = program.site
    area_err = [abs(by_id[r.id].area_m2 - r.target_area_m2)
                / r.target_area_m2 for r in program.rooms]
    adj_total = sum(len(r.adjacent_to) for r in program.rooms)
    adj_missed = sum(1 for d in plan.degradations
                     if d.kind == "adjacency_missed")
    day_req = [r for r in program.rooms if r.needs_daylight]
    day_ok = 0
    for r in day_req:
        got = by_id[r.id]
        if (got.x < 0.01 or got.y < 0.01
                or got.x + got.w > site.width_m - 0.01
                or got.y + got.d > site.depth_m - 0.01):
            day_ok += 1
    width_ok = sum(1 for r in program.rooms
                   if min(by_id[r.id].w, by_id[r.id].d) >= r.min_width_m)
    return {
        "mean_area_error": round(sum(area_err) / len(area_err), 3)
        if area_err else 0.0,
        "adjacency_satisfied": f"{adj_total - adj_missed}/{adj_total}",
        "daylight_satisfied": f"{day_ok}/{len(day_req)}",
        "min_width_satisfied": f"{width_ok}/{len(program.rooms)}",
        "max_aspect_ratio": round(max(
            max(by_id[r.id].w, by_id[r.id].d)
            / max(min(by_id[r.id].w, by_id[r.id].d), 1e-6)
            for r in program.rooms), 2) if program.rooms else 0.0,
        "degradations": len(plan.degradations),
        "floors": len(plan.floors),
        "core_aligned": _core_aligned(plan),
    }


def render_ascii(plan: FloorPlan, cols: int = 60, floor: int = 0) -> str:
    """ASCII plan of one floor, north up. Rooms labelled by id."""
    site = plan.site
    rows = max(8, round(cols * site.depth_m / site.width_m / 2))
    grid = [[" "] * cols for _ in range(rows)]
    for r in plan.rooms_on_floor(floor):
        c0 = int(r.x / site.width_m * cols)
        c1 = max(c0 + 1, int((r.x + r.w) / site.width_m * cols))
        r1 = int(r.y / site.depth_m * rows)          # from south
        r0 = max(r1 + 1, int((r.y + r.d) / site.depth_m * rows))
        label = r.id[: max(1, c1 - c0 - 2)]
        for rr in range(rows - r0, rows - r1):
            for cc in range(c0, min(c1, cols)):
                edge = rr in (rows - r0, rows - r1 - 1) or cc in (c0, c1 - 1)
                grid[rr][cc] = "#" if edge else "."
        mid_r, mid_c = (rows - r0 + rows - r1 - 1) // 2, c0 + 1
        for i, ch in enumerate(label):
            if mid_c + i < cols - 1:
                grid[mid_r][mid_c + i] = ch
    return "\n".join("".join(row) for row in grid)
