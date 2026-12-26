"""WP-12 drawing pack v0: SVG site plan + four elevations (inc. 83).

The OBJ export (increment 82) is the 3D way out; this is the 2D
sheet an architect pins up for a design review, drawn from the
same live three-channel ``HybridCompiledScene`` (never the frozen
compiled layer) plus, when supplied, the ``MasterplanResult`` it
was compiled from:

- ``site_plan`` (masterplan only): red-line site boundary,
  public spaces (plaza / courtyard / street / garden), urban
  axes, and building footprints labelled with the name, floors
  and eave elevation recorded on each ``BuildingSlot``. Without
  a masterplan there is no red line to draw, so the pack carries
  a ``roof_plan`` top projection of the scene instead and names
  the substitution -- a site boundary is never invented from a
  bounding box.
- ``elevation_south/north/east/west``: orthographic projection of
  every shell face, filled by material slot with the WP-9
  tectonic-kit base colour of the shell's style (starting
  values, legend says so), sweep paths as polylines, kit
  instances as location markers, ground datum and top-elevation
  labels, overall width/height dimensions, scale bar, title
  block with the degradation count.

Honesty rules, same discipline as the OBJ export:

- Occlusion is painter's algorithm sorted by face-centroid
  depth, far to near. That is not exact hidden-line removal:
  intersecting faces can order wrongly, and every elevation
  sheet says so in its footer and the receipt names it once.
- Kit instances are markers at ``location_cm``, not rectangles:
  the anchor semantics differ by role (a window location is its
  sill, not its centre), so drawing ``target_bounds_cm`` as a
  window frame would misplace it by half its height. Counted by
  role in the legend and named in the receipt.
- Sweep profiles are not extruded (same reason as OBJ: profile
  orientation belongs to the UE consumer); the path polyline is
  drawn and named per kind.
- Glass fill opacity is a drawing convention stated in the
  legend, not a material alpha -- the kit specifies none.
- Unknown style: grey fill + named degradation, no invented
  colour. Edge-on (zero projected area) faces are counted per
  sheet, not silently dropped. A structurally broken scene or
  masterplan (unknown slot, index out of range, non-finite or
  non-positive dimensions, wrong frame) is refused whole.
- Label sources are stated on each sheet: building names /
  floors / eave from ``BuildingSlot`` fields, public-space
  areas from ``w_m * d_m``, axis roles from ``UrbanAxis.role``,
  elevations from scene vertex ``z``. Nothing is measured off
  the drawing and presented as a source value.
- Coordinate frames differ and are printed on the sheets:
  masterplan plan coordinates are metres, x east / y north;
  the hybrid scene frame is UE cm, x east / y south / z up.
  North elevation is mirrored (east on the left) because that
  is what standing north of the building looking south shows.

Borrowing, critically: north arrow / scale bar / title block /
datum labels are adopted from architectural drawing convention
because reviewers read them without a manual; painter's
algorithm is adopted as the v0 occlusion model with its limit
named (exact BSP hidden-line removal is deferred, not faked);
DXF is rejected for v0 -- SVG is text, diffable in review, and
opens in every browser, while a DXF writer without layer/block
semantics would be lines in a CAD costume, the same objection
that rejected IFC in increment 82.
"""
from __future__ import annotations

import math
from dataclasses import asdict, dataclass, field, is_dataclass
from html import escape

from .compile import MATERIAL_SLOTS
from .ir import Degradation
from .tectonic_kit import kit_for_style_id

_SOURCE_FRAME = "ue_cm:x_east,y_south,z_up"
_UNKNOWN_FILL = "#CCCCCC"
_PUBLIC_FILLS = {
    "plaza": "#E8DFC8", "courtyard": "#DCE8D4",
    "street": "#D9D9D9", "garden": "#CBE3C2",
}
# view -> (horizontal axis fn, depth fn, axis label)
# Scene metres: x east, y south, z up. Depth grows away from viewer.
_VIEWS = {
    "south": (lambda p: p[0], lambda p: -p[1],
              "x east -> right (viewer south, looking north)"),
    "north": (lambda p: -p[0], lambda p: p[1],
              "x east -> left (viewer north, looking south)"),
    "east": (lambda p: -p[1], lambda p: -p[0],
             "south -> left, north -> right (viewer east, "
             "looking west)"),
    "west": (lambda p: p[1], lambda p: p[0],
             "north -> left, south -> right (viewer west, "
             "looking east)"),
}


@dataclass
class DrawingPack:
    """Receipt: ``sheets`` carry the SVG text; everything not
    drawn as geometry is named in ``degradations`` and the
    scene's own compile degradations ride along."""
    scene_name: str
    sheets: list = field(default_factory=list)
    degradations: list = field(default_factory=list)
    scene_degradations: list = field(default_factory=list)

    def to_dict(self) -> dict:
        out = asdict(self)
        out["degradations"] = [asdict(d) for d in self.degradations]
        return out


def _num(value, where: str, positive: bool = False) -> float:
    if (isinstance(value, bool)
            or not isinstance(value, (int, float))
            or not math.isfinite(value)
            or (positive and value <= 0)):
        raise ValueError(
            f"{where}: expected a finite number"
            f"{' > 0' if positive else ''}, got {value!r}; "
            "drawing pack refused whole")
    return float(value)


def _point_m(point, where: str) -> tuple:
    if not isinstance(point, (list, tuple)) or len(point) != 3:
        raise ValueError(
            f"{where}: expected [x, y, z] in cm, got {point!r}; "
            "drawing pack refused whole")
    return tuple(_num(c, where) / 100.0 for c in point)


def _fmt(value: float) -> str:
    text = f"{value:.2f}"
    return "0.00" if text == "-0.00" else text


class _Sheet:
    """One SVG sheet: fit world metres into a px canvas with
    margins for dimensions (left/top) and title block (bottom)."""

    def __init__(self, name: str, title: str, subtitle: str,
                 min_u: float, max_u: float,
                 min_v: float, max_v: float,
                 flip_v: bool = True):
        # v is world-up (elevation z) or world-north (plan);
        # flip_v puts larger v at the top of the sheet.
        span_u = max(max_u - min_u, 1e-6)
        span_v = max(max_v - min_v, 1e-6)
        self.scale = min(1080.0 / span_u, 720.0 / span_v)
        self.min_u, self.min_v = min_u, min_v
        self.max_u, self.max_v = max_u, max_v
        self.flip_v = flip_v
        self.margin_l, self.margin_t = 90.0, 70.0
        self.width = self.margin_l + span_u * self.scale + 40.0
        self.height = (self.margin_t + span_v * self.scale
                       + 120.0)
        self.name = name
        self.parts = [
            f'<svg xmlns="http://www.w3.org/2000/svg" '
            f'width="{_fmt(self.width)}" '
            f'height="{_fmt(self.height)}" '
            f'viewBox="0 0 {_fmt(self.width)} '
            f'{_fmt(self.height)}" '
            f'font-family="Segoe UI, Helvetica, Arial, '
            f'sans-serif">',
            f"<title>{escape(title)}</title>",
            f'<rect width="{_fmt(self.width)}" '
            f'height="{_fmt(self.height)}" fill="#FCFBF8"/>',
        ]
        self._title, self._subtitle = title, subtitle
        self._footer: list = []

    def x(self, u: float) -> float:
        return self.margin_l + (u - self.min_u) * self.scale

    def y(self, v: float) -> float:
        if self.flip_v:
            return (self.margin_t
                    + (self.max_v - v) * self.scale)
        return self.margin_t + (v - self.min_v) * self.scale

    def pts(self, points) -> str:
        return " ".join(f"{_fmt(self.x(u))},{_fmt(self.y(v))}"
                        for u, v in points)

    def text(self, u, v, content, size=11, anchor="middle",
             weight=None, fill="#333333", dy=0.0):
        w = f' font-weight="{weight}"' if weight else ""
        self.parts.append(
            f'<text x="{_fmt(self.x(u))}" '
            f'y="{_fmt(self.y(v) + dy)}" text-anchor="{anchor}" '
            f'font-size="{size}"{w} fill="{fill}">'
            f"{escape(str(content))}</text>")

    def footer(self, line: str):
        self._footer.append(line)

    def finish(self) -> str:
        fy = self.height - 78.0
        self.parts.append(
            f'<line x1="24" y1="{_fmt(fy - 14)}" '
            f'x2="{_fmt(self.width - 24)}" y2="{_fmt(fy - 14)}" '
            f'stroke="#D6D0C4"/>')
        self.parts.append(
            f'<text x="28" y="{_fmt(fy + 6)}" font-size="15" '
            f'font-weight="700" fill="#1E1C1A">'
            f"{escape(self._title)}</text>")
        self.parts.append(
            f'<text x="28" y="{_fmt(fy + 25)}" font-size="10.5" '
            f'fill="#5A554E">{escape(self._subtitle)}</text>')
        for i, line in enumerate(self._footer):
            self.parts.append(
                f'<text x="28" y="{_fmt(fy + 43 + i * 15)}" '
                f'font-size="10" fill="#9C3B2E">'
                f"{escape(line)}</text>")
        self.parts.append("</svg>")
        return "\n".join(self.parts)


def _scale_bar(sheet: _Sheet, min_u: float, base_v: float):
    """Nice-length scale bar (1/2/5 x 10^n m) under the drawing."""
    target_px = 160.0
    raw = target_px / sheet.scale
    power = 10 ** math.floor(math.log10(raw)) if raw > 0 else 1
    length = next(c * power for c in (5, 2, 1)
                  if c * power <= raw) if raw >= power else power
    y = sheet.y(base_v) + 26.0
    x0 = sheet.x(min_u)
    x1 = sheet.x(min_u + length)
    sheet.parts.append(
        f'<line x1="{_fmt(x0)}" y1="{_fmt(y)}" x2="{_fmt(x1)}" '
        f'y2="{_fmt(y)}" stroke="#333333" stroke-width="3"/>'
        f'<text x="{_fmt((x0 + x1) / 2)}" y="{_fmt(y + 14)}" '
        f'text-anchor="middle" font-size="10" fill="#333333">'
        f"{length:g} m</text>")
    return length


def _slot_fill(style: str, slot: int, degradations: list,
               seen_unknown: set):
    """(fill, semantic) from the WP-9 kit; grey + named gap for
    an unknown style, never an invented colour."""
    try:
        kit = kit_for_style_id(style)
    except ValueError:
        if style not in seen_unknown:
            seen_unknown.add(style)
            degradations.append(Degradation(
                "capability_gap", f"drawing_pack:style:{style}",
                f"style {style!r} is not a known preset, so no "
                "tectonic kit binds its materials; drawn grey "
                "rather than with invented colours"))
        return _UNKNOWN_FILL, None
    binding = next(b for b in kit.bindings if b.slot == slot)
    return binding.params.base_color_srgb, binding.semantic


def _load_scene(scene):
    doc = asdict(scene) if is_dataclass(scene) else scene
    if not isinstance(doc, dict):
        raise ValueError(
            f"scene must be a HybridCompiledScene or its dict "
            f"form, got {type(scene).__name__}")
    if doc.get("frame") != _SOURCE_FRAME:
        raise ValueError(
            f"scene frame {doc.get('frame')!r} is not "
            f"{_SOURCE_FRAME!r}; refusing to guess a projection")
    shells = doc.get("shells") or []
    if not shells:
        raise ValueError(
            "scene has no shells; an empty drawing pack would "
            "look like a successful export of nothing")
    loaded = []  # (shell, [points_m], [faces])
    for shell in shells:
        points = [_point_m(p, f"shell {shell.get('id')!r} vertex")
                  for p in shell.get("vertices_cm") or []]
        faces = []
        for face in shell.get("faces") or []:
            slot = face.get("material_slot")
            if slot not in MATERIAL_SLOTS:
                raise ValueError(
                    f"face {face.get('semantic_id')!r}: unknown "
                    f"material_slot {slot!r}; drawing pack "
                    "refused whole")
            idx = face.get("vertices") or []
            if any(isinstance(j, bool) or not isinstance(j, int)
                   or j < 0 or j >= len(points) for j in idx):
                raise ValueError(
                    f"face {face.get('semantic_id')!r}: vertex "
                    f"indices {idx!r} out of range for shell "
                    f"{shell.get('id')!r}; drawing pack refused "
                    "whole")
            faces.append((face, idx))
        loaded.append((shell, points, faces))
    sweeps = []
    for sweep in doc.get("sweeps") or []:
        sweeps.append((sweep, [_point_m(
            p, f"sweep {sweep.get('id')!r} path point")
            for p in sweep.get("path_cm") or []]))
    instances = []
    for inst in doc.get("instances") or []:
        instances.append((inst, _point_m(
            inst.get("location_cm"),
            f"instance {inst.get('id')!r} location")))
    return doc, loaded, sweeps, instances


def _elevation_sheet(view, doc, loaded, sweeps, instances,
                     degradations, seen_unknown):
    u_of, depth_of, axis_label = _VIEWS[view]
    projected = []  # (depth, shell, face, [(u, z)])
    for shell, points, faces in loaded:
        for face, idx in faces:
            if len(idx) < 3 or len(set(idx)) < 3:
                continue  # counted once by caller via return
            pts = [(u_of(points[j]), points[j][2]) for j in idx]
            depth = sum(depth_of(points[j]) for j in idx) / len(idx)
            projected.append((depth, shell, face, pts))
    sweep_pts = [([ (u_of(p), p[2]) for p in pts], sweep)
                 for sweep, pts in sweeps if len(pts) >= 2]
    inst_pts = [((u_of(p), p[2]), inst) for inst, p in instances]
    all_u = [u for _d, _s, _f, pts in projected for u, _z in pts]
    all_z = [z for _d, _s, _f, pts in projected for _u, z in pts]
    min_u, max_u = min(all_u), max(all_u)
    min_z, max_z = min(min(all_z), 0.0), max(all_z)
    sheet = _Sheet(
        f"elevation_{view}",
        f"{doc.get('scene_name')} — {view} elevation",
        f"orthographic projection, {axis_label}; source frame "
        f"{_SOURCE_FRAME}; fills = WP-9 kit base colours "
        f"(starting values); scene degradations carried: "
        f"{len(doc.get('degradations') or [])}",
        min_u, max_u, min_z, max_z)
    # ground datum
    gy = sheet.y(0.0)
    sheet.parts.append(
        f'<line x1="{_fmt(sheet.x(min_u) - 30)}" y1="{_fmt(gy)}" '
        f'x2="{_fmt(sheet.x(max_u) + 20)}" y2="{_fmt(gy)}" '
        f'stroke="#555555" stroke-dasharray="8,4"/>')
    sheet.parts.append(
        f'<text x="{_fmt(sheet.x(min_u) - 34)}" '
        f'y="{_fmt(gy + 3)}" text-anchor="end" font-size="10" '
        f'fill="#555555">±0.00</text>')
    if max_z > 0:
        sheet.parts.append(
            f'<text x="{_fmt(sheet.x(min_u) - 34)}" '
            f'y="{_fmt(sheet.y(max_z) + 3)}" text-anchor="end" '
            f'font-size="10" fill="#555555">'
            f"+{max_z:.2f}</text>")
    drawn = edge_on = 0
    legend = {}
    for _depth, shell, face, pts in sorted(
            projected, key=lambda item: -item[0]):
        area2 = abs(sum(
            pts[i][0] * pts[(i + 1) % len(pts)][1]
            - pts[(i + 1) % len(pts)][0] * pts[i][1]
            for i in range(len(pts))))
        if area2 <= 1e-9:
            edge_on += 1
            continue
        style = str(shell.get("style_id") or "")
        slot = face["material_slot"]
        fill, semantic = _slot_fill(style, slot, degradations,
                                    seen_unknown)
        legend[(style, slot)] = (fill, semantic)
        opacity = (' fill-opacity="0.55"'
                   if MATERIAL_SLOTS[slot] == "glass" else "")
        sheet.parts.append(
            f'<polygon points="{sheet.pts(pts)}" fill="{fill}"'
            f'{opacity} stroke="#2F2D2A" stroke-width="0.6" '
            f'class="face {escape(str(face.get("kind") or ""), quote=True)}" '
            f'data-semantic-id="{escape(str(face.get("semantic_id") or ""), quote=True)}"/>')
        drawn += 1
    for pts, sweep in sweep_pts:
        closed = ' data-closed="true"' if sweep.get(
            "closed_path") else ""
        sheet.parts.append(
            f'<polyline points="{sheet.pts(pts)}" fill="none" '
            f'stroke="#8A6D3B" stroke-width="1.4" '
            f'class="sweep {escape(str(sweep.get("kind") or ""), quote=True)}"'
            f"{closed}/>")
    for (u, z), inst in inst_pts:
        cx, cy = sheet.x(u), sheet.y(z)
        sheet.parts.append(
            f'<circle cx="{_fmt(cx)}" cy="{_fmt(cy)}" r="2.2" '
            f'fill="none" stroke="#9C3B2E" stroke-width="1" '
            f'class="instance {escape(str(inst.get("semantic_role") or ""), quote=True)}"/>')
    # overall dimensions
    dim_y = sheet.margin_t - 24.0
    sheet.parts.append(
        f'<line x1="{_fmt(sheet.x(min_u))}" y1="{_fmt(dim_y)}" '
        f'x2="{_fmt(sheet.x(max_u))}" y2="{_fmt(dim_y)}" '
        f'stroke="#555555"/>'
        f'<text x="{_fmt((sheet.x(min_u) + sheet.x(max_u)) / 2)}" '
        f'y="{_fmt(dim_y - 6)}" text-anchor="middle" '
        f'font-size="11" fill="#333333">'
        f"{max_u - min_u:.2f} m</text>")
    bar = _scale_bar(sheet, min_u, min_z)
    legend_text = "; ".join(
        f"{style}/{MATERIAL_SLOTS[slot]}"
        f"{'=' + semantic if semantic else ' (unknown style, grey)'}"
        for (style, slot), (_fill, semantic)
        in sorted(legend.items()))
    sheet.footer(
        "painter's-algorithm occlusion by face-centroid depth; "
        "not exact hidden-line removal")
    sheet.footer(
        f"legend (style/slot=semantic): {legend_text}; glass "
        "opacity 0.55 is a drawing convention, not kit alpha; "
        "red circles = kit instance locations (not frames)")
    svg = sheet.finish()
    return {"name": sheet.name, "kind": "elevation",
            "view": view, "svg_text": svg,
            "face_count": drawn, "edge_on_face_count": edge_on,
            "sweep_count": len(sweep_pts),
            "instance_marker_count": len(inst_pts),
            "width_m": round(max_u - min_u, 3),
            "height_m": round(max_z - min_z, 3),
            "top_elevation_m": round(max_z, 3),
            "scale_bar_m": bar,
            "legend": [{"style_id": s, "slot": slot,
                        "slot_name": MATERIAL_SLOTS[slot],
                        "semantic": sem, "fill": fill}
                       for (s, slot), (fill, sem)
                       in sorted(legend.items())]}


def _plan_sheet(doc, loaded, degradations, seen_unknown):
    """Roof plan: top projection (u=x east, v=-y_south=north)."""
    projected = []
    for shell, points, faces in loaded:
        for face, idx in faces:
            if len(idx) < 3 or len(set(idx)) < 3:
                continue
            pts = [(points[j][0], -points[j][1]) for j in idx]
            depth = sum(points[j][2] for j in idx) / len(idx)
            projected.append((depth, shell, face, pts))
    all_u = [u for _d, _s, _f, pts in projected for u, _v in pts]
    all_v = [v for _d, _s, _f, pts in projected for _u, v in pts]
    sheet = _Sheet(
        "roof_plan", f"{doc.get('scene_name')} — roof plan",
        "top projection of scene shells (x east right, north "
        "up); no masterplan supplied, so no site red line is "
        "drawn -- a boundary is not invented from a bounding box",
        min(all_u), max(all_u), min(all_v), max(all_v))
    drawn = edge_on = 0
    for _depth, shell, face, pts in sorted(
            projected, key=lambda item: item[0]):
        area2 = abs(sum(
            pts[i][0] * pts[(i + 1) % len(pts)][1]
            - pts[(i + 1) % len(pts)][0] * pts[i][1]
            for i in range(len(pts))))
        if area2 <= 1e-9:
            edge_on += 1
            continue
        fill, _sem = _slot_fill(
            str(shell.get("style_id") or ""),
            face["material_slot"], degradations, seen_unknown)
        sheet.parts.append(
            f'<polygon points="{sheet.pts(pts)}" fill="{fill}" '
            f'stroke="#2F2D2A" stroke-width="0.6" '
            f'class="face {escape(str(face.get("kind") or ""), quote=True)}" '
            f'data-semantic-id="{escape(str(face.get("semantic_id") or ""), quote=True)}"/>')
        drawn += 1
    _north_arrow(sheet)
    bar = _scale_bar(sheet, min(all_u), min(all_v))
    sheet.footer(
        "painter's-algorithm occlusion by face height; not "
        "exact hidden-line removal")
    return {"name": "roof_plan", "kind": "roof_plan",
            "svg_text": sheet.finish(), "face_count": drawn,
            "edge_on_face_count": edge_on, "scale_bar_m": bar,
            "width_m": round(max(all_u) - min(all_u), 3),
            "depth_m": round(max(all_v) - min(all_v), 3)}


def _north_arrow(sheet: _Sheet):
    nx, ny = sheet.width - 34.0, 34.0
    sheet.parts.append(
        f'<polygon points="{_fmt(nx)},{_fmt(ny - 14)} '
        f'{_fmt(nx - 6)},{_fmt(ny + 6)} {_fmt(nx)},'
        f'{_fmt(ny + 2)} {_fmt(nx + 6)},{_fmt(ny + 6)}" '
        f'fill="#222222"/>'
        f'<text x="{_fmt(nx)}" y="{_fmt(ny + 18)}" '
        f'text-anchor="middle" font-size="10" '
        f'font-weight="700" fill="#222222">N</text>')


def _site_plan_sheet(masterplan, degradations, seen_unknown):
    mp = asdict(masterplan) if is_dataclass(masterplan) \
        else masterplan
    if not isinstance(mp, dict):
        raise ValueError(
            f"masterplan must be a MasterplanResult or its dict "
            f"form, got {type(masterplan).__name__}")
    site_w = _num(mp.get("site_width_m"), "site_width_m",
                  positive=True)
    site_d = _num(mp.get("site_depth_m"), "site_depth_m",
                  positive=True)
    buildings = mp.get("buildings") or []
    public = mp.get("public_spaces") or []
    axes = mp.get("axes") or []
    # bounds include anything outside the red line; it is drawn
    # and named, never clipped away silently
    min_u = min_v = 0.0
    max_u, max_v = site_w, site_d
    rects = []
    for entry, kind in ([(b, "building") for b in buildings]
                        + [(p, "public") for p in public]):
        x = _num(entry.get("x_m"), f"{kind} {entry.get('id')!r} x_m")
        y = _num(entry.get("y_m"), f"{kind} {entry.get('id')!r} y_m")
        w = _num(entry.get("w_m"), f"{kind} {entry.get('id')!r} w_m",
                 positive=True)
        d = _num(entry.get("d_m"), f"{kind} {entry.get('id')!r} d_m",
                 positive=True)
        rects.append((kind, entry, x, y, w, d))
        min_u, min_v = min(min_u, x), min(min_v, y)
        max_u, max_v = max(max_u, x + w), max(max_v, y + d)
    metrics = mp.get("metrics") or {}
    subtitle = (
        f"layout {mp.get('layout')}; plan metres x east / "
        f"y north; labels from BuildingSlot / PublicSpace / "
        f"UrbanAxis fields")
    if metrics:
        subtitle += (
            f"; coverage {metrics.get('coverage_ratio')} / "
            f"FAR {metrics.get('far')} (source: masterplan "
            "metrics, not measured off this sheet)")
    sheet = _Sheet(
        "site_plan", f"{mp.get('name')} — site plan", subtitle,
        min_u, max_u, min_v, max_v)
    # public spaces under buildings
    for kind, entry, x, y, w, d in rects:
        if kind != "public":
            continue
        fill = _PUBLIC_FILLS.get(entry.get("kind"), "#EDEDED")
        if entry.get("kind") not in _PUBLIC_FILLS:
            degradations.append(Degradation(
                "capability_gap",
                f"drawing_pack:public:{entry.get('id')}",
                f"public space kind {entry.get('kind')!r} has "
                "no drawing fill convention; drawn neutral grey "
                "and labelled by its recorded kind"))
        sheet.parts.append(
            f'<rect x="{_fmt(sheet.x(x))}" '
            f'y="{_fmt(sheet.y(y + d))}" '
            f'width="{_fmt(w * sheet.scale)}" '
            f'height="{_fmt(d * sheet.scale)}" fill="{fill}" '
            f'stroke="#8FA88D" class="public-space '
            f'{escape(str(entry.get("kind") or ""), quote=True)}"/>')
        sheet.text(x + w / 2, y + d / 2,
                   f"{entry.get('id')} {entry.get('kind')} "
                   f"{w * d:.1f} m²", size=10, fill="#4E6B4C")
    for axis in axes:
        start, end = axis.get("start_m"), axis.get("end_m")
        if (not isinstance(start, (list, tuple)) or len(start) != 2
                or not isinstance(end, (list, tuple))
                or len(end) != 2):
            raise ValueError(
                f"axis {axis.get('id')!r}: start_m/end_m must "
                f"be [x, y], got {start!r}/{end!r}; drawing "
                "pack refused whole")
        x0 = _num(start[0], f"axis {axis.get('id')!r} start x")
        y0 = _num(start[1], f"axis {axis.get('id')!r} start y")
        x1 = _num(end[0], f"axis {axis.get('id')!r} end x")
        y1 = _num(end[1], f"axis {axis.get('id')!r} end y")
        sheet.parts.append(
            f'<line x1="{_fmt(sheet.x(x0))}" '
            f'y1="{_fmt(sheet.y(y0))}" x2="{_fmt(sheet.x(x1))}" '
            f'y2="{_fmt(sheet.y(y1))}" stroke="#7A6A53" '
            f'stroke-width="1.6" stroke-dasharray="10,4" '
            f'class="axis {escape(str(axis.get("role") or ""), quote=True)}"/>')
        sheet.text((x0 + x1) / 2, (y0 + y1) / 2,
                   f"{axis.get('id')} ({axis.get('role')})",
                   size=10, fill="#7A6A53", dy=-4)
    for kind, entry, x, y, w, d in rects:
        if kind != "building":
            continue
        if x < 0 or y < 0 or x + w > site_w or y + d > site_d:
            degradations.append(Degradation(
                "capability_gap",
                f"drawing_pack:building:{entry.get('id')}",
                f"building {entry.get('name')!r} footprint "
                f"({x:.2f},{y:.2f})-({x + w:.2f},{y + d:.2f}) "
                f"extends beyond the {site_w:.2f}x{site_d:.2f} m "
                "red line; drawn unclipped outside it"))
        rotation = entry.get("rotation_deg") or 0.0
        if rotation:
            degradations.append(Degradation(
                "capability_gap",
                f"drawing_pack:building:{entry.get('id')}",
                f"building {entry.get('name')!r} records "
                f"rotation_deg={rotation:g} but the slot pivot "
                "convention is not defined; footprint drawn "
                "axis-aligned as stored, rotation not applied"))
        fill, _sem = _slot_fill(
            str(entry.get("style_id") or ""), 1, degradations,
            seen_unknown)
        sheet.parts.append(
            f'<rect x="{_fmt(sheet.x(x))}" '
            f'y="{_fmt(sheet.y(y + d))}" '
            f'width="{_fmt(w * sheet.scale)}" '
            f'height="{_fmt(d * sheet.scale)}" fill="{fill}" '
            f'stroke="#1A1917" stroke-width="2" '
            f'class="building"/>')
        eave = entry.get("eave_height_m") or 0.0
        label = str(entry.get("name") or entry.get("id"))
        detail = f"{entry.get('max_floors')}F"
        if eave:
            detail += f" eave +{float(eave):.2f} m"
        else:
            degradations.append(Degradation(
                "capability_gap",
                f"drawing_pack:building:{entry.get('id')}",
                f"building {label!r} records no eave_height_m "
                "(0.0); label omits eave elevation rather than "
                "inventing one"))
        sheet.text(x + w / 2, y + d / 2, label, size=11,
                   weight="600", fill="#22201E", dy=-2)
        sheet.text(x + w / 2, y + d / 2, detail, size=9.5,
                   fill="#635E57", dy=12)
    # red line last, on top
    sheet.parts.append(
        f'<rect x="{_fmt(sheet.x(0))}" y="{_fmt(sheet.y(site_d))}" '
        f'width="{_fmt(site_w * sheet.scale)}" '
        f'height="{_fmt(site_d * sheet.scale)}" fill="none" '
        f'stroke="#C0392B" stroke-width="2" '
        f'stroke-dasharray="12,5" class="red-line"/>')
    sheet.text(site_w / 2, site_d,
               f"site red line {site_w:.2f} x {site_d:.2f} m "
               "(source: site_width_m/site_depth_m)",
               size=10.5, fill="#C0392B", dy=-6)
    _north_arrow(sheet)
    bar = _scale_bar(sheet, min_u, min_v)
    sheet.footer(
        "footprints are BuildingSlot rectangles; compiled shell "
        "outlines (roofs, carves) are on the elevation sheets")
    return {"name": "site_plan", "kind": "site_plan",
            "svg_text": sheet.finish(),
            "building_count": len(buildings),
            "public_space_count": len(public),
            "axis_count": len(axes), "scale_bar_m": bar,
            "site_width_m": site_w, "site_depth_m": site_d}


def export_drawing_pack(scene, masterplan=None) -> DrawingPack:
    """SVG drawing pack for a HybridCompiledScene (+ optional
    MasterplanResult for the site plan). Broken input raises
    ``ValueError``; everything merely undrawable is a named
    degradation in the receipt."""
    doc, loaded, sweeps, instances = _load_scene(scene)
    degradations: list = []
    seen_unknown: set = set()
    malformed = sum(
        1 for _shell, _pts, faces in loaded
        for _face, idx in faces
        if len(idx) < 3 or len(set(idx)) < 3)
    if malformed:
        degradations.append(Degradation(
            "capability_gap", "drawing_pack:malformed_faces",
            f"{malformed} shell face(s) have fewer than 3 "
            "distinct vertices; not drawn on any sheet"))
    degradations.append(Degradation(
        "capability_gap", "drawing_pack:occlusion",
        "elevation/roof occlusion is painter's algorithm by "
        "face-centroid depth, not exact hidden-line removal; "
        "intersecting faces can order wrongly"))
    sweep_kinds: dict = {}
    for sweep, pts in sweeps:
        if len(pts) < 2:
            degradations.append(Degradation(
                "capability_gap",
                f"drawing_pack:sweep:{sweep.get('id')}",
                f"sweep kind {sweep.get('kind')!r} has "
                f"{len(pts)} path point(s); no line drawn"))
        else:
            kind = str(sweep.get("kind") or "")
            sweep_kinds[kind] = sweep_kinds.get(kind, 0) + 1
    for kind in sorted(sweep_kinds):
        degradations.append(Degradation(
            "capability_gap", f"drawing_pack:sweep:{kind}",
            f"{sweep_kinds[kind]} {kind!r} sweep(s) drawn as "
            "path polylines only; profile not extruded (same "
            "boundary as the OBJ export)"))
    role_counts: dict = {}
    for inst, _p in instances:
        role = str(inst.get("semantic_role") or "")
        role_counts[role] = role_counts.get(role, 0) + 1
    for role in sorted(role_counts):
        degradations.append(Degradation(
            "capability_gap", f"drawing_pack:instance:{role}",
            f"{role_counts[role]} {role!r} kit instance(s) "
            "drawn as location markers, not bound rectangles: "
            "anchor semantics differ by role (window location "
            "is its sill), so a rectangle would misplace it"))
    sheets = []
    if masterplan is not None:
        sheets.append(_site_plan_sheet(masterplan, degradations,
                                       seen_unknown))
    else:
        degradations.append(Degradation(
            "capability_gap", "drawing_pack:site_plan",
            "no masterplan supplied, so no site red line / "
            "public-space sheet is drawn; a roof_plan top "
            "projection is included instead"))
        sheets.append(_plan_sheet(doc, loaded, degradations,
                                  seen_unknown))
    for view in ("south", "north", "east", "west"):
        sheets.append(_elevation_sheet(
            view, doc, loaded, sweeps, instances, degradations,
            seen_unknown))
    for sheet in sheets:
        sheet["svg_bytes"] = len(sheet["svg_text"].encode("utf-8"))
    return DrawingPack(
        scene_name=str(doc.get("scene_name") or ""),
        sheets=sheets, degradations=degradations,
        scene_degradations=list(doc.get("degradations") or []))
