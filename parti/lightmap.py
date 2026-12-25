"""Reference lightmap-UV (UV1) derivation v0 (increment 30).

Increments 26-29 pinned UV0, tangents and collision. Baked/static
lighting still has nowhere to land: UE lightmaps need a second UV
channel that is non-overlapping and inside 0..1, which world-metre
UV0 deliberately is not. This module pins that derivation in Python
first, against the golden corpus, so S1 implements a tested
contract instead of discovering atlas overflow inside the editor.

The convention, stated because packing hides choices:

- one chart per document face, triangles of a face keeping their
  relative UV0 layout (increment 26 box projection, world metres),
  so chart shape is the face shape and seams are exactly the face
  boundaries. Coplanar adjacent faces are NOT merged in v0 — the
  chart count and padding cost below measure what that merging
  would buy, and merging is the S1 decision this informs;
- charts pack by deterministic first-fit shelf packing (height
  descending, then width descending, then face index; a chart
  reuses the first shelf tall enough with room left) into a square
  atlas at a
  stated target texel density, with a stated padding gap between
  charts so bilinear filtering does not bleed across seams;
- if the shelves overflow the atlas at target density, density
  shrinks uniformly (binary search, same packing order) until they
  fit, and the shortfall is a named degradation with the achieved
  density — charts never overlap and never leave 0..1 to make the
  numbers work;
- door leaves (dynamic, as in increment 29) and glazing
  (translucent; no diffuse lightmap) are excluded by named policy
  and their triangles carry ``uv1=None``, never a borrowed chart.

Named instead of hidden: density below target, sub-texel charts
(a chart thinner than one texel at achieved density cannot hold a
light gradient and will bleed despite padding), excluded
leaf/glazing counts, and the split-vertex cost of adding UV1
beside UV0. Sloped-roof charts inherit UV0's projection distortion
(increment 26 names it); v0 does not re-project them.

A refused document derives nothing. Nothing here has run inside
Unreal; whether the building is one actor with one atlas or split
per element (each with its own) is the S0/S1 decision the measured
densities inform. Smoothing groups remain a named UE-side gap.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from .consumer import assemble_compiled_document
from .ir import Degradation
from .uv import derive_compiled_document_uvs

# Stated defaults, not discovered ones: a 1024 atlas at 32
# texels/metre is the order of magnitude UE assigns a building-size
# actor. The golden corpus does not reach it (see module docstring
# measurements in docs/compiled-geometry.md) — that shortfall is
# the finding, reported per document, not tuned away here.
DEFAULT_ATLAS_RESOLUTION = 1024
DEFAULT_TARGET_TEXELS_PER_METRE = 32.0
DEFAULT_PADDING_TEXELS = 2.0

# Face kinds excluded from static lightmapping by policy.
EXCLUDED_KINDS = ("door_leaf", "interior_door_leaf", "glazing")


@dataclass
class LightmapChart:
    """One packed face chart. ``rect_texels`` is
    [x, y, width, height] of the chart itself (padding excluded)
    in atlas texel space; UV1 = texel / atlas_resolution."""
    face_index: int
    kind: str
    semantic_id: str
    rect_texels: list
    width_m: float
    height_m: float


@dataclass
class TriangleLightmapUVs:
    """Per-corner UV1 for one assembly triangle, provenance
    intact. ``uv1`` is None for policy-excluded kinds."""
    face_index: int
    kind: str
    semantic_id: str
    uv1: list = None       # 3 x [u, v] in 0..1, or None


@dataclass
class LightmapDerivation:
    refused: bool
    atlas_resolution: int = DEFAULT_ATLAS_RESOLUTION
    target_texels_per_metre: float = \
        DEFAULT_TARGET_TEXELS_PER_METRE
    achieved_texels_per_metre: float = 0.0
    padding_texels: float = DEFAULT_PADDING_TEXELS
    charts: list = field(default_factory=list)
    triangles: list = field(default_factory=list)
    excluded_triangle_count: int = 0
    excluded_by_kind: dict = field(default_factory=dict)
    subtexel_chart_count: int = 0
    chart_area_texels: float = 0.0
    packed_area_texels: float = 0.0   # shelves incl. padding
    uv0_split_vertex_count: int = 0
    uv01_split_vertex_count: int = 0
    degradations: list = field(default_factory=list)

    @property
    def utilization(self) -> float:
        """Chart texels / atlas texels (padding not counted)."""
        return self.chart_area_texels / float(
            self.atlas_resolution ** 2)

    def summary(self) -> dict:
        """JSON-serialisable lightmap summary: the numbers the
        golden manifest records and S1 recounts before baking."""
        return {
            "refused": self.refused,
            "atlas_resolution": self.atlas_resolution,
            "target_texels_per_metre":
                self.target_texels_per_metre,
            "achieved_texels_per_metre": round(
                self.achieved_texels_per_metre, 6),
            "padding_texels": self.padding_texels,
            "chart_count": len(self.charts),
            "triangle_count": len(self.triangles),
            "excluded_triangle_count":
                self.excluded_triangle_count,
            "excluded_by_kind": dict(
                sorted(self.excluded_by_kind.items())),
            "subtexel_chart_count": self.subtexel_chart_count,
            "utilization": round(self.utilization, 6),
            "packed_fraction": round(
                self.packed_area_texels
                / float(self.atlas_resolution ** 2), 6),
            "uv0_split_vertex_count":
                self.uv0_split_vertex_count,
            "uv01_split_vertex_count":
                self.uv01_split_vertex_count,
            "lightmap_degradation_count":
                len(self.degradations),
        }


def _shelf_pack(sizes, resolution, padding):
    """First-fit shelf packing of (width, height) texel sizes,
    already in packing order (tallest first, so a shelf's height
    is its first chart's and later charts only reuse it).
    Returns (positions, packed_height) or None if a single chart
    is wider than the atlas. Positions are chart origins;
    padding is the gap after each chart and between shelves."""
    shelves = []    # [y, height, x_cursor]
    positions = []
    for width, height in sizes:
        if width > resolution:
            return None
        for shelf in shelves:
            if (height <= shelf[1] + 1e-9
                    and shelf[2] + width <= resolution):
                positions.append((shelf[2], shelf[0]))
                shelf[2] += width + padding
                break
        else:
            y = sum(s[1] + padding for s in shelves)
            shelves.append([y, height, width + padding])
            positions.append((0.0, y))
    packed_height = (shelves[-1][0] + shelves[-1][1]
                     if shelves else 0.0)
    return positions, packed_height


def derive_compiled_document_lightmap(
        doc,
        atlas_resolution=DEFAULT_ATLAS_RESOLUTION,
        target_texels_per_metre=DEFAULT_TARGET_TEXELS_PER_METRE,
        padding_texels=DEFAULT_PADDING_TEXELS) -> LightmapDerivation:
    """Derive packed lightmap UV1 for the reference mesh of a
    CompiledGeometry document (plain dict, as received over
    JSON). Mechanical only: chart, pack, name every shortfall;
    overlap nothing, clamp nothing."""
    uvs = derive_compiled_document_uvs(doc)
    if uvs.refused:
        return LightmapDerivation(
            refused=True, atlas_resolution=atlas_resolution,
            target_texels_per_metre=target_texels_per_metre,
            padding_texels=padding_texels,
            degradations=list(uvs.degradations))

    degradations = [d for d in uvs.degradations
                    if d.kind.startswith("uv_")]
    excluded_by_kind = {}
    excluded = 0
    # face_index -> chart source: uv0 bbox + provenance.
    chart_src = {}
    for tri in uvs.triangles:
        if tri.kind in EXCLUDED_KINDS:
            excluded += 1
            excluded_by_kind[tri.kind] = \
                excluded_by_kind.get(tri.kind, 0) + 1
            continue
        src = chart_src.get(tri.face_index)
        if src is None:
            src = chart_src[tri.face_index] = {
                "kind": tri.kind,
                "semantic_id": tri.semantic_id,
                "min": [min(p[k] for p in tri.uvs)
                        for k in range(2)],
                "max": [max(p[k] for p in tri.uvs)
                        for k in range(2)],
            }
        else:
            for k in range(2):
                src["min"][k] = min(
                    src["min"][k],
                    min(p[k] for p in tri.uvs))
                src["max"][k] = max(
                    src["max"][k],
                    max(p[k] for p in tri.uvs))

    # Deterministic packing order: tallest chart first.
    ordered = sorted(
        chart_src.items(),
        key=lambda item: (
            -(item[1]["max"][1] - item[1]["min"][1]),
            -(item[1]["max"][0] - item[1]["min"][0]),
            item[0]))

    def pack_at(density):
        sizes = [((src["max"][0] - src["min"][0]) * density,
                  (src["max"][1] - src["min"][1]) * density)
                 for _, src in ordered]
        packed = _shelf_pack(sizes, atlas_resolution,
                              padding_texels)
        if packed is None or packed[1] > atlas_resolution:
            return None
        return sizes, packed

    # Uniform density shrink until the shelves fit; target first.
    result = pack_at(target_texels_per_metre)
    if result is not None:
        achieved = target_texels_per_metre
    else:
        lo, hi = 0.0, target_texels_per_metre
        for _ in range(60):
            mid = (lo + hi) / 2.0
            if pack_at(mid) is not None:
                lo = mid
            else:
                hi = mid
        achieved = lo
        result = pack_at(achieved)
    sizes, (positions, packed_height) = result
    if achieved < target_texels_per_metre - 1e-9:
        degradations.append(Degradation(
            "lightmap_density_below_target", "lightmap:atlas",
            f"{len(ordered)} face chart(s) do not fit a "
            f"{atlas_resolution}x{atlas_resolution} atlas at "
            f"the target {target_texels_per_metre:g} "
            f"texels/metre with {padding_texels:g}-texel "
            f"padding; density shrunk uniformly to "
            f"{achieved:.2f} texels/metre so charts stay "
            "non-overlapping inside 0..1 — a larger atlas, "
            "per-element atlases, or merging coplanar charts "
            "is the S0/S1 decision, not made silently here"))

    charts = []
    chart_origin = {}
    subtexel = 0
    chart_area = 0.0
    for (face_index, src), (width, height), (px, py) in zip(
            ordered, sizes, positions):
        charts.append(LightmapChart(
            face_index=face_index, kind=src["kind"],
            semantic_id=src["semantic_id"],
            rect_texels=[px, py, width, height],
            width_m=src["max"][0] - src["min"][0],
            height_m=src["max"][1] - src["min"][1]))
        chart_origin[face_index] = (px, py, src["min"])
        chart_area += width * height
        if min(width, height) < 1.0:
            subtexel += 1
    if subtexel:
        degradations.append(Degradation(
            "lightmap_subtexel_charts", "lightmap:atlas",
            f"{subtexel} chart(s) are thinner than one texel "
            f"at the achieved {achieved:.2f} texels/metre; "
            "they cannot hold a light gradient and will bleed "
            "across seams despite padding — named, not "
            "inflated, because inflating would steal density "
            "from every other chart"))
    if excluded:
        named = ", ".join(
            f"{kind} {count}" for kind, count in
            sorted(excluded_by_kind.items()))
        degradations.append(Degradation(
            "lightmap_excluded_kinds", "lightmap:policy",
            f"{excluded} triangle(s) excluded from static "
            f"lightmapping by policy ({named}): door leaves "
            "are dynamic elements and glazing is translucent; "
            "they carry uv1=None, not a borrowed chart"))

    triangles = []
    uv0_pairs = set()
    uv01_pairs = set()
    # Split-vertex cost needs vertex indices, which TriangleUVs
    # does not carry; re-assemble (deterministic, same order).
    mesh = assemble_compiled_document(doc)
    for tri, tri_uv in zip(mesh.triangles, uvs.triangles):
        origin = chart_origin.get(tri.face_index)
        if origin is None:
            uv1 = None
        else:
            px, py, uv0_min = origin
            uv1 = [[(px + (p[0] - uv0_min[0]) * achieved)
                    / atlas_resolution,
                    (py + (p[1] - uv0_min[1]) * achieved)
                    / atlas_resolution]
                   for p in tri_uv.uvs]
        triangles.append(TriangleLightmapUVs(
            face_index=tri.face_index, kind=tri.kind,
            semantic_id=tri.semantic_id, uv1=uv1))
        for vertex, p0, p1 in zip(
                tri.vertices, tri_uv.uvs,
                uv1 if uv1 is not None else [None] * 3):
            key0 = (vertex, round(p0[0], 9), round(p0[1], 9))
            uv0_pairs.add(key0)
            uv01_pairs.add(key0 + (
                None if p1 is None else
                (round(p1[0], 9), round(p1[1], 9)),))
    return LightmapDerivation(
        refused=False,
        atlas_resolution=atlas_resolution,
        target_texels_per_metre=target_texels_per_metre,
        achieved_texels_per_metre=achieved,
        padding_texels=padding_texels,
        charts=charts,
        triangles=triangles,
        excluded_triangle_count=excluded,
        excluded_by_kind=excluded_by_kind,
        subtexel_chart_count=subtexel,
        chart_area_texels=chart_area,
        packed_area_texels=packed_height * atlas_resolution,
        uv0_split_vertex_count=len(uv0_pairs),
        uv01_split_vertex_count=len(uv01_pairs),
        degradations=degradations)
