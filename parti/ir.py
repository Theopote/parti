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

    def validate(self) -> list:
        errs = []
        if self.target_area_m2 <= 0:
            errs.append(f"room {self.id}: target_area_m2 must be > 0")
        if self.min_width_m <= 0:
            errs.append(f"room {self.id}: min_width_m must be > 0")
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
        return errs

    @property
    def area_m2(self) -> float:
        return self.width_m * self.depth_m


@dataclass
class Program:
    building_type: str               # house | cafe | small_office (v0)
    rooms: list                      # list[RoomProgram]
    site: Site
    corridor_width_m: float = 1.2    # 0 = no dedicated corridor strip

    def validate(self) -> list:
        errs = list(self.site.validate())
        ids = [r.id for r in self.rooms]
        if len(ids) != len(set(ids)):
            errs.append("duplicate room ids")
        for r in self.rooms:
            errs += r.validate()
            for a in r.adjacent_to:
                if a not in ids:
                    errs.append(f"room {r.id}: adjacent_to unknown {a!r}")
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
        """Share a wall segment (not just a corner point)."""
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
                         # min_width_violated | unreachable | site_overflow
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

    def to_dict(self) -> dict:
        return {
            "site": asdict(self.site),
            "rooms": [asdict(r) for r in self.rooms],
            "degradations": [asdict(d) for d in self.degradations],
        }


@dataclass
class Massing:
    """Layer 3: volume. v0 derives a single box + roof form from plan."""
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
