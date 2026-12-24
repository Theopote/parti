"""Geometry contracts v0 — the parts of the UE construction compiler
that can be verified in Python before any C++ exists.

Adopted 2026-12-24 from an external UE5 Geometry Script compiler
concept (see docs/ue-compiler-evaluation.md). Two iron laws adopted:
(1) openings are 2D polygon-with-holes problems, never 3D booleans;
(2) mesh building happens off the game thread, only submission is on
it (UE-side rule; recorded in the spike list, not testable here).

This module pins the deterministic contracts the C++ backend must
honour, so the backend is an implementation of a tested spec rather
than a second design: wall-local 2D window layout (WWR + rhythm,
avoiding anchor/column keep-outs), arched-opening arc sampling,
cornice miter compensation, roof-curve (举折) deflection, polygon-
with-holes area/validity, and the single coordinate conversion at
the UE boundary (metres right-handed x-east/y-north/z-up -> UE
centimetres left-handed, y flipped).

Performance claims from the source concept (<1 ms rebuilds etc.) are
NOT adopted as facts: nothing here has run in Unreal Engine.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from .ir import Degradation


def to_ue_cm(x_m: float, y_m: float, z_m: float) -> tuple:
    """The one coordinate conversion: Parti metres (x east, y north,
    z up, right-handed) -> UE centimetres (x east, y south, z up,
    left-handed). Backends call this; core code never converts."""
    return (x_m * 100.0, -y_m * 100.0, z_m * 100.0)


def signed_area(points) -> float:
    """Shoelace signed area: positive = CCW in x-east/y-north."""
    total = 0.0
    n = len(points)
    for i in range(n):
        x1, y1 = points[i]
        x2, y2 = points[(i + 1) % n]
        total += x1 * y2 - x2 * y1
    return total / 2.0


def to_ue_polygon_cm(points_m) -> list:
    """Convert an IR polygon (metres, CCW) to UE cm points.

    The y-flip in to_ue_cm reverses winding (CCW -> CW), which would
    flip face normals in a triangulator that trusts ring order. The
    parser therefore normalises: converted ring is reversed when its
    signed area shows the flip, restoring CCW in UE xy. The C++
    builder still checks orientation before triangulating (defence
    in depth, docs/ue-plugin-skeleton.md)."""
    pts = [(x * 100.0, -y * 100.0) for x, y in points_m]
    if signed_area(points_m) * signed_area(pts) < 0:
        pts.reverse()
    return pts


def polygon_area(points) -> float:
    """Shoelace area (absolute) of a simple polygon, m2."""
    total = 0.0
    n = len(points)
    for i in range(n):
        x1, y1 = points[i]
        x2, y2 = points[(i + 1) % n]
        total += x1 * y2 - x2 * y1
    return abs(total) / 2.0


def polygon_with_holes_area(outer, holes) -> float:
    """Net area of a wall/slab face: outer minus holes. Holes larger
    than the outer ring are a caller error, reported by validation,
    not silently clamped here."""
    return polygon_area(outer) - sum(polygon_area(h) for h in holes)


def validate_holes(outer, holes) -> list:
    """Structural checks for the 2D-extrusion contract: every hole
    inside the outer bounding box, positive area, holes disjoint
    (bounding-box test — exact polygon intersection is the backend's
    triangulator job, this catches layout bugs before it)."""
    errs = []
    ox = [p[0] for p in outer]
    oy = [p[1] for p in outer]
    boxes = []
    for i, hole in enumerate(holes):
        if polygon_area(hole) <= 0:
            errs.append(f"hole {i}: zero area")
        hx = [p[0] for p in hole]
        hy = [p[1] for p in hole]
        if min(hx) < min(ox) - 1e-9 or max(hx) > max(ox) + 1e-9 \
                or min(hy) < min(oy) - 1e-9 or max(hy) > max(oy) + 1e-9:
            errs.append(f"hole {i}: escapes outer polygon bounds")
        boxes.append((min(hx), min(hy), max(hx), max(hy)))
    for i in range(len(boxes)):
        for j in range(i + 1, len(boxes)):
            a, b = boxes[i], boxes[j]
            if a[0] < b[2] - 1e-9 and b[0] < a[2] - 1e-9 \
                    and a[1] < b[3] - 1e-9 and b[1] < a[3] - 1e-9:
                errs.append(f"holes {i} and {j} overlap")
    return errs


@dataclass(frozen=True)
class WallWindow:
    """One window in wall-local 2D coordinates: u along wall from
    segment start, v sill height above floor. The backend extrudes
    the wall polygon with these as holes; reveal/frame/glass layers
    derive from the same rectangles."""
    u_m: float
    width_m: float
    sill_m: float
    height_m: float
    rhythm_class: str = "A"

    @property
    def area_m2(self) -> float:
        return self.width_m * self.height_m

    def hole_polygon(self, arch_rise_ratio: float = 0.0,
                     arc_segments: int = 8) -> list:
        """2D hole outline. Rectangular by default; arched tops are
        sampled arcs (rise = ratio x width/2... see arch_points)."""
        x0, x1 = self.u_m, self.u_m + self.width_m
        y0, y1 = self.sill_m, self.sill_m + self.height_m
        if arch_rise_ratio <= 0:
            return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
        rise = arch_rise_ratio * self.width_m / 2.0
        spring_y = y1 - rise
        pts = [(x0, y0), (x1, y0), (x1, spring_y)]
        pts += arch_points(x0, x1, spring_y, rise, arc_segments)
        pts.append((x0, spring_y))
        return pts


def arch_points(x0: float, x1: float, spring_y: float, rise_m: float,
                segments: int = 8) -> list:
    """Sampled arch from (x1, spring_y) over the crown to (x0,
    spring_y), elliptical arc: deterministic, endpoints exact."""
    if segments < 2:
        raise ValueError("arc_segments must be >= 2")
    cx, rx = (x0 + x1) / 2.0, (x1 - x0) / 2.0
    pts = []
    for i in range(1, segments):
        theta = math.pi * i / segments      # 0 at x1 side, pi at x0
        pts.append((cx + rx * math.cos(theta),
                    spring_y + rise_m * math.sin(theta)))
    return pts


@dataclass
class WallLayout:
    windows: list = field(default_factory=list)
    achieved_wwr: float = 0.0
    degradations: list = field(default_factory=list)


def layout_wall_windows(length_m: float, height_m: float,
                        target_wwr: float, rhythm_pattern: str = "",
                        window_height_m: float = 1.5,
                        sill_m: float = 0.9,
                        keep_outs: tuple = (),
                        edge_margin_m: float = 0.3,
                        min_pier_m: float = 0.45) -> WallLayout:
    """Deterministic 2D window layout for one wall segment.

    Contract the UE backend must match: windows are placed on a
    rhythm grid (pattern letters = width classes, A widest), centred
    as a group, never crossing keep-out intervals (semantic anchors /
    column positions, given as (start, end) in wall-local u), piers
    >= min_pier_m. Achieved WWR is reported; missing the target is a
    degradation, not a silent shrink. Width classes: A = 1.5 m,
    B = 0.9 m, C = 0.6 m, D+ shrink by 0.3 m steps (floor 0.3)."""
    degradations = []
    if length_m <= 0 or height_m <= 0:
        raise ValueError("wall length/height must be > 0")
    if sill_m + window_height_m > height_m + 1e-9:
        raise ValueError("sill + window height exceeds wall height")
    pattern = rhythm_pattern.split("-") if rhythm_pattern else ["A"]
    class_width = {}
    for letter in set(pattern):
        class_width[letter] = max(0.3, 1.5 - 0.6 * (ord(letter) - 65)) \
            if letter in "AB" else max(0.3, 0.9 - 0.3 * (ord(letter) - 66))
    # Grow/shrink the pattern repetition to approach the WWR target:
    # try repetitions 1..8 of the pattern, pick closest achieved WWR
    # that fits; ties prefer fewer windows.
    wall_area = length_m * height_m
    usable = length_m - 2 * edge_margin_m
    best = None
    for reps in range(1, 9):
        seq = pattern * reps
        widths = [class_width[c] for c in seq]
        span = sum(widths) + min_pier_m * (len(widths) - 1)
        if span > usable + 1e-9:
            continue
        achieved = sum(widths) * window_height_m / wall_area
        key = (abs(achieved - target_wwr), len(widths))
        if best is None or key < best[0]:
            best = (key, seq, widths, span, achieved)
    if best is None:
        degradations.append(Degradation(
            "window_segment_too_short", "wall",
            f"wall segment {length_m:.2f} m cannot fit rhythm "
            f"{rhythm_pattern or 'A'} with piers; no windows placed"))
        return WallLayout(degradations=degradations)
    _key, seq, widths, span, achieved = best
    start = (length_m - span) / 2.0
    windows, cursor = [], start
    for letter, width in zip(seq, widths):
        windows.append(WallWindow(u_m=cursor, width_m=width,
                                  sill_m=sill_m,
                                  height_m=window_height_m,
                                  rhythm_class=letter))
        cursor += width + min_pier_m
    # Keep-out arbitration: shift the whole group minimally; if no
    # shift clears every keep-out, drop colliding windows and say so.
    def collides(win, shift):
        return any(win.u_m + shift < k_end - 1e-9
                   and k_start < win.u_m + shift + win.width_m - 1e-9
                   for k_start, k_end in keep_outs)
    shifts = [0.0]
    for k_start, k_end in keep_outs:
        for win in windows:
            shifts.append(k_end - win.u_m)
            shifts.append(k_start - (win.u_m + win.width_m))
    placed = None
    for shift in sorted(shifts, key=abs):
        if start + shift < edge_margin_m - 1e-9:
            continue
        if start + shift + span > length_m - edge_margin_m + 1e-9:
            continue
        if not any(collides(w, shift) for w in windows):
            placed = [WallWindow(u_m=w.u_m + shift, width_m=w.width_m,
                                 sill_m=w.sill_m, height_m=w.height_m,
                                 rhythm_class=w.rhythm_class)
                      for w in windows]
            break
    if placed is None:
        placed = [w for w in windows if not collides(w, 0.0)]
        dropped = len(windows) - len(placed)
        if dropped:
            degradations.append(Degradation(
                "window_keepout_collision", "wall",
                f"{dropped} rhythm window(s) dropped: no group shift "
                "clears anchor/column keep-outs "
                f"{list(keep_outs)}"))
        achieved = sum(w.area_m2 for w in placed) / wall_area
    if abs(achieved - target_wwr) > 0.05:
        degradations.append(Degradation(
            "facade_window_ratio_deviation", "wall",
            f"wall WWR {achieved:.3f} vs target {target_wwr:.3f} "
            f"(deviation {achieved - target_wwr:+.3f})"))
    return WallLayout(windows=placed, achieved_wwr=achieved,
                      degradations=degradations)


def miter_factor(corner_angle_deg: float) -> float:
    """Cornice sweep miter compensation: profile offset scales by
    1/sin(theta/2) at a corner of interior angle theta. 90 deg ->
    sqrt(2). Degenerate angles are caller errors."""
    if not 10.0 < corner_angle_deg < 350.0:
        raise ValueError("corner angle must lie in (10, 350) degrees")
    return 1.0 / math.sin(math.radians(corner_angle_deg) / 2.0)


def roof_curve_deflection(t: float, concavity: float,
                          rise_m: float) -> float:
    """举折 roof-curve deflection at normalised slope position t
    (0 eave, 1 ridge): dZ = -k * H * 4t(1-t), zero at eave and
    ridge, deepest at mid-slope. Sign: curve sags below the straight
    slope line (concave-up profile)."""
    if not 0.0 <= t <= 1.0:
        raise ValueError("t must lie in [0, 1]")
    return -concavity * rise_m * 4.0 * t * (1.0 - t)


def weathering_vertex_color(height_m: float, under_drip: bool,
                            rain_streak: float, moss_height_m: float,
                            edge_wear: float,
                            sharp_edge: bool = False) -> tuple:
    """Vertex-colour contract for deferred weathering (interface
    reservation only; no material backend yet): R = rain streak
    under drip lines, G = moss fading with height, B = sharp-edge
    wear. Values in [0, 1]; the UE Substrate material would consume
    these channels. Default-off in presets that do not ask."""
    r = rain_streak if under_drip else 0.0
    g = max(0.0, 1.0 - height_m / moss_height_m) \
        if moss_height_m > 0 else 0.0
    b = edge_wear if sharp_edge else 0.0
    return (min(1.0, r), min(1.0, g), min(1.0, b))
