"""Consumer topology audit v0 (increment 25, S0/S1 preparation).

Increment 23 pinned the triangles the consumer builds and
increment 24 made them inspectable. This module pins what S1 must
not *assume* about those triangles when it hands them to a UE
DynamicMesh: the compiled building is a collection of closed box
components (wall piers, slabs, glazing, door leaves, roof facets)
that touch and overlap at interfaces, not one manifold solid.
Measured on the golden corpus (increment 25): every example has
zero open edges and orientation-consistent manifold edges, and
every example also has non-manifold edges (44-100, incidence 4,
office2 also 2 at incidence 6) where box interfaces share an edge,
25-61 edge-connected components, and office2 has 6 coincident
triangle pairs (opposite-winding caps where the f1 wall/partition
boxes sit exactly on the f0 boxes). A consumer written against a
single-manifold assumption would fail or silently repair on this
input; the audit states the topology by name instead.

``audit_compiled_document(doc)`` is mechanical, over the reference
assembly (increment 23), so the numbers describe exactly the mesh
S1 must reproduce:

- a refused document audits nothing (``refused=True``, the
  validation findings carried through, no partial counts);
- assembly degradations are carried through first, never dropped
  at the audit boundary;
- edges are counted by incidence: open (1 triangle), manifold
  (2), non-manifold (>2), with the maximum incidence;
- a manifold edge whose two triangles traverse it in the same
  direction is an orientation inconsistency (one of the two faces
  is inside-out relative to its neighbour);
- coincident triangles (identical vertex set) are counted in
  pairs, split same-winding (true duplicates) vs opposite-winding
  (internal interface caps — coincident opposite faces are a
  z-fighting risk wherever they are exposed, and dead geometry
  where they are not; either way they are named, not culled here);
- components are edge-connected triangle sets (sharing a vertex
  alone does not connect), with the largest component's size;
- unreferenced document vertices are counted, not renumbered away;
- the Euler characteristic V-E+T over referenced vertices is
  reported as a recountable number only — with non-manifold edges
  and many components it is not a genus claim, and the audit does
  not interpret it as one.

Findings are named Degradations, aggregated where per-item naming
would flood (open / non-manifold / orientation edges: one entry
each with counts and a deterministic first example; coincident
triangles: one entry per vertex-set group naming the first pair's
faces). Nothing is repaired, welded, culled or reoriented here —
whether S1 splits components, drops internal caps, or feeds the
mesh to DynamicMesh as-is is the S0/S1 decision this audit informs,
not one it makes silently. Nothing here has run inside Unreal.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from .consumer import assemble_compiled_document
from .ir import Degradation


@dataclass
class TopologyAudit:
    """Topology of the reference mesh for one compiled document.
    Counts are zero and ``refused`` is True when validation refused
    the document — the degradations say why, by name."""
    refused: bool
    triangle_count: int = 0
    referenced_vertex_count: int = 0
    unreferenced_vertex_count: int = 0
    edge_count: int = 0
    open_edge_count: int = 0
    manifold_edge_count: int = 0
    non_manifold_edge_count: int = 0
    max_edge_incidence: int = 0
    orientation_inconsistent_edge_count: int = 0
    coincident_triangle_pair_count: int = 0
    coincident_same_winding_count: int = 0
    coincident_opposite_winding_count: int = 0
    component_count: int = 0
    largest_component_triangles: int = 0
    euler_characteristic: int = 0
    degradations: list = field(default_factory=list)

    def summary(self) -> dict:
        """JSON-serialisable topology summary: the numbers the
        golden manifest records and the UE consumer must recount
        from the same document before it assumes a topology."""
        return {
            "refused": self.refused,
            "triangle_count": self.triangle_count,
            "referenced_vertex_count": self.referenced_vertex_count,
            "unreferenced_vertex_count":
                self.unreferenced_vertex_count,
            "edge_count": self.edge_count,
            "open_edge_count": self.open_edge_count,
            "manifold_edge_count": self.manifold_edge_count,
            "non_manifold_edge_count": self.non_manifold_edge_count,
            "max_edge_incidence": self.max_edge_incidence,
            "orientation_inconsistent_edge_count":
                self.orientation_inconsistent_edge_count,
            "coincident_triangle_pair_count":
                self.coincident_triangle_pair_count,
            "coincident_same_winding_count":
                self.coincident_same_winding_count,
            "coincident_opposite_winding_count":
                self.coincident_opposite_winding_count,
            "component_count": self.component_count,
            "largest_component_triangles":
                self.largest_component_triangles,
            "euler_characteristic": self.euler_characteristic,
            "audit_degradation_count": len(self.degradations),
        }


def _is_cyclic_rotation(a, b) -> bool:
    return any(a == b[k:] + b[:k] for k in range(len(b)))


def audit_compiled_document(doc) -> TopologyAudit:
    """Audit the topology of the reference mesh assembled from a
    CompiledGeometry document (plain dict, as received over JSON).
    Mechanical only: count edge incidence, orientation consistency,
    coincident triangles and edge-connected components; name every
    finding; repair nothing."""
    mesh = assemble_compiled_document(doc)
    if mesh.refused:
        return TopologyAudit(refused=True,
                             degradations=list(mesh.degradations))

    triangles = mesh.triangles
    degradations = list(mesh.degradations)

    # Directed edge traversals per undirected edge, in assembly
    # order, so "first example" naming is deterministic.
    traversals = {}
    for index, tri in enumerate(triangles):
        v = tri.vertices
        for a, b in ((v[0], v[1]), (v[1], v[2]), (v[2], v[0])):
            traversals.setdefault(tuple(sorted((a, b))), []).append(
                (a, b, index))

    open_edges = [e for e, ts in traversals.items() if len(ts) == 1]
    manifold_edges = [e for e, ts in traversals.items()
                      if len(ts) == 2]
    non_manifold_edges = [e for e, ts in traversals.items()
                          if len(ts) > 2]
    inconsistent = [
        e for e in manifold_edges
        if traversals[e][0][:2] == traversals[e][1][:2]]

    def example(edge):
        tri = triangles[traversals[edge][0][2]]
        return (f"edge {list(edge)} first on face"
                f"[{tri.face_index}] {tri.kind} {tri.semantic_id}")

    if open_edges:
        degradations.append(Degradation(
            "topology_open_edges", "topology:edges",
            f"{len(open_edges)} open edge(s) bound only one "
            f"triangle (e.g. {example(open_edges[0])}); the mesh "
            "is not closed there — named, not stitched"))
    if non_manifold_edges:
        degradations.append(Degradation(
            "topology_non_manifold_edges", "topology:edges",
            f"{len(non_manifold_edges)} non-manifold edge(s) are "
            f"shared by more than two triangles (max incidence "
            f"{max(len(traversals[e]) for e in non_manifold_edges)}"
            f", e.g. {example(non_manifold_edges[0])}); box "
            "interfaces share edges, so the consumer must not "
            "assume a single manifold solid"))
    if inconsistent:
        degradations.append(Degradation(
            "topology_orientation_inconsistent", "topology:edges",
            f"{len(inconsistent)} manifold edge(s) are traversed "
            f"in the same direction by both triangles (e.g. "
            f"{example(inconsistent[0])}); one side is inside-out "
            "relative to its neighbour — named, not flipped"))

    # Coincident triangles: identical vertex set, grouped so a
    # large duplicate stack names once with its pair counts.
    by_vertex_set = {}
    for index, tri in enumerate(triangles):
        by_vertex_set.setdefault(
            tuple(sorted(tri.vertices)), []).append(index)
    pair_count = same_count = opposite_count = 0
    for vertex_set in sorted(by_vertex_set):
        members = by_vertex_set[vertex_set]
        if len(members) < 2:
            continue
        group_same = group_opposite = 0
        for i in range(len(members)):
            for j in range(i + 1, len(members)):
                a = triangles[members[i]].vertices
                b = triangles[members[j]].vertices
                if _is_cyclic_rotation(a, b):
                    group_same += 1
                else:
                    group_opposite += 1
        pair_count += group_same + group_opposite
        same_count += group_same
        opposite_count += group_opposite
        first, second = (triangles[members[0]],
                         triangles[members[1]])
        degradations.append(Degradation(
            "topology_coincident_triangles",
            f"topology:vertices{list(vertex_set)}",
            f"{len(members)} triangles share vertex set "
            f"{list(vertex_set)} ({group_same} same-winding "
            f"pair(s), {group_opposite} opposite-winding "
            f"pair(s)); first pair face[{first.face_index}] "
            f"{first.kind} {first.semantic_id} / "
            f"face[{second.face_index}] {second.kind} "
            f"{second.semantic_id} — coincident faces are named, "
            "not culled here"))

    # Edge-connected components (union-find over shared edges).
    parent = list(range(len(triangles)))

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for ts in traversals.values():
        for _, _, index in ts[1:]:
            ra, rb = find(ts[0][2]), find(index)
            if ra != rb:
                parent[ra] = rb
    component_sizes = {}
    for index in range(len(triangles)):
        root = find(index)
        component_sizes[root] = component_sizes.get(root, 0) + 1

    referenced = {v for tri in triangles for v in tri.vertices}
    unreferenced = len(doc["vertices_cm"]) - len(referenced)
    if unreferenced:
        degradations.append(Degradation(
            "topology_unreferenced_vertices", "topology:vertices",
            f"{unreferenced} document vertex/vertices are "
            "referenced by no triangle; counted, not renumbered "
            "away"))

    return TopologyAudit(
        refused=False,
        triangle_count=len(triangles),
        referenced_vertex_count=len(referenced),
        unreferenced_vertex_count=unreferenced,
        edge_count=len(traversals),
        open_edge_count=len(open_edges),
        manifold_edge_count=len(manifold_edges),
        non_manifold_edge_count=len(non_manifold_edges),
        max_edge_incidence=max(
            (len(ts) for ts in traversals.values()), default=0),
        orientation_inconsistent_edge_count=len(inconsistent),
        coincident_triangle_pair_count=pair_count,
        coincident_same_winding_count=same_count,
        coincident_opposite_winding_count=opposite_count,
        component_count=len(component_sizes),
        largest_component_triangles=max(
            component_sizes.values(), default=0),
        euler_characteristic=(
            len(referenced) - len(traversals) + len(triangles)),
        degradations=degradations)
