"""WP-7 Split-Grammar facade subdivision, v0 (Python contract).

Data-driven facade composition from StyleDNA parameters only --
never ``if style == X``. Two splits, in the CGA sense (adopted from
Esri CityEngine CGA split rules, adapted: our splits are bounded by
floor structure and named degradations instead of CGA's silent
scope shrinking; rejected: CGA's texture-only facade operations and
any merged facade score):

- Vertical split: ``tripartite_ratio`` (base/shaft/crown) apportioned
  to whole floors by largest remainder. A non-trivial ratio on fewer
  than 3 floors cannot form three zones and says so by name instead
  of pretending a 1-floor shed has a crown.
- Horizontal split: ``rhythm_pattern`` letters are bay width classes
  (A widest), repeated to fit the span at the target bay module, so
  ``A-B-A-B-A`` yields genuinely unequal bays with proportionally
  unequal openings. No pattern keeps the previous uniform bays
  exactly. ``corner_treatment`` closes the composition:
  ``solid_pier``/``chamfered_pilaster`` narrow the corner openings
  (solid corner), ``wrapped_glass`` extends them to 0.15 m of the
  corner (corner glazing), ``plain`` leaves them.

String courses mark the zone boundaries: ``string_course_boundaries``
names each base->shaft / shaft->crown junction by the floor level it
sits on, and ``string_course_profile_cm`` sizes the band from
``molding_complexity`` (adopted from classical string-course practice
-- a projecting horizontal band at each compositional division;
adapted: profile depth/height are parameter-scaled, not a copied
order profile; rejected: a fixed band at floor 1 regardless of the
declared ratio -- removed from the volume/masterplan path in
increment 66, which now consumes this grammar per volume).

Honest boundary: this grammar decides bay/zone subdivision, opening
proportions and string-course placement. It does not emit geometry
itself -- the form compiler consumes it per wall segment (a carved
solid's rhythm restarts per decomposition segment, its string
courses run per facade segment) and the volume/masterplan compiler
per MassingVolume (zones apportioned per volume, not building-wide;
both named in docs). True arch/pointed
opening *shapes* and loggia depth are not here yet and stay named
degradations there.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from .ir import Degradation

# Bay width class weights: A is the principal bay, B secondary, C+
# narrow. Ratios echo geometry.layout_wall_windows class widths
# (A 1.5 m / B 0.9 m) so the two rhythm consumers agree in spirit.
_CLASS_WEIGHTS = {"A": 1.30, "B": 0.85, "C": 0.65, "D": 0.55}
_MIN_WEIGHT = 0.50
ZONE_OPENING_HEIGHT_SCALE = {"base": 1.15, "shaft": 1.0, "crown": 0.80}
BASE_SILL_CAP_M = 0.45        # arcade-like base: openings start low
WRAPPED_GLASS_CORNER_MARGIN_M = 0.15
SOLID_CORNER_OPENING_FACTOR = 0.60
MIN_FACADE_SPAN_M = 2.2       # below this the wall stays solid
# String-course band: a plain ratio gets no band at all; where zones
# exist the band projects 6-18cm and stands 12-24cm tall, scaled by
# molding_complexity (classical 0.7 -> 14.4cm x 20.4cm, close to the
# old fixed 12x18cm band).
STRING_COURSE_MIN_PROTRUSION_M = 0.06
STRING_COURSE_PROTRUSION_SPAN_M = 0.12
STRING_COURSE_MIN_HEIGHT_M = 0.12
STRING_COURSE_HEIGHT_SPAN_M = 0.12


@dataclass(frozen=True)
class FacadeBay:
    letter: str               # rhythm class, "A" when uniform
    u0_m: float               # bay extent along the wall segment
    u1_m: float
    opening_u0_m: float       # opening extent (centred unless wrapped)
    opening_u1_m: float
    is_corner: bool = False

    @property
    def width_m(self) -> float:
        return self.u1_m - self.u0_m

    @property
    def opening_width_m(self) -> float:
        return self.opening_u1_m - self.opening_u0_m


@dataclass
class FacadePlan:
    span_m: float
    zones: dict = field(default_factory=dict)   # name -> tuple[floor]
    bays: list = field(default_factory=list)    # list[FacadeBay]
    string_courses: list = field(default_factory=list)
    degradations: list = field(default_factory=list)

    @property
    def opening_span_ratio(self) -> float:
        """Opening width / span for one floor. Not a WWR: opening
        heights differ per zone, so calling this WWR would lie."""
        if self.span_m <= 0:
            return 0.0
        return sum(b.opening_width_m for b in self.bays) / self.span_m

    def zone_of_floor(self, floor: int) -> str:
        for name, floors in self.zones.items():
            if floor in floors:
                return name
        return "shaft"

    def to_dict(self) -> dict:
        return {
            "span_m": round(self.span_m, 4),
            "zones": {k: list(v) for k, v in self.zones.items()},
            "bays": [{
                "letter": b.letter,
                "u0_m": round(b.u0_m, 4), "u1_m": round(b.u1_m, 4),
                "opening_u0_m": round(b.opening_u0_m, 4),
                "opening_u1_m": round(b.opening_u1_m, 4),
                "is_corner": b.is_corner,
            } for b in self.bays],
            "string_courses": [{
                "below_zone": c.below_zone,
                "above_zone": c.above_zone,
                "level_floor": c.level_floor,
            } for c in self.string_courses],
            "opening_span_ratio": round(self.opening_span_ratio, 4),
            "degradations": [
                {"kind": d.kind, "element_id": d.element_id,
                 "detail": d.detail} for d in self.degradations],
        }


def _class_weight(letter: str) -> float:
    return _CLASS_WEIGHTS.get(letter, _MIN_WEIGHT)


def split_facade_zones(floors: int, dna, element_id: str = "facade"):
    """Apportion tripartite_ratio to whole floors.

    Returns (zones, degradations): zones maps base/shaft/crown to
    floor tuples (empty zones omitted). Largest-remainder rounding;
    every zone with a positive ratio gets at least one floor when
    floors >= 3, stolen from the largest zone -- a declared crown
    must not round away silently."""
    if floors < 1:
        raise ValueError(f"floors must be >= 1, got {floors}")
    ratio = tuple(dna.tripartite_ratio)
    names = ("base", "shaft", "crown")
    if ratio == (0.0, 1.0, 0.0):
        return {"shaft": tuple(range(floors))}, []
    if floors < 3:
        return {"shaft": tuple(range(floors))}, [Degradation(
            "capability_gap", element_id,
            f"tripartite_ratio {ratio} cannot form base/shaft/crown "
            f"zones on {floors} floor(s); openings use shaft "
            "proportions on every floor")]
    raw = [r * floors for r in ratio]
    counts = [int(math.floor(v)) for v in raw]
    for i in sorted(range(3), key=lambda i: -(raw[i] - counts[i])):
        if sum(counts) >= floors:
            break
        counts[i] += 1
    for i in range(3):
        if ratio[i] > 0 and counts[i] == 0:
            donor = max(range(3), key=lambda j: counts[j])
            counts[donor] -= 1
            counts[i] = 1
    zones, start = {}, 0
    for name, count in zip(names, counts):
        if count:
            zones[name] = tuple(range(start, start + count))
        start += count
    return zones, []


@dataclass(frozen=True)
class StringCourseBoundary:
    below_zone: str
    above_zone: str
    level_floor: int   # band sits at this floor level (0 = ground)


def string_course_boundaries(floors: int, dna,
                             element_id: str = "facade"):
    """Zone junctions a string course should mark.

    Returns (boundaries, degradations) mirroring split_facade_zones:
    a plain (0,1,0) ratio has no junctions and no degradation; a
    non-trivial ratio under 3 floors has no junctions and the same
    named shortfall (callers already emitting the zone degradation
    must not emit this one twice)."""
    zones, degs = split_facade_zones(floors, dna, element_id)
    ordered = [(name, fls) for name, fls in zones.items() if fls]
    bounds = [StringCourseBoundary(below, above, fls_above[0])
              for (below, _), (above, fls_above)
              in zip(ordered, ordered[1:])]
    return bounds, degs


def string_course_profile_cm(dna) -> list:
    """Band cross-section [[u,v],...] in cm, u outward, v up from
    the boundary level; same point order as the masterplan path's
    fixed string-course profile."""
    mc = dna.molding_complexity
    if not math.isfinite(mc) or not 0.0 <= mc <= 1.0:
        raise ValueError(
            f"molding_complexity must lie in [0, 1], got {mc!r}")
    protrusion = round((STRING_COURSE_MIN_PROTRUSION_M
                        + STRING_COURSE_PROTRUSION_SPAN_M * mc) * 100, 2)
    height = round((STRING_COURSE_MIN_HEIGHT_M
                    + STRING_COURSE_HEIGHT_SPAN_M * mc) * 100, 2)
    return [[0.0, 0.0], [protrusion, 0.0],
            [protrusion, height], [0.0, height]]


def layout_facade_bays(span_m: float, dna, wwr: float) -> list:
    """Horizontal split of one wall segment into bays + openings.

    Uniform when the DNA declares no rhythm (previous compiler
    behaviour, opening formula included); unequal rhythm bays
    otherwise. Spans under MIN_FACADE_SPAN_M stay solid (no bays),
    matching the form compiler's existing threshold."""
    if not math.isfinite(span_m) or span_m <= 0:
        raise ValueError(f"span_m must be positive, got {span_m!r}")
    if not 0.0 <= wwr <= 0.9:
        raise ValueError(f"wwr must lie in [0, 0.9], got {wwr!r}")
    if span_m < MIN_FACADE_SPAN_M:
        return []
    max_win = dna.window_widths_m[-1] if dna.window_widths_m else 1.5
    bay_target = max(max_win + 0.8, 3.0)
    pattern = (dna.rhythm_pattern.split("-")
               if dna.rhythm_pattern else [])
    if pattern:
        # Repeat the whole pattern (never truncate it mid-rhythm:
        # A-B-A-B-A cut to A-B-A-B loses the closing A) choosing the
        # repetition whose mean bay is closest to the module.
        reps = min(range(1, 7),
                   key=lambda r: (abs(span_m / (len(pattern) * r)
                                      - bay_target), r))
        letters = pattern * reps
        weights = [_class_weight(c) for c in letters]
        widths = [span_m * w / sum(weights) for w in weights]
    else:
        n_bays = max(1, int(round(span_m / bay_target)))
        letters = ["A"] * n_bays
        widths = [span_m / n_bays] * n_bays
    bays, cursor = [], 0.0
    for i, (letter, width) in enumerate(zip(letters, widths)):
        if pattern:
            opening = min(
                max_win * _class_weight(letter) / _CLASS_WEIGHTS["A"],
                max(0.6, width * min(0.75, wwr * 2.1)))
        else:
            opening = min(max_win,
                          max(0.8, width * min(0.75, wwr * 2.1)))
        opening = min(opening, width - 0.3)
        is_corner = i == 0 or i == len(letters) - 1
        if is_corner and len(letters) > 1:
            if dna.corner_treatment in ("solid_pier",
                                        "chamfered_pilaster"):
                opening *= SOLID_CORNER_OPENING_FACTOR
            # wrapped_glass handled after centring, by extension.
        centre = cursor + width / 2.0
        o0, o1 = centre - opening / 2.0, centre + opening / 2.0
        if is_corner and len(letters) > 1 \
                and dna.corner_treatment == "wrapped_glass":
            if i == 0:
                o0 = WRAPPED_GLASS_CORNER_MARGIN_M
            if i == len(letters) - 1:
                o1 = span_m - WRAPPED_GLASS_CORNER_MARGIN_M
        bays.append(FacadeBay(letter, cursor, cursor + width,
                              o0, o1, is_corner))
        cursor += width
    return bays


def plan_facade(span_m: float, floors: int, dna, wwr: float,
                element_id: str = "facade") -> FacadePlan:
    """Full split: vertical zones + horizontal bays for one segment."""
    zones, degs = split_facade_zones(floors, dna, element_id)
    bounds, _ = string_course_boundaries(floors, dna, element_id)
    return FacadePlan(span_m=span_m, zones=zones,
                      bays=layout_facade_bays(span_m, dna, wwr),
                      string_courses=bounds,
                      degradations=degs)
