"""Reference OBJ export v0 (increment 24, S0/S1 preparation).

Increment 23 pinned the mesh the consumer builds from a compiled
document. This module makes that mesh *inspectable* before Unreal
exists on the authoring machine: the assembled reference mesh is
written as Wavefront OBJ, so an architect can open the exact
geometry S1 must reproduce in Blender (or any OBJ viewer) and look
at it, and S1 can diff its import against a file instead of prose.

The export is mechanical, like the assembly it wraps:

- the document is assembled through
  ``assemble_compiled_document``; a refused document exports
  nothing (``refused=True``, empty text, the validation findings
  carried through by name) — a partial OBJ that renders as a whole
  building is the silent failure this project exists to prevent;
- assembly degradations (non-planar face, degenerate triangle,
  winding disagreement) are carried into the result and counted in
  the OBJ header, never dropped at the file boundary;
- triangles are emitted grouped by material slot in slot order
  (``g``/``usemtl`` per slot, the same draw groups the UE side
  binds materials to), assembly order preserved inside a group,
  each face preceded by a provenance comment (face index, kind,
  semantic id) so a triangle picked in a viewer traces back to the
  compiled face that produced it;
- flat per-triangle normals are written (``vn`` + ``f v//n``),
  computed by the assembly, never smoothed here.

Coordinate conversion is stated, not implied. The document frame is
``ue_cm:x_east,y_south,z_up`` (left-handed, centimetres). OBJ
viewers expect right-handed Y-up; metres are the least surprising
unit. The mapping is the proper rotation

    obj = (x, z, -y) / 100        # east, up, north; metres

Determinant +1, so authored winding (and therefore outward
normals) survives the conversion — a reflection would silently
turn the building inside out. The header comment repeats the
mapping and units because OBJ itself carries neither.

Honest limits: no UVs (``vt`` absent, faces are ``v//vn`` — a
viewer that demands UVs will say so, and that absence is named in
the header), no material library (``usemtl`` names the slot; no
``.mtl`` is invented), no smoothing groups, no collision. All
document vertices are emitted in document order (indices unchanged
apart from OBJ's 1-based offset), including any a face does not
reference; the header counts those instead of quietly renumbering.
Nothing here has run inside Unreal; this is the inspectable form
of the expected-output contract, not evidence the UE side works.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from .compile import MATERIAL_SLOTS
from .consumer import assemble_compiled_document

# Stated in every exported header; OBJ has no units/frame fields.
OBJ_FRAME = "obj_m:x_east,y_up,z_north"
_SOURCE_FRAME = "ue_cm:x_east,y_south,z_up"


@dataclass
class ObjExport:
    """Result of exporting one compiled document. ``text`` is empty
    and ``refused`` is True when validation refused the document —
    the degradations say why, by name."""
    refused: bool
    text: str = ""
    triangle_count: int = 0
    vertex_count: int = 0
    unreferenced_vertex_count: int = 0
    groups: list = field(default_factory=list)  # slot names, in order
    degradations: list = field(default_factory=list)


def _fmt(value: float) -> str:
    """Deterministic fixed-point; -0.000000 is normalised to
    0.000000 so byte output never depends on a sign of zero."""
    text = f"{value:.6f}"
    return "0.000000" if text == "-0.000000" else text


def _to_obj_cm(vertex_cm):
    """Document cm (east, south, up) -> OBJ metres (east, up,
    north). Proper rotation, determinant +1: winding preserved."""
    x, y, z = vertex_cm
    return (x / 100.0, z / 100.0, -y / 100.0)


def _normal_to_obj(normal):
    """Same rotation for a unit normal (no scale)."""
    nx, ny, nz = normal
    return (nx, nz, -ny)


def export_compiled_document_obj(doc) -> ObjExport:
    """Export a CompiledGeometry document (plain dict, as received
    over JSON) as OBJ text via the reference assembly. Invalid
    documents are refused whole; assembly degradations are carried
    through and counted in the header."""
    mesh = assemble_compiled_document(doc)
    if mesh.refused:
        return ObjExport(refused=True,
                         degradations=list(mesh.degradations))

    vertices = doc["vertices_cm"]
    referenced = {j for tri in mesh.triangles for j in tri.vertices}
    unreferenced = len(vertices) - len(referenced)

    lines = [
        "# Parti reference OBJ export v0 (increment 24)",
        f"# source frame: {_SOURCE_FRAME}",
        f"# obj frame: {OBJ_FRAME} "
        "(obj = (x, z, -y) / 100; proper rotation, "
        "winding preserved)",
        f"# vertices: {len(vertices)} "
        f"(unreferenced: {unreferenced}); "
        f"triangles: {len(mesh.triangles)}; "
        f"total area m2: {mesh.total_area_m2:.6f}",
        f"# assembly degradations: {len(mesh.degradations)}"
        + ("" if not mesh.degradations else " ("
           + ", ".join(sorted({d.kind
                               for d in mesh.degradations}))
           + ")"),
        "# no UVs, no material library, flat normals only; "
        "usemtl names the material slot",
    ]
    for vertex in vertices:
        ox, oy, oz = _to_obj_cm(vertex)
        lines.append(f"v {_fmt(ox)} {_fmt(oy)} {_fmt(oz)}")

    # One flat normal per triangle, in assembly order; face lines
    # below reference normal (assembly index + 1).
    for tri in mesh.triangles:
        nx, ny, nz = _normal_to_obj(tri.normal)
        lines.append(f"vn {_fmt(nx)} {_fmt(ny)} {_fmt(nz)}")

    groups = []
    for slot in sorted({t.material_slot for t in mesh.triangles}):
        slot_name = MATERIAL_SLOTS[slot]
        groups.append(slot_name)
        lines.append(f"g {slot_name}")
        lines.append(f"usemtl {slot_name}")
        for index, tri in enumerate(mesh.triangles):
            if tri.material_slot != slot:
                continue
            lines.append(
                f"# face[{tri.face_index}] {tri.kind} "
                f"{tri.semantic_id}")
            refs = " ".join(
                f"{j + 1}//{index + 1}" for j in tri.vertices)
            lines.append(f"f {refs}")

    return ObjExport(
        refused=False,
        text="\n".join(lines) + "\n",
        triangle_count=len(mesh.triangles),
        vertex_count=len(vertices),
        unreferenced_vertex_count=unreferenced,
        groups=groups,
        degradations=list(mesh.degradations))
