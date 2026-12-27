"""Intent-scoped style-gene retrieval (increment 89).

Until now the LLM architect prompt carried the style's whole gene
set (12 genes, ~5k chars) whatever the brief asked for. That wastes
prompt budget and, worse, buries the two or three genes the brief
actually turns on under nine it does not. This module selects the
relevant subset for one stated intent and renders a brief from it.

Selection is deterministic lexical retrieval, named as such -- it is
not semantic understanding and does not claim to be:

* intent terms are CJK bigrams plus Latin words (len >= 3);
* a gene scores by distinct terms found in its fields, weighted
  name/id 3, principle/ai_use 2, guidance/taboos/variants 1;
* terms appearing in over half the gene set (e.g. 町家 inside the
  Kyoto set) are generic: dropped from scoring and named, so they
  cannot inflate every gene or fake a taboo tension -- unless the
  term appears in a gene's name, because a brief that explicitly
  says 格子 is naming that gene, however common the word is in
  the set's prose;
* relevance picks (score > 0, ties keep gene-set order) fill up to
  ``max_genes`` under a coverage invariant: a pick is deferred if
  taking it would leave fewer slots than dimensions still
  uncovered, so a roof-heavy brief still carries one
  spatial/material/ornament voice; deferred picks backfill any
  slots coverage did not need;
* if the intent matches nothing, the selection is coverage-only
  (first gene per dimension) and says so -- it never dresses an
  arbitrary subset up as relevance, and never falls back to
  stuffing the full set in silently;
* genes not selected are named in the brief and the receipt, so
  the AI knows what knowledge was withheld and can ask for it.

Conflicts are proposals, never silent arbitration (the discipline
style.py already applies to eave/ridge conflicts):

* *taboo tension*: intent terms lexically match a selected gene's
  taboo -- a signal, not proof, that the brief may ask for what
  the culture forbids. The proposal names the taboo and offers
  follow-the-gene / override-with-stated-reason / ask-the-user;
  status stays ``unresolved_requires_choice``.
* *shared-field reconciliation*: selected genes mapping onto the
  same StyleDNA field could each set it; whichever value wins
  must be attributed to a gene with a reason, not picked quietly.
* *declared conflicts*: a caller (or a previous critique round)
  may declare a gene pair in conflict; both genes are force-
  included even past ``max_genes`` -- a declared conflict is
  never dropped by a budget.

Borrowed practice, critically: retrieval-augmented generation's
"retrieve then reason" split is adopted, but embedding similarity
is rejected for now -- it would need a provider/key, its scores
are not inspectable term-by-term, and Parti's honesty bar wants
the receipt to show *which words* pulled a gene in. Lexical
retrieval's known weakness (synonyms miss) is named in every
receipt instead of hidden.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from .genes import DIMENSIONS
from .style_genes import STYLE_GENE_SETS, gene_brief, genes_for_style

# Bigrams made only of these carry no design signal.
_STOP_CHARS = set("的了与和及或是在为把被让使对从到也都就而之其这那一个")
_CJK = re.compile(r"[一-鿿]+")
_LATIN = re.compile(r"[a-z][a-z0-9_]{2,}")


def intent_terms(intent: str) -> tuple:
    """Distinct retrieval terms from an intent string, in order."""
    terms = []
    seen = set()
    for run in _CJK.findall(intent or ""):
        grams = [run] if len(run) == 1 else \
            [run[i:i + 2] for i in range(len(run) - 1)]
        for gram in grams:
            if all(c in _STOP_CHARS for c in gram):
                continue
            if gram not in seen:
                seen.add(gram)
                terms.append(gram)
    for word in _LATIN.findall((intent or "").lower()):
        if word not in seen:
            seen.add(word)
            terms.append(word)
    return tuple(terms)


@dataclass(frozen=True)
class GeneMatch:
    gene_id: str
    score: int
    matched_terms: tuple
    reason: str  # intent_match | dimension_coverage |
    #              coverage_fallback | declared_conflict

    def to_dict(self) -> dict:
        return {"gene_id": self.gene_id, "score": self.score,
                "matched_terms": list(self.matched_terms),
                "reason": self.reason}


@dataclass(frozen=True)
class GeneConflictProposal:
    kind: str  # taboo_tension | shared_field_reconciliation |
    #            declared_conflict
    gene_ids: tuple
    detail: str
    options: tuple
    status: str = "unresolved_requires_choice"
    auto_arbitrated: bool = False

    def to_dict(self) -> dict:
        return {"kind": self.kind, "gene_ids": list(self.gene_ids),
                "detail": self.detail,
                "options": list(self.options),
                "status": self.status,
                "auto_arbitrated": self.auto_arbitrated}


@dataclass(frozen=True)
class GeneSelection:
    style_id: str
    gene_set: str
    intent: str
    terms: tuple
    generic_terms: tuple
    selected: tuple          # StyleGene, gene-set order
    matches: tuple           # GeneMatch, gene-set order
    not_selected_ids: tuple
    conflicts: tuple         # GeneConflictProposal
    notes: tuple
    brief: str

    def to_dict(self) -> dict:
        return {
            "style_id": self.style_id,
            "gene_set": self.gene_set,
            "intent": self.intent,
            "terms": list(self.terms),
            "generic_terms": list(self.generic_terms),
            "selected_ids": [g.id for g in self.selected],
            "matches": [m.to_dict() for m in self.matches],
            "not_selected_ids": list(self.not_selected_ids),
            "conflicts": [c.to_dict() for c in self.conflicts],
            "notes": list(self.notes),
            "brief": self.brief,
            "method": "lexical_bigram_retrieval",
            "not_claimed": (
                "lexical matching is not semantic understanding; "
                "synonyms can miss, and a taboo-tension hit is a "
                "signal to surface, not proof of conflict"),
        }


def _score(gene, terms) -> tuple:
    """(score, matched_terms) with field weights 3/2/1."""
    weighted = ((3, f"{gene.id} {gene.name_zh}"),
                (2, f"{gene.principle} {gene.ai_use}"),
                (1, " ".join(gene.guidance + gene.taboos
                             + gene.variants)))
    score = 0
    matched = []
    for term in terms:
        hits = [w for w, text in weighted if term in text]
        if hits:
            score += max(hits)
            matched.append(term)
    return score, tuple(matched)


def select_genes_for_intent(style_id: str, intent: str,
                            max_genes: int = 6,
                            max_chars: int = 4000,
                            declared_conflicts=()):
    """GeneSelection for a style+intent, or None when the style
    has no gene set (never another style's genes as a stand-in).

    ``declared_conflicts``: iterable of (gene_id_a, gene_id_b,
    detail) triples; unknown ids are refused by name.
    """
    genes = genes_for_style(style_id)
    if genes is None:
        return None
    if max_genes < 1:
        raise ValueError("max_genes must be >= 1")
    if max_chars < 500:
        raise ValueError(
            "max_chars must be >= 500 to hold the selection "
            "header plus at least one whole gene")
    by_id = {g.id: g for g in genes}
    declared = []
    for item in declared_conflicts or ():
        try:
            a, b, detail = item
        except (TypeError, ValueError):
            raise ValueError(
                "declared_conflicts items must be "
                "(gene_id_a, gene_id_b, detail) triples, "
                f"got {item!r}") from None
        for gid in (a, b):
            if gid not in by_id:
                raise ValueError(
                    f"declared conflict gene {gid!r} is not in "
                    f"the {STYLE_GENE_SETS[style_id]} gene set; "
                    f"known: {sorted(by_id)}")
        if a == b:
            raise ValueError(
                f"declared conflict needs two distinct genes, "
                f"got {a!r} twice")
        declared.append((a, b, str(detail)))

    all_terms = intent_terms(intent)
    # Generic-term filter: a term in over half the set identifies
    # the style, not this intent's focus.
    generic = tuple(
        t for t in all_terms
        if sum(1 for g in genes if _score(g, (t,))[0] > 0)
        > len(genes) // 2
        and not any(t in g.name_zh or t in g.id for g in genes))
    terms = tuple(t for t in all_terms if t not in generic)
    scored = {g.id: _score(g, terms) for g in genes}
    order = {g.id: i for i, g in enumerate(genes)}
    reasons = {}

    relevance = sorted(
        (g for g in genes if scored[g.id][0] > 0),
        key=lambda g: (-scored[g.id][0], order[g.id]))
    deferred = []
    for g in relevance:
        if len(reasons) >= max_genes:
            break
        covered = {by_id[gid].dimension for gid in reasons}
        covered.add(g.dimension)
        uncovered = [d for d in DIMENSIONS if d not in covered
                     and any(x.dimension == d for x in genes)]
        if max_genes - len(reasons) - 1 >= len(uncovered):
            reasons[g.id] = "intent_match"
        else:
            deferred.append(g)

    notes = []
    if generic:
        notes.append(
            f"generic intent terms dropped from scoring "
            f"(present in over half the gene set): "
            f"{list(generic)}")
    if not relevance:
        # Coverage-only: first gene of each dimension, named as a
        # fallback rather than relevance.
        for dim in DIMENSIONS:
            if len(reasons) >= max_genes:
                break
            first = next((g for g in genes
                          if g.dimension == dim), None)
            if first is not None:
                reasons[first.id] = "coverage_fallback"
        notes.append(
            "intent matched no gene terms; selection is "
            "dimension-coverage fallback only, not relevance -- "
            "the full set was not stuffed in silently")
    elif len(reasons) < max_genes:
        covered = {by_id[gid].dimension for gid in reasons}
        for dim in DIMENSIONS:
            if len(reasons) >= max_genes:
                break
            if dim in covered:
                continue
            cand = sorted(
                (g for g in genes if g.dimension == dim
                 and g.id not in reasons),
                key=lambda g: (-scored[g.id][0], order[g.id]))
            if cand:
                reasons[cand[0].id] = "dimension_coverage"
                covered.add(dim)
        for g in deferred:
            if len(reasons) >= max_genes:
                break
            reasons[g.id] = "intent_match"

    # Declared conflicts force-include both genes, past the cap.
    for a, b, _detail in declared:
        for gid in (a, b):
            reasons.setdefault(gid, "declared_conflict")
    if len(reasons) > max_genes:
        notes.append(
            f"selection holds {len(reasons)} genes, past "
            f"max_genes={max_genes}, because declared-conflict "
            f"genes are never dropped by budget")

    selected = tuple(g for g in genes if g.id in reasons)
    not_selected = tuple(g.id for g in genes
                         if g.id not in reasons)
    matches = tuple(
        GeneMatch(g.id, scored[g.id][0], scored[g.id][1],
                  reasons[g.id]) for g in selected)
    missing_dims = [d for d in DIMENSIONS
                    if d not in {g.dimension for g in selected}]
    if missing_dims:
        notes.append(
            "dimensions with no selected gene: "
            + ", ".join(missing_dims)
            + " (raise max_genes or name the gap)")

    conflicts = []
    for a, b, detail in declared:
        conflicts.append(GeneConflictProposal(
            "declared_conflict", (a, b),
            detail or f"caller declared {a} and {b} in conflict",
            ("follow_first_gene", "follow_second_gene",
             "hybrid_with_stated_reason", "ask_user")))
    for g in selected:
        for taboo in g.taboos:
            hit = tuple(t for t in terms if t in taboo)
            # Three distinct terms (or one long Latin word)
            # before calling it tension: boundary bigrams make
            # two-term hits common even when the intent asks for
            # exactly what the gene protects (单向隐私 vs the
            # taboo 失去单向隐私).
            if len(hit) >= 3 or any(len(t) >= 5 for t in hit):
                conflicts.append(GeneConflictProposal(
                    "taboo_tension", (g.id,),
                    f"intent terms {list(hit)} match taboo of "
                    f"{g.id}: {taboo} (lexical signal, not proof "
                    f"the brief asks for the forbidden move)",
                    ("follow_gene", "override_with_stated_reason",
                     "ask_user")))
                break
    field_owners = {}
    for g in selected:
        for f in g.parti_fields:
            field_owners.setdefault(f, []).append(g.id)
    for f in sorted(field_owners):
        owners = field_owners[f]
        if len(owners) > 1:
            conflicts.append(GeneConflictProposal(
                "shared_field_reconciliation", tuple(owners),
                f"selected genes {owners} all map onto StyleDNA "
                f"field {f!r}; whichever guidance sets its value "
                f"must be attributed with a reason",
                ("attribute_to_one_gene_with_reason",
                 "hybrid_with_stated_reason", "ask_user")))

    header_lines = [
        f"风格基因检索（{STYLE_GENE_SETS[style_id]}，意图相关子集，"
        f"非全量）：入选 {len(selected)}/{len(genes)} 条。",
        "入选：" + "；".join(
            f"{m.gene_id}（{m.reason}"
            + (f"，命中 {','.join(m.matched_terms)}"
               if m.matched_terms else "") + "）"
            for m in matches),
    ]
    if not_selected:
        header_lines.append(
            "未入选（知识被扣下，需要时应索取而非假设）："
            + ", ".join(not_selected))
    header_lines += [f"注：{n}" for n in notes]
    if conflicts:
        header_lines.append(
            "基因冲突提案（未仲裁，不得静默取舍；须选定并说明理由，"
            "或向用户提问）：")
        header_lines += [
            f"- [{c.kind}] {','.join(c.gene_ids)}：{c.detail} "
            f"选项：{'/'.join(c.options)}"
            for c in conflicts]
    header = "\n".join(header_lines)
    body_budget = max_chars - len(header) - 2
    if body_budget < 200:
        raise ValueError(
            f"max_chars={max_chars} leaves {body_budget} chars "
            f"for gene bodies after the {len(header)}-char "
            f"selection header; refusing to truncate silently")
    brief = header + "\n\n" + gene_brief(selected,
                                         max_chars=body_budget)
    return GeneSelection(
        style_id=style_id, gene_set=STYLE_GENE_SETS[style_id],
        intent=intent or "", terms=terms,
        generic_terms=generic, selected=selected,
        matches=matches, not_selected_ids=not_selected,
        conflicts=tuple(conflicts), notes=tuple(notes),
        brief=brief)
