"""WP-2 sloped-site terraces, retaining walls, site steps, and corridor paving."""
from __future__ import annotations

import math
from typing import Optional

from ..ir import Degradation
from ..masterplan import MasterplanResult
from .types import EPS, ShellMesh, ShellBuilder

# WP-2 site works (hillside terraces / retaining walls / steps /
# corridor paving). Thresholds are geometry conventions, not code
# values: a slot whose terrain levelling plinth exceeds the flat-site
# minimum (0.3m in masterplan._place_slot) by a material margin gets
# a terraced platform; risers stay walkable at <= 0.18m.
_SITE_TERRACE_MIN_DROP_M = 0.45
_SITE_TERRACE_MARGIN_M = 1.5
_SITE_MAX_RISER_M = 0.18
_SITE_TREAD_M = 0.3
_SITE_CORRIDOR_MAX_GAP_M = 14.0
_SITE_CORRIDOR_WIDTH_M = 2.4


def _site_rects_overlap(a, b) -> bool:
    return (a[0] < b[2] - EPS and b[0] < a[2] - EPS
            and a[1] < b[3] - EPS and b[1] < a[3] - EPS)


def emit_site_works(masterplan: MasterplanResult,
                     levels: dict, degs: list) -> Optional[ShellMesh]:
    """Terraced platforms + retaining walls + entrance steps +
    inter-building corridor paving for sloped masterplans.

    Borrowing, critically: the terraced-platform / retaining-wall /
    external-stair kit is generic hillside-building practice, adopted
    as geometry only. A single downhill retaining side is *rejected*
    here: MasterplanResult carries no terrain grid or slope
    direction, so the platform is retained on all four sides and the
    entrance steps assume the south (entrance) side — both named in
    the receipt rather than silently pretending to know the slope.
    Flat masterplans emit nothing, so their scenes are unchanged.
    """
    slots = [s for s in masterplan.buildings if s.id in levels]
    obstacles = [(s.x_m, s.y_m, s.x_m + s.w_m, s.y_m + s.d_m)
                 for s in masterplan.buildings
                 if all(math.isfinite(v) for v in
                        (s.x_m, s.y_m, s.w_m, s.d_m))
                 and s.w_m > 0 and s.d_m > 0]
    building_rects = list(obstacles)
    obstacles += [(p.x_m, p.y_m, p.x_m + p.w_m, p.y_m + p.d_m)
                  for p in masterplan.public_spaces
                  if all(math.isfinite(v) for v in
                         (p.x_m, p.y_m, p.w_m, p.d_m))
                  and p.w_m > 0 and p.d_m > 0]
    sb = ShellBuilder("site:site_works", "site", "plain", (0.0, 0.0, 0.0))

    for slot in slots:
        top = levels[slot.id]
        drop = top - slot.base_elevation_m
        # Trigger on terrain levelling, not style plinth: a flat
        # site in a high-plinth style (neo_chinese 0.9m) is not a
        # hillside and must compile exactly as before.
        if slot.plinth_height_m <= _SITE_TERRACE_MIN_DROP_M:
            continue
        if not all(math.isfinite(v) for v in
                   (slot.x_m, slot.y_m, slot.w_m, slot.d_m,
                    slot.base_elevation_m)) \
                or slot.w_m <= 0 or slot.d_m <= 0:
            degs.append(Degradation(
                "capability_gap", f"site:{slot.id}",
                "site works not emitted: degenerate slot geometry "
                f"{slot.w_m:g}x{slot.d_m:g}m at "
                f"({slot.x_m:g}, {slot.y_m:g})"))
            continue
        if slot.rotation_deg:
            degs.append(Degradation(
                "capability_gap", f"site:{slot.id}",
                f"site works not emitted: rotation_deg "
                f"{slot.rotation_deg:g} not applied, an axis-aligned "
                "terrace would misalign with the slot"))
            continue
        # Terrace margin per side, clipped by site bounds and by
        # neighbouring footprints / public spaces so the platform
        # never swallows a plaza or the next building.
        margins = {"west": _SITE_TERRACE_MARGIN_M,
                   "east": _SITE_TERRACE_MARGIN_M,
                   "south": _SITE_TERRACE_MARGIN_M,
                   "north": _SITE_TERRACE_MARGIN_M}
        margins["west"] = min(margins["west"], max(0.0, slot.x_m))
        margins["south"] = min(margins["south"], max(0.0, slot.y_m))
        if math.isfinite(masterplan.site_width_m):
            margins["east"] = min(
                margins["east"],
                max(0.0, masterplan.site_width_m
                    - (slot.x_m + slot.w_m)))
        if math.isfinite(masterplan.site_depth_m):
            margins["north"] = min(
                margins["north"],
                max(0.0, masterplan.site_depth_m
                    - (slot.y_m + slot.d_m)))
        own = (slot.x_m, slot.y_m,
               slot.x_m + slot.w_m, slot.y_m + slot.d_m)
        for ob in obstacles:
            if ob == own or _site_rects_overlap(ob, own):
                continue
            if ob[1] < own[3] - EPS and own[1] < ob[3] - EPS:
                if ob[2] <= own[0] + EPS:
                    margins["west"] = min(margins["west"],
                                          own[0] - ob[2])
                if ob[0] >= own[2] - EPS:
                    margins["east"] = min(margins["east"],
                                          ob[0] - own[2])
            if ob[0] < own[2] - EPS and own[0] < ob[2] - EPS:
                if ob[3] <= own[1] + EPS:
                    margins["south"] = min(margins["south"],
                                           own[1] - ob[3])
                if ob[1] >= own[3] - EPS:
                    margins["north"] = min(margins["north"],
                                           ob[1] - own[3])
        clipped = [f"{side} {margins[side]:.2f}m"
                   for side in ("west", "east", "south", "north")
                   if margins[side] < _SITE_TERRACE_MARGIN_M - EPS]
        if clipped:
            degs.append(Degradation(
                "capability_gap", f"site:{slot.id}",
                "terrace margin clipped by site bounds / neighbour / "
                "public space: " + ", ".join(clipped)
                + f" (target {_SITE_TERRACE_MARGIN_M:g}m)"))
        x0 = slot.x_m - margins["west"]
        x1 = slot.x_m + slot.w_m + margins["east"]
        y0 = slot.y_m - margins["south"]
        y1 = slot.y_m + slot.d_m + margins["north"]
        z0 = slot.base_elevation_m
        sb.box("terrace_platform", f"site:{slot.id}:terrace", "floor",
               x0, y0, top - 0.25, x1, y1, top)
        # Entrance steps to the slot's low terrain elevation.
        # Slope direction is not carried by MasterplanResult, so
        # placement is named in the receipt. Preferred: a south
        # flight from the entrance facade. If the site bound or a
        # neighbour blocks it, a flight along the south terrace
        # strip descending west past the terrace edge. Steps may
        # land on public paving, never inside a neighbour.
        n_risers = max(1, math.ceil(drop / _SITE_MAX_RISER_M))
        riser = drop / n_risers
        run = (n_risers - 1) * _SITE_TREAD_M
        step_w = min(_SITE_CORRIDOR_WIDTH_M, slot.w_m)
        cx = slot.x_m + slot.w_m / 2.0
        south_rect = (cx - step_w / 2.0, slot.y_m - run,
                      cx + step_w / 2.0, slot.y_m)
        south_ok = run > 0 and south_rect[1] >= -EPS and not any(
            ob != own and _site_rects_overlap(ob, south_rect)
            for ob in building_rects)
        strip_w = min(1.2, margins["south"] - 0.3)
        side_rect = (x0 - _SITE_TREAD_M, y0 + 0.3,
                     x0 + run, y0 + 0.3 + strip_w)
        side_ok = (not south_ok and run > 0 and strip_w >= 0.9
                   and side_rect[0] >= -EPS and side_rect[2] <= x1
                   and not any(ob != own
                               and _site_rects_overlap(ob, side_rect)
                               for ob in building_rects))
        wall_t = 0.3
        walls = [("north", (x0, y1 - wall_t, x1, y1)),
                 ("east", (x1 - wall_t, y0 + wall_t, x1, y1 - wall_t))]
        if south_ok:
            # South retaining wall split around the step flight.
            walls += [
                ("south_west", (x0, y0, south_rect[0], y0 + wall_t)),
                ("south_east", (south_rect[2], y0, x1, y0 + wall_t)),
                ("west", (x0, y0 + wall_t, x0 + wall_t, y1 - wall_t))]
        elif side_ok:
            walls += [
                ("south", (x0, y0, x1, y0 + wall_t)),
                ("west_north", (x0, side_rect[3], x0 + wall_t,
                                y1 - wall_t))]
        else:
            walls += [
                ("south", (x0, y0, x1, y0 + wall_t)),
                ("west", (x0, y0 + wall_t, x0 + wall_t, y1 - wall_t))]
        for side, rect in walls:
            sb.box("retaining_wall",
                   f"site:{slot.id}:retaining_{side}", "wall",
                   rect[0], rect[1], z0, rect[2], rect[3], top)
        if south_ok:
            for i in range(n_risers - 1):
                sy1 = slot.y_m - i * _SITE_TREAD_M
                sb.box("site_steps",
                       f"site:{slot.id}:entrance_step_{i}", "trim",
                       south_rect[0], sy1 - _SITE_TREAD_M, z0,
                       south_rect[2], sy1, top - (i + 1) * riser)
            placement = "entrance steps placed south of the facade"
        elif side_ok:
            for i in range(n_risers - 1):
                sx0 = x0 - _SITE_TREAD_M + i * _SITE_TREAD_M
                sb.box("site_steps",
                       f"site:{slot.id}:entrance_step_{i}", "trim",
                       sx0, side_rect[1], z0,
                       sx0 + _SITE_TREAD_M, side_rect[3],
                       z0 + (i + 1) * riser)
            placement = ("south entrance flight blocked, steps placed "
                         "along the south terrace strip descending west")
        else:
            placement = None
            degs.append(Degradation(
                "capability_gap", f"site:{slot.id}",
                f"entrance steps not emitted: {n_risers} risers need "
                f"{run:.2f}m run, blocked south and along the south "
                "terrace strip by site bounds or a neighbour"))
        if placement is not None:
            degs.append(Degradation(
                "capability_gap", f"site:{slot.id}",
                f"terrace retained around the platform and {placement}: "
                "MasterplanResult carries no terrain slope direction, "
                "so the downhill side is not known to the compiler"))

    # Corridor paving between facing neighbours at different levels:
    # each slot links to its nearest facing neighbour (gap <= 14m,
    # projection overlap >= corridor width), deduplicated per pair.
    pairs = {}
    for a in slots:
        if a.rotation_deg or not all(
                math.isfinite(v) for v in
                (a.x_m, a.y_m, a.w_m, a.d_m)):
            continue
        best = None
        for b in slots:
            if b.id == a.id or b.rotation_deg or not all(
                    math.isfinite(v) for v in
                    (b.x_m, b.y_m, b.w_m, b.d_m)):
                continue
            for axis in ("x", "y"):
                if axis == "x":
                    gap = max(b.x_m - (a.x_m + a.w_m),
                              a.x_m - (b.x_m + b.w_m))
                    overlap = (min(a.y_m + a.d_m, b.y_m + b.d_m)
                               - max(a.y_m, b.y_m))
                else:
                    gap = max(b.y_m - (a.y_m + a.d_m),
                              a.y_m - (b.y_m + b.d_m))
                    overlap = (min(a.x_m + a.w_m, b.x_m + b.w_m)
                               - max(a.x_m, b.x_m))
                if 0 < gap <= _SITE_CORRIDOR_MAX_GAP_M \
                        and overlap >= _SITE_CORRIDOR_WIDTH_M:
                    cand = (gap, b.id, axis, overlap)
                    if best is None or cand < best[0]:
                        best = (cand, b)
        if best is not None:
            (gap, _bid, axis, overlap), b = best
            key = tuple(sorted((a.id, b.id)))
            pairs.setdefault(key, (a, b, axis, gap, overlap))
    for (aid, bid), (a, b, axis, gap, overlap) in sorted(pairs.items()):
        lo, hi = (a, b) if levels[a.id] <= levels[b.id] else (b, a)
        diff = levels[hi.id] - levels[lo.id]
        if diff <= _SITE_MAX_RISER_M:
            continue
        if axis == "x":
            gx0 = min(a.x_m + a.w_m, b.x_m + b.w_m)
            gx1 = gx0 + gap
            cy = (max(a.y_m, b.y_m)
                  + min(a.y_m + a.d_m, b.y_m + b.d_m)) / 2.0
            rect = (gx0, cy - _SITE_CORRIDOR_WIDTH_M / 2.0,
                    gx1, cy + _SITE_CORRIDOR_WIDTH_M / 2.0)
            hi_at_high_end = hi.x_m >= gx1 - EPS
        else:
            gy0 = min(a.y_m + a.d_m, b.y_m + b.d_m)
            gy1 = gy0 + gap
            cx = (max(a.x_m, b.x_m)
                  + min(a.x_m + a.w_m, b.x_m + b.w_m)) / 2.0
            rect = (cx - _SITE_CORRIDOR_WIDTH_M / 2.0, gy0,
                    cx + _SITE_CORRIDOR_WIDTH_M / 2.0, gy1)
            hi_at_high_end = hi.y_m >= gy1 - EPS
        sb.box("corridor_paving", f"site:corridor:{aid}:{bid}",
               "floor", rect[0], rect[1], levels[lo.id] - 0.15,
               rect[2], rect[3], levels[lo.id])
        n_risers = max(1, math.ceil(diff / _SITE_MAX_RISER_M))
        run = (n_risers - 1) * _SITE_TREAD_M
        if run > gap - 0.3:
            degs.append(Degradation(
                "capability_gap", f"site:corridor:{aid}:{bid}",
                f"corridor paving emitted at the lower level but "
                f"{diff:.2f}m rise is unstepped: {n_risers} risers "
                f"need {run:.2f}m run, gap is {gap:.2f}m"))
            continue
        riser = diff / n_risers
        for i in range(n_risers - 1):
            # i = 0 is the lowest step, next to the low building.
            if axis == "x":
                if hi_at_high_end:
                    sx1 = rect[2] - (n_risers - 2 - i) * _SITE_TREAD_M
                    sx0 = sx1 - _SITE_TREAD_M
                else:
                    sx0 = rect[0] + (n_risers - 2 - i) * _SITE_TREAD_M
                    sx1 = sx0 + _SITE_TREAD_M
                sb.box("site_steps",
                       f"site:corridor:{aid}:{bid}:step_{i}", "trim",
                       sx0, rect[1], levels[lo.id], sx1, rect[3],
                       levels[lo.id] + (i + 1) * riser)
            else:
                if hi_at_high_end:
                    sy1 = rect[3] - (n_risers - 2 - i) * _SITE_TREAD_M
                    sy0 = sy1 - _SITE_TREAD_M
                else:
                    sy0 = rect[1] + (n_risers - 2 - i) * _SITE_TREAD_M
                    sy1 = sy0 + _SITE_TREAD_M
                sb.box("site_steps",
                       f"site:corridor:{aid}:{bid}:step_{i}", "trim",
                       rect[0], sy0, levels[lo.id], rect[2], sy1,
                       levels[lo.id] + (i + 1) * riser)
    return sb.build() if sb.faces else None


# Increment 194 (architecture queue P2-1, fourth batch): emit_site_works
# is imported by sibling compiler modules and the hybrid_compiler
# facade, so it carries a public name; the underscore spelling remains
# as an alias.
_emit_site_works = emit_site_works
