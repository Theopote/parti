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
* program words are a declared signal class (increment 93): a
  brief like 京都町家咖啡馆 names a style (generic, dropped) and
  a use (咖啡馆), and no gene prose says 咖啡 -- the commercial
  genes say 商业/营业/店铺 instead. A small declared lexicon
  maps program words to the canonical use terms gene prose
  actually uses; hits through it are labelled ``program_match``
  with ``word→term`` provenance, never merged into direct
  ``intent_match``. Canonical terms pass the same generic filter,
  and taboo tension is computed from direct terms only, so an
  expansion cannot manufacture a conflict. The lexicon is a
  classification claim, kept small and named in every receipt it
  touches; uses it does not cover (lodging, schools, ...) get no
  expansion rather than a guessed one;
* if the intent matches nothing, direct or program-expanded, the
  selection is coverage-only (first gene per dimension) and says
  so -- it never dresses an arbitrary subset up as relevance,
  and never falls back to stuffing the full set in silently;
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
the receipt to show *which words* pulled a gene in. The program
lexicon borrows query expansion from classical IR, restricted to
declared program categories aligned with architect_agent's
_PROGRAM_KEYWORDS (cafe/office) plus retail/museum -- free
synonym expansion is rejected: every mapping is a claim a reader
can dispute line by line. Lexical retrieval's remaining weakness
(synonyms outside the lexicon miss) is named in every receipt
instead of hidden.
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

# Declared program lexicon (increment 93): (program words in the
# intent, canonical use terms gene prose uses, category). A row
# fires on the first of its words found in the intent. Canonical
# terms are scored like direct terms but labelled program_match
# with word→term provenance; they still pass the generic filter.
PROGRAM_EXPANSIONS = (
    (("咖啡馆", "茶馆", "茶室", "餐厅", "饭馆", "餐吧", "酒吧",
      "cafe", "coffee", "restaurant"),
     ("商业", "营业", "店铺"), "commercial_hospitality"),
    (("商店", "零售", "商场", "店铺", "shop", "store"),
     ("商业", "店铺", "营业"), "commercial_retail"),
    (("办公室", "办公楼", "写字楼", "office"),
     ("办公", "工作室"), "office"),
    (("美术馆", "博物馆", "museum", "gallery"),
     ("美术馆",), "museum"),
)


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
    reason: str  # intent_match | program_match |
    #              dimension_coverage | coverage_fallback |
    #              declared_conflict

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
    # Increment 98: what the proposal is *about* when kind+genes
    # do not identify it alone -- the shared StyleDNA field for
    # shared_field_reconciliation (the same gene pair can share
    # two fields; the mediterranean eval case does). Empty for
    # taboo_tension (at most one per gene) and declared_conflict
    # (duplicate pairs are refused by name below).
    subject: str = ""

    @property
    def proposal_id(self) -> str:
        """Deterministic id the LLM must name in capability_gaps
        to count as having addressed this proposal. Rendered in
        the brief next to the proposal, so naming it is possible
        and checkable -- before increment 98 proposals had no id
        and nobody could tell whether the planner had faced one.
        """
        base = f"{self.kind}:{'+'.join(self.gene_ids)}"
        return f"{base}:{self.subject}" if self.subject else base

    def to_dict(self) -> dict:
        return {"proposal_id": self.proposal_id,
                "kind": self.kind, "gene_ids": list(self.gene_ids),
                "subject": self.subject,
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
    expansions: tuple        # dicts: program_word, category,
    #                          canonical_terms, dropped_generic_terms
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
            "program_expansions": [dict(e)
                                   for e in self.expansions],
            "selected_ids": [g.id for g in self.selected],
            "matches": [m.to_dict() for m in self.matches],
            "not_selected_ids": list(self.not_selected_ids),
            "conflicts": [c.to_dict() for c in self.conflicts],
            "notes": list(self.notes),
            "brief": self.brief,
            "method": "lexical_bigram_retrieval",
            "not_claimed": (
                "lexical matching is not semantic understanding; "
                "program expansion is a declared lexicon, not "
                "inference, synonyms outside it can miss, and a "
                "taboo-tension hit is a signal to surface, not "
                "proof of conflict"),
        }


def conflict_disposition_receipt(conflicts, capability_gap_texts,
                                 *, consulted: bool,
                                 basis: str) -> dict:
    """Increment 98: did the planner face each conflict proposal?

    A proposal counts ``addressed_by_name`` only when the LLM's
    capability_gaps name its proposal_id verbatim -- the brief
    and the system prompt both instruct exactly that. Naming is
    evidence the proposal was faced, not proof the choice made
    was sound, and the proposal itself stays
    ``unresolved_requires_choice`` either way: this receipt
    never auto-arbitrates. When the LLM was not consulted (rule
    planner, fallback after a failed call, masterplan, empty
    prompt) every proposal is ``not_consulted`` by name, never
    silently implied handled. Consulted but unnamed is
    ``unresolved_not_addressed`` -- the gap this increment
    exists to make visible.
    """
    texts = [t for t in (capability_gap_texts or ()) if t]
    proposals = []
    counts = {"addressed_by_name": 0,
              "unresolved_not_addressed": 0,
              "not_consulted": 0}
    for c in conflicts or ():
        if not consulted:
            disposition = "not_consulted"
        elif any(c.proposal_id in t for t in texts):
            disposition = "addressed_by_name"
        else:
            disposition = "unresolved_not_addressed"
        counts[disposition] += 1
        proposals.append({
            "proposal_id": c.proposal_id,
            "kind": c.kind,
            "gene_ids": list(c.gene_ids),
            "subject": c.subject,
            "disposition": disposition,
            "status": c.status,
            "auto_arbitrated": c.auto_arbitrated,
        })
    return {
        "planner_consulted": consulted,
        "basis": basis,
        "proposals": proposals,
        "counts": counts,
        "note": ("addressed_by_name means the planner named the "
                 "proposal_id in capability_gaps; it is not proof "
                 "the choice was sound, and every proposal stays "
                 "unresolved_requires_choice -- nothing here is "
                 "auto-arbitrated"),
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


def _is_generic(genes, term) -> bool:
    """In over half the set and in no gene name: identifies the
    style, not this intent's focus."""
    return (sum(1 for g in genes if _score(g, (term,))[0] > 0)
            > len(genes) // 2
            and not any(term in g.name_zh or term in g.id
                        for g in genes))


def _program_expansions(intent, genes, direct_terms=()):
    """(receipts, kept) for declared program words in the intent.

    ``kept`` is ((canonical_term, program_word), ...) deduplicated
    in lexicon order. Generic canonical terms are dropped and
    named in the receipt instead of scoring; canonical terms the
    intent already hits directly (the term itself, or all its
    bigrams, among ``direct_terms``) are not scored twice and are
    named as already-direct.
    """
    low = (intent or "").lower()
    direct = set(direct_terms)
    receipts = []
    kept = []
    seen = set()
    for words, canonical, category in PROGRAM_EXPANSIONS:
        word = next((w for w in words if w in low), None)
        if word is None:
            continue
        dropped = tuple(t for t in canonical
                        if _is_generic(genes, t))
        already = tuple(
            t for t in canonical if t not in dropped and (
                t in direct or (len(t) > 2 and all(
                    t[i:i + 2] in direct
                    for i in range(len(t) - 1)))))
        receipts.append({
            "program_word": word,
            "category": category,
            "canonical_terms": [t for t in canonical
                                if t not in dropped
                                and t not in already],
            "dropped_generic_terms": list(dropped),
            "already_direct_terms": list(already),
        })
        for term in canonical:
            if (term not in dropped and term not in already
                    and term not in seen):
                seen.add(term)
                kept.append((term, word))
    return tuple(receipts), tuple(kept)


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
        if any({a, b} == {x, y} for x, y, _ in declared):
            # Same pair twice would mint the same proposal_id
            # for two different details; refuse by name instead
            # of letting one silently shadow the other.
            raise ValueError(
                f"declared conflict pair {a!r}/{b!r} declared "
                f"twice; merge the details into one declaration")
        declared.append((a, b, str(detail)))

    all_terms = intent_terms(intent)
    generic = tuple(t for t in all_terms if _is_generic(genes, t))
    terms = tuple(t for t in all_terms if t not in generic)
    expansions, kept_canonical = _program_expansions(
        intent, genes, direct_terms=terms)
    # Direct and program-expanded scores stay separate so the
    # reason can say which signal pulled a gene in; a gene with
    # both is intent_match (direct dominates), program-only is
    # program_match. Matched terms carry word→term provenance.
    direct = {g.id: _score(g, terms) for g in genes}
    program = {}
    for g in genes:
        p_score, p_matched = _score(
            g, tuple(t for t, _w in kept_canonical))
        provenance = {t: w for t, w in kept_canonical}
        program[g.id] = (p_score, tuple(
            f"{provenance[t]}→{t}" for t in p_matched))
    scored = {g.id: (direct[g.id][0] + program[g.id][0],
                     direct[g.id][1] + program[g.id][1])
              for g in genes}

    def relevance_reason(gene_id):
        return ("intent_match" if direct[gene_id][0] > 0
                else "program_match")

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
            reasons[g.id] = relevance_reason(g.id)
        else:
            deferred.append(g)

    notes = []
    if generic:
        notes.append(
            f"generic intent terms dropped from scoring "
            f"(present in over half the gene set): "
            f"{list(generic)}")
    for e in expansions:
        note = (f"program word {e['program_word']!r} expanded "
                f"via declared lexicon ({e['category']}) to "
                f"{e['canonical_terms']}; hits through it are "
                f"program_match, not direct intent_match")
        if e["dropped_generic_terms"]:
            note += (f"; generic canonical terms dropped: "
                     f"{e['dropped_generic_terms']}")
        if e["already_direct_terms"]:
            note += (f"; already direct, not scored twice: "
                     f"{e['already_direct_terms']}")
        notes.append(note)
    if kept_canonical and not any(program[g.id][0] > 0
                                  for g in genes):
        notes.append(
            "program expansion matched no gene in this set; "
            "the use is named but no gene prose covers it")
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
            "intent matched no gene terms, direct or "
            "program-expanded; selection is dimension-coverage "
            "fallback only, not relevance -- the full set was "
            "not stuffed in silently")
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
            reasons[g.id] = relevance_reason(g.id)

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
            # Direct terms only: an expanded canonical term must
            # not manufacture taboo tension the brief never said.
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
                 "hybrid_with_stated_reason", "ask_user"),
                subject=f))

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
            "或向用户提问；处置须在 capability_gaps 中点名该提案的 "
            "proposal_id，未点名即视为未处置并会被具名记录）：")
        header_lines += [
            f"- [{c.proposal_id}] {c.detail} "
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
        generic_terms=generic, expansions=expansions,
        selected=selected,
        matches=matches, not_selected_ids=not_selected,
        conflicts=tuple(conflicts), notes=tuple(notes),
        brief=brief)
