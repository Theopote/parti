"""Reference tangent derivation v0 (increment 28, S0/S1 prep).

Increment 26 pinned the UVs materials bind with and increment 27
carried them into the OBJ export; both named the same remaining
absence: tangents. A normal map cannot shade without a tangent
frame, and the frame's handedness is exactly where a left-handed
document frame (``ue_cm:x_east,y_south,z_up``) silently mirrors
normal detail if the consumer assumes instead of recounts. This
module pins the derivation S1 implements, in Python first, against
the golden corpus.

The convention, stated because a tangent carries no frame of its
own:

- per assembly triangle, from its positions (document metres) and
  its increment-26 UVs: ``T_raw = dP/du``, ``B_raw = dP/dv`` by the
  standard UV-gradient inverse; the stored tangent is ``T_raw``
  orthogonalised against the triangle normal (Gram-Schmidt) and
  normalised — the unit tangent UE stores as ``FVector4`` xyz;
- handedness ``w`` is the sign of ``dot(cross(N, T), B_raw)``, so
  the consumer reconstructs ``B = cross(N, T) * w`` (UE's ``w``).
  It is measured per triangle, never assumed global.

Measured on the golden corpus (increment 28): ``w`` is -1 on every
triangle of all four examples — the tangent-frame face of the
uniformly negative signed UV area of increment 26. If S0 flips v,
``w`` flips with it, here, once; a consumer hard-coding ``w = +1``
would mirror every normal map on this corpus. ``|T_raw|`` and
``|B_raw|`` are exactly 1.0 (world-metre UVs on axis-aligned
faces) and T/B shear is exactly 0, so the stored unit tangent
loses nothing on the corpus. The full render-vertex split cost
(distinct vertex+UV+normal+tangent+w) exceeds the UV-only split
of increment 26 by only 6-14 vertices per example (house
1472 vs 1466): the UV plane already separates almost every
orientation, so tangents arrive nearly free — counted here
instead of surprising S1.

Named instead of hidden:

- anisotropy: where ``|T_raw|`` or ``|B_raw|`` leaves the exact
  scale (a sloped roof facet: ``|B_raw| = 1.155`` at 30 degrees,
  the tangent-frame face of increment 26's projection
  distortion), the unit tangent plus reconstructed unit bitangent
  cannot represent the true UV gradient — normal-map detail
  stretches along the slope. Counted, worst face named,
  aggregated into one degradation; not silently normalised away.
- shear: T/B angle deviating from 90 degrees beyond
  ``SHEAR_TOL_DEG`` (box projection cannot shear an axis-aligned
  or singly-sloped face, so shear means the UV promise broke
  upstream) — counted, worst named.
- a degenerate UV triangle (zero UV determinant) has no tangent:
  named per face, ``tangent`` is None and ``w`` is 0 — no
  arbitrary orthogonal fallback is invented for the consumer to
  shade with.
- mixed handedness, if it ever occurs, is named: per-vertex ``w``
  is then load-bearing and no global sign may be assumed.

A refused document derives nothing (``refused=True``, findings
carried through); UV/assembly degradations are carried through
first. Nothing here has run inside Unreal; smoothing groups and
collision stay named UE-side gaps.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from .consumer import assemble_compiled_document
from .ir import Degradation
from .uv import derive_compiled_document_uvs

# UV determinant (2x signed UV area, m2) at/below this has no
# usable gradient inverse. Matches the UV layer's degenerate
# floor order; box projection cannot produce it from a
# non-degenerate triangle.
_MIN_UV_DETERMINANT_M2 = 1e-12

# Raw tangent/bitangent scale outside [1/1.111..., 1.111...] —
# the reciprocal band of increment 26's 0.9 distortion floor —
# counts as anisotropic: the reconstructed unit frame then
# misrepresents the UV gradient by more than ~11%.
SCALE_FLOOR = 0.9

# T/B angle this far from 90 degrees counts as shear. Exact
# box-projection faces sit at 0.0; this only absorbs float noise.
SHEAR_TOL_DEG = 0.01


@dataclass
class TriangleTangent:
    """Tangent frame for one assembly triangle, provenance intact.
    ``tangent`` is unit and orthogonal to the triangle normal, or
    None when the UV triangle is degenerate (then ``handedness``
    is 0). ``tangent_scale``/``bitangent_scale`` are the raw
    |dP/du|/|dP/dv| before normalisation — 1.0 is exact world
    scale; ``shear_deg`` is the T/B angle's deviation from 90."""
    face_index: int
    kind: str
    semantic_id: str
    material_slot: int
    tangent: list           # unit [x, y, z] or None
    handedness: int         # +1 / -1, or 0 when degenerate
    tangent_scale: float
    bitangent_scale: float
    shear_deg: float


@dataclass
class TangentDerivation:
    """Tangents for the reference mesh of one compiled document.
    Empty and ``refused`` True when validation refused the
    document — the degradations say why, by name."""
    refused: bool
    triangles: list = field(default_factory=list)
    derived_count: int = 0
    degenerate_count: int = 0
    positive_handedness_count: int = 0
    negative_handedness_count: int = 0
    anisotropic_count: int = 0
    sheared_count: int = 0
    min_tangent_scale: float = 1.0
    max_tangent_scale: float = 1.0
    min_bitangent_scale: float = 1.0
    max_bitangent_scale: float = 1.0
    max_shear_deg: float = 0.0
    max_normal_dot: float = 0.0
    uv_split_vertex_count: int = 0
    full_split_vertex_count: int = 0
    degradations: list = field(default_factory=list)

    def summary(self) -> dict:
        """JSON-serialisable tangent summary: the numbers the
        golden manifest records and the UE consumer must recount
        from the same document before it shades a normal map."""
        return {
            "refused": self.refused,
            "triangle_count": len(self.triangles),
            "derived_count": self.derived_count,
            "degenerate_count": self.degenerate_count,
            "positive_handedness_count":
                self.positive_handedness_count,
            "negative_handedness_count":
                self.negative_handedness_count,
            "anisotropic_count": self.anisotropic_count,
            "sheared_count": self.sheared_count,
            "min_tangent_scale": round(self.min_tangent_scale, 6),
            "max_tangent_scale": round(self.max_tangent_scale, 6),
            "min_bitangent_scale":
                round(self.min_bitangent_scale, 6),
            "max_bitangent_scale":
                round(self.max_bitangent_scale, 6),
            "max_shear_deg": round(self.max_shear_deg, 6),
            "max_normal_dot": round(self.max_normal_dot, 6),
            "uv_split_vertex_count": self.uv_split_vertex_count,
            "full_split_vertex_count": self.full_split_vertex_count,
            "tangent_degradation_count": len(self.degradations),
        }


def _sub(a, b):
    return [a[k] - b[k] for k in range(3)]


def _cross(a, b):
    return [a[1] * b[2] - a[2] * b[1],
            a[2] * b[0] - a[0] * b[2],
            a[0] * b[1] - a[1] * b[0]]


def _dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def derive_compiled_document_tangents(doc) -> TangentDerivation:
    """Derive per-triangle tangent frames for the reference mesh
    assembled from a CompiledGeometry document (plain dict, as
    received over JSON), from the increment-26 UVs. Mechanical
    only: invert the UV gradient, orthogonalise, measure scale /
    shear / handedness, name every shortfall; repair nothing."""
    mesh = assemble_compiled_document(doc)
    if mesh.refused:
        return TangentDerivation(
            refused=True, degradations=list(mesh.degradations))
    uvs = derive_compiled_document_uvs(doc)
    degradations = list(uvs.degradations)
    vertices_m = [[c / 100.0 for c in v]
                  for v in doc["vertices_cm"]]

    triangles = []
    derived = degenerate = positive = negative = 0
    anisotropic = sheared = 0
    min_t = min_b = float("inf")
    max_t = max_b = 0.0
    max_shear = 0.0
    max_normal_dot = 0.0
    worst_aniso = None      # (deviation, triangle, t_scale, b_scale)
    worst_shear = None      # (shear_deg, triangle)
    full_split = set()

    for tri, tuv in zip(mesh.triangles, uvs.triangles):
        p = [vertices_m[j] for j in tri.vertices]
        u = tuv.uvs
        e1, e2 = _sub(p[1], p[0]), _sub(p[2], p[0])
        d1 = [u[1][k] - u[0][k] for k in range(2)]
        d2 = [u[2][k] - u[0][k] for k in range(2)]
        det = d1[0] * d2[1] - d2[0] * d1[1]
        if abs(det) <= _MIN_UV_DETERMINANT_M2:
            degenerate += 1
            degradations.append(Degradation(
                "tangent_degenerate_uv",
                f"tangent:face[{tri.face_index}]:{tri.semantic_id}",
                "zero UV determinant: no tangent frame exists for "
                f"{tri.kind} {tri.semantic_id}; tangent is None "
                "and handedness 0 — no arbitrary orthogonal "
                "fallback invented for the consumer to shade "
                "with"))
            triangles.append(TriangleTangent(
                face_index=tri.face_index, kind=tri.kind,
                semantic_id=tri.semantic_id,
                material_slot=tri.material_slot, tangent=None,
                handedness=0, tangent_scale=0.0,
                bitangent_scale=0.0, shear_deg=0.0))
            continue
        t_raw = [(e1[k] * d2[1] - e2[k] * d1[1]) / det
                 for k in range(3)]
        b_raw = [(e2[k] * d1[0] - e1[k] * d2[0]) / det
                 for k in range(3)]
        t_scale = math.sqrt(_dot(t_raw, t_raw))
        b_scale = math.sqrt(_dot(b_raw, b_raw))
        cosang = max(-1.0, min(1.0, _dot(t_raw, b_raw)
                               / (t_scale * b_scale)))
        shear = abs(math.degrees(math.acos(cosang)) - 90.0)
        normal = tri.normal
        d = _dot(normal, t_raw)
        ortho = [t_raw[k] - d * normal[k] for k in range(3)]
        ortho_len = math.sqrt(_dot(ortho, ortho))
        if ortho_len <= 1e-12:
            degenerate += 1
            degradations.append(Degradation(
                "tangent_parallel_normal",
                f"tangent:face[{tri.face_index}]:{tri.semantic_id}",
                "UV gradient dP/du is parallel to the triangle "
                f"normal on {tri.kind} {tri.semantic_id}; no "
                "orthogonal tangent exists — named, not "
                "substituted"))
            triangles.append(TriangleTangent(
                face_index=tri.face_index, kind=tri.kind,
                semantic_id=tri.semantic_id,
                material_slot=tri.material_slot, tangent=None,
                handedness=0, tangent_scale=t_scale,
                bitangent_scale=b_scale, shear_deg=shear))
            continue
        tangent = [c / ortho_len for c in ortho]
        handedness = (1 if _dot(_cross(normal, tangent), b_raw) >= 0
                      else -1)
        derived += 1
        if handedness > 0:
            positive += 1
        else:
            negative += 1
        min_t, max_t = min(min_t, t_scale), max(max_t, t_scale)
        min_b, max_b = min(min_b, b_scale), max(max_b, b_scale)
        max_shear = max(max_shear, shear)
        max_normal_dot = max(max_normal_dot,
                             abs(_dot(normal, tangent)))
        deviation = max(t_scale, b_scale, 1.0 / min(t_scale, b_scale))
        if deviation > 1.0 / SCALE_FLOOR:
            anisotropic += 1
            if worst_aniso is None or deviation > worst_aniso[0]:
                worst_aniso = (deviation, tri, t_scale, b_scale)
        if shear > SHEAR_TOL_DEG:
            sheared += 1
            if worst_shear is None or shear > worst_shear[0]:
                worst_shear = (shear, tri)
        for j, uv in zip(tri.vertices, u):
            full_split.add((
                j, round(uv[0], 9), round(uv[1], 9),
                tuple(round(c, 9) for c in normal),
                tuple(round(c, 9) for c in tangent), handedness))
        triangles.append(TriangleTangent(
            face_index=tri.face_index, kind=tri.kind,
            semantic_id=tri.semantic_id,
            material_slot=tri.material_slot, tangent=tangent,
            handedness=handedness, tangent_scale=t_scale,
            bitangent_scale=b_scale, shear_deg=shear))

    if anisotropic:
        deviation, tri, t_scale, b_scale = worst_aniso
        degradations.append(Degradation(
            "tangent_scale_anisotropy", "tangent:anisotropy",
            f"{anisotropic} triangle(s) have raw tangent/"
            f"bitangent scale outside the exact band (worst "
            f"|dP/du| {t_scale:.3f}, |dP/dv| {b_scale:.3f} on "
            f"face[{tri.face_index}] {tri.kind} "
            f"{tri.semantic_id}); the stored unit tangent plus "
            "reconstructed unit bitangent cannot represent that "
            "UV gradient, so normal-map detail stretches along "
            "the slope — named, not normalised away; a "
            "roof-specific projection is the S0/S1 decision "
            "this informs"))
    if sheared:
        shear, tri = worst_shear
        degradations.append(Degradation(
            "tangent_shear", "tangent:shear",
            f"{sheared} triangle(s) have T/B shear beyond "
            f"{SHEAR_TOL_DEG} degrees (worst {shear:.3f} on "
            f"face[{tri.face_index}] {tri.kind} "
            f"{tri.semantic_id}); box projection cannot shear "
            "these faces, so the UV promise broke upstream — "
            "named, not orthogonalised into silence"))
    if positive and negative:
        degradations.append(Degradation(
            "tangent_mixed_handedness", "tangent:handedness",
            f"handedness is mixed ({positive} positive, "
            f"{negative} negative): per-vertex w is load-bearing "
            "and no global sign may be assumed by the consumer"))

    return TangentDerivation(
        refused=False,
        triangles=triangles,
        derived_count=derived,
        degenerate_count=degenerate,
        positive_handedness_count=positive,
        negative_handedness_count=negative,
        anisotropic_count=anisotropic,
        sheared_count=sheared,
        min_tangent_scale=min_t if derived else 1.0,
        max_tangent_scale=max_t if derived else 1.0,
        min_bitangent_scale=min_b if derived else 1.0,
        max_bitangent_scale=max_b if derived else 1.0,
        max_shear_deg=max_shear,
        max_normal_dot=max_normal_dot,
        uv_split_vertex_count=uvs.split_vertex_count,
        full_split_vertex_count=len(full_split),
        degradations=degradations)
