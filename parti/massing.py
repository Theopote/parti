"""Massing layer v0 — derive the volume from the plan, and evaluate it.

Until now ``BuildingPlan.massing`` was an IR placeholder nothing filled.
This module derives it deterministically from a solved ``FloorPlan``:
footprint, storeys, eaves/ridge height, gross floor area, net-to-gross
efficiency, wall area per orientation, roof geometry (flat / gable /
hip), envelope area and form factor (envelope / volume, the standard
compactness proxy). It mirrors the openings layer's shape: read the IR,
return a result object plus ``Degradation`` receipts, change nothing
else. :func:`apply_massing` is the one mutating helper; it writes the
derived ``Massing`` back into a ``BuildingPlan``.

Degradation speaks, as everywhere in Parti:

- floor area that is neither a program room nor circulation is named
  per floor (``unassigned_area``) instead of being silently absorbed
  into room areas — the remaining-area attribution the solver's
  tiling otherwise hides;
- rooms reaching beyond the site, storeys beyond ``site.max_floors``,
  and missing intermediate storeys (the massing must still stack
  through them) are named;
- optional limits (height, site coverage, minimum efficiency) report
  ``*_exceeded`` / ``efficiency_below_target`` when set and missed.
  They are opt-in because Parti has no zoning data: inventing a
  default limit would be a fake code claim.

Honest limits (v0): the footprint is the site rectangle. The solver
tiles the whole site; plot/footprint separation lives in
``parti.site.SiteContext`` (increment 14) and only reaches this
module as the coverage denominator when a context is passed —
without one, coverage is 1.0 by construction and the receipt says
so. There is still no L-shaped footprint. Single box only: no step-backs, no
podium/tower, no roof overhang, wall thickness ignored (areas are
to the site boundary, as the plan's are). Form factor is a geometry
proxy, not an energy simulation.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Optional

from .ir import (BuildingPlan, Degradation, FloorPlan, Massing, Program,
                 RoomUse)

_EPS = 0.01          # m, extent tolerance (matches PlacedRoom.touches)
_AREA_EPS = 0.05     # m2, below this a gap is rounding, not a finding
ROOFS = ("flat", "gable", "hip")
_CIRCULATION = (RoomUse.CORRIDOR, RoomUse.STAIR)


@dataclass
class MassingParams:
    """Roof form plus opt-in limits. ``roof_pitch_deg`` applies only to
    gable/hip (ignored for flat, not an error — a UI may keep the last
    pitch while flat is selected). Limits default to None = not
    checked; Parti ships no zoning defaults."""
    roof: str = "flat"               # flat | gable | hip
    roof_pitch_deg: float = 30.0
    max_height_m: Optional[float] = None      # to ridge
    max_coverage: Optional[float] = None      # footprint / site, (0, 1]
    min_efficiency: Optional[float] = None    # net program / GFA, (0, 1]

    def __post_init__(self):
        if self.roof not in ROOFS:
            raise ValueError(f"roof must be one of {ROOFS}, "
                             f"got {self.roof!r}")
        if self.roof != "flat" and not 5.0 <= self.roof_pitch_deg <= 60.0:
            raise ValueError("roof_pitch_deg for gable/hip must lie in "
                             f"[5, 60], got {self.roof_pitch_deg}")
        if self.max_height_m is not None and self.max_height_m <= 0:
            raise ValueError("max_height_m must be > 0")
        for name in ("max_coverage", "min_efficiency"):
            v = getattr(self, name)
            if v is not None and not 0 < v <= 1:
                raise ValueError(f"{name} must lie in (0, 1], got {v}")


@dataclass
class MassingMetrics:
    footprint_w_m: float
    footprint_d_m: float
    footprint_area_m2: float
    site_coverage: float             # footprint / site (1.0 in v0)
    floors: int                      # stacked storeys incl. empty ones
    eaves_height_m: float
    ridge_height_m: float            # == eaves for flat
    gross_floor_area_m2: float       # footprint x floors
    net_program_area_m2: float       # placed rooms excl. circulation
    circulation_area_m2: float       # corridor + stair/landing
    unassigned_area_m2: float        # GFA - net - circulation
    efficiency: float                # net / GFA
    volume_m3: float                 # box + roof volume
    wall_area_m2: dict               # orientation -> area, incl. gables
    roof_area_m2: float              # sloped surface, not projection
    envelope_area_m2: float          # walls + roof
    form_factor: float               # envelope / volume (1/m)


@dataclass
class MassingResult:
    massing: Massing
    metrics: MassingMetrics
    degradations: list = field(default_factory=list)


def _resolve(program_or_doc, plan):
    if isinstance(program_or_doc, BuildingPlan):
        doc = program_or_doc
        if doc.plan is None:
            raise ValueError("BuildingPlan has no floor plan yet; "
                             "solve before deriving massing")
        return doc.program, doc.plan
    if plan is None:
        raise ValueError("pass (program, plan) or a BuildingPlan")
    return program_or_doc, plan


def _roof_geometry(w: float, d: float, params: MassingParams):
    """(rise_m, roof_area_m2, roof_volume_m3, gable_wall_area_m2,
    gable_edges). Ridge runs along the longer axis; for a square
    footprint gable ridge runs east-west by convention."""
    if params.roof == "flat":
        return 0.0, w * d, 0.0, 0.0, ()
    pitch = math.radians(params.roof_pitch_deg)
    span, length = min(w, d), max(w, d)
    rise = (span / 2.0) * math.tan(pitch)
    if params.roof == "gable":
        slope = (span / 2.0) / math.cos(pitch)
        roof_area = 2.0 * slope * length
        roof_volume = 0.5 * span * rise * length
        gable_area = span * rise          # two triangles: 2 x 1/2 span rise
        edges = ("east", "west") if w >= d else ("north", "south")
        return rise, roof_area, roof_volume, gable_area, edges
    # hip: every facet at the same pitch, so sloped area is the
    # projection divided by cos(pitch) exactly. Volume by prismatoid:
    # bottom footprint, mid section shrunk by span/4 on each side,
    # top a ridge segment (zero area).
    roof_area = (w * d) / math.cos(pitch)
    mid_area = (w - span / 2.0) * (d - span / 2.0)
    roof_volume = rise / 6.0 * (w * d + 4.0 * mid_area)
    return rise, roof_area, roof_volume, 0.0, ()


def derive_massing(program_or_doc, plan: FloorPlan = None,
                   params: MassingParams = None,
                   site_context=None) -> MassingResult:
    """Derive massing + metrics + degradations from a solved plan.
    Pure: same plan and params, same result. ``site_context``
    (parti.site.SiteContext, increment 14) splits plot from
    footprint: coverage is then footprint / plot instead of the
    v0 identity 1.0. Envelope/setback findings stay with
    ``evaluate_site``; they are not duplicated here."""
    program, plan = _resolve(program_or_doc, plan)
    params = params or MassingParams()
    site = program.site
    w, d = site.width_m, site.depth_m
    footprint = w * d
    degradations = []

    placed_floors = plan.floors
    floors = max(placed_floors) + 1
    for f in range(floors):
        if f not in placed_floors:
            degradations.append(Degradation(
                "empty_floor", f"floor_{f}",
                f"no rooms placed on floor {f}; massing still stacks "
                f"{floors} storeys through it"))
    if floors > site.max_floors:
        degradations.append(Degradation(
            "floor_overflow", "massing",
            f"plan stacks {floors} storeys, site max_floors is "
            f"{site.max_floors}"))

    net = circulation = 0.0
    for floor in placed_floors:
        rooms = plan.rooms_on_floor(floor)
        for r in rooms:
            if r.x < -_EPS or r.y < -_EPS or r.x + r.w > w + _EPS \
                    or r.y + r.d > d + _EPS:
                degradations.append(Degradation(
                    "footprint_overflow", r.id,
                    f"room reaches x {r.x:.2f}..{r.x + r.w:.2f}, "
                    f"y {r.y:.2f}..{r.y + r.d:.2f} m, beyond the "
                    f"{w:.2f} x {d:.2f} m footprint"))
        placed_area = sum(r.area_m2 for r in rooms)
        gap = footprint - placed_area
        if gap > _AREA_EPS:
            degradations.append(Degradation(
                "unassigned_area", f"floor_{floor}",
                f"{gap:.1f} m2 of floor {floor} is neither a program "
                "room nor circulation; it is not absorbed into room "
                "areas"))
        elif gap < -_AREA_EPS:
            degradations.append(Degradation(
                "unassigned_area", f"floor_{floor}",
                f"placed rooms exceed the footprint by {-gap:.1f} m2 "
                f"on floor {floor} (overlap or overflow; see plan "
                "evaluation)"))
        net += sum(r.area_m2 for r in rooms if r.use not in _CIRCULATION)
        circulation += sum(r.area_m2 for r in rooms
                           if r.use in _CIRCULATION)

    eaves = floors * site.floor_height_m
    rise, roof_area, roof_volume, gable_area, gable_edges = \
        _roof_geometry(w, d, params)
    ridge = eaves + rise
    wall_area = {"south": w * eaves, "north": w * eaves,
                 "east": d * eaves, "west": d * eaves}
    for edge in gable_edges:
        wall_area[edge] += gable_area / 2.0
    envelope = sum(wall_area.values()) + roof_area
    volume = footprint * eaves + roof_volume
    gfa = footprint * floors
    efficiency = net / gfa if gfa else 0.0
    plot_area = site_context.plot_area_m2 if site_context is not None \
        else site.area_m2
    coverage = footprint / plot_area if plot_area else 0.0

    if params.max_height_m is not None and ridge > params.max_height_m:
        degradations.append(Degradation(
            "height_limit_exceeded", "massing",
            f"ridge height {ridge:.2f} m exceeds limit "
            f"{params.max_height_m:.2f} m"))
    if params.max_coverage is not None and coverage > params.max_coverage:
        degradations.append(Degradation(
            "coverage_exceeded", "massing",
            f"site coverage {coverage:.2f} exceeds limit "
            f"{params.max_coverage:.2f}"
            + ("; no SiteContext supplied, so the footprint is "
               "the whole site by construction"
               if site_context is None else
               f" (footprint {footprint:.1f} m2 on a "
               f"{plot_area:.1f} m2 plot)")))
    if params.min_efficiency is not None \
            and efficiency < params.min_efficiency:
        degradations.append(Degradation(
            "efficiency_below_target", "massing",
            f"net-to-gross efficiency {efficiency:.2f} below target "
            f"{params.min_efficiency:.2f} (circulation "
            f"{circulation:.1f} m2 of {gfa:.1f} m2 GFA)"))

    metrics = MassingMetrics(
        footprint_w_m=w, footprint_d_m=d, footprint_area_m2=footprint,
        site_coverage=coverage, floors=floors, eaves_height_m=eaves,
        ridge_height_m=ridge, gross_floor_area_m2=gfa,
        net_program_area_m2=net, circulation_area_m2=circulation,
        unassigned_area_m2=gfa - net - circulation,
        efficiency=efficiency, volume_m3=volume, wall_area_m2=wall_area,
        roof_area_m2=roof_area, envelope_area_m2=envelope,
        form_factor=envelope / volume if volume else 0.0)
    massing = Massing(footprint_w_m=w, footprint_d_m=d, floors=floors,
                      floor_height_m=site.floor_height_m,
                      roof=params.roof)
    return MassingResult(massing=massing, metrics=metrics,
                         degradations=degradations)


def apply_massing(doc: BuildingPlan,
                  params: MassingParams = None,
                  site_context=None) -> MassingResult:
    """Derive massing for a BuildingPlan and store it in ``doc.massing``
    (the IR layer that was previously always None). Returns the full
    result so the caller can show metrics and degradations."""
    result = derive_massing(doc, params=params,
                            site_context=site_context)
    doc.massing = result.massing
    return result
