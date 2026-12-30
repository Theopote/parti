"""Core 3-channel HybridCompiledScene v2 dataclasses, frame helpers, and builders."""
from __future__ import annotations

import math
from dataclasses import asdict, dataclass, field

from ..compile import MATERIAL_SLOTS
from ..geometry import to_ue_cm
from ..style import StyleDNA
from ..typology import MassingVolume

HYBRID_SCHEMA_VERSION = "2"
HYBRID_FRAME = "ue_cm:x_east,y_south,z_up"
_SLOT_BY_NAME = {name: number for number, name in MATERIAL_SLOTS.items()}
SLOT = {
    "slab": _SLOT_BY_NAME["slab"],
    "floor": _SLOT_BY_NAME["slab"],
    "primary_wall": _SLOT_BY_NAME["primary_wall"],
    "wall": _SLOT_BY_NAME["primary_wall"],
    "glass": _SLOT_BY_NAME["glass"],
    "roof_surface": _SLOT_BY_NAME["roof_surface"],
    "roof": _SLOT_BY_NAME["roof_surface"],
    "trim": _SLOT_BY_NAME["trim"],
    "accent": _SLOT_BY_NAME["trim"],
}
EPS = 1e-6
DOOR_ROLES = ("main", "entry_wing", "podium")


def window_kit_tag(dna: StyleDNA) -> str:
    if dna.opening_shape == "pointed_arch":
        return "window_pointed_arch"
    if dna.opening_shape == "round_arch":
        return "window_arched"
    return ("window_ribbon"
            if 0 < dna.opening_aspect_ratio <= 0.35
            else "window_standard")


def validate_dna(dna: StyleDNA) -> None:
    """Reject an invalid StyleDNA at the compiler door.

    Without this, ``roof="mansard"`` silently compiled as gable and a
    negative window width reached the UE contract as a negative
    ``target_bounds_cm`` — validation existed but this entry point
    never called it.
    """
    errs = dna.validate()
    if errs:
        raise ValueError(
            f"invalid StyleDNA {dna.id!r}: " + "; ".join(errs))



def validate_volume(vol: MassingVolume) -> None:
    for name in ("x_m", "y_m", "w_m", "d_m", "floor_height_m"):
        v = getattr(vol, name)
        if isinstance(v, bool) or not isinstance(v, (int, float)) \
                or not math.isfinite(v):
            raise ValueError(
                f"volume {vol.id!r}: {name} must be finite, got {v!r}")
    if vol.w_m <= 0 or vol.d_m <= 0:
        raise ValueError(
            f"volume {vol.id!r}: footprint must be positive, "
            f"got {vol.w_m:g}x{vol.d_m:g}m")
    if vol.floors < 1:
        raise ValueError(
            f"volume {vol.id!r}: floors must be >= 1, got {vol.floors}")
    if vol.base_floor < 0:
        raise ValueError(
            f"volume {vol.id!r}: base_floor must be >= 0, "
            f"got {vol.base_floor}")
    if vol.floor_height_m <= 0:
        raise ValueError(
            f"volume {vol.id!r}: floor_height_m must be > 0, "
            f"got {vol.floor_height_m:g}")


@dataclass
class ShellFace:
    kind: str            # plinth | exterior_wall | partition | slab |
                         # roof | gable | parapet | courtyard_paving | plaza_paving |
                         # terrace_platform | retaining_wall | site_steps |
                         # corridor_paving
    semantic_id: str
    material_slot: int
    vertices: list       # indices into ShellMesh.vertices_cm


@dataclass
class ShellMesh:
    id: str
    building_id: str
    style_id: str
    vertices_cm: list    # list[[x, y, z], ...]
    faces: list          # list[ShellFace]


@dataclass
class ProfileSweep:
    id: str
    building_id: str
    kind: str            # cornice | plinth_trim | string_course | window_trim | roof_ridge
    semantic_id: str
    material_slot: int
    path_cm: list        # list[[x, y, z], ...] 3D polyline in UE cm
    profile_2d_cm: list  # list[[u, v], ...] 2D cross-section in cm
    closed_path: bool = False


@dataclass
class KitInstance:
    id: str
    building_id: str
    semantic_role: str   # window_assembly | door_assembly | column |
                         # shading_louver | ornament_node | accent_light
    kit_tag: str         # e.g. window_arched | window_standard | column_circular |
                         # louver_vertical | abstracted_dougong | wash_light
    style_id: str
    material_slot: int
    location_cm: list    # [x, y, z]
    rotation_deg: list   # [pitch, yaw, roll]
    target_bounds_cm: list  # [width_cm, depth_cm, height_cm]
    semantic_id: str


@dataclass
class HybridCompileMetrics:
    building_count: int
    shell_count: int
    vertex_count: int
    face_count: int
    sweep_count: int
    instance_count: int
    instance_counts_by_role: dict
    courtyard_count: int
    styles_used: list


@dataclass
class HybridCompiledScene:
    schema_version: str
    frame: str
    units: str
    scene_name: str
    shells: list         # list[ShellMesh]
    sweeps: list         # list[ProfileSweep]
    instances: list      # list[KitInstance]
    material_palettes: dict  # style_id -> {wall, roof, floor, accent}
    metrics: HybridCompileMetrics
    # Increment 120: style_id -> TectonicKit bindings + UE MID
    # application receipt, so UE consumes declared PBR starting
    # parameters instead of guessing from semantic-name
    # substrings. Empty only for hand-built scenes; compilers
    # fill it and name unknown style ids as degradations.
    tectonic_kits: dict = field(default_factory=dict)
    degradations: list = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)


def rotate_xy(x_m: float, y_m: float, rotation_deg: float,
               pivot_m: tuple[float, float]) -> tuple[float, float]:
    """Rotate a plan point CCW (x east, y north) about a pivot."""
    if not rotation_deg:
        return x_m, y_m
    rad = math.radians(rotation_deg)
    cos_r, sin_r = math.cos(rad), math.sin(rad)
    dx, dy = x_m - pivot_m[0], y_m - pivot_m[1]
    return (pivot_m[0] + dx * cos_r - dy * sin_r,
            pivot_m[1] + dx * sin_r + dy * cos_r)


class ShellBuilder:
    def __init__(self, mesh_id: str, building_id: str, style_id: str,
                 offset_m: tuple[float, float, float] = (0.0, 0.0, 0.0),
                 rotation_deg: float = 0.0,
                 pivot_m: tuple[float, float] = (0.0, 0.0)):
        self.mesh_id = mesh_id
        self.building_id = building_id
        self.style_id = style_id
        self.ox, self.oy, self.oz = offset_m
        # WP-4: local (unrotated) geometry is rotated about the
        # pivot at vertex emission, so every box/face helper above
        # stays axis-aligned in local space while the shell lands
        # rotated in the scene. Rotation is CCW in Parti plan
        # coordinates (x east, y north).
        self.rotation_deg = rotation_deg
        self.pivot_m = pivot_m
        self._verts: list[tuple[float, float, float]] = []
        self._vmap: dict[tuple[float, float, float], int] = {}
        self.faces: list[ShellFace] = []

    def _v(self, p_m: tuple[float, float, float]) -> int:
        rx, ry = rotate_xy(p_m[0], p_m[1], self.rotation_deg,
                            self.pivot_m)
        wx = round(rx + self.ox, 5)
        wy = round(ry + self.oy, 5)
        wz = round(p_m[2] + self.oz, 5)
        key = (wx, wy, wz)
        idx = self._vmap.get(key)
        if idx is None:
            idx = len(self._verts)
            self._vmap[key] = idx
            self._verts.append(key)
        return idx

    def face(self, kind: str, semantic_id: str, slot_name: str,
             pts_m: list[tuple[float, float, float]]) -> None:
        # Reverse ring so right-hand normal stays outward after y-flip in to_ue_cm
        indices = [self._v(p) for p in reversed(pts_m)]
        self.faces.append(ShellFace(kind, semantic_id, SLOT[slot_name], indices))

    def box(self, kind: str, semantic_id: str, slot_name: str,
            x0: float, y0: float, z0: float,
            x1: float, y1: float, z1: float) -> bool:
        if x1 - x0 <= EPS or y1 - y0 <= EPS or z1 - z0 <= EPS:
            return False
        c = [
            (x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0),
            (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1),
        ]
        for ring in (
            (0, 3, 2, 1), (4, 5, 6, 7),
            (0, 1, 5, 4), (2, 3, 7, 6),
            (0, 4, 7, 3), (1, 2, 6, 5),
        ):
            self.face(kind, semantic_id, slot_name, [c[i] for i in ring])
        return True

    def build(self) -> ShellMesh:
        verts_cm = [list(to_ue_cm(x, y, z)) for x, y, z in self._verts]
        return ShellMesh(
            id=self.mesh_id,
            building_id=self.building_id,
            style_id=self.style_id,
            vertices_cm=verts_cm,
            faces=self.faces,
        )


def pt_ue(x_m: float, y_m: float, z_m: float,
           offset_m: tuple[float, float, float],
           rotation_deg: float = 0.0,
           pivot_m: tuple[float, float] = (0.0, 0.0)) -> list[float]:
    rx, ry = rotate_xy(x_m, y_m, rotation_deg, pivot_m)
    return list(to_ue_cm(rx + offset_m[0], ry + offset_m[1],
                         z_m + offset_m[2]))


def build_metrics(
    building_count: int,
    courtyard_count: int,
    shells: list[ShellMesh],
    sweeps: list[ProfileSweep],
    instances: list[KitInstance],
    styles_used: list[str],
) -> HybridCompileMetrics:
    by_role: dict[str, int] = {}
    for inst in instances:
        by_role[inst.semantic_role] = by_role.get(inst.semantic_role, 0) + 1
    return HybridCompileMetrics(
        building_count=building_count,
        shell_count=len(shells),
        vertex_count=sum(len(s.vertices_cm) for s in shells),
        face_count=sum(len(s.faces) for s in shells),
        sweep_count=len(sweeps),
        instance_count=len(instances),
        instance_counts_by_role=by_role,
        courtyard_count=courtyard_count,
        styles_used=sorted(set(styles_used)),
    )


# Increment 192 (architecture queue P2-1, second batch): the helpers
# above are the compiler subpackage's shared internal API, imported by
# sibling compiler modules and the hybrid_compiler facade, so they carry
# public names; the underscore spellings remain as aliases.
_ShellBuilder = ShellBuilder
_pt_ue = pt_ue
_build_metrics = build_metrics
_validate_dna = validate_dna
_rotate_xy = rotate_xy
_window_kit_tag = window_kit_tag
_EPS = EPS
_SLOT = SLOT
_validate_volume = validate_volume
_DOOR_ROLES = DOOR_ROLES
