"""Arbitrary 2D Plot Polygon & Buildable Envelope Framework (M2 Foundation).

Breaks Parti's site input free from rectangular-only lots so UE5's
future ``UPartiSiteDrawEdMode`` can draw arbitrary urban parcels,
trapezoids, or angled corner lots.

Capabilities (pure stdlib, deterministic):
- CCW orientation normalization & exact shoelace area / perimeter
- Dominant street-edge orientation angle (rotates local solving frame
  parallel to the primary street frontage)
- Exact inward setback clipping via Sutherland-Hodgman half-plane
  clipping against every edge's setback distance
- Inscribed buildable rectangle extraction inside the setback polygon,
  reporting exact utilization ratio and naming any setback collapse or
  irregular-lot loss as an explicit ``Degradation``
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
    return list(pts) if area > 0 else list(reversed(pts))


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


def _rotate_pt(x: float, y: float, angle_rad: float) -> tuple[float, float]:
    c, s = math.cos(angle_rad), math.sin(angle_rad)
    return (x * c - y * s, x * s + y * c)


def _point_in_poly(x: float, y: float, poly: list[tuple[float, float]]) -> bool:
    inside = False
    n = len(poly)
    for i in range(n):
        x1, y1 = poly[i]
        x2, y2 = poly[(i + 1) % n]
        if ((y1 > y) != (y2 > y)) and (x < (x2 - x1) * (y - y1) / (y2 - y1 + 1e-12) + x1):
            inside = not inside
    return inside


def solve_plot_polygon(plot: PlotPolygon) -> BuildableEnvelopeResult:
    """Compute setback polygon and largest aligned buildable rectangle."""
    raw = [(float(p[0]), float(p[1])) for p in plot.vertices_m]
    pts = normalize_ccw(raw)
    n = len(pts)
    degs: list[Degradation] = []

    plot_area = round(abs(signed_area(pts)), 3)
    perim = round(sum(
        math.hypot(pts[(i + 1) % n][0] - pts[i][0], pts[(i + 1) % n][1] - pts[i][1])
        for i in range(n)
    ), 3)

    # Dominant street edge angle (in degrees)
    se_idx = plot.street_edge_indices[0] if plot.street_edge_indices else 0
    se_idx = se_idx % n
    p0, p1 = pts[se_idx], pts[(se_idx + 1) % n]
    dom_rad = math.atan2(p1[1] - p0[1], p1[0] - p0[0])
    dom_deg = round(math.degrees(dom_rad), 3)

    # Apply per-edge inward setbacks via half-plane clipping
    clipped = list(pts)
    for i in range(n):
        sb = float(plot.setbacks_m[i]) if i < len(plot.setbacks_m) else 0.0
        if sb < 0:
            raise ValueError(f"edge {i} setback must be >= 0, got {sb}")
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

    sb_area = round(abs(signed_area(clipped)), 3) if len(clipped) >= 3 else 0.0
    if sb_area <= _EPS:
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
    # the largest axis-aligned buildable rectangle (deterministic 24x24 grid)
    grid = 24
    dx = (max_x - min_x) / grid
    dy = (max_y - min_y) / grid
    occ = [
        [
            _point_in_poly(min_x + (ix + 0.5) * dx, min_y + (iy + 0.5) * dy, rot_pts)
            for ix in range(grid)
        ]
        for iy in range(grid)
    ]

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
    util = round((bw * bd) / max(_EPS, sb_area), 4)

    if util < 0.72:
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
