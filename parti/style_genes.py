"""Style culture genes — design knowledge the AI architect calls on.

Increment 43 (2026-12-25, Navi): a style is not only a parameter
preset (``parti/style.py`` StyleDNA). Behind the parameters sits a
culture: where the forms come from, what spatial logic they serve,
which proportions and details are conventional, what is taboo, and
where the variants legitimately diverge. This module records that
layer as typed, sourced entries the AI architect can consult while
designing — guidance for judgement, not a template that decides.

Stations: Chinese (中式, increment 43), Kyoto machiya
(京都町家, increment 46), classical (古典, increment 47),
ando_concrete (清水混凝土, increment 48) and
mediterranean_villa (地中海/托斯卡纳, increment 49),
nordic_timber (北欧木屋, increment 50), high_tech
(高技派, increment 51), islamic_courtyard (伊斯兰庭院,
increment 69), gothic_stone (哥特石构, increment 70) and
southeast_asian_tropical (东南亚热带, increment 71),
art_deco_tower (装饰艺术塔楼, increment 72) and
brutalist_monolith (粗野主义巨构, increment 73,
WP-8 new traditions, now complete: 12 styled traditions
plus plain = 13 presets; plain has no style
and gets no genes). Chinese was distilled from FormaCraft's Chinese
building work (Theopote/FormaCraft_Mod @ d0b90f0, docs cited per
gene). FormaCraft speaks in Minecraft blocks; Parti speaks in metres
and UE geometry. What transfers is the *logic* — its three-layer
split （风格 / 单体类型 / 群落布局）, its roof-form distinctions, its
courtyard organisation, and its discipline that an unknown variant
is refused by name rather than silently degraded, and that a
block-level approximation is never sold as historical restoration.
What does not transfer is any block count: proportions here are
stated as ratios/ranges for the AI to apply at real scale.

Honesty contract, same as the rest of Parti: every gene names how
much of it the current engine can actually express
(``expressed`` / ``partial`` / ``gap``). A ``gap`` gene is design
knowledge the AI may reason with and must surface as a
capability_gap if a design leans on it — never fake it with a
texture or a renamed preset. ``gene_brief`` renders the entries
into the compact text an LLM architect reads; if a character
budget forces omission, omitted genes are named, not dropped
silently.
"""
from __future__ import annotations

from dataclasses import fields

from .genes import (
    ANDO_CONCRETE_GENES, CAPABILITIES, CHINESE_GENES, CLASSICAL_GENES,
    DIMENSIONS, HIGH_TECH_GENES, KYOTO_MACHIYA_GENES,
    GOTHIC_STONE_GENES, ISLAMIC_COURTYARD_GENES,
    SOUTHEAST_ASIAN_TROPICAL_GENES, ART_DECO_TOWER_GENES,
    BRUTALIST_MONOLITH_GENES,
    MEDITERRANEAN_VILLA_GENES,
    NORDIC_TIMBER_GENES, StyleGene,
)
from .style import StyleDNA


GENE_SETS = {"chinese": CHINESE_GENES,
             "kyoto_machiya": KYOTO_MACHIYA_GENES,
             "classical": CLASSICAL_GENES,
             "ando_concrete": ANDO_CONCRETE_GENES,
             "mediterranean_villa": MEDITERRANEAN_VILLA_GENES,
             "nordic_timber": NORDIC_TIMBER_GENES,
             "high_tech": HIGH_TECH_GENES,
             "islamic_courtyard": ISLAMIC_COURTYARD_GENES,
             "gothic_stone": GOTHIC_STONE_GENES,
             "southeast_asian_tropical":
                 SOUTHEAST_ASIAN_TROPICAL_GENES,
             "art_deco_tower": ART_DECO_TOWER_GENES,
             "brutalist_monolith": BRUTALIST_MONOLITH_GENES}

# StyleDNA preset id -> gene set name. Presets absent here have no
# gene set yet; callers must say so rather than borrow another
# style's genes.

STYLE_GENE_SETS = {"neo_chinese": "chinese",
                   "kyoto_machiya": "kyoto_machiya",
                   "classical": "classical",
                   "ando_concrete": "ando_concrete",
                   "mediterranean_villa": "mediterranean_villa",
                   "nordic_timber": "nordic_timber",
                   "high_tech": "high_tech",
                   "islamic_courtyard": "islamic_courtyard",
                   "gothic_stone": "gothic_stone",
                   "southeast_asian_tropical":
                       "southeast_asian_tropical",
                   "art_deco_tower": "art_deco_tower",
                   "brutalist_monolith": "brutalist_monolith"}


def genes_for_style(style_id: str):
    """Genes for a StyleDNA preset id, or None if that style has
    no gene set yet (never another style's genes as a stand-in)."""
    name = STYLE_GENE_SETS.get(style_id)
    return GENE_SETS[name] if name is not None else None


def gene_brief_for_style(style_id: str, max_chars: int = 6000):
    """(brief_text, gene_count, set_name) for a preset, or None
    when the style has no gene set. Omitted genes are named inside
    the brief by gene_brief itself."""
    genes = genes_for_style(style_id)
    if genes is None:
        return None
    return gene_brief(genes, max_chars=max_chars), len(genes), \
        STYLE_GENE_SETS[style_id]


def gene_index_line(style_id: str):
    """Compact one-line index of a style's culture genes
    (increment 176): every gene's name with its dimension and
    engine capability, or None when the style has no gene set.

    This is an index for choosing between styles, not the genes
    themselves: principle/guidance/taboos stay in ``gene_brief``
    for the one style actually supplied in full. A ``gap`` marker
    here warns the chooser before it leans on knowledge the
    engine cannot express; it never substitutes for the brief.
    """
    genes = genes_for_style(style_id)
    if genes is None:
        return None
    return "; ".join(
        f"{g.name_zh}[{g.dimension}/{g.capability}]"
        for g in genes)



def validate_genes(genes) -> list:
    """Structural honesty checks; returns error strings (empty=ok)."""
    errs = []
    dna_fields = {f.name for f in fields(StyleDNA)}
    seen = set()
    for g in genes:
        if g.id in seen:
            errs.append(f"duplicate gene id {g.id!r}")
        seen.add(g.id)
        if not g.id or not g.id.replace("_", "").isalnum():
            errs.append(f"gene id {g.id!r} must be a slug")
        if g.dimension not in DIMENSIONS:
            errs.append(f"{g.id}: dimension must be one of "
                        f"{DIMENSIONS}")
        if g.capability not in CAPABILITIES:
            errs.append(f"{g.id}: capability must be one of "
                        f"{CAPABILITIES}")
        if g.capability != "expressed" and not g.gap_note:
            errs.append(f"{g.id}: capability {g.capability!r} "
                        f"requires a gap_note")
        for name in ("name_zh", "principle", "ai_use"):
            if not getattr(g, name).strip():
                errs.append(f"{g.id}: {name} must not be empty")
        for name in ("guidance", "taboos", "variants", "sources"):
            if not getattr(g, name):
                errs.append(f"{g.id}: {name} must not be empty")
        for fname in g.parti_fields:
            if fname not in dna_fields:
                errs.append(f"{g.id}: parti_fields {fname!r} is not "
                            f"a StyleDNA field")
    return errs


def genes_for_dimension(genes, dimension: str) -> tuple:
    if dimension not in DIMENSIONS:
        raise ValueError(f"dimension must be one of {DIMENSIONS}, "
                         f"got {dimension!r}")
    return tuple(g for g in genes if g.dimension == dimension)


def gene_brief(genes, max_chars: int = 6000) -> str:
    """Render genes as the compact brief an LLM architect reads.

    Whole genes only: if the budget runs out, remaining genes are
    named in an explicit omission line — a brief that silently
    drops the taboos would be worse than a shorter honest one.
    """
    if max_chars <= 0:
        raise ValueError("max_chars must be positive")
    blocks = []
    omitted = []
    used = 0
    for g in genes:
        lines = [f"[{g.id}] {g.name_zh}（{g.dimension}）",
                 f"原理：{g.principle}"]
        lines += [f"做法：{item}" for item in g.guidance]
        lines += [f"禁忌：{item}" for item in g.taboos]
        lines += [f"变体：{item}" for item in g.variants]
        lines.append(f"调用：{g.ai_use}")
        if g.capability != "expressed":
            lines.append(f"引擎边界（{g.capability}）：{g.gap_note}"
                         f"依赖此基因时必须报 capability_gap。")
        block = "\n".join(lines)
        if used + len(block) + 1 > max_chars:
            if not blocks:
                raise ValueError(
                    f"max_chars={max_chars} cannot hold even the "
                    f"first gene {g.id!r} ({len(block)} chars); "
                    f"refusing to truncate it silently")
            omitted.append(g.id)
            continue
        blocks.append(block)
        used += len(block) + 1
    text = "\n\n".join(blocks)
    if omitted:
        note = f"\n\n（预算所限未收录基因：{', '.join(omitted)}）"
        if len(text) + len(note) > max_chars:
            # Even the omission note busts the budget: say so in
            # the shortest honest form instead of truncating ids.
            note = f"\n\n（未收录 {len(omitted)} 条基因，预算不足）"
        text += note
    return text


def preset_gene_report(dna: StyleDNA, genes) -> tuple:
    """Per gene: which mapped StyleDNA fields this preset actually
    sets (non-default), so preset coverage is read, not assumed."""
    defaults = StyleDNA(id="_default", name="_default")
    report = []
    for g in genes:
        set_fields = tuple(
            f for f in g.parti_fields
            if getattr(dna, f) != getattr(defaults, f))
        if not g.parti_fields:
            status = "no_fields"
        elif set_fields:
            status = "fields_set"
        else:
            status = "fields_default"
        report.append((g.id, status, set_fields))
    return tuple(report)
