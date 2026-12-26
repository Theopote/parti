"""Per-style architectural culture gene data modules."""
from .types import CAPABILITIES, DIMENSIONS, StyleGene
from .chinese import CHINESE_GENES
from .kyoto_machiya import KYOTO_MACHIYA_GENES
from .classical import CLASSICAL_GENES
from .ando_concrete import ANDO_CONCRETE_GENES
from .mediterranean_villa import MEDITERRANEAN_VILLA_GENES
from .nordic_timber import NORDIC_TIMBER_GENES
from .high_tech import HIGH_TECH_GENES
from .islamic_courtyard import ISLAMIC_COURTYARD_GENES
from .gothic_stone import GOTHIC_STONE_GENES
from .southeast_asian_tropical import SOUTHEAST_ASIAN_TROPICAL_GENES
from .art_deco_tower import ART_DECO_TOWER_GENES
from .brutalist_monolith import BRUTALIST_MONOLITH_GENES

__all__ = [
    "CAPABILITIES", "DIMENSIONS", "StyleGene",
    "CHINESE_GENES", "KYOTO_MACHIYA_GENES", "CLASSICAL_GENES",
    "ANDO_CONCRETE_GENES", "MEDITERRANEAN_VILLA_GENES",
    "NORDIC_TIMBER_GENES", "HIGH_TECH_GENES",
    "ISLAMIC_COURTYARD_GENES", "GOTHIC_STONE_GENES",
    "SOUTHEAST_ASIAN_TROPICAL_GENES", "ART_DECO_TOWER_GENES",
    "BRUTALIST_MONOLITH_GENES",
]
