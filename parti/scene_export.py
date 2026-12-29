"""WP-12 export half v0: semantic-grouped OBJ + MTL (increment 82).

The import half (increment 81) brought external red lines and
neighbour massing in. This is the way back out: a
``HybridCompiledScene`` (form recipe or masterplan, the live
three-channel scene -- not the frozen compiled layer) written as
Wavefront OBJ an architect can open in Rhino / SketchUp / Blender,
grouped the way the scene already means it:

- one ``g`` per (building, shell-face kind, style, material slot),
  ``usemtl <style>__<slot_name>`` -- two buildings in different
  styles never share a material name by accident;
- a companion MTL built from the WP-9 tectonic kit of each style
  actually used (``Kd`` from the semantic base colour, ``Pr`` /
  ``Pm`` PBR extension roughness / metallic, ``Ni`` for glass).
  Parameters are the kit's stated starting values, not measured
  materials, and the MTL says so. Glass opacity is not in the kit,
  so no ``d`` is invented: transparent materials carry a named
  degradation and a comment instead of a made-up alpha;
- shell faces fan-triangulated with flat normals and a provenance
  comment per face (kind + semantic id), same discipline as the
  compiled-layer reference export in ``parti.obj_export``;
- coordinate conversion stated in the header, the same proper
  rotation as ``obj_export``: ``obj = (x, z, -y) / 100`` from
  ``ue_cm:x_east,y_south,z_up`` to metres east/up/north,
  determinant +1 so winding survives.

What is *not* exported as geometry, named rather than faked:

- profile sweeps (cornice, string course, ridge, ...) export as
  OBJ ``l`` path lines only. The profile orientation convention
  belongs to the UE ``AppendSweepPolygon`` consumer and is not
  defined in Python; extruding here would invent which way the
  profile faces. One ``capability_gap`` per sweep kind says so.
- kit instances (window/door assemblies, columns, louvres,
  ornaments, accent lights) are placements with target bounds,
  not meshes. Exporting their bounds as boxes would render as
  solid blocks where windows belong, so they are counted by role
  in the header and named in a ``capability_gap`` per role.
- degenerate / malformed faces are skipped by name, never
  silently; a structurally broken scene (unknown material slot,
  out-of-range vertex index, non-finite coordinate) is refused
  whole with ``ValueError`` -- a partial OBJ that renders as a
  whole building is the silent failure this project prevents.
- the scene's own compile degradations are counted in the header
  and carried in the receipt, not dropped at the file boundary.
- increment 164: a slot whose scene payload declares an external
  asset (WP-9 ``external_asset_path`` in ``tectonic_kits``) is
  named in the MTL comment and the material record, with a
  capability_gap saying the declared asset itself is not exported
  and the MTL parameters are kit starting values only -- before
  this the exporter rebuilt the kit from the style id and the
  declaration vanished silently at the file boundary.

Borrowing, critically: OBJ ``g``/``usemtl`` grouping and the MTL
PBR extension (``Pr``/``Pm``, as written by Blender) are adopted
because every target tool reads them; glTF was considered and
deferred (binary buffers + node graph deserve their own contract,
and the queue orders SVG drawings next), and IFC export is
rejected for v0 -- writing IFC without entity semantics would be
a mesh in a BIM costume.
"""
from __future__ import annotations

import math
import re
from dataclasses import asdict, dataclass, field, is_dataclass

from .compile import MATERIAL_SLOTS
from .ir import Degradation
from .tectonic_kit import kit_for_style_id

OBJ_FRAME = "obj_m:x_east,y_up,z_north"
_SOURCE_FRAME = "ue_cm:x_east,y_south,z_up"
_UNSAFE = re.compile(r"[^A-Za-z0-9_.\-]")


@dataclass
class SceneObjExport:
    """Receipt for one scene export. ``obj_text`` / ``mtl_text``
    are the files; everything not in them is named in
    ``degradations`` (export-side) or ``scene_degradations``
    (carried from compilation)."""
    scene_name: str
    obj_text: str
    mtl_text: str
    mtl_filename: str
    vertex_count: int = 0
    unreferenced_vertex_count: int = 0
    face_count: int = 0          # shell faces exported
    triangle_count: int = 0
    sweep_line_count: int = 0    # sweeps exported as path lines
    instance_counts_by_role: dict = field(default_factory=dict)
    groups: list = field(default_factory=list)
    materials: list = field(default_factory=list)
    degradations: list = field(default_factory=list)
    scene_degradations: list = field(default_factory=list)

    def to_dict(self) -> dict:
        out = asdict(self)
        out["degradations"] = [asdict(d) for d in self.degradations]
        return out


def _fmt(value: float) -> str:
    text = f"{value:.6f}"
    return "0.000000" if text == "-0.000000" else text


def _to_obj_m(vertex_cm):
    x, y, z = vertex_cm
    return (x / 100.0, z / 100.0, -y / 100.0)


def _scene_dict(scene) -> dict:
    if isinstance(scene, dict):
        return scene
    if is_dataclass(scene):
        return asdict(scene)
    raise ValueError(
        f"scene must be a HybridCompiledScene or its dict form, "
        f"got {type(scene).__name__}")


def _check_point(point, where: str) -> tuple:
    if (not isinstance(point, (list, tuple)) or len(point) != 3
            or any(isinstance(c, bool)
                   or not isinstance(c, (int, float))
                   or not math.isfinite(c) for c in point)):
        raise ValueError(
            f"{where}: expected a finite [x, y, z] in cm, "
            f"got {point!r}; export refused whole")
    return tuple(float(c) for c in point)


class _Names:
    """OBJ-safe names with deterministic collision handling: two
    distinct scene names that sanitise to the same token get
    ``_2``, ``_3`` ... and a named degradation, never a merge."""

    def __init__(self, degradations: list):
        self._by_original = {}
        self._used = {}
        self._degradations = degradations

    def name(self, original: str) -> str:
        if original in self._by_original:
            return self._by_original[original]
        base = _UNSAFE.sub("_", original) or "_"
        candidate, n = base, 2
        while candidate in self._used:
            candidate = f"{base}_{n}"
            n += 1
        if candidate != base:
            self._degradations.append(Degradation(
                "capability_gap", f"scene_export:name:{original}",
                f"name {original!r} sanitises to {base!r}, already "
                f"taken by {self._used[base]!r}; exported as "
                f"{candidate!r} so the two are not merged"))
        self._used[candidate] = original
        self._by_original[original] = candidate
        return candidate


def export_hybrid_scene_obj(scene,
                            mtl_filename: str = "parti_scene.mtl"
                            ) -> SceneObjExport:
    """Export a HybridCompiledScene (or its ``to_dict()`` form)
    as grouped OBJ + MTL text. Structurally broken scenes raise
    ``ValueError``; everything merely unexportable is a named
    degradation in the receipt."""
    if (not isinstance(mtl_filename, str) or not mtl_filename
            or "/" in mtl_filename or "\\" in mtl_filename
            or any(c.isspace() for c in mtl_filename)):
        raise ValueError(
            f"mtl_filename must be a bare filename without spaces, "
            f"got {mtl_filename!r}")
    doc = _scene_dict(scene)
    frame = doc.get("frame")
    if frame != _SOURCE_FRAME:
        raise ValueError(
            f"scene frame {frame!r} is not {_SOURCE_FRAME!r}; "
            "refusing to guess a coordinate conversion")
    shells = doc.get("shells") or []
    sweeps = doc.get("sweeps") or []
    instances = doc.get("instances") or []
    if not shells:
        raise ValueError(
            "scene has no shells; an empty OBJ would render as a "
            "successful export of nothing")

    degradations: list = []
    names = _Names(degradations)

    # --- vertices: every shell concatenated, offsets recorded ---
    vertices_m: list = []
    shell_offsets = []
    for shell in shells:
        shell_offsets.append(len(vertices_m))
        for i, vertex in enumerate(shell.get("vertices_cm") or []):
            vertices_m.append(_to_obj_m(_check_point(
                vertex, f"shell {shell.get('id')!r} vertex {i}")))

    # --- faces grouped by (building, kind, style, slot) ---
    groups: dict = {}
    group_order: list = []
    referenced = set()
    face_count = 0
    skipped = 0
    for shell, offset in zip(shells, shell_offsets):
        building = str(shell.get("building_id") or shell.get("id"))
        style = str(shell.get("style_id") or "")
        n_verts = len(shell.get("vertices_cm") or [])
        for face in shell.get("faces") or []:
            slot = face.get("material_slot")
            if slot not in MATERIAL_SLOTS:
                raise ValueError(
                    f"face {face.get('semantic_id')!r}: unknown "
                    f"material_slot {slot!r} (known: "
                    f"{sorted(MATERIAL_SLOTS)}); export refused "
                    "whole instead of guessing a material")
            indices = face.get("vertices") or []
            if any(isinstance(j, bool) or not isinstance(j, int)
                   or j < 0 or j >= n_verts for j in indices):
                raise ValueError(
                    f"face {face.get('semantic_id')!r}: vertex "
                    f"indices {indices!r} out of range for shell "
                    f"{shell.get('id')!r} ({n_verts} vertices); "
                    "export refused whole")
            if len(indices) < 3 or len(set(indices)) < 3:
                skipped += 1
                degradations.append(Degradation(
                    "capability_gap",
                    f"scene_export:face:{face.get('semantic_id')}",
                    f"face kind {face.get('kind')!r} has "
                    f"{len(indices)} vertices ({len(set(indices))} "
                    "distinct); skipped, not exported as a sliver"))
                continue
            key = (building, str(face.get("kind") or ""), style, slot)
            if key not in groups:
                groups[key] = []
                group_order.append(key)
            groups[key].append((face, offset))
            referenced.update(offset + j for j in indices)
            face_count += 1

    # --- materials for the (style, slot) pairs actually used ---
    materials: dict = {}   # material name -> MTL lines / record
    material_order: list = []
    for _building, _kind, style, slot in group_order:
        mat_name = names.name(f"{style}__{MATERIAL_SLOTS[slot]}")
        if mat_name in materials:
            continue
        record = {"material": mat_name, "style_id": style,
                  "slot": slot, "slot_name": MATERIAL_SLOTS[slot],
                  "semantic": None, "source": None,
                  "external_asset_path": None}
        lines = [f"newmtl {mat_name}"]
        try:
            kit = kit_for_style_id(style)
        except ValueError:
            degradations.append(Degradation(
                "capability_gap", f"scene_export:style:{style}",
                f"style {style!r} is not a known preset, so no "
                "tectonic kit binds its materials; usemtl names "
                "are exported with no MTL parameters rather than "
                "invented colours"))
            lines.append("# no parameters: unknown style, named "
                         "in the export receipt")
            record["source"] = "unknown_style"
        else:
            binding = next(b for b in kit.bindings
                           if b.slot == slot)
            p = binding.params
            record["semantic"] = binding.semantic
            record["source"] = binding.source
            # Increment 164: the scene payload, not the rebuilt
            # kit, carries any declared external asset for this
            # slot; name it instead of dropping it silently.
            declared_path = None
            kits = doc.get("tectonic_kits")
            if isinstance(kits, dict):
                kit_doc = kits.get(style)
                if isinstance(kit_doc, dict):
                    for entry in kit_doc.get("bindings") or []:
                        if (isinstance(entry, dict)
                                and entry.get("slot") == slot):
                            raw_path = entry.get(
                                "external_asset_path")
                            if isinstance(raw_path, str) and raw_path:
                                declared_path = raw_path
                            break
            if declared_path is not None:
                record["external_asset_path"] = declared_path
                lines.append(
                    f"# declared external asset "
                    f"{declared_path!r} (unverified, not "
                    f"exported); parameters below are kit "
                    f"starting values, not the external "
                    f"asset's")
                degradations.append(Degradation(
                    "capability_gap",
                    f"scene_export:external_asset:{mat_name}",
                    f"material {mat_name!r} (semantic "
                    f"{binding.semantic!r}) declares external "
                    f"asset {declared_path!r} in the scene "
                    f"payload; OBJ/MTL cannot carry a UE asset, "
                    f"so the path is named here and in the MTL "
                    f"comment and the exported parameters are "
                    f"kit starting values only"))
            r = int(p.base_color_srgb[1:3], 16) / 255.0
            g = int(p.base_color_srgb[3:5], 16) / 255.0
            b = int(p.base_color_srgb[5:7], 16) / 255.0
            lines += [
                f"# semantic {binding.semantic} "
                f"({binding.source}); WP-9 starting values, "
                "not measured",
                f"Kd {_fmt(r)} {_fmt(g)} {_fmt(b)}",
                f"Pr {_fmt(p.roughness)}",
                f"Pm {_fmt(p.metallic)}",
            ]
            if p.transparent:
                lines.append(
                    "# transparent in the tectonic kit; opacity "
                    "is not specified there, so no d/Tr is "
                    "invented -- set alpha in the target tool")
                if p.ior is not None:
                    lines.append(f"Ni {_fmt(p.ior)}")
                degradations.append(Degradation(
                    "capability_gap",
                    f"scene_export:material:{mat_name}",
                    f"material {mat_name!r} (semantic "
                    f"{binding.semantic!r}) is transparent but "
                    "the kit specifies no opacity; exported "
                    "without d/Tr rather than an invented alpha"))
        materials[mat_name] = (record, lines)
        material_order.append(mat_name)

    # --- triangles with flat normals, group by group ---
    body: list = []
    group_records = []
    triangle_count = 0
    degenerate = 0
    for key in group_order:
        building, kind, style, slot = key
        mat_name = names.name(f"{style}__{MATERIAL_SLOTS[slot]}")
        group_name = names.name(
            f"{building}__{kind}__{style}__{MATERIAL_SLOTS[slot]}")
        body.append(f"g {group_name}")
        body.append(f"usemtl {mat_name}")
        tris = 0
        for face, offset in groups[key]:
            idx = [offset + j for j in face["vertices"]]
            body.append(
                f"# face {kind} {face.get('semantic_id')}")
            for i in range(1, len(idx) - 1):
                tri = (idx[0], idx[i], idx[i + 1])  # fan
                pa, pb, pc = (vertices_m[tri[0]], vertices_m[tri[1]],
                              vertices_m[tri[2]])
                ux, uy, uz = (pb[0] - pa[0], pb[1] - pa[1],
                              pb[2] - pa[2])
                vx, vy, vz = (pc[0] - pa[0], pc[1] - pa[1],
                              pc[2] - pa[2])
                nx = uy * vz - uz * vy
                ny = uz * vx - ux * vz
                nz = ux * vy - uy * vx
                norm = math.sqrt(nx * nx + ny * ny + nz * nz)
                if norm <= 1e-12:
                    degenerate += 1
                    continue
                body.append(
                    f"vn {_fmt(nx / norm)} {_fmt(ny / norm)} "
                    f"{_fmt(nz / norm)}")
                vn = triangle_count + 1
                body.append(
                    "f " + " ".join(f"{j + 1}//{vn}" for j in tri))
                triangle_count += 1
                tris += 1
        group_records.append({
            "group": group_name, "building_id": building,
            "kind": kind, "style_id": style, "slot": slot,
            "slot_name": MATERIAL_SLOTS[slot],
            "material": mat_name,
            "face_count": len(groups[key]),
            "triangle_count": tris})
    if degenerate:
        degradations.append(Degradation(
            "capability_gap", "scene_export:degenerate_triangles",
            f"{degenerate} fan triangle(s) had zero area and were "
            "skipped; their faces are named in the group comments"))

    # --- sweeps as path lines, instances counted not faked ---
    sweep_lines: list = []
    sweep_kinds: dict = {}
    sweep_vertices: list = []
    for sweep in sweeps:
        path = sweep.get("path_cm") or []
        pts = [_to_obj_m(_check_point(
            p, f"sweep {sweep.get('id')!r} path point"))
            for p in path]
        if len(pts) < 2:
            degradations.append(Degradation(
                "capability_gap",
                f"scene_export:sweep:{sweep.get('id')}",
                f"sweep kind {sweep.get('kind')!r} has "
                f"{len(pts)} path point(s); no line exported"))
            continue
        base = len(vertices_m) + len(sweep_vertices)
        sweep_vertices.extend(pts)
        refs = [base + i + 1 for i in range(len(pts))]
        if sweep.get("closed_path"):
            refs.append(refs[0])
        group_name = names.name(
            f"{sweep.get('building_id')}__sweep__"
            f"{sweep.get('kind')}")
        sweep_lines.append(f"g {group_name}")
        sweep_lines.append(
            f"# sweep {sweep.get('kind')} "
            f"{sweep.get('semantic_id')} path only; profile "
            "not extruded (named in receipt)")
        sweep_lines.append("l " + " ".join(str(r) for r in refs))
        kind = str(sweep.get("kind") or "")
        sweep_kinds[kind] = sweep_kinds.get(kind, 0) + 1
    for kind in sorted(sweep_kinds):
        degradations.append(Degradation(
            "capability_gap", f"scene_export:sweep:{kind}",
            f"{sweep_kinds[kind]} {kind!r} sweep(s) exported as "
            "path lines only; the profile orientation convention "
            "belongs to the UE sweep consumer and is not defined "
            "in Python, so no extrusion is invented here"))

    instance_counts: dict = {}
    for inst in instances:
        role = str(inst.get("semantic_role") or "")
        instance_counts[role] = instance_counts.get(role, 0) + 1
    for role in sorted(instance_counts):
        degradations.append(Degradation(
            "capability_gap", f"scene_export:instance:{role}",
            f"{instance_counts[role]} {role!r} kit instance(s) "
            "are placements with target bounds, not meshes; not "
            "exported as bound boxes (they would render as solid "
            "blocks), counted here by role"))

    scene_degradations = doc.get("degradations") or []
    unreferenced = len(vertices_m) - len(referenced)
    header = [
        "# Parti scene OBJ export v0 (WP-12, increment 82)",
        f"# scene: {doc.get('scene_name')}",
        f"# source frame: {_SOURCE_FRAME}",
        f"# obj frame: {OBJ_FRAME} "
        "(obj = (x, z, -y) / 100; proper rotation, "
        "winding preserved)",
        f"mtllib {mtl_filename}",
        f"# shell vertices: {len(vertices_m)} "
        f"(unreferenced: {unreferenced}); faces: {face_count} "
        f"(skipped malformed: {skipped}); "
        f"triangles: {triangle_count}",
        f"# groups: {len(group_records)} "
        "(building__kind__style__slot); "
        f"materials: {len(material_order)} (style__slot, "
        "WP-9 tectonic kit starting values)",
        f"# sweeps as path lines: {sum(sweep_kinds.values())} "
        f"({sweep_kinds}); profiles not extruded, named in "
        "receipt",
        f"# kit instances not exported as geometry: "
        f"{sum(instance_counts.values())} {instance_counts}",
        f"# scene compile degradations carried: "
        f"{len(scene_degradations)}"
        + ("" if not scene_degradations else " ("
           + ", ".join(sorted({str(d.get('kind'))
                               for d in scene_degradations}))
           + ")"),
        f"# export degradations: {len(degradations)} (see "
        "receipt; nothing dropped silently)",
        "# no UVs, no tangents: shell faces carry no UV "
        "contract yet; flat normals only",
    ]
    vertex_lines = [f"v {_fmt(x)} {_fmt(y)} {_fmt(z)}"
                    for x, y, z in vertices_m + sweep_vertices]
    obj_text = "\n".join(header + vertex_lines + body
                         + sweep_lines) + "\n"
    mtl_text = "\n".join(
        ["# Parti scene MTL v0 (WP-12, increment 82)",
         "# Kd/Pr/Pm/Ni from WP-9 tectonic kits: starting "
         "values, not measured materials"]
        + [line for mat in material_order
           for line in materials[mat][1]]) + "\n"

    return SceneObjExport(
        scene_name=str(doc.get("scene_name") or ""),
        obj_text=obj_text, mtl_text=mtl_text,
        mtl_filename=mtl_filename,
        vertex_count=len(vertices_m) + len(sweep_vertices),
        unreferenced_vertex_count=unreferenced,
        face_count=face_count, triangle_count=triangle_count,
        sweep_line_count=sum(sweep_kinds.values()),
        instance_counts_by_role=instance_counts,
        groups=group_records,
        materials=[materials[m][0] for m in material_order],
        degradations=degradations,
        scene_degradations=list(scene_degradations))
