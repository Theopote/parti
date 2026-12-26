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
both named in docs). True arch/pointed opening shapes live here
too (``arch_opening_profile``: outline + stepped spandrel
decomposition both compilers consume); the recessed loggia
plan (``loggia_recess_plan``, increment 68) also lives here --
south bays only in both compilers, named there.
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


# --- True arch / pointed-arch opening shapes (WP-7 remainder) ---
# Borrowing, critically: the two-centred pointed arch is adopted
# from Gothic construction geometry (each arc's centre offset
# toward the opposite jamb, so the arcs meet in a point at the
# crown) and the round arch as an elliptical arc through the
# springing points (geometry.arch_points semantics); adapted:
# rise is parameter-driven (arch_rise_ratio x width/2, the
# existing DNA semantics, not redefined) and the wall hole is
# decomposed into stepped spandrel boxes because the shell
# channel is axis-aligned boxes -- the step underside never
# intrudes into the arch opening. Rejected: the previous
# trim-sweep-plus-two-cheeks fake (a rectangular hole wearing an
# arch line) and any texture/kit-only arch claim.
ARCH_SPANDREL_COLUMNS = 8
ARCH_MAX_RISE_FRACTION = 0.80   # of opening height; jamb stays real


@dataclass(frozen=True)
class ArchOpeningProfile:
    shape: str            # rectangular | round_arch | pointed_arch
    width_m: float
    height_m: float
    rise_m: float         # crown above springing line
    spring_m: float       # springing height above sill
    outline: tuple        # (u, z) rel. sill-left, CCW from (0,0)
    spandrel_boxes: tuple  # (u0, u1, z0, z1) rel., wall fill above arch
    notes: tuple = ()     # named shortfalls (rise capped, ...)

    @property
    def is_arched(self) -> bool:
        return self.shape != "rectangular"

    def curve_z(self, u_m: float) -> float:
        """Arch underside height at u (rel. sill); spring_m at jambs."""
        if not self.is_arched:
            return self.height_m
        half = self.width_m / 2.0
        x = min(max(u_m, 0.0), self.width_m) - half
        if self.shape == "round_arch":
            frac = max(0.0, 1.0 - (x / half) ** 2) if half else 0.0
            return self.spring_m + self.rise_m * math.sqrt(frac)
        # Two-centred: left arc centre at +a, right at -a (rel.
        # centre), radius a+half; a from rise^2 = a*width + half^2.
        a = (self.rise_m ** 2 - half ** 2) / self.width_m
        centre = a if x < 0 else -a
        radius = a + half
        return self.spring_m + math.sqrt(
            max(0.0, radius ** 2 - (x - centre) ** 2))


def arch_opening_profile(dna, width_m: float, height_m: float,
                         segments: int = 12) -> ArchOpeningProfile:
    """Opening outline + spandrel decomposition for one opening.

    Shape comes only from StyleDNA parameters: ``opening_shape``
    plus ``arch_rise_ratio`` (rise = ratio x width/2). A pointed
    arch needs ratio > 1 (rise above the semicircle); validation
    enforces that, this function raises rather than faking a
    point on a semicircle. Rise is capped at 80% of the opening
    height so a straight jamb remains; the cap is named in
    ``notes``, never silent."""
    if not (math.isfinite(width_m) and width_m > 0):
        raise ValueError(f"width_m must be positive, got {width_m!r}")
    if not (math.isfinite(height_m) and height_m > 0):
        raise ValueError(f"height_m must be positive, got {height_m!r}")
    if segments < 4:
        raise ValueError("segments must be >= 4")
    shape = getattr(dna, "opening_shape", "rectangular")
    ratio = dna.arch_rise_ratio
    if shape == "rectangular":
        if ratio > 0:
            raise ValueError(
                "opening_shape 'rectangular' conflicts with "
                f"arch_rise_ratio {ratio:g} > 0; declare "
                "round_arch/pointed_arch or set the ratio to 0")
        outline = ((0.0, 0.0), (width_m, 0.0),
                   (width_m, height_m), (0.0, height_m))
        return ArchOpeningProfile(shape, width_m, height_m, 0.0,
                                  height_m, outline, ())
    if shape not in ("round_arch", "pointed_arch"):
        raise ValueError(f"unknown opening_shape {shape!r}")
    if ratio <= 0:
        raise ValueError(
            f"opening_shape {shape!r} needs arch_rise_ratio > 0")
    if shape == "pointed_arch" and ratio <= 1.0:
        raise ValueError(
            "pointed_arch needs arch_rise_ratio > 1 (rise above "
            f"the semicircle), got {ratio:g}")
    notes = []
    rise = ratio * width_m / 2.0
    cap = ARCH_MAX_RISE_FRACTION * height_m
    if rise > cap:
        notes.append(
            f"{shape} rise {rise:.2f}m capped at {cap:.2f}m "
            f"({ARCH_MAX_RISE_FRACTION:.0%} of opening height) so "
            "a straight jamb remains")
        rise = cap
        if shape == "pointed_arch" and rise <= width_m / 2.0:
            notes.append(
                "capped rise no longer exceeds the semicircle; "
                "the crown point is lost at this opening size")
    spring = height_m - rise
    # Outline: sill -> right jamb -> arch right-to-left -> left jamb.
    probe = ArchOpeningProfile(shape, width_m, height_m, rise,
                               spring, (), ())
    pts = [(0.0, 0.0), (width_m, 0.0), (width_m, spring)]
    for i in range(1, segments):
        u = width_m * (1.0 - i / segments)
        pts.append((u, probe.curve_z(u)))
    pts.append((0.0, spring))
    # Stepped spandrel fill: per column, fill from the highest
    # curve point in that column up to the head, so fill never
    # intrudes into the opening (faceting is named in docs).
    boxes = []
    col = width_m / ARCH_SPANDREL_COLUMNS
    for i in range(ARCH_SPANDREL_COLUMNS):
        u0, u1 = i * col, (i + 1) * col
        samples = [probe.curve_z(u0), probe.curve_z(u1)]
        if u0 < width_m / 2.0 < u1:
            samples.append(height_m)
        z0 = max(samples)
        if height_m - z0 > 0.01:
            boxes.append((u0, u1, z0, height_m))
    return ArchOpeningProfile(shape, width_m, height_m, rise,
                              spring, tuple(pts), tuple(boxes),
                              tuple(notes))


# --- Recessed loggia (WP-7 remainder, increment 68) ---
# Borrowing, critically: the loggia as a roofed, side-open
# threshold room (Mediterranean gene loggia_threshold: depth
# enough for a table, same-level connection, rhythm aligned to
# bays) is adopted as a recess *inside* the facade line --
# mouth in the outer wall, back wall carrying the window,
# cheeks/slab/ceiling between. Adapted: depth is the StyleDNA
# parameter loggia_depth_m and the mouth reuses the bay opening
# so pier decomposition stays continuous. Rejected: the
# protruding cantilever balcony relabelled "loggia" (that is a
# balcony, already emitted as one) and a shallow decorative
# recess a person cannot stand in (gene taboo) -- below
# LOGGIA_MIN_DEPTH_M the plan refuses by name instead.
LOGGIA_MIN_DEPTH_M = 0.9
LOGGIA_MIN_INTERIOR_M = 1.8   # room depth left behind the back wall
LOGGIA_HEAD_BEAM_M = 0.35
LOGGIA_CHEEK_M = 0.12


@dataclass(frozen=True)
class LoggiaRecessPlan:
    depth_m: float        # outer wall inner face -> back wall face
    mouth_height_m: float  # floor -> underside of head beam
    notes: tuple = ()


def loggia_recess_plan(dna, building_depth_m: float,
                       floor_height_m: float):
    """Recess plan for one south bay, or (None, notes).

    Depth 0 is "no loggia" (no plan, no notes). A declared depth
    that cannot fit -- capped by the interior remainder, or
    under the stand-in minimum -- is named, never silently
    shrunk into a fake shallow recess."""
    declared = getattr(dna, "loggia_depth_m", 0.0)
    if not math.isfinite(declared) or declared < 0:
        raise ValueError(
            f"loggia_depth_m must be >= 0, got {declared!r}")
    if declared == 0:
        return None, ()
    if not (math.isfinite(building_depth_m)
            and building_depth_m > 0):
        raise ValueError("building_depth_m must be positive, "
                         f"got {building_depth_m!r}")
    if floor_height_m - LOGGIA_HEAD_BEAM_M < 1.9:
        return None, (
            f"loggia depth {declared:.2f}m not emitted: floor "
            f"height {floor_height_m:.2f}m leaves a mouth under "
            "1.9m clear",)
    notes = []
    depth = declared
    cap = building_depth_m - LOGGIA_MIN_INTERIOR_M
    if depth > cap:
        notes.append(
            f"loggia depth {declared:.2f}m capped at {cap:.2f}m "
            f"so {LOGGIA_MIN_INTERIOR_M:.1f}m of interior remains "
            "behind the back wall")
        depth = cap
    if depth < LOGGIA_MIN_DEPTH_M:
        notes.append(
            f"loggia not emitted: usable depth {depth:.2f}m is "
            f"under the {LOGGIA_MIN_DEPTH_M:.1f}m stand-in "
            "minimum (a shallower recess would be facade "
            "decoration, not a loggia)")
        return None, tuple(notes)
    return LoggiaRecessPlan(
        depth_m=round(depth, 4),
        mouth_height_m=round(floor_height_m - LOGGIA_HEAD_BEAM_M, 4),
        notes=tuple(notes)), tuple(notes)


# --- Diagonal struts (WP-7 remainder, increment 74) ---
# Borrowing, critically: the braced bay is adopted from high-tech
# practice (Pompidou gerberette frames, HSBC hanger trusses, the
# low-rise braced-frame variant the diagrid gene names) as real
# members on the structural bay module the compilers already use
# for exposed columns (3.6 m), alternating direction bay to bay
# so nodes land on floor lines (Warren-like), never as a diagonal
# line pattern on glass (gene taboo). Adapted: member size is a
# stated magnitude, not a structural calculation, and only the
# south/north facades carry struts in v0 -- east/west, node
# gussets, tie rods and any cantilever load claim stay named
# gaps in the compilers. Rejected: clamping an out-of-range
# angle into a decorative shallow/steep diagonal; a bay whose
# angle falls outside the efficient band refuses by name.
STRUT_BAY_MODULE_M = 3.6     # same module as exposed columns
STRUT_MIN_SPAN_M = 2.4       # narrower facade: no braced bay
STRUT_MIN_ANGLE_DEG = 25.0
STRUT_MAX_ANGLE_DEG = 65.0
STRUT_SECTION_M = 0.18       # magnitude, not sized structure
STRUT_FACE_OFFSET_M = 0.15   # member centreline off the wall face


@dataclass(frozen=True)
class DiagonalStrutPlan:
    bay_width_m: float
    angle_deg: float
    # (u0_m, u1_m, rises_right) per bay along the facade span
    bays: tuple = ()
    notes: tuple = ()


def diagonal_strut_plan(span_m: float, floor_height_m: float):
    """Braced-bay plan for one facade span, or (None, notes).

    Direction alternates per bay and repeats per floor, so the
    compilers emit one member per bay per floor with nodes on
    floor lines. An angle outside [25, 65] degrees refuses by
    name instead of emitting an inefficient diagonal."""
    if not (math.isfinite(span_m) and span_m > 0):
        raise ValueError(f"span_m must be positive, got {span_m!r}")
    if not (math.isfinite(floor_height_m) and floor_height_m > 0):
        raise ValueError(
            f"floor_height_m must be positive, "
            f"got {floor_height_m!r}")
    if span_m < STRUT_MIN_SPAN_M:
        return None, (
            f"diagonal struts not emitted: facade span "
            f"{span_m:.2f}m is under the {STRUT_MIN_SPAN_M:.1f}m "
            "braced-bay minimum",)
    n_bays = max(1, int(round(span_m / STRUT_BAY_MODULE_M)))
    bay_w = span_m / n_bays
    angle = math.degrees(math.atan2(floor_height_m, bay_w))
    if not STRUT_MIN_ANGLE_DEG <= angle <= STRUT_MAX_ANGLE_DEG:
        return None, (
            f"diagonal struts not emitted: bay {bay_w:.2f}m x "
            f"floor {floor_height_m:.2f}m gives a {angle:.0f} "
            f"degree diagonal, outside the "
            f"{STRUT_MIN_ANGLE_DEG:.0f}-{STRUT_MAX_ANGLE_DEG:.0f} "
            "degree efficient band (not clamped into "
            "decoration)",)
    bays = tuple(
        (round(i * bay_w, 4), round((i + 1) * bay_w, 4), i % 2 == 0)
        for i in range(n_bays))
    return DiagonalStrutPlan(
        bay_width_m=round(bay_w, 4), angle_deg=round(angle, 2),
        bays=bays), ()


# Lattice screen / 格栅 (WP-7 remainder, increment 75). Adopted:
# mashrabiya/jali and koshi practice -- a real slat array whose
# spacing is the privacy/shading decision, reported as porosity.
# Adapted: one flat rectangular-slat plan serves vertical louvers,
# horizontal fins and the perforated grid; profiled/turned members
# and operable sashes stay named gaps in the compilers. Rejected:
# a screen texture or one token louver per window claiming the
# declared spacing (the pre-75 volume path did exactly that), and
# clamping an out-of-band spacing into a decorative density.
LATTICE_SLAT_WIDTH_M = 0.04   # magnitude, not a sized member
LATTICE_MIN_SPACING_M = 0.06  # denser: slats eat the opening
LATTICE_MAX_SPACING_M = 0.45  # sparser: fins, not a screen
LATTICE_FACE_OFFSET_M = 0.15  # slat centreline off the wall face
LATTICE_KINDS = ("vertical", "horizontal", "grid")


@dataclass(frozen=True)
class LatticeScreenPlan:
    kind: str
    spacing_m: float          # actual, after fitting whole slats
    slat_width_m: float
    depth_m: float
    porosity: float           # open fraction, magnitude only
    vertical_centres_m: tuple = ()    # u offsets in the opening
    horizontal_centres_m: tuple = ()  # z offsets in the opening
    notes: tuple = ()


def lattice_screen_plan(opening_w_m: float, opening_h_m: float,
                        spacing_m: float, depth_m: float,
                        kind: str):
    """Slat plan for one opening, or (None, notes) refusing by name.

    Whole slats fit the opening (actual spacing reported, never
    the declared one when they differ). Spacing outside
    [0.06, 0.45]m, or a declared screen with no spacing/depth,
    refuses instead of inventing a density."""
    if kind not in LATTICE_KINDS:
        raise ValueError(f"kind must be one of {LATTICE_KINDS}")
    for name, v in (("opening_w_m", opening_w_m),
                    ("opening_h_m", opening_h_m)):
        if not (math.isfinite(v) and v > 0):
            raise ValueError(f"{name} must be positive, got {v!r}")
    if not (math.isfinite(spacing_m) and spacing_m > 0) \
            or not (math.isfinite(depth_m) and depth_m > 0):
        return None, (
            "lattice screen not emitted: shading spacing/depth "
            f"declared as {spacing_m:g}m/{depth_m:g}m -- a screen "
            "density is a design decision, not a default to "
            "invent",)
    if spacing_m < LATTICE_MIN_SPACING_M:
        return None, (
            f"lattice screen not emitted: spacing {spacing_m:g}m "
            f"is under the {LATTICE_MIN_SPACING_M:g}m minimum -- "
            f"{LATTICE_SLAT_WIDTH_M:g}m slats would eat the "
            "opening (a wall, not a screen; not clamped)",)
    if spacing_m > LATTICE_MAX_SPACING_M:
        return None, (
            f"lattice screen not emitted: spacing {spacing_m:g}m "
            f"exceeds the {LATTICE_MAX_SPACING_M:g}m screen "
            "maximum -- that is sparse fins, not a lattice "
            "(not clamped)",)

    def centres(span):
        n = max(1, int(round(span / spacing_m)))
        actual = span / n
        return tuple(round((i + 0.5) * actual, 4)
                     for i in range(n)), actual

    v_centres, v_actual = (centres(opening_w_m)
                           if kind in ("vertical", "grid")
                           else ((), spacing_m))
    h_centres, h_actual = (centres(opening_h_m)
                           if kind in ("horizontal", "grid")
                           else ((), spacing_m))
    porosity = 1.0
    if v_centres:
        porosity *= max(0.0, 1.0 - LATTICE_SLAT_WIDTH_M / v_actual)
    if h_centres:
        porosity *= max(0.0, 1.0 - LATTICE_SLAT_WIDTH_M / h_actual)
    actual = v_actual if v_centres else h_actual
    return LatticeScreenPlan(
        kind=kind, spacing_m=round(actual, 4),
        slat_width_m=LATTICE_SLAT_WIDTH_M, depth_m=depth_m,
        porosity=round(porosity, 4),
        vertical_centres_m=v_centres,
        horizontal_centres_m=h_centres), ()


# --- Eave brackets / 斗拱 (WP-7 remainder, increment 76) ---
# Borrowing, critically: the dougong logic in the chinese gene
# station (layered 出跳 carrying the eave back to the column
# head, densest shadow under the eave, never a decal on a wall
# face) is adopted as an abstract layered bracket -- a dou block
# on the column-head line, two tiers of outward arms (华栱
# direction) each carrying a transverse arm (横栱 direction) at
# its tip, projection growing tier by tier. Adapted: positions
# follow the same 3.6m column module the volume compiler places
# exposed columns on, so brackets land on column heads (corners
# included), and projection is bounded by the declared eave
# depth. Rejected: the pre-76 token KitInstance per bracket with
# no members, inferring brackets from a deep eave alone (a
# southeast_asian deep eave is not a dougong), and any claim of
# a historical 铺作 system -- 昂/耍头/转角铺作 and load sizing
# stay named gaps in the compilers.
BRACKET_BAY_MODULE_M = 3.6    # same module as exposed columns
BRACKET_MIN_SPAN_M = 2.4
BRACKET_MIN_EAVE_M = 0.45     # shallower: decal, not support
BRACKET_MAX_PROJECTION_M = 0.90
BRACKET_EAVE_CLEARANCE_M = 0.25  # projection stays under drip
BRACKET_SECTION_M = 0.14      # magnitude, not sized timber
BRACKET_STACK_M = 0.60        # dou base -> eave underside


@dataclass(frozen=True)
class EaveBracketPlan:
    positions_m: tuple        # u along facade (column heads)
    spacing_m: float          # actual, after fitting the module
    projection_m: float       # top tier outward reach from face
    # (z_below_eave_m, transverse_len_m, outward_len_m) per tier
    tiers: tuple = ()
    notes: tuple = ()


def eave_bracket_plan(span_m: float, eave_depth_m: float):
    """Layered bracket plan for one facade span, or (None, notes).

    A declared stepped_brackets strategy under an eave shallower
    than BRACKET_MIN_EAVE_M refuses by name: there is no overhang
    to carry, so a bracket would be wall decoration. Projection
    is capped under the eave drip line and the cap is named."""
    if not (math.isfinite(span_m) and span_m > 0):
        raise ValueError(f"span_m must be positive, got {span_m!r}")
    if not math.isfinite(eave_depth_m) or eave_depth_m < 0:
        raise ValueError(
            f"eave_depth_m must be >= 0, got {eave_depth_m!r}")
    if span_m < BRACKET_MIN_SPAN_M:
        return None, (
            f"eave brackets not emitted: facade span "
            f"{span_m:.2f}m is under the {BRACKET_MIN_SPAN_M:.1f}m "
            "minimum for a bracket bay",)
    if eave_depth_m < BRACKET_MIN_EAVE_M:
        return None, (
            f"eave brackets not emitted: declared "
            f"stepped_brackets under a {eave_depth_m:.2f}m eave "
            f"(under the {BRACKET_MIN_EAVE_M:.2f}m minimum) has "
            "no overhang to carry -- a bracket there would be "
            "wall decoration, not support (not clamped)",)
    notes = []
    projection = eave_depth_m - BRACKET_EAVE_CLEARANCE_M
    if projection > BRACKET_MAX_PROJECTION_M:
        notes.append(
            f"bracket projection capped at "
            f"{BRACKET_MAX_PROJECTION_M:.2f}m under the "
            f"{eave_depth_m:.2f}m eave; the remaining overhang "
            "is carried by the roof structure, not the bracket")
        projection = BRACKET_MAX_PROJECTION_M
    nx = max(2, int(round(span_m / BRACKET_BAY_MODULE_M)) + 1)
    positions = tuple(
        round(i * span_m / (nx - 1), 4) for i in range(nx))
    tiers = ((-0.42, 0.72, round(projection * 0.55, 4)),
             (-0.24, 0.54, round(projection, 4)))
    return EaveBracketPlan(
        positions_m=positions,
        spacing_m=round(span_m / (nx - 1), 4),
        projection_m=round(projection, 4),
        tiers=tiers, notes=tuple(notes)), tuple(notes)


# --- Perimeter gallery / 檐廊 (WP-7 remainder, increment 77) ---
# Borrowing, critically: the engawa / serambi / 回廊 threshold in
# the gene stations -- a stand-in-depth covered walk under the
# eave, columns on the structural module, the deck a real place
# to stand, sit and pass, not a fascia strip -- is adopted as a
# declared depth (StyleDNA.gallery_depth_m) driving deck, beam
# and column members in both compilers. Adapted: v0 wraps the
# south/east/west facades of a ground volume (north wrap, upper
# galleries and courtyard connection stay named gaps), column
# positions follow the same 3.6m module as exposed columns and
# brackets, and the entrance bay keeps a clear opening. Rejected:
# inferring a gallery from a deep eave alone (the pre-77 volume
# path did; a classical tripartite eave is not a portico and a
# deep eave is not an engawa), token column instances with no
# members, and clamping a sub-stand-in depth into decoration --
# under 0.9m refuses by name (gene guidance: 浅于站人深度只是
# 檐廊装饰).
GALLERY_BAY_MODULE_M = 3.6    # same module as exposed columns
GALLERY_MIN_DEPTH_M = 0.9     # stand-in minimum (engawa half-ken)
GALLERY_MAX_DEPTH_M = 2.4     # deeper is a room, capped by name
GALLERY_MIN_SPAN_M = 3.0
GALLERY_MIN_CLEAR_M = 2.1     # deck -> beam underside
GALLERY_BEAM_M = 0.25         # beam depth below clear height cap
GALLERY_CLEAR_CAP_M = 2.75
GALLERY_COLUMN_SECTION_M = 0.18  # magnitude, not sized timber


@dataclass(frozen=True)
class PerimeterGalleryPlan:
    depth_m: float            # wall face -> column line outer edge
    clear_height_m: float     # deck -> beam underside
    positions_m: tuple        # column u along the facade span
    spacing_m: float          # actual, after fitting the module
    notes: tuple = ()


def perimeter_gallery_plan(span_m: float, depth_m: float,
                           floor_height_m: float):
    """Gallery plan for one facade span, or (None, notes).

    Depth 0 is "no gallery" (no plan, no notes). A declared
    depth under the stand-in minimum, a span too narrow for a
    column bay, or a floor too low for clear passage refuses
    by name; a depth over the gallery maximum is capped and
    the cap is named, never silently shrunk."""
    if not (math.isfinite(span_m) and span_m > 0):
        raise ValueError(f"span_m must be positive, got {span_m!r}")
    if not math.isfinite(depth_m) or depth_m < 0:
        raise ValueError(
            f"gallery_depth_m must be >= 0, got {depth_m!r}")
    if not (math.isfinite(floor_height_m)
            and floor_height_m > 0):
        raise ValueError(
            f"floor_height_m must be positive, "
            f"got {floor_height_m!r}")
    if depth_m == 0:
        return None, ()
    if depth_m < GALLERY_MIN_DEPTH_M:
        return None, (
            f"perimeter gallery not emitted: declared depth "
            f"{depth_m:.2f}m is under the "
            f"{GALLERY_MIN_DEPTH_M:.1f}m stand-in minimum -- "
            "a shallower strip is eave decoration, not a "
            "gallery (not clamped)",)
    if span_m < GALLERY_MIN_SPAN_M:
        return None, (
            f"perimeter gallery not emitted: facade span "
            f"{span_m:.2f}m is under the "
            f"{GALLERY_MIN_SPAN_M:.1f}m column-bay minimum",)
    clear = min(GALLERY_CLEAR_CAP_M,
                floor_height_m - GALLERY_BEAM_M)
    if clear < GALLERY_MIN_CLEAR_M:
        return None, (
            f"perimeter gallery not emitted: floor height "
            f"{floor_height_m:.2f}m leaves {clear:.2f}m clear "
            f"under the beam, under the "
            f"{GALLERY_MIN_CLEAR_M:.1f}m passage minimum",)
    notes = []
    depth = depth_m
    if depth > GALLERY_MAX_DEPTH_M:
        notes.append(
            f"gallery depth {depth_m:.2f}m capped at "
            f"{GALLERY_MAX_DEPTH_M:.1f}m; deeper than that is "
            "a room, not a gallery")
        depth = GALLERY_MAX_DEPTH_M
    nx = max(2, int(round(span_m / GALLERY_BAY_MODULE_M)) + 1)
    positions = tuple(
        round(i * span_m / (nx - 1), 4) for i in range(nx))
    return PerimeterGalleryPlan(
        depth_m=round(depth, 4),
        clear_height_m=round(clear, 4),
        positions_m=positions,
        spacing_m=round(span_m / (nx - 1), 4),
        notes=tuple(notes)), tuple(notes)
