"""WP-12 v0: import external red lines / context massing (GeoJSON, OBJ).

The blueprint's last work package is interop with SketchUp / Rhino /
IFC / glTF. This v0 covers the Python-side import contract for the
two formats that can be parsed honestly with the standard library:
GeoJSON (site red line + neighbouring footprints) and Wavefront OBJ
(context massing exported from SketchUp/Rhino). glTF/IFC are NOT
supported here and say so by name (``capability_gap``) instead of
pretending a half-parser is support.

The honesty rules, because interchange formats are where silent
unit/axis errors breed:

- GeoJSON coordinates are degrees (RFC 7946), not metres. The caller
  must supply an explicit ``origin_lon_lat``; conversion is a local
  equirectangular projection about that origin, named as an
  approximation in every receipt, with a degradation past 2 km
  extent and refusal past 10 km (a city-scale import needs a real
  projected CRS, not this). No origin -> refusal, never a guessed
  centroid silently treated as surveyed truth.
- OBJ carries no units and no axis frame. The caller must declare
  ``unit`` (m/cm/mm) and ``source_frame``; undeclared is refused,
  because a SketchUp export in inches read as metres is exactly the
  silent failure this project exists to prevent. (Inches/feet are
  accepted when declared -- SketchUp's default export is often
  imperial, and refusing it would just push the conversion into an
  unrecorded manual step.)
- Nothing is invented: a neighbouring building without ``height_m``
  (or ``levels`` plus a caller-supplied ``floor_height_m``) is
  skipped and named, not given a default 3 m/storey height. Holes in
  polygons, altitude ordinates, materials, UVs/normals, line/point
  geometry and non-polygon features are each named when dropped.
- Output lands in the frames the rest of Parti already consumes:
  plot polygon in metres (translated so its bounding-box SW corner
  is the origin, translation stated in the receipt, neighbours
  translated identically so relative positions survive) and
  neighbours as WP-3 ``NeighborBuilding`` axis-aligned boxes, with
  the source footprint retained beside the box and a degradation
  when a rotated footprint was reduced to its AABB (bounds, not
  facade facts -- same caveat WP-3 already states).

Borrowed, critically: OSM/GeoJSON ``building:levels`` + explicit
height tagging practice (adopted, but levels only convert with a
caller-stated floor height); GIS local-tangent-plane projection for
site-scale work (adopted with stated extent limits); guessing units
from coordinate magnitude (rejected -- magnitude heuristics fail
exactly on the small sites Parti targets); importing OBJ materials
as Parti material slots by name similarity (rejected -- names are
reported, mapping is a later explicit decision).
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from .ir import Degradation
from .plot_polygon import _is_simple_polygon, signed_area
from .site import NeighborBuilding

_EARTH_R_M = 6371008.8
_WARN_EXTENT_M = 2000.0
_MAX_EXTENT_M = 10000.0
_MAX_OBJ_VERTICES = 2_000_000

OBJ_UNITS_M = {"m": 1.0, "cm": 0.01, "mm": 0.001,
               "in": 0.0254, "ft": 0.3048}
# Declared source frame -> (x_east, y_north, z_up) component picking
# with signs, applied to the raw OBJ (x, y, z) triple.
OBJ_FRAMES = {
    # Standard OBJ / Blender / Rhino Y-up export: x east, y up,
    # z toward viewer = south if north is -z (stated, caller owns it).
    "y_up_z_south": (0, -2, 1),
    "y_up_z_north": (0, 2, 1),
    # Z-up CAD (SketchUp/Rhino architectural export): x east, y north.
    "z_up_y_north": (0, 1, 2),
    # UE-style left-handed: x east, y south, z up.
    "z_up_y_south": (0, -1, 2),
}


@dataclass
class ImportReceipt:
    format: str
    coordinate_statement: str
    plot_polygon_m: list = field(default_factory=list)  # [[x, y], ...]
    plot_area_m2: float | None = None
    neighbors: list = field(default_factory=list)  # NeighborBuilding
    neighbor_footprints_m: dict = field(default_factory=dict)
    skipped: list = field(default_factory=list)  # names, with reasons
    stats: dict = field(default_factory=dict)
    degradations: list = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "format": self.format,
            "coordinate_statement": self.coordinate_statement,
            "plot_polygon_m": [[round(x, 3), round(y, 3)]
                               for x, y in self.plot_polygon_m],
            "plot_area_m2": (None if self.plot_area_m2 is None
                             else round(self.plot_area_m2, 2)),
            "neighbors": [
                {"name": n.name, "min_x_m": round(n.min_x_m, 3),
                 "min_y_m": round(n.min_y_m, 3),
                 "max_x_m": round(n.max_x_m, 3),
                 "max_y_m": round(n.max_y_m, 3),
                 "height_m": round(n.height_m, 3),
                 "base_z_m": round(n.base_z_m, 3)}
                for n in self.neighbors],
            "neighbor_footprints_m": {
                k: [[round(x, 3), round(y, 3)] for x, y in v]
                for k, v in self.neighbor_footprints_m.items()},
            "skipped": list(self.skipped),
            "stats": dict(self.stats),
            "degradations": [
                {"kind": d.kind, "element_id": d.element_id,
                 "detail": d.detail} for d in self.degradations],
        }


def _deg(receipt, kind, element_id, detail):
    receipt.degradations.append(Degradation(kind, element_id, detail))


def _finite_number(value, where):
    if isinstance(value, bool) or not isinstance(value, (int, float)) \
            or not math.isfinite(value):
        raise ValueError(f"{where} must be a finite number, "
                         f"got {value!r}")
    return float(value)


# --- GeoJSON ----------------------------------------------------------

def _project(lon, lat, origin_lon, origin_lat):
    x = _EARTH_R_M * math.cos(math.radians(origin_lat)) \
        * math.radians(lon - origin_lon)
    y = _EARTH_R_M * math.radians(lat - origin_lat)
    return (x, y)


def _ring_to_xy(ring, origin, receipt, element_id):
    """One GeoJSON linear ring -> metre points (closure dropped)."""
    if not isinstance(ring, list) or len(ring) < 3:
        raise ValueError(f"{element_id}: ring must have >= 3 "
                         f"positions, got {ring!r}")
    pts = []
    altitude_seen = False
    for i, pos in enumerate(ring):
        if not isinstance(pos, (list, tuple)) or len(pos) < 2:
            raise ValueError(f"{element_id} position {i} must be "
                             f"[lon, lat], got {pos!r}")
        lon = _finite_number(pos[0], f"{element_id} position {i} lon")
        lat = _finite_number(pos[1], f"{element_id} position {i} lat")
        if not -180.0 <= lon <= 180.0 or not -90.0 <= lat <= 90.0:
            raise ValueError(
                f"{element_id} position {i} ({lon}, {lat}) is outside "
                "lon/lat range; GeoJSON is degrees (RFC 7946) -- if "
                "these are already metres, this importer is the "
                "wrong door and will not reinterpret them")
        if len(pos) > 2:
            altitude_seen = True
        pts.append(_project(lon, lat, *origin))
    if altitude_seen:
        _deg(receipt, "capability_gap", element_id,
             f"{element_id}: altitude ordinates present and dropped; "
             "import is 2D footprint + stated height only")
    if pts[0] == pts[-1]:
        pts = pts[:-1]
    else:
        _deg(receipt, "capability_gap", element_id,
             f"{element_id}: ring not closed (RFC 7946 requires "
             "first == last); treated as closed explicitly")
    deduped = [pts[0]]
    for p in pts[1:]:
        if p != deduped[-1]:
            deduped.append(p)
    if len(deduped) != len(pts):
        _deg(receipt, "capability_gap", element_id,
             f"{element_id}: {len(pts) - len(deduped)} consecutive "
             "duplicate position(s) dropped")
    if len(deduped) < 3 or abs(signed_area(deduped)) < 1e-9:
        raise ValueError(f"{element_id}: ring has no area "
                         f"({len(deduped)} distinct positions)")
    return deduped


def _is_axis_aligned_rect(pts):
    if len(pts) != 4:
        return False
    xs = {round(p[0], 6) for p in pts}
    ys = {round(p[1], 6) for p in pts}
    return len(xs) == 2 and len(ys) == 2


def import_geojson(doc, *, origin_lon_lat=None, floor_height_m=None):
    """Import a GeoJSON FeatureCollection / Feature / Polygon.

    Features carry ``properties.role`` (``plot`` | ``neighbor``),
    ``properties.name``, and for neighbours ``height_m`` or
    ``levels``/``building:levels``. ``origin_lon_lat`` is required:
    degrees are not metres and the projection origin is the caller's
    stated choice, not a guess.
    """
    if origin_lon_lat is None:
        raise ValueError(
            "origin_lon_lat is required: GeoJSON coordinates are "
            "degrees, and converting them to metres needs a stated "
            "projection origin (usually the site centre); Parti "
            "will not guess one")
    if not isinstance(origin_lon_lat, (list, tuple)) \
            or len(origin_lon_lat) != 2:
        raise ValueError(f"origin_lon_lat must be [lon, lat], "
                         f"got {origin_lon_lat!r}")
    origin = (_finite_number(origin_lon_lat[0], "origin lon"),
              _finite_number(origin_lon_lat[1], "origin lat"))
    if not -180.0 <= origin[0] <= 180.0 \
            or not -90.0 <= origin[1] <= 90.0:
        raise ValueError(f"origin_lon_lat {origin!r} outside "
                         "lon/lat range")
    if floor_height_m is not None:
        floor_height_m = _finite_number(floor_height_m,
                                        "floor_height_m")
        if floor_height_m <= 0:
            raise ValueError(f"floor_height_m must be > 0, "
                             f"got {floor_height_m!r}")
    if not isinstance(doc, dict):
        raise ValueError(f"GeoJSON document must be an object, "
                         f"got {doc!r}")

    receipt = ImportReceipt(
        format="geojson",
        coordinate_statement=(
            f"GeoJSON degrees projected equirectangularly about "
            f"origin lon/lat {origin} (local tangent approximation, "
            "not a surveyed CRS); output metres, x east / y north"))
    features = []
    dtype = doc.get("type")
    if dtype == "FeatureCollection":
        raw = doc.get("features")
        if not isinstance(raw, list) or not raw:
            raise ValueError("FeatureCollection.features must be a "
                             "non-empty list")
        features = raw
    elif dtype == "Feature":
        features = [doc]
    elif dtype in ("Polygon", "MultiPolygon"):
        features = [{"type": "Feature", "geometry": doc,
                     "properties": {"role": "plot"}}]
        _deg(receipt, "capability_gap", "document",
             "bare geometry with no properties: assumed to be the "
             "plot red line and named as an assumption; wrap it in "
             "a Feature with properties.role to state it")
    else:
        raise ValueError(f"unsupported GeoJSON type {dtype!r}; "
                         "expected FeatureCollection, Feature, "
                         "Polygon or MultiPolygon")

    plot_candidates = []
    pending_neighbors = []  # (name, footprint pts, height, base_z)
    for fi, feature in enumerate(features):
        if not isinstance(feature, dict) \
                or feature.get("type") != "Feature":
            raise ValueError(f"features[{fi}] must be a GeoJSON "
                             f"Feature, got {feature!r}")
        props = feature.get("properties") or {}
        if not isinstance(props, dict):
            raise ValueError(f"features[{fi}].properties must be an "
                             f"object, got {props!r}")
        name = str(props.get("name") or feature.get("id")
                   or f"feature_{fi}")
        role = props.get("role") or props.get("parti_role")
        geom = feature.get("geometry")
        if not isinstance(geom, dict):
            receipt.skipped.append(
                f"{name}: no geometry, skipped")
            _deg(receipt, "capability_gap", name,
                 f"{name}: feature has no geometry; skipped by name")
            continue
        if role not in ("plot", "neighbor"):
            receipt.skipped.append(
                f"{name}: role {role!r} not plot/neighbor, skipped")
            _deg(receipt, "capability_gap", name,
                 f"{name}: properties.role {role!r} is not 'plot' "
                 "or 'neighbor'; skipped rather than guessed "
                 "(state the role to import it)")
            continue
        gtype = geom.get("type")
        if gtype not in ("Polygon", "MultiPolygon"):
            receipt.skipped.append(
                f"{name}: geometry {gtype!r} not a polygon, skipped")
            _deg(receipt, "capability_gap", name,
                 f"{name}: geometry type {gtype!r} cannot be a red "
                 "line or footprint; skipped by name")
            continue
        polygons = [geom["coordinates"]] if gtype == "Polygon" \
            else geom["coordinates"]
        if not isinstance(polygons, list) or not polygons:
            raise ValueError(f"{name}: coordinates must be a "
                             "non-empty list")
        for pi, polygon in enumerate(polygons):
            part_name = name if len(polygons) == 1 \
                else f"{name}#{pi + 1}"
            if not isinstance(polygon, list) or not polygon:
                raise ValueError(f"{part_name}: polygon must have "
                                 "at least an outer ring")
            if len(polygon) > 1:
                _deg(receipt, "capability_gap", part_name,
                     f"{part_name}: {len(polygon) - 1} inner ring(s) "
                     "(holes/courtyards) not subtracted; outer ring "
                     "only, so area/footprint overstates the solid")
            pts = _ring_to_xy(polygon[0], origin, receipt, part_name)
            if role == "plot":
                plot_candidates.append((part_name, pts))
                continue
            height = props.get("height_m", props.get("height"))
            levels = props.get("levels",
                               props.get("building:levels"))
            if height is not None:
                height = _finite_number(height, f"{name} height_m")
                if height <= 0:
                    raise ValueError(f"{name} height_m must be > 0, "
                                     f"got {height!r}")
            elif levels is not None and floor_height_m is not None:
                levels = _finite_number(levels, f"{name} levels")
                if levels <= 0:
                    raise ValueError(f"{name} levels must be > 0, "
                                     f"got {levels!r}")
                height = levels * floor_height_m
                _deg(receipt, "capability_gap", part_name,
                     f"{part_name}: height derived as {levels:g} "
                     f"levels x caller-stated floor height "
                     f"{floor_height_m:g} m = {height:.2f} m; a "
                     "derived height, not a measured one")
            else:
                why = ("no height_m and no levels" if levels is None
                       else "levels present but no caller-stated "
                            "floor_height_m to convert them")
                receipt.skipped.append(
                    f"{part_name}: {why}, skipped (height not "
                    "invented)")
                _deg(receipt, "capability_gap", part_name,
                     f"{part_name}: neighbour skipped -- {why}; "
                     "Parti does not invent a storey height")
                continue
            base_z = _finite_number(props.get("base_z_m", 0.0),
                                    f"{name} base_z_m")
            pending_neighbors.append((part_name, pts, height, base_z))

    if len(plot_candidates) > 1:
        raise ValueError(
            "multiple plot polygons "
            f"{[n for n, _ in plot_candidates]!r}: which one is the "
            "red line is the caller's decision; import one plot or "
            "mark the others as neighbors")
    all_pts = [p for _, pts in plot_candidates for p in pts] + \
        [p for _, pts, _, _ in pending_neighbors for p in pts]
    if all_pts:
        xs = [p[0] for p in all_pts]
        ys = [p[1] for p in all_pts]
        extent = math.hypot(max(xs) - min(xs), max(ys) - min(ys))
        if extent > _MAX_EXTENT_M:
            raise ValueError(
                f"import extent {extent:.0f} m exceeds "
                f"{_MAX_EXTENT_M:.0f} m: the local projection is "
                "not honest at that scale; split the import or "
                "supply a projected-CRS source (and check the "
                "coordinates really are degrees -- values that are "
                "already metres project to a continent)")
        if extent > _WARN_EXTENT_M:
            _deg(receipt, "capability_gap", "document",
                 f"import extent {extent:.0f} m: equirectangular "
                 "approximation error grows with distance from the "
                 "origin; treat far features as context, not "
                 "survey")

    # Translate so the plot bbox SW corner is the origin (the frame
    # WP-3 neighbour assessment and masterplan slots already use);
    # neighbours move identically. No plot -> origin-relative metres.
    tx = ty = 0.0
    if plot_candidates:
        _, pts = plot_candidates[0]
        tx = min(p[0] for p in pts)
        ty = min(p[1] for p in pts)
        shifted = [(x - tx, y - ty) for x, y in pts]
        if not _is_simple_polygon(shifted):
            raise ValueError(
                f"plot polygon {plot_candidates[0][0]!r} is "
                "self-intersecting; fix the red line at the source")
        receipt.plot_polygon_m = shifted
        receipt.plot_area_m2 = abs(signed_area(shifted))
        receipt.coordinate_statement += (
            f"; translated by ({-tx:.2f}, {-ty:.2f}) m so the plot "
            "bounding-box SW corner is (0, 0), neighbours shifted "
            "identically")
    used_names = set()
    for name, pts, height, base_z in pending_neighbors:
        shifted = [(x - tx, y - ty) for x, y in pts]
        unique = name
        suffix = 2
        while unique in used_names:
            unique = f"{name}-{suffix}"
            suffix += 1
        if unique != name:
            _deg(receipt, "capability_gap", name,
                 f"duplicate neighbour name {name!r} renamed to "
                 f"{unique!r} (WP-3 requires unique names)")
        used_names.add(unique)
        receipt.neighbors.append(NeighborBuilding(
            name=unique,
            min_x_m=min(p[0] for p in shifted),
            min_y_m=min(p[1] for p in shifted),
            max_x_m=max(p[0] for p in shifted),
            max_y_m=max(p[1] for p in shifted),
            height_m=height, base_z_m=base_z))
        receipt.neighbor_footprints_m[unique] = shifted
        if not _is_axis_aligned_rect(shifted):
            _deg(receipt, "capability_gap", unique,
                 f"{unique}: footprint is not an axis-aligned "
                 "rectangle; WP-3 consumes its bounding box (bounds, "
                 "not facade facts), true footprint retained in "
                 "neighbor_footprints_m")
    receipt.stats = {
        "feature_count": len(features),
        "plot_imported": bool(plot_candidates),
        "neighbor_count": len(receipt.neighbors),
        "skipped_count": len(receipt.skipped),
    }
    return receipt


# --- OBJ --------------------------------------------------------------

def import_obj(text, *, unit=None, source_frame=None,
               role="neighbors"):
    """Import OBJ context massing as neighbour AABBs, one per
    ``o``/``g`` group (ungrouped faces form one named group).

    ``unit`` and ``source_frame`` are required declarations (OBJ
    itself carries neither). ``role`` is ``neighbors`` only in v0:
    an OBJ red line is a 3D mesh, not a surveyed boundary, and
    deriving a plot polygon from it would be a guess wearing a
    contract's clothes.
    """
    if unit not in OBJ_UNITS_M:
        raise ValueError(
            f"unit must be declared as one of {sorted(OBJ_UNITS_M)}, "
            f"got {unit!r}: OBJ carries no units and Parti will not "
            "guess them from coordinate magnitude")
    if source_frame not in OBJ_FRAMES:
        raise ValueError(
            f"source_frame must be declared as one of "
            f"{sorted(OBJ_FRAMES)}, got {source_frame!r}: OBJ "
            "carries no axis frame")
    if role != "neighbors":
        raise ValueError(
            f"OBJ role {role!r} not supported in v0: OBJ imports "
            "as context massing (neighbors) only; a red line comes "
            "from GeoJSON or the site boundary tool, not from "
            "projecting a mesh")
    if not isinstance(text, str) or not text.strip():
        raise ValueError("OBJ text must be a non-empty string")

    scale = OBJ_UNITS_M[unit]
    pick = OBJ_FRAMES[source_frame]

    def convert(raw):
        vals = [raw[abs(i)] * (1 if i >= 0 else -1) for i in pick]
        return tuple(v * scale for v in vals)

    receipt = ImportReceipt(
        format="obj",
        coordinate_statement=(
            f"OBJ declared unit {unit!r} and frame "
            f"{source_frame!r} by the caller (OBJ itself carries "
            "neither); output metres, x east / y north / z up, "
            "authored origin preserved"))
    vertices = []
    groups = {}          # name -> list of vertex indices used by faces
    group_order = []
    current = None
    materials = []
    counts = {"faces": 0, "degenerate_faces": 0, "polygon_faces": 0,
              "vt": 0, "vn": 0, "lines_points": 0,
              "unsupported_statements": 0}

    def ensure_group(name):
        if name not in groups:
            groups[name] = []
            group_order.append(name)
        return name

    for lineno, raw_line in enumerate(text.splitlines(), 1):
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split()
        stmt, args = parts[0], parts[1:]
        if stmt == "v":
            if len(args) < 3:
                raise ValueError(f"OBJ line {lineno}: 'v' needs 3 "
                                 f"coordinates, got {line!r}")
            try:
                raw = tuple(float(a) for a in args[:3])
            except ValueError:
                raise ValueError(f"OBJ line {lineno}: non-numeric "
                                 f"vertex {line!r}") from None
            if not all(math.isfinite(v) for v in raw):
                raise ValueError(f"OBJ line {lineno}: non-finite "
                                 f"vertex {line!r}")
            if len(args) > 3:
                counts["unsupported_statements"] += 1
            vertices.append(convert(raw))
            if len(vertices) > _MAX_OBJ_VERTICES:
                raise ValueError(
                    f"OBJ exceeds {_MAX_OBJ_VERTICES} vertices; "
                    "decimate context massing before import")
        elif stmt in ("o", "g"):
            current = ensure_group(" ".join(args) or
                                   f"group_{len(group_order) + 1}")
        elif stmt == "usemtl":
            name = " ".join(args)
            if name and name not in materials:
                materials.append(name)
        elif stmt == "f":
            if len(args) < 3:
                raise ValueError(f"OBJ line {lineno}: face needs "
                                 f">= 3 vertices, got {line!r}")
            if current is None:
                current = ensure_group("ungrouped")
                _deg(receipt, "capability_gap", "ungrouped",
                     "faces before any o/g statement grouped as "
                     "'ungrouped' and named as such")
            idxs = []
            for token in args:
                head = token.split("/")[0]
                try:
                    idx = int(head)
                except ValueError:
                    raise ValueError(
                        f"OBJ line {lineno}: bad face index "
                        f"{token!r}") from None
                if idx == 0:
                    raise ValueError(f"OBJ line {lineno}: face index "
                                     "0 is invalid (OBJ is 1-based)")
                resolved = idx - 1 if idx > 0 \
                    else len(vertices) + idx
                if not 0 <= resolved < len(vertices):
                    raise ValueError(
                        f"OBJ line {lineno}: face index {idx} out "
                        f"of range for {len(vertices)} vertices")
                idxs.append(resolved)
            counts["faces"] += 1
            if len(idxs) > 3:
                counts["polygon_faces"] += 1
            if len(set(idxs)) < 3:
                counts["degenerate_faces"] += 1
                continue
            groups[current].extend(idxs)
        elif stmt == "vt":
            counts["vt"] += 1
        elif stmt == "vn":
            counts["vn"] += 1
        elif stmt in ("l", "p"):
            counts["lines_points"] += 1
        elif stmt in ("mtllib", "s"):
            counts["unsupported_statements"] += 1
        else:
            counts["unsupported_statements"] += 1

    if not vertices:
        raise ValueError("OBJ contains no vertices")
    if counts["faces"] == 0:
        raise ValueError(
            "OBJ contains vertices but no faces; a point cloud is "
            "not context massing and no bounding box will be "
            "invented from it")
    if materials:
        _deg(receipt, "capability_gap", "materials",
             f"OBJ material(s) {materials!r} reported, not mapped "
             "to Parti material slots; mapping by name similarity "
             "is refused, assign slots explicitly in a later pass")
    if counts["vt"] or counts["vn"]:
        _deg(receipt, "capability_gap", "uv_normals",
             f"{counts['vt']} vt / {counts['vn']} vn statement(s) "
             "dropped; context massing import is bounds-only")
    if counts["lines_points"]:
        _deg(receipt, "capability_gap", "lines_points",
             f"{counts['lines_points']} line/point statement(s) "
             "dropped; only faces form massing")
    if counts["degenerate_faces"]:
        _deg(receipt, "capability_gap", "faces",
             f"{counts['degenerate_faces']} degenerate face(s) "
             "(< 3 distinct vertices) dropped and counted")
    if counts["polygon_faces"]:
        _deg(receipt, "capability_gap", "faces",
             f"{counts['polygon_faces']} polygon face(s) with > 3 "
             "vertices: bounds use all their vertices (no "
             "triangulation claimed)")

    used = set()
    for name in group_order:
        idxs = groups[name]
        if not idxs:
            receipt.skipped.append(
                f"{name}: group has no faces, skipped")
            _deg(receipt, "capability_gap", name,
                 f"group {name!r} declared but has no faces; "
                 "skipped by name")
            continue
        pts = [vertices[i] for i in set(idxs)]
        unique = name
        suffix = 2
        while unique in used:
            unique = f"{name}-{suffix}"
            suffix += 1
        used.add(unique)
        min_x = min(p[0] for p in pts)
        max_x = max(p[0] for p in pts)
        min_y = min(p[1] for p in pts)
        max_y = max(p[1] for p in pts)
        min_z = min(p[2] for p in pts)
        max_z = max(p[2] for p in pts)
        if max_x <= min_x or max_y <= min_y or max_z <= min_z:
            receipt.skipped.append(
                f"{unique}: flat/degenerate bounds "
                f"({max_x - min_x:.2f} x {max_y - min_y:.2f} x "
                f"{max_z - min_z:.2f} m), skipped")
            _deg(receipt, "capability_gap", unique,
                 f"group {unique!r} bounds are flat in at least "
                 "one axis (a plane, not a mass); skipped rather "
                 "than padded to a fake volume")
            continue
        receipt.neighbors.append(NeighborBuilding(
            name=unique, min_x_m=min_x, min_y_m=min_y,
            max_x_m=max_x, max_y_m=max_y,
            height_m=max_z - min_z, base_z_m=min_z))
        _deg(receipt, "capability_gap", unique,
             f"{unique}: mesh reduced to its axis-aligned bounding "
             "box for WP-3 (bounds, not facade facts); roof form "
             "and setbacks inside the box are not represented")
    receipt.stats = {"vertex_count": len(vertices), **counts,
                     "material_names": materials,
                     "neighbor_count": len(receipt.neighbors),
                     "skipped_count": len(receipt.skipped)}
    return receipt


def import_external(fmt, payload, **kwargs):
    """Dispatch by declared format. glTF/IFC/SKP/RVT are named as
    unsupported rather than half-parsed."""
    if fmt == "geojson":
        return import_geojson(payload, **kwargs)
    if fmt == "obj":
        return import_obj(payload, **kwargs)
    raise ValueError(
        f"format {fmt!r} not supported in WP-12 v0 (supported: "
        "'geojson', 'obj'); glTF/IFC/SketchUp-native import is a "
        "named capability gap, not a silent no-op -- export OBJ "
        "from SketchUp/Rhino or GeoJSON from GIS in the meantime")
