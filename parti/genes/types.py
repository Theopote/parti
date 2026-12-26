"""Typed StyleGene dataclass & constants."""
from __future__ import annotations

from dataclasses import dataclass

DIMENSIONS = ("spatial", "roof", "structure", "facade", "material", "ornament")
CAPABILITIES = ("expressed", "partial", "gap")


@dataclass(frozen=True)
class StyleGene:
    """One culture gene: principle, conventions, taboos, variants.

    ``guidance`` holds proportion/detail conventions as ranges or
    ratios the AI applies with judgement; ``taboos`` are the moves
    that break the culture's logic (not mere taste); ``variants``
    name legitimate divergences so the AI does not flatten regional
    or era differences into one "Chinese style". ``ai_use`` states
    when to invoke the gene and what decision stays with the AI.
    ``parti_fields`` maps the gene onto StyleDNA fields that exist
    today (validated); ``capability``/``gap_note`` state plainly
    what the engine cannot yet do.
    """
    id: str
    name_zh: str
    dimension: str
    principle: str
    guidance: tuple
    taboos: tuple
    variants: tuple
    ai_use: str
    sources: tuple
    parti_fields: tuple = ()
    capability: str = "gap"
    gap_note: str = ""


