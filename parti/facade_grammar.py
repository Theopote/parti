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

Honest boundary (v0): this grammar decides bay/zone subdivision and
opening proportions. It does not emit geometry itself -- the form
compiler consumes it per wall segment, so a carved solid's rhythm
restarts per decomposition segment (named in docs). True arch/pointed
opening *shapes*, loggia depth and string-course sweeps in the form
path are not here yet and stay named degradations there.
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
    return FacadePlan(span_m=span_m, zones=zones,
                      bays=layout_facade_bays(span_m, dna, wwr),
                      degradations=degs)
