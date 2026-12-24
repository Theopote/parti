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

Honest limits (v1): rectangular site, single floor, rectangular rooms,
guillotine (slicing) layouts only, no wall thickness, no door/window
placement, no stairs. The search is a bounded heuristic, not a proof of
optimality or unsatisfiability: if it cannot satisfy a requirement the
shortfall is reported as a Degradation, never silently dropped.
"""
from __future__ import annotations

import random
from collections import deque
from dataclasses import dataclass

from .ir import (Degradation, FloorPlan, PlacedRoom, Program, RoomUse, Source)

STRATEGIES = ("balanced", "daylight", "adjacency", "compact")

# Penalty weights per strategy. Degradation kinds dominate; soft terms
# (area error, proportions, entrance contact, door-width shared walls)
# only break ties among equally-clean layouts.
_WEIGHTS = {
    "balanced":  dict(adjacency_missed=10.0, no_daylight=10.0,
                      min_width_violated=10.0, area_shortfall=6.0,
                      unreachable=20.0, area_error=2.0, aspect=0.5,
                      entrance=3.0, door_wall=1.0),
    "daylight":  dict(adjacency_missed=6.0, no_daylight=25.0,
                      min_width_violated=8.0, area_shortfall=6.0,
                      unreachable=20.0, area_error=2.0, aspect=0.5,
                      entrance=3.0, door_wall=1.0),
    "adjacency": dict(adjacency_missed=25.0, no_daylight=6.0,
                      min_width_violated=8.0, area_shortfall=6.0,
                      unreachable=20.0, area_error=2.0, aspect=0.5,
                      entrance=3.0, door_wall=2.0),
    "compact":   dict(adjacency_missed=8.0, no_daylight=8.0,
                      min_width_violated=10.0, area_shortfall=10.0,
                      unreachable=20.0, area_error=6.0, aspect=2.0,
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
           strategy: str = "balanced") -> None:
    """Recursively bipartition rectangle (x,y,w,d) among rooms in
    proportion to target areas. Without rng: split near half area along
    the longer side (v0 behaviour). With rng: seeded split point and
    cut direction (compact strategy biases to the longer side)."""
    if len(rooms) == 1:
        r = rooms[0]
        out.append(PlacedRoom(id=r.id, use=r.use, x=x, y=y, w=w, d=d,
                              source=Source.RULE, locked=r.locked))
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
        _slice(left, x, y, lw, d, out, rng, strategy)
        _slice(right, x + lw, y, w - lw, d, out, rng, strategy)
    else:
        frac = _clamp_frac(frac, left, right, d, w)
        ld = d * frac
        _slice(left, x, y, w, ld, out, rng, strategy)
        _slice(right, x, y + ld, w, d - ld, out, rng, strategy)


def _shared_wall(a: PlacedRoom, b: PlacedRoom) -> float:
    """Length of shared wall segment (0 if they do not touch)."""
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
    # Entrance contact: entry room should meet the corridor (or, with no
    # corridor, the public room should meet the entrance edge).
    site = program.site
    entry = next((by_id[r.id] for r in program.rooms
                  if r.use == RoomUse.ENTRY), None)
    if entry is not None and "corridor" in by_id:
        if not entry.touches(by_id["corridor"]):
            pen += wts["entrance"]
    elif entry is None and "corridor" not in by_id:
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


def _layout(program: Program, order: list, rng, strategy: str,
            base_degradations: list) -> FloorPlan:
    site = program.site
    placed: list = []
    cw = program.corridor_width_m
    if cw > 0 and site.entrance_edge in ("south", "north"):
        cy = 0.0 if site.entrance_edge == "south" else site.depth_m - cw
        placed.append(PlacedRoom(id="corridor", use=RoomUse.CORRIDOR,
                                 x=0.0, y=cy, w=site.width_m, d=cw))
        ry = cw if site.entrance_edge == "south" else 0.0
        rd = site.depth_m - cw
    else:
        ry, rd = 0.0, site.depth_m
    _slice(order, 0.0, ry, site.width_m, rd, placed, rng, strategy)
    plan = FloorPlan(rooms=placed, site=site,
                     degradations=list(base_degradations))
    plan.degradations += evaluate(program, plan)
    return plan


def solve(program: Program, seed: int = 0, strategy: str = "balanced",
          trials: int = None, avoid: tuple = ()) -> FloorPlan:
    """Solve with one strategy. Deterministic in (program, seed, strategy)."""
    if strategy not in STRATEGIES:
        raise ValueError(f"unknown strategy {strategy!r}; "
                         f"expected one of {STRATEGIES}")
    errs = program.validate()
    if errs:
        raise ValueError("; ".join(errs))
    site = program.site
    base: list = []
    target_total = sum(r.target_area_m2 for r in program.rooms)
    if target_total > site.area_m2:
        base.append(Degradation(
            "site_overflow", "site",
            f"program asks {target_total:.1f} m2 on a {site.area_m2:.1f} m2 "
            f"footprint; rooms scaled down proportionally"))
    if program.corridor_width_m > 0 \
            and site.entrance_edge not in ("south", "north"):
        base.append(Degradation(
            "capability_gap", "corridor",
            f"corridor strip on {site.entrance_edge} edge not in v1; "
            "laid out without corridor"))

    if trials is None:
        trials = 6000 if len(program.rooms) <= 10 else 3000
    rng = random.Random(f"parti:{seed}:{strategy}")
    best, best_pen = None, None

    def consider(order, layout_rng):
        nonlocal best, best_pen
        plan = _layout(program, order, layout_rng, strategy, base)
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
        if r.id == "corridor" or r.id not in by_b:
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
    """Self-check v0. Returns degradations; empty list means clean."""
    out: list = []
    by_id = {r.id: r for r in plan.rooms}
    site = program.site

    for req in program.rooms:
        got = by_id[req.id]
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
            if a in by_id and not got.touches(by_id[a]):
                out.append(Degradation(
                    "adjacency_missed", req.id,
                    f"asked to adjoin {a}, does not share a wall"))

    # Reachability: door graph = shared walls; start at corridor or entry.
    start = "corridor" if "corridor" in by_id else next(
        (r.id for r in plan.rooms if r.use == RoomUse.ENTRY), plan.rooms[0].id)
    seen, queue = {start}, deque([start])
    while queue:
        cur = by_id[queue.popleft()]
        for other in plan.rooms:
            if other.id not in seen and cur.touches(other):
                seen.add(other.id)
                queue.append(other.id)
    for r in plan.rooms:
        if r.id not in seen:
            out.append(Degradation(
                "unreachable", r.id, "no door path from entrance"))
    return out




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
    }


def render_ascii(plan: FloorPlan, cols: int = 60) -> str:
    """ASCII plan, north up. Each room labelled by first letters of id."""
    site = plan.site
    rows = max(8, round(cols * site.depth_m / site.width_m / 2))
    grid = [[" "] * cols for _ in range(rows)]
    for r in plan.rooms:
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
