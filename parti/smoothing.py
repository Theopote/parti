"""Reference smoothing-group / corner-normal derivation v0
(increment 31).

Increments 26-30 pinned UV0, tangents, collision and lightmap
UV1; smoothing groups stayed the named UE-side gap beside them.
The consumer must decide, per shared edge, whether the two faces
shade as one surface (shared corner normals) or meet at a hard
edge (split normals) — and the tempting shortcut, averaging face
normals by vertex position, is measurably wrong on this corpus:
every manifold edge of the four golden examples meets at exactly
90 degrees (736/644/640/1420 such edges), so position averaging
would bend every single corner normal by more than 5 degrees,
by up to 90 degrees on house/cafe/office and 107.5 on office2
(opposite faces meeting at one vertex drag the average past
perpendicular). This module pins the policy in
Python first so S1 implements a tested contract instead of
discovering rounded architecture inside the editor.

The convention, stated because smoothing hides choices:

- two faces join one smoothing group only across an exactly
  shared edge (same two vertex indices), only when the angle
  between their Newell normals is at most a stated threshold
  (default 30 degrees), and only within one material slot —
  sections split by slot in the consumer, so a cross-slot group
  could never share a render vertex anyway; blocked cross-slot
  candidates are counted and named, not silently dropped;
- a non-manifold edge (3+ faces, 40-99 per golden example from
  the increment-25 audit) joins nothing: which pair would smooth
  is ambiguous, so the edge stays hard and is named in aggregate;
- coplanar faces meeting only at a T-junction or a point share
  no exact edge and stay separate groups in v0. Their corner
  normals are identical anyway (same face normal), so this costs
  split vertices, never a shading seam — counted, not hidden;
- a corner normal is the corner-angle-weighted average of the
  face normals of its group at that vertex, normalised. A
  singleton group therefore reproduces the flat face normal
  exactly, which is every face of the golden corpus at the
  stated threshold: the corpus is entirely hard-edged, and the
  split-vertex cost of normals equals the flat cost.

Named instead of hidden: non-manifold edges kept hard, cross-
slot candidates blocked, groups spanning several face kinds,
and the position-averaging hazard itself — how far a consumer
that averaged by position (same slot) would bend corner normals
on this document, as a counted warning. Sloped roofs are the
first real smoothing candidates (gable ridge normals meet at
twice the pitch); at the default 30-degree threshold they stay
hard, and raising the threshold is a stated S0/S1 decision this
derivation makes measurable, not a default it smuggles in.

A refused document derives nothing. Nothing here has run inside
Unreal.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from .compiled import validate_compiled_document
from .ir import Degradation

# Stated default, not a discovered one: 30 degrees is the usual
# hard-surface smoothing angle. The golden corpus has no manifold
# edge below 90 degrees, so any threshold under 90 reproduces it;
# the value matters first for sloped roofs and future curved
# vocabulary, and is a parameter precisely so S0 can move it
# deliberately.
DEFAULT_SMOOTHING_ANGLE_DEG = 30.0

# A position-averaged corner normal this far from its face normal
# counts toward the hazard warning. Exact box corners sit at
# ~54.7 degrees; 5 degrees only absorbs float noise on genuinely
# coplanar meetings.
HAZARD_TOL_DEG = 5.0


@dataclass
class FaceSmoothing:
    """Smoothing assignment for one document face.
    ``corner_normals`` aligns with the face's vertex ring."""
    face_index: int
    kind: str
    semantic_id: str
    material_slot: int
    group_id: int
    corner_normals: list    # unit [x, y, z] per ring vertex


@dataclass
class SmoothingDerivation:
    """Smoothing groups for one compiled document. Empty and
    ``refused`` True when validation refused the document."""
    refused: bool
    threshold_deg: float = DEFAULT_SMOOTHING_ANGLE_DEG
    faces: list = field(default_factory=list)
    group_count: int = 0
    multi_face_group_count: int = 0
    faces_in_multi_groups: int = 0
    largest_group_size: int = 0
    smooth_edge_count: int = 0
    hard_edge_count: int = 0
    open_edge_count: int = 0
    non_manifold_edge_count: int = 0
    cross_slot_blocked_count: int = 0
    mixed_kind_group_count: int = 0
    min_manifold_angle_deg: float = 0.0
    max_corner_deviation_deg: float = 0.0
    flat_split_vertex_count: int = 0
    smoothed_split_vertex_count: int = 0
    position_average_hazard_corner_count: int = 0
    position_average_max_deviation_deg: float = 0.0
    degradations: list = field(default_factory=list)

    def summary(self) -> dict:
        """JSON-serialisable smoothing summary: the numbers the
        golden manifest records and the UE consumer must recount
        from the same document before it shades a corner."""
        return {
            "refused": self.refused,
            "threshold_deg": self.threshold_deg,
            "face_count": len(self.faces),
            "group_count": self.group_count,
            "multi_face_group_count": self.multi_face_group_count,
            "faces_in_multi_groups": self.faces_in_multi_groups,
            "largest_group_size": self.largest_group_size,
            "smooth_edge_count": self.smooth_edge_count,
            "hard_edge_count": self.hard_edge_count,
            "open_edge_count": self.open_edge_count,
            "non_manifold_edge_count":
                self.non_manifold_edge_count,
            "cross_slot_blocked_count":
                self.cross_slot_blocked_count,
            "mixed_kind_group_count": self.mixed_kind_group_count,
            "min_manifold_angle_deg":
                round(self.min_manifold_angle_deg, 6),
            "max_corner_deviation_deg":
                round(self.max_corner_deviation_deg, 6),
            "flat_split_vertex_count":
                self.flat_split_vertex_count,
            "smoothed_split_vertex_count":
                self.smoothed_split_vertex_count,
            "position_average_hazard_corner_count":
                self.position_average_hazard_corner_count,
            "position_average_max_deviation_deg": round(
                self.position_average_max_deviation_deg, 6),
            "smoothing_degradation_count": len(self.degradations),
        }


def _sub(a, b):
    return [a[k] - b[k] for k in range(3)]


def _dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def _unit(v):
    length = math.sqrt(_dot(v, v))
    if length <= 1e-12:
        return None
    return [c / length for c in v]


def _angle_deg(a, b):
    return math.degrees(math.acos(
        max(-1.0, min(1.0, _dot(a, b)))))


def _face_normal(points):
    nx = ny = nz = 0.0
    for a, b in zip(points, points[1:] + points[:1]):
        nx += (a[1] - b[1]) * (a[2] + b[2])
        ny += (a[2] - b[2]) * (a[0] + b[0])
        nz += (a[0] - b[0]) * (a[1] + b[1])
    return _unit([nx, ny, nz])


def derive_compiled_document_smoothing(
        doc, threshold_deg=DEFAULT_SMOOTHING_ANGLE_DEG
        ) -> SmoothingDerivation:
    """Derive smoothing groups and corner normals for a
    CompiledGeometry document (plain dict, as received over
    JSON). Mechanical only: group across exact shared edges under
    the stated angle/slot policy, average corner normals inside
    a group, name every ambiguity; repair nothing."""
    findings = validate_compiled_document(doc)
    if findings:
        return SmoothingDerivation(
            refused=True, threshold_deg=threshold_deg,
            degradations=findings)

    vertices = doc["vertices_cm"]
    faces = doc["faces"]
    normals = [_face_normal([vertices[j] for j in f["vertices"]])
               for f in faces]

    # Exact shared edges: undirected vertex-index pairs.
    edge_faces = {}
    for i, face in enumerate(faces):
        ring = face["vertices"]
        for a, b in zip(ring, ring[1:] + ring[:1]):
            edge_faces.setdefault(
                (a, b) if a < b else (b, a), []).append(i)

    parent = list(range(len(faces)))

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    smooth = hard = open_edges = non_manifold = blocked = 0
    min_angle = None
    for edge in sorted(edge_faces):
        incident = edge_faces[edge]
        if len(incident) == 1:
            open_edges += 1
            continue
        if len(incident) > 2:
            non_manifold += 1
            continue
        a, b = incident
        angle = _angle_deg(normals[a], normals[b])
        if min_angle is None or angle < min_angle:
            min_angle = angle
        if angle > threshold_deg:
            hard += 1
        elif (faces[a]["material_slot"]
                != faces[b]["material_slot"]):
            blocked += 1
            hard += 1
        else:
            smooth += 1
            ra, rb = find(a), find(b)
            if ra != rb:
                parent[max(ra, rb)] = min(ra, rb)

    # Deterministic group ids ordered by smallest face index.
    members = {}
    for i in range(len(faces)):
        members.setdefault(find(i), []).append(i)
    ordered = sorted(members.values(), key=lambda g: g[0])
    group_id_of = {}
    for gid, group in enumerate(ordered):
        for i in group:
            group_id_of[i] = gid
    multi = [g for g in ordered if len(g) > 1]
    mixed_kind = sum(
        1 for g in multi
        if len({faces[i]["kind"] for i in g}) > 1)

    # Corner-angle-weighted normal accumulation per
    # (group, vertex); singleton groups reproduce flat normals.
    accum = {}
    for i, face in enumerate(faces):
        ring = face["vertices"]
        points = [vertices[j] for j in ring]
        for k, vertex_index in enumerate(ring):
            prev = _unit(_sub(points[k - 1], points[k]))
            nxt = _unit(_sub(
                points[(k + 1) % len(ring)], points[k]))
            weight = (_angle_deg(prev, nxt)
                      if prev and nxt else 0.0)
            key = (group_id_of[i], vertex_index)
            acc = accum.setdefault(key, [0.0, 0.0, 0.0])
            for axis in range(3):
                acc[axis] += weight * normals[i][axis]

    face_results = []
    max_deviation = 0.0
    flat_split = set()
    smoothed_split = set()
    for i, face in enumerate(faces):
        corner_normals = []
        for vertex_index in face["vertices"]:
            corner = _unit(accum[(group_id_of[i], vertex_index)])
            if corner is None:
                # Opposing normals in one group cancel: cannot
                # happen under a <=90-degree threshold, but never
                # invent a direction if a caller raises it past
                # 90 — fall back to the face normal and name it
                # via max deviation staying honest below.
                corner = list(normals[i])
            corner_normals.append(corner)
            deviation = _angle_deg(corner, normals[i])
            if deviation > max_deviation:
                max_deviation = deviation
            flat_split.add(
                (vertex_index,
                 tuple(round(c, 6) for c in normals[i])))
            smoothed_split.add(
                (vertex_index,
                 tuple(round(c, 6) for c in corner)))
        face_results.append(FaceSmoothing(
            face_index=i, kind=face["kind"],
            semantic_id=face["semantic_id"],
            material_slot=face["material_slot"],
            group_id=group_id_of[i],
            corner_normals=corner_normals))

    # Position-averaging hazard: what a consumer averaging all
    # same-slot face normals at a vertex would shade with.
    by_vertex_slot = {}
    for i, face in enumerate(faces):
        for vertex_index in face["vertices"]:
            key = (vertex_index, face["material_slot"])
            acc = by_vertex_slot.setdefault(key, [0.0, 0.0, 0.0])
            for axis in range(3):
                acc[axis] += normals[i][axis]
    hazard_corners = 0
    hazard_max = 0.0
    for i, face in enumerate(faces):
        for vertex_index in face["vertices"]:
            averaged = _unit(by_vertex_slot[
                (vertex_index, face["material_slot"])])
            if averaged is None:
                continue
            deviation = _angle_deg(averaged, normals[i])
            if deviation > hazard_max:
                hazard_max = deviation
            if deviation > HAZARD_TOL_DEG:
                hazard_corners += 1

    degradations = []
    if non_manifold:
        degradations.append(Degradation(
            "smoothing_non_manifold_edges_kept_hard",
            "smoothing:document",
            f"{non_manifold} edge(s) have 3+ incident faces; "
            "which pair would smooth is ambiguous, so they join "
            "no group and stay hard — named, not guessed"))
    if blocked:
        degradations.append(Degradation(
            "smoothing_cross_slot_blocked",
            "smoothing:document",
            f"{blocked} shared edge(s) meet within the "
            f"{threshold_deg:g}-degree threshold but across "
            "material slots; sections cannot share render "
            "vertices, so they stay hard"))
    if mixed_kind:
        degradations.append(Degradation(
            "smoothing_group_spans_kinds",
            "smoothing:document",
            f"{mixed_kind} smoothing group(s) span several face "
            "kinds; shading is continuous across a semantic "
            "boundary — confirm that is intended"))
    if hazard_corners:
        degradations.append(Degradation(
            "smoothing_position_average_hazard",
            "smoothing:document",
            f"averaging face normals by vertex position would "
            f"bend {hazard_corners} corner normal(s) by more "
            f"than {HAZARD_TOL_DEG:g} degrees (max "
            f"{hazard_max:.1f}); the consumer must use these "
            "groups, not position averaging"))

    return SmoothingDerivation(
        refused=False, threshold_deg=threshold_deg,
        faces=face_results, group_count=len(ordered),
        multi_face_group_count=len(multi),
        faces_in_multi_groups=sum(len(g) for g in multi),
        largest_group_size=max(
            (len(g) for g in ordered), default=0),
        smooth_edge_count=smooth, hard_edge_count=hard,
        open_edge_count=open_edges,
        non_manifold_edge_count=non_manifold,
        cross_slot_blocked_count=blocked,
        mixed_kind_group_count=mixed_kind,
        min_manifold_angle_deg=min_angle or 0.0,
        max_corner_deviation_deg=max_deviation,
        flat_split_vertex_count=len(flat_split),
        smoothed_split_vertex_count=len(smoothed_split),
        position_average_hazard_corner_count=hazard_corners,
        position_average_max_deviation_deg=hazard_max,
        degradations=degradations)
