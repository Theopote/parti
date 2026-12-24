"""Weathering contract v0 — vertex-colour writing rules + parameter map.

Adopted 2026-12-24 from an external UE material concept (see
docs/weathering-and-ui.md). The material-graph craft is sound and
adopted as the backend contract: vertex colour must not drive a
plain Lerp (airbrush gradient); masks are broken up by world-space
procedural noise through a HeightLerp-style contrast curve,
FinalMask = Saturate((VC x Intensity - (1 - Noise)) x Contrast),
so weathering bites into mortar joints and pores. Channels:
R rain streaks (vertically stretched noise), G moss (height fade +
low-frequency patches, crevices first), B edge wear (high-frequency
grunge, power-narrowed). Substrate layering and node/function names
(HeightLerp, Fuzz, HorizontalBlend...) are UE-side and unverified
until installed-machine spike; performance claims unmeasured.

What Python pins now: where vertex colour is *written* (geometry
rules: under drip lines, wall-base height fade, sharp-edge marks),
the mask formula, and the StyleDNA -> material-parameter mapping.
Default discipline: weathering is near-zero unless the style asks;
ArchViz clients usually want a new building, and an AI-default
grimy aesthetic must not kidnap the design. User can always zero it.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from .style import StyleDNA


def height_lerp_mask(vertex_value: float, intensity: float,
                     noise: float, contrast: float) -> float:
    """FinalMask = Saturate((VC x Intensity - (1 - Noise)) x
    Contrast). Noise in [0, 1] from the backend's world-space
    sampling; this formula is the contract both sides test against."""
    if not 0.0 <= noise <= 1.0:
        raise ValueError("noise must lie in [0, 1]")
    if contrast <= 0:
        raise ValueError("contrast must be > 0")
    return min(1.0, max(0.0, (vertex_value * intensity
                              - (1.0 - noise)) * contrast))


@dataclass(frozen=True)
class MaterialWeatheringParams:
    """StyleDNA weathering + palette roughness -> master-material
    instance parameters (MID injection contract). Scales are the
    source concept's starting values, to be tuned in spike, not
    measured facts."""
    rain_intensity: float
    moss_intensity: float
    moss_height_m: float
    edge_wear_intensity: float
    roughness_by_slot: dict = field(default_factory=dict)
    # Noise sampling contract (world-space, metres in Parti units;
    # backend converts): rain stretched ~9x vertically.
    rain_noise_scale_horizontal_m: float = 0.4    # source: /40 cm
    rain_noise_scale_vertical_m: float = 3.5      # source: /350 cm
    rain_contrast: float = 6.0                    # source range 4-8
    rain_wet_roughness: float = 0.25
    rain_dry_roughness: float = 0.85
    moss_roughness: float = 0.92
    moss_fuzz: float = 0.6          # Substrate param, verify in spike
    edge_noise_scale_m: float = 0.15              # source: /15 cm
    edge_contrast: float = 10.0
    edge_power: float = 2.0
    enabled: bool = True

    @property
    def is_near_zero(self) -> bool:
        return (self.rain_intensity < 0.01
                and self.moss_intensity < 0.01
                and self.edge_wear_intensity < 0.01)


def weathering_params(dna: StyleDNA,
                      enabled: bool = True) -> MaterialWeatheringParams:
    """Map Style DNA weathering law to material parameters. Disabled
    or unrequested weathering maps to exact zeros — off means off,
    not a tasteful default grime."""
    if not enabled:
        return MaterialWeatheringParams(
            rain_intensity=0.0, moss_intensity=0.0, moss_height_m=0.0,
            edge_wear_intensity=0.0,
            roughness_by_slot=dict(dna.material_roughness),
            enabled=False)
    return MaterialWeatheringParams(
        rain_intensity=dna.weathering_rain_streak,
        moss_intensity=1.0 if dna.weathering_moss_height_m > 0 else 0.0,
        moss_height_m=dna.weathering_moss_height_m,
        edge_wear_intensity=dna.weathering_edge_wear,
        roughness_by_slot=dict(dna.material_roughness),
        enabled=True)


@dataclass(frozen=True)
class VertexSample:
    """One backend vertex, in Parti metres, with the geometric facts
    the writing rules need. The backend computes under_drip /
    sharp_edge from geometry (eave/sill projection, dihedral angle);
    the rules here decide the colour."""
    height_m: float
    under_drip: bool = False      # below eave or window sill line
    sharp_edge: bool = False      # convex sharp edge (wear target)
    crevice: float = 0.0          # 0..1 joint/pore factor (moss first)


def write_vertex_color(sample: VertexSample,
                       params: MaterialWeatheringParams) -> tuple:
    """(R, G, B) vertex colour contract: R rain only under drip
    lines; G moss fading with height, boosted in crevices; B wear
    only on sharp edges. Near-zero params write near-zero colour —
    a new building stays new."""
    if not params.enabled or params.is_near_zero:
        return (0.0, 0.0, 0.0)
    r = params.rain_intensity if sample.under_drip else 0.0
    if params.moss_height_m > 0:
        fade = max(0.0, 1.0 - sample.height_m / params.moss_height_m)
        g = min(1.0, fade * (0.6 + 0.4 * sample.crevice)
                * params.moss_intensity)
    else:
        g = 0.0
    b = params.edge_wear_intensity if sample.sharp_edge else 0.0
    return (min(1.0, r), min(1.0, g), min(1.0, b))
