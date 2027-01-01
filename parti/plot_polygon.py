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
  consecutive vertices, self-intersecting boundaries, empty,
  duplicate or out-of-range street-edge indices and surplus setback
  entries raise ``ValueError``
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


def is_simple_polygon(pts: list[tuple[float, float]]) -> bool:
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


def point_in_poly_inclusive(x: float, y: float,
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
    if not is_simple_polygon(dedup):
        return None, "offset polygon self-intersects (setbacks too deep for a wing/neck)"
    for pt in dedup:
        if not point_in_poly_inclusive(pt[0], pt[1], pts):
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


def segment_crosses_open_rect(p, q, x0, y0, x1, y1) -> bool:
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


def _validated_street_edge_indices(plot: PlotPolygon,
                                   n: int) -> list:
    """Street edges, present-strict (increment 246).

    An empty tuple used to read as the default edge 0 through
    ``list(...) or [0]`` in both solvers -- the server even
    documented ``[]`` as "no street edge" while the envelope
    silently oriented on edge 0 with zero degradations. The
    solving frame needs a primary street edge, so empty is
    named and rejected (omit the field / keep the dataclass
    default for edge 0); duplicates name the same physical
    edge twice and are rejected too. Additional distinct
    edges are valid declarations -- the solvers name them in
    a degradation, since only the primary orients the frame.
    """
    street_in = list(plot.street_edge_indices)
    if not street_in:
        raise ValueError(
            "street_edge_indices must name at least one street "
            "edge; an empty list is not omission (omit the "
            "field for the default edge 0)")
    for idx in street_in:
        if not isinstance(idx, int) or isinstance(idx, bool) \
                or not 0 <= idx < n:
            raise ValueError(
                f"street_edge_indices entry {idx!r} out of "
                f"range for {n} edges")
    if len(set(street_in)) != len(street_in):
        raise ValueError(
            f"street_edge_indices {street_in} names the same "
            "edge more than once; state each street edge once")
    return street_in


def _additional_street_edges_degradation(street_in: list,
                                         element_id: str):
    """Named gap for street edges beyond the primary.

    Only ``street_in[0]`` orients the solving frame; further
    declared edges (a corner lot's second frontage) used to
    be validated and then silently ignored.
    """
    if len(street_in) < 2:
        return None
    return Degradation(
        "capability_gap", element_id,
        f"street_edge_indices={street_in}: only the primary "
        f"edge {street_in[0]} orients the solving frame; "
        f"additional street edge(s) {street_in[1:]} are "
        "recorded but not applied (no second-frontage "
        "handling yet)")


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
    if not is_simple_polygon(raw):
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
    street_in = _validated_street_edge_indices(plot, n)
    if not math.isfinite(float(plot.north_offset_deg)):
        raise ValueError("north_offset_deg must be finite")

    degs: list[Degradation] = []
    extra_street = _additional_street_edges_degradation(
        street_in, "plot:additional_street_edges")
    if extra_street is not None:
        degs.append(extra_street)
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
            ok = all(point_in_poly_inclusive(cx, cy, rot_pts)
                     for cx, cy in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)))
            if ok:
                ok = not any(
                    segment_crosses_open_rect(rot_pts[k], rot_pts[(k + 1) % m],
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


# ---------------------------------------------------------------------------
# WP-1: plot subdivision — main street + central plaza + buildable parcels
# (docs/execution-roadmap.md Phase 1). Deterministic guillotine partition in
# the street-aligned frame: every piece is the plot polygon clipped against
# an axis-aligned cell (Sutherland-Hodgman half-planes, exact for concave
# subjects), so pieces cannot overlap and their areas sum to the plot area
# by construction; the residual is still measured and reported, never
# assumed. Topology is fixed in v0 (street band across the middle, plaza
# straddling it at the centre, six parcels: left/right x start/centre/end);
# wide plots get a named degradation instead of a silent extra split.
# Borrowed idea, critically: CityEngine/CGA-style block subdivision starts
# from streets and public space before parcels (adopted ordering), but CGA
# shape-grammar recursion is rejected here — a fixed, auditable partition
# whose area conservation is provable beats a grammar whose pieces must be
# re-measured for overlaps after the fact.
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class SubdivisionParams:
    """Design parameters for :func:`solve_plot_subdivision` (metres)."""
    street_width_m: float = 12.0
    plaza_width_m: float = 24.0    # along the street
    plaza_depth_m: float = 28.0    # across the street; must exceed street
    parcel_setback_m: float = 3.0
    min_parcel_area_m2: float = 300.0


@dataclass
class SubdivisionSpace:
    """A public-space piece of the subdivision (street or plaza)."""
    id: str
    kind: str                      # street | plaza
    polygons_m: list               # list of polygons, world frame
    area_m2: float
    width_m: float                 # street width / plaza width along street
    depth_m: float                 # street width / plaza depth across street


@dataclass
class Parcel:
    """One buildable sub-plot with setback envelope and street frontage."""
    id: str
    side: str                      # left | right of street direction
    position: str                  # start | centre | end along street
    polygon_m: list                # world frame [[x, y], ...]
    area_m2: float
    centroid_m: list
    frontage_kind: str             # street | plaza
    frontage_length_m: float
    facing_deg: float              # world direction the parcel faces
    setback_m: float
    buildable_polygon_m: list
    buildable_area_m2: float


@dataclass
class SubdivisionResult:
    schema_version: str
    plot_area_m2: float
    dominant_angle_deg: float
    street: SubdivisionSpace
    plaza: SubdivisionSpace
    parcels: list                  # list[Parcel]
    public_area_m2: float
    parcel_area_m2: float
    residual_area_m2: float        # plot - public - parcels; ~0 by design
    degradations: list = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)


def _clean_polygon(pts):
    """Drop consecutive duplicates and collinear vertices (area-neutral)."""
    out = []
    for pt in pts:
        if not out or math.hypot(pt[0] - out[-1][0],
                                 pt[1] - out[-1][1]) > 1e-9:
            out.append(pt)
    if len(out) > 1 and math.hypot(out[0][0] - out[-1][0],
                                   out[0][1] - out[-1][1]) <= 1e-9:
        out.pop()
    changed = True
    while changed and len(out) > 3:
        changed = False
        kept = []
        m = len(out)
        for i in range(m):
            a, b, c = out[i - 1], out[i], out[(i + 1) % m]
            cross = _cross(b[0] - a[0], b[1] - a[1],
                           c[0] - b[0], c[1] - b[1])
            dot = (b[0] - a[0]) * (c[0] - b[0]) + (b[1] - a[1]) * (c[1] - b[1])
            if abs(cross) <= 1e-9 and dot > 0:
                changed = True
                continue  # b lies on segment a-c; removing it changes nothing
            kept.append(b)
        out = kept
    return out


def _clip_cell(poly, u0, u1, v0, v1):
    """Intersect a polygon with the axis-aligned cell [u0,u1] x [v0,v1]."""
    out = _clip_polygon_halfplane(poly, u0, 0.0, 1.0, 0.0)
    out = _clip_polygon_halfplane(out, u1, 0.0, -1.0, 0.0)
    out = _clip_polygon_halfplane(out, 0.0, v0, 0.0, 1.0)
    out = _clip_polygon_halfplane(out, 0.0, v1, 0.0, -1.0)
    return _clean_polygon(out)


def _centroid(pts):
    a = signed_area(pts)
    if abs(a) <= _EPS:
        return (sum(p[0] for p in pts) / len(pts),
                sum(p[1] for p in pts) / len(pts))
    cx = cy = 0.0
    for i in range(len(pts)):
        x1, y1 = pts[i]
        x2, y2 = pts[(i + 1) % len(pts)]
        w = x1 * y2 - x2 * y1
        cx += (x1 + x2) * w
        cy += (y1 + y2) * w
    return (cx / (6.0 * a), cy / (6.0 * a))


def _frontage_length(pts, v_line):
    """Total length of polygon edges lying on the horizontal line v=v_line."""
    total = 0.0
    for i in range(len(pts)):
        a, b = pts[i], pts[(i + 1) % len(pts)]
        if abs(a[1] - v_line) <= 1e-6 and abs(b[1] - v_line) <= 1e-6:
            total += abs(b[0] - a[0])
    return total


def _parcel_buildable(parcel_id, pts_world, setback, degs):
    """Inset a parcel polygon by a uniform setback, loudly."""
    if setback == 0:
        return pts_world, abs(signed_area(pts_world))
    n = len(pts_world)
    reflex = any(
        _cross(pts_world[i][0] - pts_world[i - 1][0],
               pts_world[i][1] - pts_world[i - 1][1],
               pts_world[(i + 1) % n][0] - pts_world[i][0],
               pts_world[(i + 1) % n][1] - pts_world[i][1]) < -_EPS
        for i in range(n))
    if reflex:
        clipped, reason = _miter_setback(pts_world, [setback] * n)
        if clipped is None:
            degs.append(Degradation(
                "capability_gap", f"{parcel_id}:setback",
                f"concave parcel setback offset failed validation "
                f"({reason}); conservative half-plane intersection used, "
                "which may cut concave wings"))
            clipped = _halfplane_setback(pts_world, [setback] * n)
    else:
        clipped = _halfplane_setback(pts_world, [setback] * n)
    clipped = _clean_polygon(clipped)
    area = abs(signed_area(clipped)) if len(clipped) >= 3 else 0.0
    if area <= _EPS:
        degs.append(Degradation(
            "site_overflow", f"{parcel_id}:setback",
            f"{setback}m parcel setback collapsed the buildable envelope "
            "to zero area; parcel is not buildable at this setback"))
        return [], 0.0
    return clipped, area


def solve_plot_subdivision(plot: PlotPolygon,
                           params: SubdivisionParams = SubdivisionParams()
                           ) -> SubdivisionResult:
    """Subdivide a large plot into main street + plaza + parcels (WP-1).

    The street runs parallel to the dominant street edge through the
    plot's centre in that frame; the plaza straddles it at the centre;
    six parcels flank street and plaza. Every parcel reports its
    frontage (street or plaza), facing direction, and setback buildable
    envelope. Pieces are exact clips of the plot, so they never overlap
    and areas conserve; anything the fixed topology cannot honour
    (concave boundary eating a cell, sliver parcel, landlocked frontage,
    over-wide parcel) is a named ``Degradation``, not a silent fix-up.
    Impossible parameters raise ``ValueError`` with the numbers.
    """
    for name in ("street_width_m", "plaza_width_m", "plaza_depth_m",
                 "min_parcel_area_m2"):
        value = float(getattr(params, name))
        if not math.isfinite(value) or value <= 0:
            raise ValueError(f"{name} must be finite and > 0, got {value}")
    if not math.isfinite(float(params.parcel_setback_m)) \
            or params.parcel_setback_m < 0:
        raise ValueError(
            f"parcel_setback_m must be finite and >= 0, "
            f"got {params.parcel_setback_m}")
    if params.plaza_depth_m <= params.street_width_m:
        raise ValueError(
            f"plaza_depth_m ({params.plaza_depth_m}) must exceed "
            f"street_width_m ({params.street_width_m}): the plaza "
            "straddles the street, it does not hide inside it")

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
    if not is_simple_polygon(raw):
        raise ValueError("PlotPolygon boundary is self-intersecting")
    street_in = _validated_street_edge_indices(plot, n)
    if not math.isfinite(float(plot.north_offset_deg)):
        raise ValueError("north_offset_deg must be finite")

    degs: list[Degradation] = []
    extra_street = _additional_street_edges_degradation(
        street_in, "subdivision:additional_street_edges")
    if extra_street is not None:
        degs.append(extra_street)
    if float(plot.north_offset_deg) != 0.0:
        degs.append(Degradation(
            "capability_gap", "subdivision:north_offset",
            f"north_offset_deg={plot.north_offset_deg} supplied but not "
            "yet applied: facing_deg stays in plot coordinates"))
    if any(float(sb) > 0 for sb in plot.setbacks_m):
        degs.append(Degradation(
            "capability_gap", "subdivision:plot_setbacks",
            "plot-level setbacks_m supplied but subdivision v0 does not "
            "apply them before partitioning; per-parcel setbacks are "
            "applied instead — shrink the plot first if a perimeter "
            "setback must hold"))

    if signed_area(raw) < 0:
        pts = normalize_ccw(raw)
        street_idx = (n - 1 - street_in[0]) % n
    else:
        pts = normalize_ccw(raw)
        street_idx = street_in[0]
    plot_area = abs(signed_area(pts))

    p0, p1 = pts[street_idx], pts[(street_idx + 1) % n]
    dom_rad = math.atan2(p1[1] - p0[1], p1[0] - p0[0])
    dom_deg = math.degrees(dom_rad)
    rot = [_rotate_pt(x, y, -dom_rad) for x, y in pts]
    u0 = min(p[0] for p in rot)
    u1 = max(p[0] for p in rot)
    v0 = min(p[1] for p in rot)
    v1 = max(p[1] for p in rot)
    width, depth = u1 - u0, v1 - v0
    if width < params.plaza_width_m + 16.0:
        raise ValueError(
            f"plot width along street {width:.1f}m cannot hold a "
            f"{params.plaza_width_m}m plaza plus 8m flank parcels on "
            "both sides; reduce plaza_width_m or subdivide a larger plot")
    if depth < params.plaza_depth_m + 16.0:
        raise ValueError(
            f"plot depth across street {depth:.1f}m cannot hold a "
            f"{params.plaza_depth_m}m plaza plus 8m centre parcels on "
            "both sides; reduce plaza_depth_m or subdivide a larger plot")

    uc, vc = 0.5 * (u0 + u1), 0.5 * (v0 + v1)
    pu0, pu1 = uc - params.plaza_width_m / 2, uc + params.plaza_width_m / 2
    pv0, pv1 = vc - params.plaza_depth_m / 2, vc + params.plaza_depth_m / 2
    sv0, sv1 = vc - params.street_width_m / 2, vc + params.street_width_m / 2

    def to_world(cell_pts):
        return [_rotate_pt(x, y, dom_rad) for x, y in cell_pts]

    def rounded(poly):
        return [[round(x, 3), round(y, 3)] for x, y in poly]

    # Plaza and street (two segments flanking the plaza).
    plaza_cell = _clip_cell(rot, pu0, pu1, pv0, pv1)
    plaza_area = abs(signed_area(plaza_cell)) if len(plaza_cell) >= 3 else 0.0
    plaza_rect = params.plaza_width_m * params.plaza_depth_m
    if plaza_area < 0.5 * plaza_rect:
        degs.append(Degradation(
            "capability_gap", "subdivision:plaza",
            f"irregular boundary leaves only {plaza_area:.1f}m2 of the "
            f"{plaza_rect:.1f}m2 central plaza inside the plot; the "
            "plaza is not relocated silently — move the street/plaza "
            "centre explicitly in a later increment"))
    plaza = SubdivisionSpace(
        id="plaza", kind="plaza",
        polygons_m=[rounded(to_world(plaza_cell))] if plaza_area > _EPS else [],
        area_m2=round(plaza_area, 3),
        width_m=params.plaza_width_m, depth_m=params.plaza_depth_m)

    street_polys = []
    street_area = 0.0
    for label, cell in (("start", (u0, pu0, sv0, sv1)),
                        ("end", (pu1, u1, sv0, sv1))):
        seg = _clip_cell(rot, *cell)
        seg_area = abs(signed_area(seg)) if len(seg) >= 3 else 0.0
        if seg_area <= _EPS:
            degs.append(Degradation(
                "capability_gap", f"subdivision:street_{label}",
                f"street {label} segment falls entirely outside the "
                "plot boundary; the main street does not reach that side"))
            continue
        street_polys.append(rounded(to_world(seg)))
        street_area += seg_area
    street_rect = (width - params.plaza_width_m) * params.street_width_m
    if street_area < 0.5 * street_rect:
        degs.append(Degradation(
            "capability_gap", "subdivision:street",
            f"irregular boundary leaves only {street_area:.1f}m2 of the "
            f"{street_rect:.1f}m2 street band inside the plot; street "
            "continuity across the plot is not guaranteed"))
    street = SubdivisionSpace(
        id="main_street", kind="street", polygons_m=street_polys,
        area_m2=round(street_area, 3),
        width_m=params.street_width_m, depth_m=params.street_width_m)

    # Six parcels: left (+v) / right (-v) x start / centre / end.
    cells = [
        ("left", "start", (u0, pu0, sv1, v1), "street", sv1, dom_deg - 90.0),
        ("left", "centre", (pu0, pu1, pv1, v1), "plaza", pv1, dom_deg - 90.0),
        ("left", "end", (pu1, u1, sv1, v1), "street", sv1, dom_deg - 90.0),
        ("right", "start", (u0, pu0, v0, sv0), "street", sv0, dom_deg + 90.0),
        ("right", "centre", (pu0, pu1, v0, pv0), "plaza", pv0, dom_deg + 90.0),
        ("right", "end", (pu1, u1, v0, sv0), "street", sv0, dom_deg + 90.0),
    ]
    parcels: list[Parcel] = []
    parcel_area = 0.0
    for side, position, cell, front_kind, front_v, facing in cells:
        parcel_id = f"parcel_{side}_{position}"
        cell_pts = _clip_cell(rot, *cell)
        area = abs(signed_area(cell_pts)) if len(cell_pts) >= 3 else 0.0
        if area <= _EPS:
            degs.append(Degradation(
                "capability_gap", parcel_id,
                "parcel cell falls entirely outside the plot boundary "
                "(concave/irregular lot); no parcel emitted for this cell"))
            continue
        parcel_area += area
        frontage = _frontage_length(cell_pts, front_v)
        if area < params.min_parcel_area_m2:
            degs.append(Degradation(
                "area_shortfall", parcel_id,
                f"parcel area {area:.1f}m2 is below the "
                f"{params.min_parcel_area_m2}m2 minimum; kept and named, "
                "not merged silently"))
        if frontage < 8.0:
            degs.append(Degradation(
                "capability_gap", f"{parcel_id}:frontage",
                f"parcel touches the {front_kind} for only "
                f"{frontage:.1f}m (< 8m); access/frontage is not "
                "guaranteed for this parcel"))
        cell_w = cell[1] - cell[0]
        if cell_w > 60.0:
            degs.append(Degradation(
                "capability_gap", f"{parcel_id}:width",
                f"parcel cell is {cell_w:.1f}m wide along the street; "
                "v0 fixed topology does not split flanks further — "
                "expect an over-wide parcel until flank splitting lands"))
        world = to_world(cell_pts)
        buildable, buildable_area = _parcel_buildable(
            parcel_id, world, float(params.parcel_setback_m), degs)
        cx, cy = _centroid(world)
        facing_norm = (facing + 180.0) % 360.0 - 180.0
        parcels.append(Parcel(
            id=parcel_id, side=side, position=position,
            polygon_m=rounded(world), area_m2=round(area, 3),
            centroid_m=[round(cx, 3), round(cy, 3)],
            frontage_kind=front_kind,
            frontage_length_m=round(frontage, 3),
            facing_deg=round(facing_norm, 3),
            setback_m=float(params.parcel_setback_m),
            buildable_polygon_m=rounded(buildable),
            buildable_area_m2=round(buildable_area, 3)))

    if len(parcels) < 4:
        degs.append(Degradation(
            "capability_gap", "subdivision:parcel_count",
            f"only {len(parcels)} parcels survived the boundary "
            "(WP-1 target 4-8); the fixed topology does not fit this "
            "lot shape"))
    public_area = street_area + plaza_area
    residual = plot_area - public_area - parcel_area
    if abs(residual) > max(0.01, 0.001 * plot_area):
        degs.append(Degradation(
            "site_overflow", "subdivision:area_conservation",
            f"partition residual {residual:.3f}m2 exceeds tolerance; "
            "pieces should tile the plot exactly — treat as a bug, "
            "not as landscape"))

    return SubdivisionResult(
        schema_version=DOCUMENT_SCHEMA_VERSION,
        plot_area_m2=round(plot_area, 3),
        dominant_angle_deg=round(dom_deg, 3),
        street=street, plaza=plaza, parcels=parcels,
        public_area_m2=round(public_area, 3),
        parcel_area_m2=round(parcel_area, 3),
        residual_area_m2=round(residual, 3),
        degradations=degs)


# Increment 191 (architecture queue P2-1, first batch): see tools.py.
_is_simple_polygon = is_simple_polygon
_point_in_poly_inclusive = point_in_poly_inclusive
_segment_crosses_open_rect = segment_crosses_open_rect
