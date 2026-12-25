"""Reference UV derivation v0 (increment 26, S0/S1 preparation).

Increments 23-25 pinned the triangles the consumer builds, made
them inspectable, and counted their topology. They all named the
same absence: no UVs. Materials cannot bind without them, so this
module pins the derivation S1 implements, in Python first, against
the golden corpus: world-scale box projection over the reference
assembly (increment 23).

The convention, stated because UVs carry no frame of their own:

- each triangle projects along its dominant normal axis (largest
  |component|, ties to the lowest axis index — deterministic);
- UVs are world metres (document cm / 100), so a 1 m texture tile
  is 1 m on the building and texel density is uniform by
  construction, not by per-face normalisation;
- u runs screen-right and v screen-up as seen from outside the
  face (walls: v is +z, texture upright; tops: v is north), so
  text on a texture reads correctly from outside. The table below
  is the whole convention; it is geometric, in the document frame
  ``ue_cm:x_east,y_south,z_up``.

Measured on the golden corpus (increment 26): every triangle is
axis-aligned (the corpus compiles flat roofs), so UV area equals
mesh area exactly on all four examples, and every signed UV area
is negative — with the geometric convention above in this
left-handed frame, authored winding is clockwise in UV space,
uniformly. If UE's tangent derivation wants the opposite, the
flip (negate v) happens here, once, like the winding flip in
``parti.compiled`` — it is an S0 check, named, not assumed.

Named instead of hidden:

- distortion: a triangle whose dominant-axis factor
  ``|n[dominant]|`` falls below ``DISTORTION_FLOOR`` (a sloped
  roof facet is the real case) gets its texture stretched by
  ``1/factor`` along the slope; counted, worst face named by
  provenance, aggregated into one degradation. Whether S1 gives
  roofs their own projection is the S0/S1 decision this informs;
- a degenerate UV triangle (zero UV area) is named per face —
  box projection cannot produce one from a non-degenerate
  triangle (factor >= 1/sqrt(3)), so its presence means the
  assembly promise broke upstream;
- UVs are per-corner: the same document vertex carries different
  UVs on differently-oriented faces, so the consumer must split
  vertices. ``split_vertex_count`` (distinct vertex+UV pairs) vs
  ``referenced_vertex_count`` states that cost in the summary —
  house 1466 split vertices from 460 referenced vertices — instead
  of S1 discovering it as a vertex-count surprise. Box-projection
  seams at element edges are inherent to the convention and are
  not repaired here.

A refused document derives nothing (``refused=True``, validation
findings carried through); assembly degradations are carried
through first. Nothing here has run inside Unreal; tangents are
derived from these UVs in increment 28 (parti/tangents.py);
smoothing groups stay a named UE-side gap.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from .compile import MATERIAL_SLOTS
from .consumer import assemble_compiled_document
from .ir import Degradation

# A triangle below this dominant-axis factor stretches its texture
# by more than ~11% along the slope and is named as distorted.
# Axis-aligned faces sit at exactly 1.0; a 30-degree roof facet at
# cos(30) = 0.866. The floor separates "box" from "slope", it does
# not forgive either.
DISTORTION_FLOOR = 0.9

# UV area at/below this (m2) is degenerate: no texture can map.
_MIN_UV_AREA_M2 = 1e-12

# (dominant axis, normal sign) -> (u axis, u sign, v axis, v sign),
# geometric screen-right/screen-up viewed from outside the face, in
# document axes (0=x_east, 1=y_south, 2=z_up). Walls keep v=+z so
# texture is upright; the top face takes v=north (-y).
_PROJECTION = {
    (0, 1): (1, -1, 2, 1),    # east wall: right is north
    (0, -1): (1, 1, 2, 1),    # west wall: right is south
    (1, 1): (0, 1, 2, 1),     # south wall: right is east
    (1, -1): (0, -1, 2, 1),   # north wall: right is west
    (2, 1): (0, 1, 1, -1),    # top: right east, up north
    (2, -1): (0, -1, 1, -1),  # underside: right west, up north
}

_PLANE_LABELS = {(0, 1): "+x", (0, -1): "-x", (1, 1): "+y",
                 (1, -1): "-y", (2, 1): "+z", (2, -1): "-z"}


@dataclass
class TriangleUVs:
    """Per-corner UVs for one assembly triangle, provenance intact.
    ``uvs`` aligns with the triangle's vertex order; ``factor`` is
    the dominant-axis |normal| component (1.0 = exact scale)."""
    face_index: int
    kind: str
    semantic_id: str
    material_slot: int
    plane: str              # "+x" .. "-z", the projection plane
    uvs: list               # 3 x [u, v] in world metres
    factor: float


@dataclass
class UVDerivation:
    """UVs for the reference mesh of one compiled document. Empty
    and ``refused`` True when validation refused the document —
    the degradations say why, by name."""
    refused: bool
    triangles: list = field(default_factory=list)
    referenced_vertex_count: int = 0
    split_vertex_count: int = 0
    exact_scale_triangle_count: int = 0
    distorted_triangle_count: int = 0
    degenerate_uv_count: int = 0
    worst_factor: float = 1.0
    uv_area_m2: float = 0.0
    mesh_area_m2: float = 0.0
    positive_signed_count: int = 0
    negative_signed_count: int = 0
    by_plane: dict = field(default_factory=dict)
    by_material_slot: list = field(default_factory=list)
    uv_min: list = field(default_factory=list)
    uv_max: list = field(default_factory=list)
    degradations: list = field(default_factory=list)

    def summary(self) -> dict:
        """JSON-serialisable UV summary: the numbers the golden
        manifest records and the UE consumer must recount from the
        same document before it binds a material."""
        return {
            "refused": self.refused,
            "triangle_count": len(self.triangles),
            "referenced_vertex_count":
                self.referenced_vertex_count,
            "split_vertex_count": self.split_vertex_count,
            "exact_scale_triangle_count":
                self.exact_scale_triangle_count,
            "distorted_triangle_count":
                self.distorted_triangle_count,
            "degenerate_uv_count": self.degenerate_uv_count,
            "worst_factor": round(self.worst_factor, 6),
            "uv_area_m2": round(self.uv_area_m2, 6),
            "mesh_area_m2": round(self.mesh_area_m2, 6),
            "positive_signed_count": self.positive_signed_count,
            "negative_signed_count": self.negative_signed_count,
            "by_plane": dict(sorted(self.by_plane.items())),
            "by_material_slot": [
                {"slot": slot, "uv_area_m2": round(area, 6)}
                for slot, area in self.by_material_slot],
            "uv_min": [round(v, 6) for v in self.uv_min],
            "uv_max": [round(v, 6) for v in self.uv_max],
            "uv_degradation_count": len(self.degradations),
        }


def derive_compiled_document_uvs(doc) -> UVDerivation:
    """Derive world-scale box-projection UVs for the reference
    mesh assembled from a CompiledGeometry document (plain dict,
    as received over JSON). Mechanical only: project, measure
    distortion, name every shortfall; repair nothing."""
    mesh = assemble_compiled_document(doc)
    if mesh.refused:
        return UVDerivation(refused=True,
                            degradations=list(mesh.degradations))

    vertices = doc["vertices_cm"]
    degradations = list(mesh.degradations)
    triangles = []
    split_pairs = set()
    referenced = set()
    by_plane = {}
    slot_uv_area = {}
    exact = distorted = degenerate = positive = negative = 0
    worst_factor = 1.0
    worst_tri = None
    uv_area_total = 0.0
    uv_min = [float("inf")] * 2
    uv_max = [float("-inf")] * 2

    for tri in mesh.triangles:
        normal = tri.normal
        dominant = max(range(3),
                       key=lambda k: (abs(normal[k]), -k))
        sign = 1 if normal[dominant] >= 0 else -1
        u_axis, u_sign, v_axis, v_sign = _PROJECTION[
            (dominant, sign)]
        factor = abs(normal[dominant])
        uvs = [[u_sign * vertices[j][u_axis] / 100.0,
                v_sign * vertices[j][v_axis] / 100.0]
               for j in tri.vertices]
        for j, uv in zip(tri.vertices, uvs):
            referenced.add(j)
            split_pairs.add((j, round(uv[0], 9), round(uv[1], 9)))
            for k in range(2):
                uv_min[k] = min(uv_min[k], uv[k])
                uv_max[k] = max(uv_max[k], uv[k])
        signed_area = (
            (uvs[1][0] - uvs[0][0]) * (uvs[2][1] - uvs[0][1])
            - (uvs[2][0] - uvs[0][0])
            * (uvs[1][1] - uvs[0][1])) / 2.0
        uv_area_total += abs(signed_area)
        slot = MATERIAL_SLOTS[tri.material_slot]
        slot_uv_area[slot] = (slot_uv_area.get(slot, 0.0)
                              + abs(signed_area))
        plane = _PLANE_LABELS[(dominant, sign)]
        by_plane[plane] = by_plane.get(plane, 0) + 1
        if signed_area > 0:
            positive += 1
        elif signed_area < 0:
            negative += 1
        if factor >= 1.0 - 1e-9:
            exact += 1
        if factor < DISTORTION_FLOOR:
            distorted += 1
        if abs(signed_area) <= _MIN_UV_AREA_M2:
            degenerate += 1
            degradations.append(Degradation(
                "uv_degenerate_triangle",
                f"uv:face[{tri.face_index}]:{tri.semantic_id}",
                "box projection produced a zero-area UV triangle "
                f"for {tri.kind} {tri.semantic_id}; projection "
                "cannot do this to a non-degenerate triangle, so "
                "the assembly promise broke upstream — named, "
                "not nudged"))
        if factor < worst_factor:
            worst_factor = factor
            worst_tri = tri
        triangles.append(TriangleUVs(
            face_index=tri.face_index, kind=tri.kind,
            semantic_id=tri.semantic_id,
            material_slot=tri.material_slot, plane=plane,
            uvs=uvs, factor=factor))

    if distorted:
        degradations.append(Degradation(
            "uv_projection_distortion", "uv:projection",
            f"{distorted} triangle(s) project below the "
            f"distortion floor {DISTORTION_FLOOR} (worst factor "
            f"{worst_factor:.3f} on face[{worst_tri.face_index}] "
            f"{worst_tri.kind} {worst_tri.semantic_id}, texture "
            f"stretched x{1.0 / worst_factor:.2f} along the "
            "slope); box projection is kept and the stretch "
            "named — a roof-specific projection is an S0/S1 "
            "decision, not made silently here"))

    return UVDerivation(
        refused=False,
        triangles=triangles,
        referenced_vertex_count=len(referenced),
        split_vertex_count=len(split_pairs),
        exact_scale_triangle_count=exact,
        distorted_triangle_count=distorted,
        degenerate_uv_count=degenerate,
        worst_factor=worst_factor if triangles else 1.0,
        uv_area_m2=uv_area_total,
        mesh_area_m2=mesh.total_area_m2,
        positive_signed_count=positive,
        negative_signed_count=negative,
        by_plane=by_plane,
        by_material_slot=sorted(slot_uv_area.items()),
        uv_min=uv_min if triangles else [],
        uv_max=uv_max if triangles else [],
        degradations=degradations)
