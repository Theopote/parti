"""Reference collision-proxy derivation v0 (increment 29, S0/S1 prep).

Increments 23-28 pinned what the consumer builds, audits, UVs and
tangents; each named the same remaining absence beside smoothing
groups: collision. A walkable ArchViz building cannot collide
against the render mesh by assumption, and the obvious shortcut is
measurably wrong: one AABB per edge-connected component (increment
25's components) seals every opening the compiler cut — on the
golden corpus the component AABBs total 90.1 m3 against 84.8 m3 of
actual solid for the house, and the difference is exactly the
doorways and window openings a visitor must pass or see through.
This module pins the derivation S1 implements, in Python first:
collision boxes are an exact decomposition of the *solid volume*,
so openings stay open by construction, not by exception list.

The derivation, mechanical over the document faces:

- a refused document derives nothing (``refused=True``, the
  validation findings carried through); assembly degradations are
  carried through first, never dropped at this boundary;
- static solids are the axis-aligned rectangular faces of every
  kind except the door leaves (policy below). Inside/outside is
  decided by winding-number sweep along +x per (y, z) coordinate-
  compression row, so overlapping box elements (wall/slab/partition
  interfaces) union correctly instead of cancelling by parity;
  the inside intervals are merged across rows into maximal boxes,
  pairwise disjoint, whose volumes sum to the union solid volume;
- door leaves (``door_leaf`` / ``interior_door_leaf``) are
  excluded from static collision and named, counted by leaf: a
  static leaf would make the building unenterable, so leaves are
  the consumer's dynamic/openable elements, and this derivation
  says so instead of silently including or dropping them;
- glazing stays static: a window pane blocks passage even though
  it passes light, and the tests pin a glazing centre inside a
  collision box beside a doorway centre outside every box;
- a non-axis-aligned face (sloped roof facet, gable triangle) has
  no box-solid behind it in the document — the compiler emits
  those as single surfaces — so it is excluded and named by kind
  with counts: there is no collision above the eaves in v0, and
  inventing a sloped proxy here would be a design decision S0
  makes with Unreal present, not a silent default;
- a non-rectangular axis-aligned face, and a sweep row whose
  winding never returns to zero (an open solid), are likewise
  named and contribute no box: partial collision is reported,
  never papered over with a guessed extent.

Measured on the golden corpus (increment 29): house 71 boxes /
81.59 m3, cafe 65 / 87.39, office 61 / 90.56, office2 180 /
150.77, every box pairwise disjoint and the volumes exact unions
of the static solids. The golden manifest records the summary, so
S1 recounts its collision against expected output. Nothing here
has run inside Unreal; smoothing groups stay a named UE-side gap,
and whether UE wants these as simple-collision boxes on one actor
or per-element components is the S0/S1 decision this informs.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from .consumer import assemble_compiled_document
from .ir import Degradation

# Kinds excluded from static collision by stated policy (see module
# docstring): leaves are dynamic/openable consumer elements.
DYNAMIC_KINDS = frozenset({"door_leaf", "interior_door_leaf"})

_EPS_M = 1e-9


@dataclass
class CollisionBox:
    """One static collision box, document frame metres
    (x east, y south, z up — the document's own axes, cm / 100).
    Boxes in one derivation are pairwise disjoint."""
    min_m: list
    max_m: list

    @property
    def volume_m3(self) -> float:
        volume = 1.0
        for k in range(3):
            volume *= self.max_m[k] - self.min_m[k]
        return volume

    def contains(self, point_m) -> bool:
        """Strict interior test: a point on a face is contact,
        not penetration, so boundary points are not contained."""
        return all(self.min_m[k] < point_m[k] < self.max_m[k]
                   for k in range(3))


@dataclass
class CollisionDerivation:
    """Static collision boxes for one compiled document. Empty and
    ``refused`` True when validation refused the document — the
    degradations say why, by name."""
    refused: bool
    boxes: list = field(default_factory=list)
    total_volume_m3: float = 0.0
    included_face_count: int = 0
    dynamic_leaf_count: int = 0
    non_axis_face_count: int = 0
    non_rectangular_face_count: int = 0
    open_row_count: int = 0
    degradations: list = field(default_factory=list)

    def summary(self) -> dict:
        """JSON-serialisable collision summary: the numbers the
        golden manifest records and the UE consumer must recount
        from the same document before a visitor walks into it."""
        return {
            "refused": self.refused,
            "box_count": len(self.boxes),
            "total_volume_m3": round(self.total_volume_m3, 6),
            "included_face_count": self.included_face_count,
            "dynamic_leaf_count": self.dynamic_leaf_count,
            "non_axis_face_count": self.non_axis_face_count,
            "non_rectangular_face_count":
                self.non_rectangular_face_count,
            "open_row_count": self.open_row_count,
            "collision_degradation_count": len(self.degradations),
        }


def _newell_x(points) -> float:
    total = 0.0
    for i in range(len(points)):
        a, b = points[i], points[(i + 1) % len(points)]
        total += (a[1] - b[1]) * (a[2] + b[2])
    return total


def _merge_boxes(cells, coords):
    """Merge [x0, x1, yi0, yi1, zi0, zi1] cells across y, z and x
    until stable. Deterministic: groups keyed by the fixed axes,
    runs merged in index order; the result is sorted by
    (z, y, x) minima so equal documents derive equal box lists."""
    def merge(cells, axis):
        # axis selects the (lo, hi) index pair: 0=x values,
        # 2=y indices, 4=z indices.
        groups = {}
        for cell in cells:
            key = tuple(cell[i] for i in range(6)
                        if i not in (axis, axis + 1))
            groups.setdefault(key, []).append(cell)
        out = []
        for group in groups.values():
            group.sort(key=lambda c: c[axis])
            current = list(group[0])
            for cell in group[1:]:
                if cell[axis] == current[axis + 1]:
                    current[axis + 1] = cell[axis + 1]
                else:
                    out.append(current)
                    current = list(cell)
            out.append(current)
        return out

    previous = None
    while len(cells) != previous:
        previous = len(cells)
        cells = merge(cells, 2)
        cells = merge(cells, 4)
        cells = merge(cells, 0)
    boxes = [CollisionBox(
        min_m=[x0, coords[1][yi0], coords[2][zi0]],
        max_m=[x1, coords[1][yi1], coords[2][zi1]])
        for x0, x1, yi0, yi1, zi0, zi1 in cells]
    boxes.sort(key=lambda b: (b.min_m[2], b.min_m[1], b.min_m[0],
                              b.max_m[2], b.max_m[1], b.max_m[0]))
    return boxes


def derive_compiled_document_collision(doc) -> CollisionDerivation:
    """Derive static collision boxes from a CompiledGeometry
    document (plain dict, as received over JSON). Mechanical only:
    classify faces by the stated policy, sweep winding numbers,
    merge the union solid into disjoint boxes, name every
    exclusion; repair nothing."""
    mesh = assemble_compiled_document(doc)
    if mesh.refused:
        return CollisionDerivation(
            refused=True, degradations=list(mesh.degradations))
    degradations = list(mesh.degradations)
    vertices_m = [[c / 100.0 for c in v]
                  for v in doc["vertices_cm"]]

    x_faces = []            # (x, y0, y1, z0, z1, normal sign)
    coords = [set(), set(), set()]
    included = 0
    dynamic_leaves = {}     # kind -> set of semantic ids
    non_axis = {}           # kind -> [count, first semantic id]
    non_rectangular = {}
    for face in doc["faces"]:
        kind = face["kind"]
        if kind in DYNAMIC_KINDS:
            dynamic_leaves.setdefault(kind, set()).add(
                face["semantic_id"])
            continue
        points = [vertices_m[v] for v in face["vertices"]]
        lo = [min(p[k] for p in points) for k in range(3)]
        hi = [max(p[k] for p in points) for k in range(3)]
        flat = [k for k in range(3) if hi[k] - lo[k] <= _EPS_M]
        if len(flat) != 1:
            entry = non_axis.setdefault(
                kind, [0, face["semantic_id"]])
            entry[0] += 1
            continue
        axis = flat[0]
        others = [k for k in range(3) if k != axis]
        corners = {(round(p[others[0]], 9),
                    round(p[others[1]], 9)) for p in points}
        expected = {(round(lo[others[0]], 9),
                     round(lo[others[1]], 9)),
                    (round(lo[others[0]], 9),
                     round(hi[others[1]], 9)),
                    (round(hi[others[0]], 9),
                     round(lo[others[1]], 9)),
                    (round(hi[others[0]], 9),
                     round(hi[others[1]], 9))}
        if corners != expected:
            entry = non_rectangular.setdefault(
                kind, [0, face["semantic_id"]])
            entry[0] += 1
            continue
        included += 1
        for k in range(3):
            coords[k].add(round(lo[k], 9))
            coords[k].add(round(hi[k], 9))
        if axis == 0:
            sign = 1 if _newell_x(points) > 0 else -1
            x_faces.append((round(lo[0], 9), lo[1], hi[1],
                            lo[2], hi[2], sign))

    leaf_count = sum(len(ids) for ids in dynamic_leaves.values())
    if leaf_count:
        detail = ", ".join(
            f"{len(ids)} {kind}" for kind, ids
            in sorted(dynamic_leaves.items()))
        degradations.append(Degradation(
            "collision_dynamic_leaves", "collision:doors",
            f"{leaf_count} door leaf/leaves ({detail}) excluded "
            "from static collision by policy: a static leaf "
            "would seal its doorway, so leaves are the "
            "consumer's dynamic/openable elements — named, "
            "not silently included or dropped"))
    non_axis_count = sum(e[0] for e in non_axis.values())
    if non_axis_count:
        detail = ", ".join(
            f"{count} {kind} (first {first})"
            for kind, (count, first) in sorted(non_axis.items()))
        degradations.append(Degradation(
            "collision_non_axis_faces", "collision:faces",
            f"{non_axis_count} non-axis-aligned face(s) "
            f"excluded ({detail}): the document carries them "
            "as single surfaces with no box solid behind them, "
            "so v0 has no collision there (above the eaves for "
            "sloped roofs) — a sloped proxy is an S0 decision, "
            "not a silent default"))
    non_rect_count = sum(e[0] for e in non_rectangular.values())
    if non_rect_count:
        detail = ", ".join(
            f"{count} {kind} (first {first})"
            for kind, (count, first)
            in sorted(non_rectangular.items()))
        degradations.append(Degradation(
            "collision_non_rectangular_faces", "collision:faces",
            f"{non_rect_count} axis-aligned but "
            f"non-rectangular face(s) excluded ({detail}): "
            "the winding sweep reads rectangular faces only, "
            "so any solid they bound is missing here — named, "
            "not approximated by its bounding rectangle"))

    coords = [sorted(c) for c in coords]
    cells = []
    open_rows = 0
    for yi in range(len(coords[1]) - 1):
        y_centre = (coords[1][yi] + coords[1][yi + 1]) / 2.0
        for zi in range(len(coords[2]) - 1):
            z_centre = (coords[2][zi] + coords[2][zi + 1]) / 2.0
            hits = {}
            for x, y0, y1, z0, z1, sign in x_faces:
                if y0 < y_centre < y1 and z0 < z_centre < z1:
                    # Outward +x face is an exit: winding
                    # decreases. Grouped by x so coincident
                    # interface faces cancel in one step.
                    hits[x] = hits.get(x, 0) - sign
            if not hits:
                continue
            winding = 0
            start = None
            for x in sorted(hits):
                before = winding
                winding += hits[x]
                if before == 0 and winding != 0:
                    start = x
                elif before != 0 and winding == 0:
                    if x > start:
                        cells.append([start, x, yi, yi + 1,
                                      zi, zi + 1])
                    start = None
            if winding != 0:
                open_rows += 1
    if open_rows:
        degradations.append(Degradation(
            "collision_open_solid", "collision:solid",
            f"{open_rows} sweep row(s) never returned to zero "
            "winding: some included solid is open along +x, "
            "and its unterminated interval contributes no "
            "collision box — named, not extended to a guessed "
            "extent"))

    boxes = _merge_boxes(cells, coords) if cells else []
    return CollisionDerivation(
        refused=False,
        boxes=boxes,
        total_volume_m3=sum(b.volume_m3 for b in boxes),
        included_face_count=included,
        dynamic_leaf_count=leaf_count,
        non_axis_face_count=non_axis_count,
        non_rectangular_face_count=non_rect_count,
        open_row_count=open_rows,
        degradations=degradations)
