"""Reference consumer mesh assembly v0 (increment 23, S0/S1 prep).

Increment 21 pinned what the UE PartiCore side checks on receipt
(``validate_compiled_document``) and increment 22 froze the input
corpus. This module pins the next step: what the consumer *builds*
from a valid document, written in Python first so S1 implements
against a tested contract instead of prose.

The assembly is deliberately mechanical — the thin compiler executes,
it does not re-derive design rules:

- validate first; an invalid document is refused by name and no
  partial mesh is produced (a half-built building rendered as if
  whole is the silent failure this project exists to prevent);
- each face polygon is fan-triangulated from its first vertex,
  winding preserved exactly as authored (whether UE's triangulator
  wants this winding is still the open S0 check — if S0 flips it,
  the flip happens once in ``parti.compiled``, not here and not
  per-builder in C++);
- every triangle carries its face's ``kind``, ``semantic_id`` and
  ``material_slot`` through, so selection / weathering / receipt
  keying survives triangulation;
- per-triangle unit normal (right-hand rule over the authored
  winding) and area are computed, never trusted from the document;
- triangles are grouped by material slot (the draw groups the UE
  side binds materials to) and by kind, with counts and areas that
  partition the whole — the summary the golden manifest now records
  per document, so S1 can prove its mesh matches this one.

Named, never hidden:

- a non-planar face (vertices off the Newell plane by more than
  ``PLANARITY_TOL_CM``): fan triangulation of a warped quad depends
  on the chosen diagonal, so the face is named with its deviation
  and still triangulated deterministically from vertex 0 — the
  consumer reports the warp instead of picking a diagonal silently;
- a degenerate fan triangle (collinear triple inside a face whose
  total area is fine): named and skipped, because a zero-area
  triangle has no normal and shipping one would poison shading;
- a face whose fan triangles' normals disagree with the face's
  Newell normal (concave or self-intersecting ring): named, since
  fan-from-vertex-0 is only sound for convex rings and the compiler
  promises boxes/facets — a disagreement means that promise broke.

Honest limits: no vertex welding beyond the document's own
deduplication, no smoothing groups / UVs / tangents / collision —
those are UE-side derivations S0/S1 decides, named here as absent
rather than implied. Nothing here has run inside Unreal; this is
the expected-output contract S1 verifies against.
"""
from __future__ import annotations

import math
from dataclasses import asdict, dataclass, field

from .compile import MATERIAL_SLOTS
from .compiled import validate_compiled_document
from .ir import Degradation

# A face vertex further than this from the face plane counts as
# warped. Compiled faces are boxes/facets and are exactly planar in
# the golden corpus (max deviation 0 cm); 0.01 cm only absorbs
# float round-trip noise, it does not forgive real warp.
PLANARITY_TOL_CM = 0.01

# Fan triangle with area at/below this (cm2) is degenerate: no
# usable normal. Same order as the document validator's face-area
# floor, applied per triangle instead of per polygon.
_MIN_TRIANGLE_AREA_CM2 = 1e-6


@dataclass
class ConsumerTriangle:
    """One fan triangle of one compiled face, provenance intact."""
    face_index: int
    kind: str
    semantic_id: str
    material_slot: int
    vertices: list          # 3 indices into the document vertices
    normal: list            # unit, right-hand rule, document frame
    area_m2: float


@dataclass
class ConsumerGroup:
    """Draw-group summary: one material slot, or one face kind."""
    key: str                # slot name or face kind
    triangle_count: int
    area_m2: float
    semantic_ids: list      # sorted, deduplicated


@dataclass
class ConsumerMesh:
    """What the consumer builds. ``triangles`` is empty and
    ``refused`` is True when validation failed — the degradations
    say why, by name, and no partial mesh exists to render."""
    refused: bool
    triangles: list = field(default_factory=list)
    by_material_slot: list = field(default_factory=list)
    by_kind: list = field(default_factory=list)
    total_area_m2: float = 0.0
    bbox_min_cm: list = field(default_factory=list)
    bbox_max_cm: list = field(default_factory=list)
    degradations: list = field(default_factory=list)

    def summary(self) -> dict:
        """JSON-serialisable expected-output summary (no triangle
        list): the numbers the golden manifest records and the UE
        consumer must reproduce from the same document."""
        return {
            "refused": self.refused,
            "triangle_count": len(self.triangles),
            "total_area_m2": round(self.total_area_m2, 6),
            "by_material_slot": [
                {"slot": g.key,
                 "triangle_count": g.triangle_count,
                 "area_m2": round(g.area_m2, 6)}
                for g in self.by_material_slot],
            "by_kind": [
                {"kind": g.key,
                 "triangle_count": g.triangle_count,
                 "area_m2": round(g.area_m2, 6)}
                for g in self.by_kind],
            "bbox_min_cm": list(self.bbox_min_cm),
            "bbox_max_cm": list(self.bbox_max_cm),
            "assembly_degradation_count": len(self.degradations),
        }

    def to_dict(self) -> dict:
        return asdict(self)


def _sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1],
            a[2] * b[0] - a[0] * b[2],
            a[0] * b[1] - a[1] * b[0])


def _newell(points):
    nx = ny = nz = 0.0
    for a, b in zip(points, points[1:] + points[:1]):
        nx += (a[1] - b[1]) * (a[2] + b[2])
        ny += (a[2] - b[2]) * (a[0] + b[0])
        nz += (a[0] - b[0]) * (a[1] + b[1])
    return (nx, ny, nz)


def assemble_compiled_document(doc) -> ConsumerMesh:
    """Build the reference mesh from a CompiledGeometry document
    (plain dict, as received over JSON). Mechanical only: validate,
    fan-triangulate preserving winding, compute normals/areas,
    group by slot and kind. Every defect is a named Degradation;
    an invalid document is refused whole."""
    findings = validate_compiled_document(doc)
    if findings:
        return ConsumerMesh(refused=True, degradations=findings)

    vertices = [tuple(v) for v in doc["vertices_cm"]]
    degradations = []
    triangles = []

    for face_index, face in enumerate(doc["faces"]):
        indices = face["vertices"]
        points = [vertices[j] for j in indices]
        where = (f"consumer:face[{face_index}]"
                 f":{face['semantic_id']}")

        # Planarity against the Newell plane through the centroid.
        newell = _newell(points)
        newell_len = math.sqrt(sum(c * c for c in newell))
        # Validator already refused degenerate faces, so len > 0.
        unit = tuple(c / newell_len for c in newell)
        centroid = tuple(
            sum(p[k] for p in points) / len(points) for k in range(3))
        deviation = max(
            abs(sum((p[k] - centroid[k]) * unit[k]
                    for k in range(3)))
            for p in points)
        if deviation > PLANARITY_TOL_CM:
            degradations.append(Degradation(
                "consumer_non_planar_face", where,
                f"face vertices deviate {deviation:.3f} cm from "
                f"the face plane (tolerance "
                f"{PLANARITY_TOL_CM} cm); fan diagonal from "
                "vertex 0 chosen deterministically, warp named "
                "instead of hidden"))

        for k in range(1, len(indices) - 1):
            tri_indices = [indices[0], indices[k], indices[k + 1]]
            a, b, c = (vertices[j] for j in tri_indices)
            cross = _cross(_sub(b, a), _sub(c, a))
            cross_len = math.sqrt(sum(x * x for x in cross))
            area_cm2 = cross_len / 2.0
            if area_cm2 <= _MIN_TRIANGLE_AREA_CM2:
                degradations.append(Degradation(
                    "consumer_degenerate_triangle", where,
                    f"fan triangle {tri_indices} has area "
                    f"{area_cm2:.3g} cm2 (collinear triple); "
                    "skipped — a zero-area triangle has no "
                    "normal to shade with"))
                continue
            normal = [x / cross_len for x in cross]
            if sum(normal[i] * unit[i] for i in range(3)) <= 0:
                degradations.append(Degradation(
                    "consumer_winding_disagreement", where,
                    f"fan triangle {tri_indices} normal opposes "
                    "the face Newell normal; ring is concave or "
                    "self-intersecting and fan-from-vertex-0 is "
                    "not sound for it — compiler promise broken, "
                    "named instead of rendered inside-out"))
            triangles.append(ConsumerTriangle(
                face_index=face_index,
                kind=face["kind"],
                semantic_id=face["semantic_id"],
                material_slot=face["material_slot"],
                vertices=tri_indices,
                normal=normal,
                area_m2=area_cm2 / 10000.0))

    def groups(key_of, name_of):
        buckets = {}
        for tri in triangles:
            key = key_of(tri)
            bucket = buckets.setdefault(key, {
                "count": 0, "area": 0.0, "ids": set()})
            bucket["count"] += 1
            bucket["area"] += tri.area_m2
            bucket["ids"].add(tri.semantic_id)
        return [ConsumerGroup(
                    key=name_of(key),
                    triangle_count=buckets[key]["count"],
                    area_m2=buckets[key]["area"],
                    semantic_ids=sorted(buckets[key]["ids"]))
                for key in sorted(buckets)]

    return ConsumerMesh(
        refused=False,
        triangles=triangles,
        by_material_slot=groups(
            lambda t: t.material_slot,
            lambda slot: MATERIAL_SLOTS[slot]),
        by_kind=groups(lambda t: t.kind, lambda kind: kind),
        total_area_m2=sum(t.area_m2 for t in triangles),
        bbox_min_cm=[min(v[k] for v in vertices) for k in range(3)]
        if vertices else [],
        bbox_max_cm=[max(v[k] for v in vertices) for k in range(3)]
        if vertices else [],
        degradations=degradations)
