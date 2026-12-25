"""Arbitrary 2D Plot Polygon & Buildable Envelope Framework (M2 Foundation).

Breaks Parti's site input free from rectangular-only lots so UE5's
future ``UPartiSiteDrawEdMode`` can draw arbitrary urban parcels,
trapezoids, or angled corner lots.

Capabilities (pure stdlib, deterministic):
- CCW orientation normalization & exact shoelace area / perimeter.
  Clockwise input is re-traversed counter-clockwise *with per-edge
  setbacks and street-edge indices remapped to the same physical
  edges* (reversing the vertex list alone would pin each setback to
  the wrong side of the lot).
- Dominant street-edge orientation angle (rotates local solving frame
  parallel to the primary street frontage). The angle follows the
  CCW traversal direction of that edge.
- Inward setbacks: convex lots use exact Sutherland-Hodgman
  half-plane clipping; concave lots use miter intersection of the
  offset edge lines (half-plane clipping against every edge would
  silently amputate concave wings — an L-shaped lot lost 71% of its
  true setback area that way). A miter result that fails validation
  (self-intersection, flipped edge, escaping the lot) falls back to
  the conservative half-plane intersection and says so in a named
  ``Degradation``.
- Inscribed buildable rectangle extraction inside the setback polygon
  on a deterministic grid whose cells must lie fully inside the
  polygon (corner + edge-crossing test), so the reported rectangle
  never overhangs a slanted or notched boundary. Utilization ratio
  and any irregular-lot loss are reported as explicit ``Degradation``.
- Input validation is loud: non-finite coordinates, duplicate
  consecutive vertices, self-intersecting boundaries, out-of-range
  street-edge indices and surplus setback entries raise ``ValueError``
  instead of producing a plausible-looking envelope. A non-zero
  ``north_offset_deg`` is accepted but not yet applied to the solving
  frame; that gap is named in ``degradations`` rather than ignored.
"""
from __future__ import annotations

import math
from dataclasses import asdict, dataclass, field

from .ir import DOCUMENT_SCHEMA_VERSION, Degradation

_EPS = 1e-7


@dataclass(frozen=True)
class PlotPolygon:
    """Arbitrary 2D site boundary in world/local metres."""
    vertices_m: tuple            # tuple[(x, y), ...], >= 3 vertices
    street_edge_indices: tuple = (0,)
    setbacks_m: tuple = ()       # per-edge setback in metres (empty -> 0.0)
    north_offset_deg: float = 0.0


@dataclass
class BuildableEnvelopeResult:
    schema_version: str
    plot_area_m2: float
    plot_perimeter_m: float
    dominant_angle_deg: float    # rotation of primary street edge
    setback_polygon_m: list      # list[[x, y], ...] after inward setbacks
    setback_area_m2: float
    buildable_origin_m: list     # [x, y] SW corner in world frame
    buildable_width_m: float
    buildable_depth_m: float
    utilization_ratio: float     # (buildable_w * buildable_d) / setback_area
    degradations: list = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)


def signed_area(pts: list[tuple[float, float]]) -> float:
    n = len(pts)
    if n < 3:
        return 0.0
    s = 0.0
    for i in range(n):
        x1, y1 = pts[i]
        x2, y2 = pts[(i + 1) % n]
        s += x1 * y2 - x2 * y1
    return 0.5 * s


def normalize_ccw(pts: list[tuple[float, float]]) -> list[tuple[float, float]]:
    if len(pts) < 3:
        raise ValueError("PlotPolygon requires at least 3 vertices")
    area = signed_area(pts)
    if abs(area) <= _EPS:
        raise ValueError("PlotPolygon vertices are collinear (zero area)")
    if area > 0:
        return list(pts)
    # Keep vertex 0 fixed and reverse the rest: normalized edge j is
    # the reverse traversal of original edge (n - 1 - j), which is the
    # mapping solve_plot_polygon uses to remap per-edge data.
    return [pts[0]] + list(reversed(pts[1:]))


def _cross(ax: float, ay: float, bx: float, by: float) -> float:
    return ax * by - ay * bx


def _segments_intersect(p1, p2, p3, p4) -> bool:
    """True if segments p1p2 and p3p4 meet at all (touching counts)."""
    d1 = _cross(p4[0] - p3[0], p4[1] - p3[1], p1[0] - p3[0], p1[1] - p3[1])
    d2 = _cross(p4[0] - p3[0], p4[1] - p3[1], p2[0] - p3[0], p2[1] - p3[1])
    d3 = _cross(p2[0] - p1[0], p2[1] - p1[1], p3[0] - p1[0], p3[1] - p1[1])
    d4 = _cross(p2[0] - p1[0], p2[1] - p1[1], p4[0] - p1[0], p4[1] - p1[1])
    if ((d1 > _EPS and d2 < -_EPS) or (d1 < -_EPS and d2 > _EPS)) and \
       ((d3 > _EPS and d4 < -_EPS) or (d3 < -_EPS and d4 > _EPS)):
        return True

    def on_segment(a, b, c) -> bool:  # b collinear with ac: within bbox?
        return (min(a[0], c[0]) - _EPS <= b[0] <= max(a[0], c[0]) + _EPS and
                min(a[1], c[1]) - _EPS <= b[1] <= max(a[1], c[1]) + _EPS)

    return ((abs(d1) <= _EPS and on_segment(p3, p1, p4)) or
            (abs(d2) <= _EPS and on_segment(p3, p2, p4)) or
            (abs(d3) <= _EPS and on_segment(p1, p3, p2)) or
            (abs(d4) <= _EPS and on_segment(p1, p4, p2)))


def _is_simple_polygon(pts: list[tuple[float, float]]) -> bool:
    n = len(pts)
    for i in range(n):
        a, b = pts[i], pts[(i + 1) % n]
        for j in range(i + 1, n):
            if j == i + 1 or (i == 0 and j == n - 1):
                continue  # adjacent edges share a vertex legitimately
            c, d = pts[j], pts[(j + 1) % n]
            if _segments_intersect(a, b, c, d):
                return False
    return True


def _clip_polygon_halfplane(
    poly: list[tuple[float, float]],
    px: float, py: float,
    nx: float, ny: float,
) -> list[tuple[float, float]]:
    """Keep points where dot((x - px, y - py), (nx, ny)) >= 0."""
    if not poly:
        return []
    out: list[tuple[float, float]] = []
    n = len(poly)

    def inside(pt: tuple[float, float]) -> float:
        return (pt[0] - px) * nx + (pt[1] - py) * ny

    for i in range(n):
        a = poly[i]
        b = poly[(i + 1) % n]
        da = inside(a)
        db = inside(b)
        if da >= -_EPS:
            if db >= -_EPS:
                out.append(b)
            else:
                t = da / (da - db)
                out.append((a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1])))
        elif db >= -_EPS:
            t = da / (da - db)
            out.append((a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1])))
            out.append(b)
    return out


def _halfplane_setback(pts, setbacks):
    """Exact for convex lots; conservative (wing-cutting) for concave."""
    clipped = list(pts)
    n = len(pts)
    for i in range(n):
        sb = setbacks[i]
        if sb == 0:
            continue
        a = pts[i]
        b = pts[(i + 1) % n]
        ex, ey = b[0] - a[0], b[1] - a[1]
        elen = math.hypot(ex, ey)
        if elen <= _EPS:
            continue
        # Inward unit normal for CCW edge is (-ey, ex) / elen
        nx, ny = -ey / elen, ex / elen
        px, py = a[0] + nx * sb, a[1] + ny * sb
        clipped = _clip_polygon_halfplane(clipped, px, py, nx, ny)
        if len(clipped) < 3:
            break
    return clipped


def _point_in_poly_inclusive(x: float, y: float,
                             poly: list[tuple[float, float]]) -> bool:
    """Ray casting with boundary points counted as inside."""
    n = len(poly)
    for i in range(n):
        x1, y1 = poly[i]
        x2, y2 = poly[(i + 1) % n]
        ex, ey = x2 - x1, y2 - y1
        elen2 = ex * ex + ey * ey
        if elen2 <= _EPS:
            continue
        t = max(0.0, min(1.0, ((x - x1) * ex + (y - y1) * ey) / elen2))
        if math.hypot(x - (x1 + t * ex), y - (y1 + t * ey)) <= 1e-9:
            return True
    inside = False
    for i in range(n):
        x1, y1 = poly[i]
        x2, y2 = poly[(i + 1) % n]
        if ((y1 > y) != (y2 > y)) and \
                (x < (x2 - x1) * (y - y1) / (y2 - y1) + x1):
            inside = not inside
    return inside


def _miter_setback(pts, setbacks):
    """Offset-line intersection polygon for concave lots.

    Returns (polygon, None) on success or (None, reason) when the
    offset degenerates (parallel adjacent offset lines with unequal
    setbacks, a flipped/consumed edge, self-intersection, or a vertex
    escaping the lot) so the caller can fall back loudly.
    """
    n = len(pts)
    lines = []  # per edge: (point on offset line, unit direction)
    for i in range(n):
        a = pts[i]
        b = pts[(i + 1) % n]
        ex, ey = b[0] - a[0], b[1] - a[1]
        elen = math.hypot(ex, ey)
        ux, uy = ex / elen, ey / elen
        nx, ny = -uy, ux
        lines.append(((a[0] + nx * setbacks[i], a[1] + ny * setbacks[i]),
                      (ux, uy)))
    out: list[tuple[float, float]] = []
    for i in range(n):
        (p, u) = lines[i - 1]
        (q, v) = lines[i]
        denom = _cross(u[0], u[1], v[0], v[1])
        if abs(denom) <= _EPS:
            if setbacks[i - 1] != setbacks[i]:
                return None, (f"collinear edges at vertex {i} carry unequal "
                              "setbacks; offset step is not modelled")
            out.append((pts[i][0] + (-u[1]) * setbacks[i],
                        pts[i][1] + u[0] * setbacks[i]))
            continue
        t = _cross(q[0] - p[0], q[1] - p[1], v[0], v[1]) / denom
        out.append((p[0] + t * u[0], p[1] + t * u[1]))
    # Drop consecutive duplicates (an edge fully consumed by setbacks).
    dedup = [pt for k, pt in enumerate(out)
             if math.hypot(pt[0] - out[k - 1][0], pt[1] - out[k - 1][1]) > 1e-9]
    if len(dedup) < 3:
        return None, "offset collapsed below 3 vertices"
    if signed_area(dedup) <= _EPS:
        return None, "offset polygon has non-positive signed area"
    if not _is_simple_polygon(dedup):
        return None, "offset polygon self-intersects (setbacks too deep for a wing/neck)"
    for pt in dedup:
        if not _point_in_poly_inclusive(pt[0], pt[1], pts):
            return None, "offset vertex escapes the lot boundary"
    # No offset edge may run backwards against its source edge.
    if len(dedup) == n:
        for i in range(n):
            a, b = dedup[i], dedup[(i + 1) % n]
            src = (pts[(i + 1) % n][0] - pts[i][0],
                   pts[(i + 1) % n][1] - pts[i][1])
            if (b[0] - a[0]) * src[0] + (b[1] - a[1]) * src[1] < -_EPS:
                return None, f"offset edge {i} flipped (setback deeper than the wing it bounds)"
    return dedup, None


def _rotate_pt(x: float, y: float, angle_rad: float) -> tuple[float, float]:
    c, s = math.cos(angle_rad), math.sin(angle_rad)
    return (x * c - y * s, x * s + y * c)


def _segment_crosses_open_rect(p, q, x0, y0, x1, y1) -> bool:
    """True if segment pq passes through the rect interior (boundary ok)."""
    dx, dy = q[0] - p[0], q[1] - p[1]
    t_lo, t_hi = 0.0, 1.0
    for start, delta, lo, hi in ((p[0], dx, x0, x1), (p[1], dy, y0, y1)):
        if abs(delta) <= _EPS:
            if start < lo - _EPS or start > hi + _EPS:
                return False
            continue
        ta, tb = (lo - start) / delta, (hi - start) / delta
        if ta > tb:
            ta, tb = tb, ta
        t_lo, t_hi = max(t_lo, ta), min(t_hi, tb)
        if t_lo > t_hi:
            return False
    if t_hi - t_lo <= _EPS:
        return False
    tm = 0.5 * (t_lo + t_hi)
    mx, my = p[0] + tm * dx, p[1] + tm * dy
    return x0 + 1e-9 < mx < x1 - 1e-9 and y0 + 1e-9 < my < y1 - 1e-9


def solve_plot_polygon(plot: PlotPolygon) -> BuildableEnvelopeResult:
    """Compute setback polygon and largest aligned buildable rectangle."""
    raw = [(float(p[0]), float(p[1])) for p in plot.vertices_m]
    if len(raw) < 3:
        raise ValueError("PlotPolygon requires at least 3 vertices")
    for i, (x, y) in enumerate(raw):
        if not (math.isfinite(x) and math.isfinite(y)):
            raise ValueError(f"vertex {i} is not finite: {(x, y)}")
    n = len(raw)
    for i in range(n):
        a, b = raw[i], raw[(i + 1) % n]
        if math.hypot(b[0] - a[0], b[1] - a[1]) <= _EPS:
            raise ValueError(f"duplicate consecutive vertices at edge {i}")
    if not _is_simple_polygon(raw):
        raise ValueError("PlotPolygon boundary is self-intersecting")
    if len(plot.setbacks_m) > n:
        raise ValueError(
            f"setbacks_m has {len(plot.setbacks_m)} entries for {n} edges")
    setbacks_in = [0.0] * n
    for i, sb in enumerate(plot.setbacks_m):
        sb = float(sb)
        if not math.isfinite(sb) or sb < 0:
            raise ValueError(f"edge {i} setback must be finite and >= 0, got {sb}")
        setbacks_in[i] = sb
    street_in = list(plot.street_edge_indices) or [0]
    for idx in street_in:
        if not isinstance(idx, int) or isinstance(idx, bool) \
                or not 0 <= idx < n:
            raise ValueError(
                f"street_edge_indices entry {idx!r} out of range for {n} edges")
    if not math.isfinite(float(plot.north_offset_deg)):
        raise ValueError("north_offset_deg must be finite")

    degs: list[Degradation] = []
    if float(plot.north_offset_deg) != 0.0:
        degs.append(Degradation(
            "capability_gap", "plot:north_offset",
            f"north_offset_deg={plot.north_offset_deg} supplied but not yet "
            "applied: dominant_angle_deg and the buildable frame stay in "
            "plot coordinates"))

    # Normalize orientation, remapping per-edge data to physical edges.
    if signed_area(raw) < 0:
        pts = normalize_ccw(raw)
        setbacks = [setbacks_in[(n - 1 - j) % n] for j in range(n)]
        street = [(n - 1 - i) % n for i in street_in]
    else:
        pts = normalize_ccw(raw)  # raises on zero area
        setbacks = setbacks_in
        street = street_in

    plot_area = round(abs(signed_area(pts)), 3)
    perim = round(sum(
        math.hypot(pts[(i + 1) % n][0] - pts[i][0], pts[(i + 1) % n][1] - pts[i][1])
        for i in range(n)
    ), 3)

    # Dominant street edge angle (in degrees, CCW traversal direction)
    se_idx = street[0]
    p0, p1 = pts[se_idx], pts[(se_idx + 1) % n]
    dom_rad = math.atan2(p1[1] - p0[1], p1[0] - p0[0])
    dom_deg = round(math.degrees(dom_rad), 3)

    # Inward setbacks: half-plane clipping is exact only when convex.
    reflex = []
    for i in range(n):
        a, b, c = pts[i - 1], pts[i], pts[(i + 1) % n]
        if _cross(b[0] - a[0], b[1] - a[1], c[0] - b[0], c[1] - b[1]) < -_EPS:
            reflex.append(i)
    if reflex and any(sb > 0 for sb in setbacks):
        clipped, reason = _miter_setback(pts, setbacks)
        if clipped is None:
            degs.append(Degradation(
                "capability_gap", "plot:concave_setback",
                f"concave setback offset failed validation ({reason}); "
                "conservative half-plane intersection used instead, which "
                "may cut concave wings"))
            clipped = _halfplane_setback(pts, setbacks)
    else:
        clipped = _halfplane_setback(pts, setbacks)

    sb_area_raw = abs(signed_area(clipped)) if len(clipped) >= 3 else 0.0
    sb_area = round(sb_area_raw, 3)
    if sb_area_raw <= _EPS:
        degs.append(Degradation(
            "site_overflow", "plot:setbacks",
            "inward setbacks collapsed the buildable envelope to zero area"))
        return BuildableEnvelopeResult(
            schema_version=DOCUMENT_SCHEMA_VERSION,
            plot_area_m2=plot_area,
            plot_perimeter_m=perim,
            dominant_angle_deg=dom_deg,
            setback_polygon_m=[],
            setback_area_m2=0.0,
            buildable_origin_m=[0.0, 0.0],
            buildable_width_m=0.0,
            buildable_depth_m=0.0,
            utilization_ratio=0.0,
            degradations=degs,
        )

    # Rotate clipped polygon so dominant street edge aligns with +X
    rot_pts = [_rotate_pt(x, y, -dom_rad) for x, y in clipped]
    xs = [p[0] for p in rot_pts]
    ys = [p[1] for p in rot_pts]
    min_x, max_x = min(xs), max(xs)
    min_y, max_y = min(ys), max(ys)

    # Sample an inscribed grid inside the rotated setback polygon to find
    # the largest axis-aligned buildable rectangle (deterministic 24x24
    # grid). A cell counts only if it lies fully inside the polygon —
    # centre-inside sampling let the rectangle overhang slanted edges.
    grid = 24
    dx = (max_x - min_x) / grid
    dy = (max_y - min_y) / grid
    m = len(rot_pts)
    occ = []
    for iy in range(grid):
        row = []
        for ix in range(grid):
            x0, y0 = min_x + ix * dx, min_y + iy * dy
            x1, y1 = x0 + dx, y0 + dy
            ok = all(_point_in_poly_inclusive(cx, cy, rot_pts)
                     for cx, cy in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)))
            if ok:
                ok = not any(
                    _segment_crosses_open_rect(rot_pts[k], rot_pts[(k + 1) % m],
                                               x0, y0, x1, y1)
                    for k in range(m))
            row.append(ok)
        occ.append(row)

    # Maximal rectangle in binary matrix (classic O(grid^2) histogram DP)
    heights = [0] * grid
    best_area = 0.0
    best_box = (0, 0, 0, 0)  # (ix0, iy0, ix1, iy1)
    for iy in range(grid):
        for ix in range(grid):
            heights[ix] = heights[ix] + 1 if occ[iy][ix] else 0
        stack: list[int] = []
        for ix in range(grid + 1):
            cur_h = heights[ix] if ix < grid else 0
            while stack and heights[stack[-1]] > cur_h:
                h = heights[stack.pop()]
                left = stack[-1] + 1 if stack else 0
                w_cells = ix - left
                area = (w_cells * dx) * (h * dy)
                if area > best_area:
                    best_area = area
                    best_box = (left, iy - h + 1, ix, iy + 1)
            stack.append(ix)

    ix0, iy0, ix1, iy1 = best_box
    bw = round((ix1 - ix0) * dx, 3)
    bd = round((iy1 - iy0) * dy, 3)
    ox_rot = min_x + ix0 * dx
    oy_rot = min_y + iy0 * dy
    ox_w, oy_w = _rotate_pt(ox_rot, oy_rot, dom_rad)
    util = round(best_area / max(_EPS, sb_area_raw), 4)

    if best_area <= _EPS:
        degs.append(Degradation(
            "capability_gap", "plot:inscribed_rectangle",
            "no 24x24 grid cell fits fully inside the setback polygon; "
            "buildable rectangle reported as zero rather than overhanging"))
    elif util < 0.72:
        degs.append(Degradation(
            "capability_gap", "plot:irregular_shape",
            f"irregular setback polygon leaves {1.0 - util:.1%} outside the "
            "inscribed rectangular solver envelope (reserved for yard/landscape)"))

    return BuildableEnvelopeResult(
        schema_version=DOCUMENT_SCHEMA_VERSION,
        plot_area_m2=plot_area,
        plot_perimeter_m=perim,
        dominant_angle_deg=dom_deg,
        setback_polygon_m=[[round(x, 3), round(y, 3)] for x, y in clipped],
        setback_area_m2=sb_area,
        buildable_origin_m=[round(ox_w, 3), round(oy_w, 3)],
        buildable_width_m=bw,
        buildable_depth_m=bd,
        utilization_ratio=util,
        degradations=degs,
    )
