"""WP-11 v0: opt-in interior fit-out inside a FormRecipe envelope.

Strategic order (docs/master-blueprint.md): masterplan -> form ->
facade/style -> interior last, and only on request. This module is
that request. It is OFF by default: ``enabled=False`` returns an
empty receipt that says so, and no solver run happens. Turning it
on requires an explicit ``Program`` per node -- the fit-out never
invents a room program, never silently scales target areas to the
envelope, and never fits a rotated / bridge / plinth volume by
pretending it is an axis-aligned room box. Every skipped node,
unfitted volume, void the plan ignores, and room too small for its
furniture anchor is a named ``Degradation``.

What it emits (contract data, not UE geometry): placed rooms in
recipe world coordinates, partition wall segments with the interior
door ids that pierce them, interior doors, dog-leg stair flights
(reusing ``stair.plan_stair``), slab openings over stair cores, and
furniture *anchors* (a named footprint a later UE pass can dress;
no furniture model is claimed). The deterministic solver / doors /
stair layers are reused as-is; this module only adapts the envelope
(clear dimensions inside the exterior wall, floor height from the
node) and transforms local plan coordinates to recipe coordinates.

Borrowed, critically: the "shell first, fit-out as a separate
opt-in pass" split follows how ArchViz blockout tools keep massing
approval separate from interior dressing (adopted); auto-generating
a program from floor area alone (rejected -- that is the AI
architect's / user's decision, and inventing it silently is exactly
the fake-success pattern this project refuses); merged interior
quality scores (rejected, degradations stay itemised).
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field

from .form_grammar import FormRecipe, evaluate_form_recipe
from .interior_doors import generate_interior_doors
from .ir import Degradation, Program, RoomUse, Site
from .solver import evaluate, solve
from .stair import plan_stair

_EPS = 1e-9
# Roles/ops that are not room-bearing envelopes. Fitting rooms into a
# bridge or plinth by default would be a silent category error.
_NON_ROOM_OPS = ("plinth_base", "add_bridge")
_NON_ROOM_ROLES = ("plinth", "bridge", "void")
MIN_CLEAR_M = 3.0          # below this a slicing plan is not a room
MIN_FLOOR_HEIGHT_M = 2.4   # stated habitability floor, not a clamp
MAX_FLOOR_HEIGHT_M = 5.0   # above this floors/h is not storeys

# Furniture anchor footprint (w, d) per use: a placement claim only.
# Uses absent here (corridor/stair/entry/storage...) get no anchor,
# by design and stated in the receipt notes, not by omission.
ANCHOR_FOOTPRINTS = {
    RoomUse.LIVING: ("sofa_group", 2.4, 1.6),
    RoomUse.BEDROOM: ("bed", 1.6, 2.1),
    RoomUse.KITCHEN: ("kitchen_counter", 2.4, 0.65),
    RoomUse.BATHROOM: ("bath_suite", 1.7, 0.8),
    RoomUse.STUDY: ("desk", 1.4, 0.7),
    RoomUse.DINING: ("dining_table", 1.6, 0.95),
    RoomUse.CAFE_SEATING: ("cafe_tables", 2.4, 2.4),
    RoomUse.COUNTER: ("service_counter", 2.0, 0.7),
    RoomUse.OFFICE: ("desk_cluster", 2.4, 1.6),
    RoomUse.MEETING: ("meeting_table", 2.2, 1.1),
    RoomUse.WC: ("wc_suite", 1.2, 0.7),
    RoomUse.PANTRY: ("pantry_counter", 1.8, 0.65),
}


@dataclass
class InteriorFitOutParams:
    exterior_wall_m: float = 0.24
    partition_wall_m: float = 0.12
    seed: int = 0
    strategy: str = "balanced"

    def validate(self) -> None:
        if not (0 < self.exterior_wall_m < 1.0):
            raise ValueError(
                f"exterior_wall_m must be in (0, 1), "
                f"got {self.exterior_wall_m}")
        if not (0 < self.partition_wall_m < 0.5):
            raise ValueError(
                f"partition_wall_m must be in (0, 0.5), "
                f"got {self.partition_wall_m}")


@dataclass
class InteriorFitOutReceipt:
    enabled: bool
    recipe_name: str
    fitted_node_ids: list = field(default_factory=list)
    rooms: list = field(default_factory=list)
    partition_walls: list = field(default_factory=list)
    doors: list = field(default_factory=list)
    stair_flights: list = field(default_factory=list)
    slab_openings: list = field(default_factory=list)
    furniture_anchors: list = field(default_factory=list)
    degradations: list = field(default_factory=list)
    notes: list = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)


def _shared_segment(a, b):
    if a.floor != b.floor:
        return None
    y0, y1 = max(a.y, b.y), min(a.y + a.d, b.y + b.d)
    if y1 - y0 > 0.01:
        if abs(a.x + a.w - b.x) < 0.01:
            return ("v", a.x + a.w, y0, y1)
        if abs(b.x + b.w - a.x) < 0.01:
            return ("v", b.x + b.w, y0, y1)
    x0, x1 = max(a.x, b.x), min(a.x + a.w, b.x + b.w)
    if x1 - x0 > 0.01:
        if abs(a.y + a.d - b.y) < 0.01:
            return ("h", a.y + a.d, x0, x1)
        if abs(b.y + b.d - a.y) < 0.01:
            return ("h", b.y + b.d, x0, x1)
    return None


def fit_out_form_recipe(recipe: FormRecipe,
                        programs: dict | None = None,
                        enabled: bool = False,
                        params: InteriorFitOutParams | None = None,
                        ) -> InteriorFitOutReceipt:
    """Fit interiors into FormRecipe envelopes, only when asked.

    ``programs`` maps node id -> Program. Disabled (the default)
    returns an empty, self-describing receipt. Enabled without any
    program raises: a room program is a design decision, not a
    default this layer may invent.
    """
    params = params or InteriorFitOutParams()
    params.validate()
    evaluate_form_recipe(recipe)  # raises when the recipe is invalid
    receipt = InteriorFitOutReceipt(enabled=bool(enabled),
                                    recipe_name=recipe.name)
    if not enabled:
        receipt.notes.append(
            "interior fit-out disabled (opt-in, WP-11): envelope "
            "only, no rooms/walls/stairs/anchors generated; pass "
            "enabled=True with an explicit program per node to "
            "deepen the interior")
        return receipt
    if not programs:
        raise ValueError(
            "interior fit-out enabled but no program given: pass "
            "programs={node_id: Program}; this layer does not "
            "invent a room program from floor area")
    by_id = {n.id: n for n in recipe.nodes}
    unknown = sorted(set(programs) - set(by_id))
    if unknown:
        raise ValueError(
            f"programs reference unknown node ids {unknown}; "
            f"recipe nodes: {sorted(by_id)}")
    voids = [n for n in recipe.nodes if n.is_void]
    wall = params.exterior_wall_m

    for node in recipe.nodes:
        if node.is_void:
            continue
        if node.id not in programs:
            if node.op not in _NON_ROOM_OPS and \
                    node.role not in _NON_ROOM_ROLES and node.floors >= 1:
                receipt.degradations.append(Degradation(
                    "capability_gap", node.id,
                    "room-bearing volume not fitted: no program "
                    "assigned to this node (programs are per-node "
                    "by design, one program is not silently "
                    "duplicated into every wing)"))
            continue
        program = programs[node.id]
        if not isinstance(program, Program):
            raise ValueError(
                f"programs[{node.id!r}] must be a Program, "
                f"got {type(program).__name__}")
        skip = None
        if node.op in _NON_ROOM_OPS or node.role in _NON_ROOM_ROLES:
            skip = (f"{node.op}/{node.role} is not a room-bearing "
                    "envelope; interior fit-out refused, not "
                    "forced into a bridge/plinth")
        elif node.rotation_deg:
            skip = (f"rotated envelope ({node.rotation_deg} deg): "
                    "the slicing solver is axis-aligned; fitting "
                    "the unrotated box would put rooms outside "
                    "the real walls, so this node is skipped by "
                    "name until a rotated-plan pass exists")
        elif node.floors < 1:
            skip = "node declares 0 floors; nothing to fit out"
        clear_w, clear_d = node.w_m - 2 * wall, node.d_m - 2 * wall
        floor_h = node.h_m / node.floors if node.floors else 0.0
        if skip is None and (clear_w < MIN_CLEAR_M
                             or clear_d < MIN_CLEAR_M):
            skip = (f"clear interior {clear_w:.2f} x {clear_d:.2f} m "
                    f"inside a {wall:.2f} m exterior wall is below "
                    f"the stated {MIN_CLEAR_M} m minimum; skipped, "
                    "not shrunk into token rooms")
        if skip is None and not (MIN_FLOOR_HEIGHT_M - _EPS <= floor_h
                                 <= MAX_FLOOR_HEIGHT_M + _EPS):
            skip = (f"derived floor height {floor_h:.2f} m "
                    f"({node.h_m} m / {node.floors} floors) is "
                    f"outside the stated {MIN_FLOOR_HEIGHT_M}-"
                    f"{MAX_FLOOR_HEIGHT_M} m storey band; skipped, "
                    "floor count is not silently reinterpreted")
        prog_floors = max(program.floors) + 1 if program.rooms else 1
        if skip is None and prog_floors > node.floors:
            skip = (f"program occupies {prog_floors} floors but the "
                    f"envelope has {node.floors}; rooms are not "
                    "silently stacked or dropped")
        if skip is not None:
            receipt.degradations.append(
                Degradation("capability_gap", node.id, skip))
            continue
        for void in voids:
            ox = min(node.x_m + node.w_m, void.x_m + void.w_m) \
                - max(node.x_m, void.x_m)
            oy = min(node.y_m + node.d_m, void.y_m + void.d_m) \
                - max(node.y_m, void.y_m)
            oz = min(node.z_m + node.h_m, void.z_m + void.h_m) \
                - max(node.z_m, void.z_m)
            if ox > _EPS and oy > _EPS and oz > _EPS:
                receipt.degradations.append(Degradation(
                    "capability_gap", node.id,
                    f"carve void {void.id!r} intersects this "
                    "envelope; the slicing plan does not subtract "
                    "it, so rooms may overlap the void -- named, "
                    "not hidden"))
        target = sum(r.target_area_m2 for r in program.rooms)
        capacity = clear_w * clear_d * node.floors
        if target > capacity + _EPS:
            receipt.degradations.append(Degradation(
                "area_shortfall", node.id,
                f"program target area {target:.1f} m2 exceeds "
                f"clear envelope capacity {capacity:.1f} m2; "
                "target areas are NOT scaled down silently, the "
                "solver shortfall below is the honest result"))
        adapted = Program(
            building_type=program.building_type,
            rooms=list(program.rooms),
            site=Site(width_m=clear_w, depth_m=clear_d,
                      entrance_edge=program.site.entrance_edge,
                      max_floors=node.floors, floor_height_m=floor_h),
            corridor_width_m=program.corridor_width_m,
            stair_core=program.stair_core)
        errs = adapted.validate()
        if errs:
            receipt.degradations.append(Degradation(
                "capability_gap", node.id,
                "program does not validate inside this envelope: "
                + "; ".join(errs)))
            continue
        plan = solve(adapted, seed=params.seed,
                     strategy=params.strategy)
        receipt.fitted_node_ids.append(node.id)
        receipt.degradations.extend(evaluate(adapted, plan))
        ox, oy = node.x_m + wall, node.y_m + wall
        for r in plan.rooms:
            receipt.rooms.append({
                "id": f"{node.id}:{r.id}", "node_id": node.id,
                "room_id": r.id, "use": r.use.value,
                "floor": r.floor,
                "x_m": round(ox + r.x, 4), "y_m": round(oy + r.y, 4),
                "z_m": round(node.z_m + r.floor * floor_h, 4),
                "w_m": round(r.w, 4), "d_m": round(r.d, 4),
                "area_m2": round(r.area_m2, 3)})
            anchor = ANCHOR_FOOTPRINTS.get(r.use)
            if anchor is not None:
                kind, aw, ad = anchor
                if aw <= r.w + _EPS and ad <= r.d + _EPS:
                    receipt.furniture_anchors.append({
                        "id": f"{node.id}:{r.id}:{kind}",
                        "node_id": node.id, "room_id": r.id,
                        "kind": kind, "floor": r.floor,
                        "x_m": round(ox + r.x + (r.w - aw) / 2, 4),
                        "y_m": round(oy + r.y + (r.d - ad) / 2, 4),
                        "z_m": round(node.z_m + r.floor * floor_h, 4),
                        "w_m": aw, "d_m": ad})
                else:
                    receipt.degradations.append(Degradation(
                        "capability_gap", f"{node.id}:{r.id}",
                        f"room {r.w:.2f} x {r.d:.2f} m cannot hold "
                        f"its {kind} anchor footprint {aw} x {ad} "
                        "m; anchor omitted by name, not shrunk"))
            if r.use is RoomUse.STAIR and r.floor >= 1:
                receipt.slab_openings.append({
                    "id": f"{node.id}:{r.id}:slab_opening",
                    "node_id": node.id, "floor": r.floor,
                    "x_m": round(ox + r.x, 4),
                    "y_m": round(oy + r.y, 4),
                    "z_m": round(node.z_m + r.floor * floor_h, 4),
                    "w_m": round(r.w, 4), "d_m": round(r.d, 4)})
        doors = generate_interior_doors(adapted, plan)
        receipt.degradations.extend(doors.degradations)
        door_ids_by_wall: dict = {}
        for d in doors.doors:
            receipt.doors.append({
                "id": f"{node.id}:{d.id}", "node_id": node.id,
                "room_a": d.room_a, "room_b": d.room_b,
                "floor": d.floor, "orientation": d.orientation,
                "coord_m": round((ox if d.orientation == "v" else oy)
                                 + d.coord, 4),
                "offset_m": round((oy if d.orientation == "v" else ox)
                                  + d.offset_m, 4),
                "width_m": d.width_m, "height_m": d.height_m,
                "reason": d.reason})
            key = (d.floor, d.orientation, round(d.coord, 4))
            door_ids_by_wall.setdefault(key, []).append(
                f"{node.id}:{d.id}")
        rooms = list(plan.rooms)
        for i, a in enumerate(rooms):
            for b in rooms[i + 1:]:
                seg = _shared_segment(a, b)
                if seg is None:
                    continue
                orient, coord, s, e = seg
                receipt.partition_walls.append({
                    "id": f"{node.id}:wall:{a.id}:{b.id}",
                    "node_id": node.id, "floor": a.floor,
                    "room_a": a.id, "room_b": b.id,
                    "orientation": orient,
                    "coord_m": round(
                        (ox if orient == "v" else oy) + coord, 4),
                    "start_m": round(
                        (oy if orient == "v" else ox) + s, 4),
                    "end_m": round(
                        (oy if orient == "v" else ox) + e, 4),
                    "z_m": round(node.z_m + a.floor * floor_h, 4),
                    "height_m": round(floor_h, 4),
                    "thickness_m": params.partition_wall_m,
                    "door_ids": door_ids_by_wall.get(
                        (a.floor, orient, round(coord, 4)), [])})
        top = max((r.floor for r in rooms), default=0)
        for r in rooms:
            if r.use is RoomUse.STAIR and r.floor < top:
                flight, degs = plan_stair(r, floor_h)
                receipt.degradations.extend(degs)
                if flight is not None:
                    receipt.stair_flights.append({
                        "id": f"{node.id}:{r.id}:flight",
                        "node_id": node.id, "core_room_id": r.id,
                        "floor_from": r.floor,
                        "riser_count": flight.riser_count,
                        "riser_m": round(flight.riser_m, 4),
                        "tread_m": round(flight.tread_m, 4),
                        "steps": [{
                            "flight": s.flight, "index": s.index,
                            "x_m": round(ox + s.x, 4),
                            "y_m": round(oy + s.y, 4),
                            "z_top_m": round(node.z_m
                                             + r.floor * floor_h
                                             + s.z_top_m, 4),
                            "w_m": round(s.w, 4),
                            "d_m": round(s.d, 4)}
                            for s in flight.steps]})
    receipt.notes.append(
        "furniture anchors are named footprints for a later UE "
        "dressing pass, not furniture models; circulation/storage "
        "uses get no anchor by design")
    receipt.notes.append(
        "partition walls are centreline segments with door ids; "
        "wall solid geometry / UE emission is not in this v0")
    return receipt
