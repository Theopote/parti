"""BuildingPlan IR v0 — strong-typed intermediate representation.

Five layers: program / plan / massing / facade / material.
Design rules (from FormaCraft round-10 lessons):
- No loose envelope: unknown fields are rejected, never silently kept.
- Every element has a stable id and a source tag (llm / user / rule).
- Anything the system cannot express or satisfy is recorded in
  ``capability_gaps`` / ``degradations`` — degradation must speak.
Units: metres. Coordinates: x east, y north, origin at site SW corner.
"""
from __future__ import annotations

from dataclasses import dataclass, field, asdict
from enum import Enum
from typing import Optional

# Version of the serialised document form (schemas/*.json, presets/).
# Consumers reject an unknown version by name, never guess.
DOCUMENT_SCHEMA_VERSION = "1"


class Source(str, Enum):
    LLM = "llm"
    USER = "user"      # hand-edited; locked against regeneration by default
    RULE = "rule"      # filled in by deterministic rules


class RoomUse(str, Enum):
    LIVING = "living"
    BEDROOM = "bedroom"
    KITCHEN = "kitchen"
    BATHROOM = "bathroom"
    STUDY = "study"
    DINING = "dining"
    ENTRY = "entry"
    CORRIDOR = "corridor"
    CAFE_SEATING = "cafe_seating"
    COUNTER = "counter"
    STORAGE = "storage"
    OFFICE = "office"
    MEETING = "meeting"
    WC = "wc"
    UTILITY = "utility"
    # Added for small-office / multi-floor programs. PANTRY is distinct
    # from UTILITY: a tea point people gather at (adjacency to open
    # office matters), not plant/storage. STAIR is the vertical core:
    # solver-placed, identical footprint on every floor.
    PANTRY = "pantry"
    STAIR = "stair"


@dataclass
class RoomProgram:
    """One functional requirement. Area is a target, not a promise."""
    id: str
    use: RoomUse
    target_area_m2: float
    min_width_m: float = 2.4
    needs_daylight: bool = True
    adjacent_to: tuple = ()          # room ids the user asked to be next to
    source: Source = Source.LLM
    locked: bool = False             # hand-edited: solver must not move it
    floor: int = 0                   # storey this room belongs to (0=ground)

    def validate(self) -> list:
        errs = []
        if self.target_area_m2 <= 0:
            errs.append(f"room {self.id}: target_area_m2 must be > 0")
        if self.min_width_m <= 0:
            errs.append(f"room {self.id}: min_width_m must be > 0")
        if not isinstance(self.floor, int) or isinstance(self.floor, bool) \
                or self.floor < 0:
            errs.append(f"room {self.id}: floor must be an int >= 0")
        return errs


@dataclass
class Site:
    width_m: float                   # east-west
    depth_m: float                   # north-south
    entrance_edge: str = "south"     # south|north|east|west
    max_floors: int = 1
    floor_height_m: float = 3.0

    def validate(self) -> list:
        errs = []
        if self.width_m <= 0 or self.depth_m <= 0:
            errs.append("site dimensions must be > 0")
        if self.entrance_edge not in ("south", "north", "east", "west"):
            errs.append(f"bad entrance_edge {self.entrance_edge!r}")
        if self.max_floors < 1:
            errs.append("max_floors must be >= 1")
        if self.floor_height_m <= 0:
            errs.append("floor_height_m must be > 0")
        return errs

    @property
    def area_m2(self) -> float:
        return self.width_m * self.depth_m


@dataclass
class StairCore:
    """Vertical circulation core, reserved as a strip on one side.

    The solver reserves a full-depth strip of ``width_m`` along the
    ``anchor`` edge (east|west) on every floor; the stair itself
    (``width_m`` x ``depth_m``, default 2.4 x 5.4 m — a dog-leg stair
    footprint) sits at the strip's north end, identical x/y/w/d on
    every floor, and the rest of the strip is the landing. Rooms are
    sliced in the remaining rectangle, so nothing can overlap the core.
    """
    width_m: float = 2.4
    depth_m: float = 5.4
    anchor: str = "east"             # east | west (strip edge)

    def validate(self, site: "Site") -> list:
        errs = []
        if self.width_m <= 0 or self.depth_m <= 0:
            errs.append("stair core dimensions must be > 0")
        if self.anchor not in ("east", "west"):
            errs.append(f"bad stair core anchor {self.anchor!r}")
        if self.width_m >= site.width_m:
            errs.append("stair core width must leave room width "
                        f"(< site width {site.width_m} m)")
        if self.depth_m > site.depth_m:
            errs.append("stair core depth exceeds site depth "
                        f"({self.depth_m} > {site.depth_m} m)")
        return errs

    def fitted_to(self, site: "Site") -> tuple:
        """Core shrunk to fit ``site``, with each shrink named.

        For system-created mismatches only: a masterplan slot refit
        that shrinks a program below its declared core, or the
        solver's default core on a shallow site. A core the model
        declared against its own site is still rejected by
        ``validate`` -- this never launders a declared impossibility
        into a silent fit. Returns ``(core, adjustments)``; the
        caller must surface every adjustment as a degradation.
        Depth clamps to the site depth (the strip is full-depth
        anyway; the landing is what disappears). Width clamps to
        half the site width so rooms keep a slice beside the strip.
        A non-positive site dimension is left untouched so
        ``validate`` still names it.
        """
        width_m, depth_m = self.width_m, self.depth_m
        adjustments = []
        if site.depth_m > 0 and depth_m > site.depth_m:
            adjustments.append(
                f"stair core depth {depth_m:.2f}m exceeds site depth "
                f"{site.depth_m:.2f}m; core depth shrunk to "
                f"{site.depth_m:.2f}m (landing strip gone, dog-leg "
                "footprint compressed -- not honored as declared)")
            depth_m = site.depth_m
        if site.width_m > 0 and width_m >= site.width_m:
            fitted_w = round(site.width_m / 2.0, 3)
            adjustments.append(
                f"stair core width {width_m:.2f}m leaves no room "
                f"width on a {site.width_m:.2f}m site; core width "
                f"shrunk to {fitted_w:.2f}m -- not honored as "
                "declared")
            width_m = fitted_w
        if not adjustments:
            return self, []
        return StairCore(width_m=width_m, depth_m=depth_m,
                         anchor=self.anchor), adjustments


@dataclass
class Program:
    building_type: str               # house | cafe | small_office (v0)
    rooms: list                      # list[RoomProgram]
    site: Site
    corridor_width_m: float = 1.2    # 0 = no dedicated corridor strip
    stair_core: Optional[StairCore] = None  # None + multi-floor = default
                                            # core inserted, and reported

    @property
    def floors(self) -> list:
        """Sorted storeys the program occupies (at least [0])."""
        return sorted({r.floor for r in self.rooms}) or [0]

    def validate(self) -> list:
        errs = list(self.site.validate())
        ids = [r.id for r in self.rooms]
        if len(ids) != len(set(ids)):
            errs.append("duplicate room ids")
        by_id = {r.id: r for r in self.rooms}
        for r in self.rooms:
            errs += r.validate()
            if isinstance(r.floor, int) and r.floor >= self.site.max_floors:
                errs.append(
                    f"room {r.id}: floor {r.floor} exceeds site "
                    f"max_floors {self.site.max_floors}")
            for a in r.adjacent_to:
                if a not in ids:
                    errs.append(f"room {r.id}: adjacent_to unknown {a!r}")
                elif by_id[a].floor != r.floor:
                    # A shared wall cannot span storeys; say so instead
                    # of letting the solver chase an impossible wish.
                    errs.append(
                        f"room {r.id}: adjacent_to {a!r} is on floor "
                        f"{by_id[a].floor}, not floor {r.floor} "
                        "(cross-floor adjacency is not a shared wall)")
        if self.stair_core is not None:
            errs += self.stair_core.validate(self.site)
        return errs


@dataclass
class PlacedRoom:
    id: str
    use: RoomUse
    x: float
    y: float
    w: float
    d: float
    floor: int = 0
    source: Source = Source.RULE
    locked: bool = False

    @property
    def area_m2(self) -> float:
        return self.w * self.d

    def touches(self, other: "PlacedRoom", eps: float = 0.01) -> bool:
        """Share a wall segment (not just a corner point). Rooms on
        different floors never touch, however their footprints overlap
        in plan projection — vertical connection is the stair's job."""
        if self.floor != other.floor:
            return False
        x_overlap = min(self.x + self.w, other.x + other.w) - max(self.x, other.x)
        y_overlap = min(self.y + self.d, other.y + other.d) - max(self.y, other.y)
        side_by_side = (abs(self.x + self.w - other.x) < eps or
                        abs(other.x + other.w - self.x) < eps)
        stacked = (abs(self.y + self.d - other.y) < eps or
                   abs(other.y + other.d - self.y) < eps)
        return (side_by_side and y_overlap > eps) or (stacked and x_overlap > eps)


@dataclass
class Degradation:
    """A place where reality fell short of the program. Must be shown."""
    kind: str            # area_shortfall | adjacency_missed | no_daylight |
                         # min_width_violated | unreachable | site_overflow |
                         # core_misaligned | stair_missing |
                         # stair_unreachable | room_overlap | room_missing |
                         # floor_overflow | floor_mismatch | empty_floor | stair_fit |
                         # stair_core_defaulted | capability_gap |
                         # invalid_document | invalid_opening
    element_id: str
    detail: str


@dataclass
class FloorPlan:
    rooms: list                      # list[PlacedRoom], incl. corridor if any
    site: Site
    degradations: list = field(default_factory=list)

    def room(self, rid: str) -> Optional[PlacedRoom]:
        for r in self.rooms:
            if r.id == rid:
                return r
        return None

    @property
    def floors(self) -> list:
        return sorted({r.floor for r in self.rooms}) or [0]

    def rooms_on_floor(self, floor: int) -> list:
        return [r for r in self.rooms if r.floor == floor]

    def to_dict(self) -> dict:
        return {
            "site": asdict(self.site),
            "rooms": [asdict(r) for r in self.rooms],
            "degradations": [asdict(d) for d in self.degradations],
        }


@dataclass
class Massing:
    """Layer 3: volume. v0 derives a single box + roof form from plan;
    multi-box stacks live in parti.multibox (increment 16)."""
    footprint_w_m: float
    footprint_d_m: float
    floors: int
    floor_height_m: float
    roof: str = "flat"               # flat | gable | hip (enum, not free text)


@dataclass
class Facade:
    """Layer 4: openings discipline, not decoration."""
    window_ratio_target: float = 0.25
    entrance_edge: str = "south"
    style: str = "plain"             # constrained vocabulary, grows by review


@dataclass
class MaterialPalette:
    """Layer 5."""
    wall: str = "render_white"
    roof: str = "standing_seam_grey"
    floor: str = "oak"
    accent: str = "blackened_steel"


@dataclass
class BuildingPlan:
    """The full IR document. Candidates differ by ``candidate_index``;
    user-locked elements survive regeneration (see docs/buildingplan-ir.md)."""
    program: Program
    plan: Optional[FloorPlan] = None
    massing: Optional[Massing] = None
    facade: Facade = field(default_factory=Facade)
    materials: MaterialPalette = field(default_factory=MaterialPalette)
    capability_gaps: list = field(default_factory=list)  # intent we cannot express
    candidate_index: int = 0
    seed: int = 0
