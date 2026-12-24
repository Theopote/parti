"""Deterministic floor-plan solver v0.

Method: slicing floorplan (recursive bipartition) over an adjacency-aware
room order, with an optional corridor strip reserved along the entrance
edge. Same input -> same output, always. No LLM in here: the LLM only
translates language into a Program; this solver owns geometry.

Honest limits (v0): rectangular site, single floor, rectangular rooms,
no wall thickness, no door/window placement, no stairs. Anything it
cannot satisfy is reported as a Degradation, never silently dropped.
"""
from __future__ import annotations

from collections import deque

from .ir import (Degradation, FloorPlan, PlacedRoom, Program, RoomUse, Source)


def _room_order(program: Program) -> list:
    """BFS from entry (or first room) over requested adjacencies, so rooms
    that want to be neighbours end up near each other in the slicing order.
    Remaining rooms follow in program order. Fully deterministic."""
    rooms = {r.id: r for r in program.rooms}
    start = next((r.id for r in program.rooms if r.use == RoomUse.ENTRY),
                 program.rooms[0].id)
    adj = {rid: [] for rid in rooms}
    for r in program.rooms:
        for a in r.adjacent_to:
            if a in rooms:
                adj[r.id].append(a)
                adj[a].append(r.id)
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


def _slice(rooms: list, x: float, y: float, w: float, d: float,
           out: list) -> None:
    """Recursively bipartition rectangle (x,y,w,d) among rooms in
    proportion to target areas, splitting the longer side."""
    if len(rooms) == 1:
        r = rooms[0]
        out.append(PlacedRoom(id=r.id, use=r.use, x=x, y=y, w=w, d=d,
                              source=Source.RULE, locked=r.locked))
        return
    total = sum(r.target_area_m2 for r in rooms)
    # split point: smallest prefix reaching half the area (keep both non-empty)
    acc, k = 0.0, 1
    for i, r in enumerate(rooms[:-1]):
        acc += r.target_area_m2
        k = i + 1
        if acc >= total / 2:
            break
    left, right = rooms[:k], rooms[k:]
    frac = sum(r.target_area_m2 for r in left) / total
    if w >= d:  # vertical cut
        lw = w * frac
        _slice(left, x, y, lw, d, out)
        _slice(right, x + lw, y, w - lw, d, out)
    else:       # horizontal cut
        ld = d * frac
        _slice(left, x, y, w, ld, out)
        _slice(right, x, y + ld, w, d - ld, out)


def solve(program: Program) -> FloorPlan:
    errs = program.validate()
    if errs:
        raise ValueError("; ".join(errs))
    site = program.site
    degradations: list = []

    target_total = sum(r.target_area_m2 for r in program.rooms)
    if target_total > site.area_m2:
        degradations.append(Degradation(
            "site_overflow", "site",
            f"program asks {target_total:.1f} m2 on a {site.area_m2:.1f} m2 "
            f"footprint; rooms scaled down proportionally"))

    # Reserve corridor strip along the entrance edge (south in v0 layout;
    # other edges rotate the same scheme — v0 implements south/north).
    placed: list = []
    cw = program.corridor_width_m
    if cw > 0 and site.entrance_edge in ("south", "north"):
        cy = 0.0 if site.entrance_edge == "south" else site.depth_m - cw
        placed.append(PlacedRoom(id="corridor", use=RoomUse.CORRIDOR,
                                 x=0.0, y=cy, w=site.width_m, d=cw))
        ry = cw if site.entrance_edge == "south" else 0.0
        rd = site.depth_m - cw
    else:
        if cw > 0:
            degradations.append(Degradation(
                "capability_gap", "corridor",
                f"corridor strip on {site.entrance_edge} edge not in v0; "
                "laid out without corridor"))
        ry, rd = 0.0, site.depth_m

    _slice(_room_order(program), 0.0, ry, site.width_m, rd, placed)

    plan = FloorPlan(rooms=placed, site=site, degradations=degradations)
    plan.degradations += evaluate(program, plan)
    return plan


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
    """Coarse quality numbers for candidate comparison. Not a grade."""
    by_id = {r.id: r for r in plan.rooms}
    area_err = []
    for req in program.rooms:
        got = by_id[req.id].area_m2
        area_err.append(abs(got - req.target_area_m2) / req.target_area_m2)
    adj_total = sum(len(r.adjacent_to) for r in program.rooms)
    adj_missed = sum(1 for d in plan.degradations
                     if d.kind == "adjacency_missed")
    return {
        "mean_area_error": round(sum(area_err) / len(area_err), 3) if area_err else 0.0,
        "adjacency_satisfied": f"{adj_total - adj_missed}/{adj_total}",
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
