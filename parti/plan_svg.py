"""Architectural 2D Floor-Plan SVG Exporter (zero external dependencies).

Renders any ``TypologyPlan`` into a crisp, dimensioned architectural
presentation drawing (SVG) showing:
- Building footprint & thick exterior walls
- Courtyard / terrace negative spaces with garden/water shading
- Individual rooms with zone tints, labels, and exact areas (m²)
- Overall X/Y dimension lines, North arrow, scale bar, and title block

Gives Parti genuine 2D CAD/presentation + 3D UE5 dual-deliverable power.
"""
from __future__ import annotations

import math
from collections import Counter
from html import escape

from .ir import RoomUse
from .typology import TypologyPlan

_ZONE_FILLS = {
    RoomUse.LIVING: "#F5F0E6",
    RoomUse.DINING: "#F3EDE2",
    RoomUse.ENTRY: "#EFEAE0",
    RoomUse.CAFE_SEATING: "#F5EFE6",
    RoomUse.OFFICE: "#EEF2F5",
    RoomUse.MEETING: "#E9EFF4",
    RoomUse.BEDROOM: "#F2EFE9",
    RoomUse.STUDY: "#EEF0EA",
    RoomUse.KITCHEN: "#E6ECEF",
    RoomUse.BATHROOM: "#E2ECF0",
    RoomUse.WC: "#E2ECF0",
    RoomUse.UTILITY: "#E7E8E8",
    RoomUse.STORAGE: "#E7E8E8",
    RoomUse.CORRIDOR: "#FAF8F5",
    RoomUse.STAIR: "#EAE6DF",
    RoomUse.COUNTER: "#ECE7DF",
    RoomUse.PANTRY: "#E8EEEC",
}


def render_typology_svg(
    plan: TypologyPlan,
    floor: int = 0,
    title: str = "Parti Architectural Plan",
    style_id: str = "",
    scale_px_per_m: float = 42.0,
) -> str:
    """Render one storey of a TypologyPlan to a clean standalone SVG string.

    Raises ``ValueError`` naming the problem instead of silently drawing
    an empty/wrong sheet: a floor the plan does not have, a non-positive
    or non-finite scale, or non-finite site dimensions. Degradations on
    the plan are named in the title block — a presentation drawing must
    not look cleaner than the plan it presents.
    """
    if isinstance(floor, bool) or not isinstance(floor, int):
        raise ValueError(f"floor must be an integer, got {floor!r}")
    if (isinstance(scale_px_per_m, bool)
            or not isinstance(scale_px_per_m, (int, float))
            or not math.isfinite(scale_px_per_m) or scale_px_per_m <= 0):
        raise ValueError(
            f"scale_px_per_m must be a finite number > 0, got {scale_px_per_m!r}")
    W = plan.site.width_m
    D = plan.site.depth_m
    if not (math.isfinite(W) and math.isfinite(D)) or W <= 0 or D <= 0:
        raise ValueError(
            f"site dimensions must be finite and > 0, got {W!r} x {D!r}")
    available_floors = sorted(
        {r.floor for r in plan.floor_plan.rooms}
        | {f for v in plan.volumes
           for f in range(v.base_floor, v.base_floor + v.floors)})
    if floor not in available_floors:
        raise ValueError(
            f"floor {floor} not in plan; available floors: {available_floors}")
    degradations = list(plan.degradations or [])
    margin_l, margin_t, margin_r, margin_b = 70.0, 70.0, 70.0, 110.0
    if degradations:
        margin_b += 20.0  # room for the degradation warning line
    svg_w = round(W * scale_px_per_m + margin_l + margin_r, 1)
    svg_h = round(D * scale_px_per_m + margin_t + margin_b, 1)

    def sx(x_m: float) -> float:
        return round(margin_l + x_m * scale_px_per_m, 2)

    def sy(y_m: float) -> float:
        # Flip Y so North (+y) is UP in architectural plan drawings
        return round(margin_t + (D - y_m) * scale_px_per_m, 2)

    parts: list[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{svg_w}" height="{svg_h}" '
        f'viewBox="0 0 {svg_w} {svg_h}" font-family="Segoe UI, Helvetica, Arial, sans-serif">',
        f'  <rect width="{svg_w}" height="{svg_h}" fill="#FCFBF8"/>',
        # Site boundary dashed line
        f'  <rect x="{sx(0)}" y="{sy(D)}" width="{round(W * scale_px_per_m, 2)}" '
        f'height="{round(D * scale_px_per_m, 2)}" fill="#F7F5F0" stroke="#BDB6AA" '
        f'stroke-width="1" stroke-dasharray="6,4"/>',
    ]

    # Courtyards / negative spaces
    for c in plan.courtyards:
        cx, cy = sx(c.x_m), sy(c.y_m + c.d_m)
        cw, ch = round(c.w_m * scale_px_per_m, 2), round(c.d_m * scale_px_per_m, 2)
        parts.append(
            f'  <rect x="{cx}" y="{cy}" width="{cw}" height="{ch}" '
            f'fill="#E4EFE3" stroke="#8FA88D" stroke-width="1.2"/>'
        )
        parts.append(
            f'  <text x="{round(cx + cw / 2, 1)}" y="{round(cy + ch / 2, 1)}" '
            f'text-anchor="middle" font-size="11" fill="#4E6B4C" font-style="italic">'
            f'{escape(c.kind)} ({c.area_m2:.1f} m²)</text>'
        )

    # Rooms on requested floor
    rooms = [r for r in plan.floor_plan.rooms if r.floor == floor]
    for r in rooms:
        rx, ry = sx(r.x), sy(r.y + r.d)
        rw, rh = round(r.w * scale_px_per_m, 2), round(r.d * scale_px_per_m, 2)
        fill = _ZONE_FILLS.get(r.use, "#F3F1EC")
        parts.append(
            f'  <rect x="{rx}" y="{ry}" width="{rw}" height="{rh}" '
            f'fill="{fill}" stroke="#2F2D2A" stroke-width="2.0"/>'
        )
        cx, cy = round(rx + rw / 2, 1), round(ry + rh / 2, 1)
        parts.append(
            f'  <text x="{cx}" y="{cy - 3}" text-anchor="middle" '
            f'font-size="11" font-weight="600" fill="#22201E">{escape(r.id)}</text>'
        )
        parts.append(
            f'  <text x="{cx}" y="{cy + 12}" text-anchor="middle" '
            f'font-size="9.5" fill="#635E57">{r.area_m2:.1f} m² ({r.w:.1f}×{r.d:.1f}m)</text>'
        )

    # Thick architectural poché around massing volume envelopes
    for v in plan.volumes:
        if v.base_floor <= floor < v.base_floor + v.floors:
            vx, vy = sx(v.x_m), sy(v.y_m + v.d_m)
            vw, vh = round(v.w_m * scale_px_per_m, 2), round(v.d_m * scale_px_per_m, 2)
            parts.append(
                f'  <rect x="{vx}" y="{vy}" width="{vw}" height="{vh}" '
                f'fill="none" stroke="#1A1917" stroke-width="4.5"/>'
            )

    # Overall dimension lines (Width along top, Depth along left)
    dim_y = margin_t - 24
    parts.append(
        f'  <line x1="{sx(0)}" y1="{dim_y}" x2="{sx(W)}" y2="{dim_y}" stroke="#555" stroke-width="1"/>'
        f'  <text x="{round((sx(0) + sx(W)) / 2, 1)}" y="{dim_y - 6}" text-anchor="middle" '
        f'font-size="11" fill="#333">{W:.2f} m</text>'
    )
    dim_x = margin_l - 24
    parts.append(
        f'  <line x1="{dim_x}" y1="{sy(D)}" x2="{dim_x}" y2="{sy(0)}" stroke="#555" stroke-width="1"/>'
        f'  <text x="{dim_x - 8}" y="{round((sy(D) + sy(0)) / 2, 1)}" text-anchor="middle" '
        f'font-size="11" fill="#333" transform="rotate(-90 {dim_x - 8} {round((sy(D) + sy(0)) / 2, 1)})">{D:.2f} m</text>'
    )

    # North arrow (top right)
    nx, ny = svg_w - 34, 34
    parts.append(
        f'  <polygon points="{nx},{ny - 14} {nx - 6},{ny + 6} {nx},{ny + 2} {nx + 6},{ny + 6}" fill="#222"/>'
        f'  <text x="{nx}" y="{ny + 18}" text-anchor="middle" font-size="10" font-weight="700" fill="#222">N</text>'
    )

    # Title block & metrics footer
    fy = svg_h - 62
    m = plan.metrics
    subtitle = (
        f"Typology: {m.typology}  |  Floor: F{floor}  |  "
        f"Footprint: {m.footprint_area_m2:.1f} m²  |  "
        f"Courtyard: {m.courtyard_area_m2:.1f} m²  |  "
        f"GFA: {m.total_gfa_m2:.1f} m²"
    )
    if style_id:
        subtitle += f"  |  Style: {style_id}"
    subtitle += f"  |  Degradations: {len(degradations)}"
    parts.append(f'  <line x1="24" y1="{fy - 14}" x2="{svg_w - 24}" y2="{fy - 14}" stroke="#D6D0C4" stroke-width="1"/>')
    parts.append(f'  <text x="28" y="{fy + 6}" font-size="14" font-weight="700" fill="#1E1C1A">{escape(title)}</text>')
    parts.append(f'  <text x="28" y="{fy + 25}" font-size="10.5" fill="#5A554E">{escape(subtitle)}</text>')
    if degradations:
        kinds = ", ".join(
            f"{kind}×{count}" if count > 1 else kind
            for kind, count in sorted(Counter(d.kind for d in degradations).items()))
        parts.append(
            f'  <text x="28" y="{fy + 45}" font-size="10.5" font-weight="600" '
            f'fill="#9C3B2E">⚠ {len(degradations)} degradation(s) not shown '
            f'spatially: {escape(kinds)}</text>')
    parts.append('</svg>')
    return "\n".join(parts)
