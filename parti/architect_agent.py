"""AI Architect Planning Brain & Non-Destructive Co-Design Session.

Bridges natural-language architectural briefs to Parti's deterministic
Typology / Masterplan / HybridCompiler pipeline while preserving two
foundational long-term guarantees:

1. **Element Locking (Non-Destructive Co-Design)**:
   Anything the user locks (a typology, a style, a room, a site size)
   survives subsequent AI iterations. Conflicts between a new prompt
   and a locked element are reported by name, never silently overwritten.
2. **Honest Planner Provenance**:
   When a BYOK LLM key is configured and enabled, program translation
   runs through ``parti.llm.translate_description`` (tagged
   ``source="llm_planner"``). When running offline / without a key,
   a deterministic bilingual (ZH/EN) architectural intent parser runs
   and explicitly labels itself ``source="rule_planner"`` — never
   pretending to be a live LLM.
"""
from __future__ import annotations

import copy
import math
import os
import re
import threading
from functools import wraps
from dataclasses import asdict, dataclass, field, fields, replace
from typing import Optional

from .examples import cafe, house, office, office_two_floor
from .hybrid_compiler import (HybridCompiledScene, compile_masterplan_hybrid,
                              compile_typology_hybrid)
from .ir import Degradation, Program, Site
from .llm import (LlmConfigError, LlmTransportError, ProgramParseError,
                  summarize_capability_gap_records,
                  translate_description)
from .masterplan import (MASTERPLAN_LAYOUTS, MasterplanSpec, solve_masterplan)
from .masterplan_llm import (bespoke_building_brief,
                             composition_to_spec,
                             masterplan_style_catalogue,
                             translate_masterplan_description)
from .site import Setbacks, SiteContext
from .site_strategy import (derive_site_strategies,
                            site_strategy_disposition_receipt,
                            strategy_brief)
from .critique_pipeline import run_architectural_critique
from .deliberation import (build_deliberation_trace,
                           render_deliberation_trace)
from .style import PRESETS
from .gene_retrieval import (conflict_disposition_receipt,
                             select_genes_for_intent)
from .iteration_context import (iteration_brief,
                                partial_focus_disposition_receipt)
from .gene_expression import (gene_deepening_self_report_receipt,
                              partial_gene_expression_receipt,
                              self_report_scene_diff_receipt)
from .style_genes import (STYLE_GENE_SETS, gene_index_line,
                          genes_for_style)
from .typology import (TYPOLOGIES, solve_typology,
                       typology_catalogue)

MAX_SNAPSHOTS = 50


def _serialized_by_instance_lock(fn):
    """Run a session method under the instance RLock (increment 184).

    The local backend is a ThreadingHTTPServer: WP-6 live drag,
    a panel design click and a critique-apply can hit the same
    ArchitectSession concurrently, and version/snapshot/lock
    mutation was unsynchronized. RLock (not Lock) because
    design_candidates() and rollback() call design() internally.
    Per-instance, so different sessions never block each other.
    """
    @wraps(fn)
    def wrapper(self, *args, **kwargs):
        with self._lock:
            return fn(self, *args, **kwargs)
    return wrapper


_PROVIDER_DEFAULTS = {
    "openai_compatible": ("https://api.openai.com/v1", "gpt-4o-mini"),
    "openai": ("https://api.openai.com/v1", "gpt-4o-mini"),
    "gemini": ("https://generativelanguage.googleapis.com/v1beta/openai", "gemini-3.5-flash-lite"),
    "anthropic": ("https://api.anthropic.com/v1", "claude-sonnet-4-20250514"),
    "deepseek": ("https://api.deepseek.com/v1", "deepseek-chat"),
    "qwen": ("https://dashscope.aliyuncs.com/compatible-mode/v1", "qwen-plus"),
    "openrouter": ("https://openrouter.ai/api/v1", "openai/gpt-4o-mini"),
    "ollama": ("http://127.0.0.1:11434/v1", "qwen2.5:14b"),
}

_STRICT_NAMED_PROVIDERS = {"gemini", "anthropic", "openai", "deepseek", "qwen", "openrouter"}


def detect_provider_from_key(api_key: str) -> str:
    """Best-effort provider detection from standard API key prefixes/shapes."""
    k = (api_key or "").strip()
    if k.startswith("AIza"):
        return "gemini"
    if k.startswith("sk-ant-"):
        return "anthropic"
    if k.startswith("sk-or-v1-"):
        return "openrouter"
    if k.startswith("sk-proj-"):
        return "openai"
    # DeepSeek (and DashScope Qwen) keys are sk- + 32 lowercase hex chars
    if re.fullmatch(r"sk-[0-9a-fA-F]{32}", k):
        return "deepseek"
    if k.startswith("sk-"):
        return "openai"
    return "openai_compatible"


def llm_configured() -> bool:
    """Return True iff BYOK PARTI_LLM_* env vars are all set."""
    return all(os.environ.get(k, "").strip() for k in (
        "PARTI_LLM_BASE_URL", "PARTI_LLM_API_KEY", "PARTI_LLM_MODEL",
    ))


def _mask_key(key: str) -> str:
    k = key.strip()
    if not k:
        return ""
    if len(k) <= 8:
        return "****"
    return f"{k[:3]}...{k[-4:]}"


def get_llm_settings_status() -> dict:
    """Return non-secret LLM configuration status (never returns raw key)."""
    key = os.environ.get("PARTI_LLM_API_KEY", "")
    return {
        "configured": llm_configured(),
        "provider": os.environ.get("PARTI_LLM_PROVIDER", "openai_compatible"),
        "base_url": os.environ.get("PARTI_LLM_BASE_URL", ""),
        "model": os.environ.get("PARTI_LLM_MODEL", ""),
        "api_key_masked": _mask_key(key),
    }


def configure_llm_settings(
    provider: str = "openai_compatible",
    base_url: str = "",
    model: str = "",
    api_key: Optional[str] = None,
    clear: bool = False,
) -> dict:
    """Update in-memory BYOK LLM settings for the local backend session.

    Enforces provider-endpoint binding: named providers ('gemini',
    'anthropic') reject custom third-party URLs; custom relays/local
    endpoints must use 'openai_compatible'. Keys live only in process
    memory and are never echoed back in full.
    """
    if clear:
        for env_key in ("PARTI_LLM_API_KEY", "PARTI_LLM_BASE_URL", "PARTI_LLM_MODEL", "PARTI_LLM_PROVIDER"):
            os.environ.pop(env_key, None)
        return {**get_llm_settings_status(),
                "api_key_cleared_reason": None}

    if provider == "auto":
        provider = detect_provider_from_key(api_key or "")

    if provider not in _PROVIDER_DEFAULTS:
        raise ValueError(f"unknown provider {provider!r}; choose from {sorted(['auto', *_PROVIDER_DEFAULTS])}")
    default_url, default_model = _PROVIDER_DEFAULTS[provider]

    resolved_url = (base_url or "").strip() or default_url
    if provider in _STRICT_NAMED_PROVIDERS and resolved_url != default_url:
        raise ValueError(
            f"named provider {provider!r} is bound to {default_url!r}; "
            "use provider='openai_compatible' for custom endpoints"
        )
    resolved_model = (model or "").strip() or default_model

    # Increment 181 (external review, Navi 2026-12-30): a stored
    # key belongs to the provider/endpoint it was entered for.
    # Changing provider or base_url without supplying a new key
    # used to keep the old key, so the next /test or design call
    # would send it to the new endpoint. Clear it instead and
    # name the clearing in the receipt; a model-only change on
    # the same endpoint keeps the key.
    cleared_reason = None
    if api_key is None and os.environ.get("PARTI_LLM_API_KEY", "").strip():
        old_provider = os.environ.get("PARTI_LLM_PROVIDER", "")
        old_url = os.environ.get("PARTI_LLM_BASE_URL", "")
        if provider != old_provider or resolved_url != old_url:
            os.environ.pop("PARTI_LLM_API_KEY", None)
            cleared_reason = (
                "stored api_key cleared: provider/base_url changed "
                f"({old_provider or 'unset'} {old_url or 'unset'} -> "
                f"{provider} {resolved_url}) without a new key; "
                "the old key is never sent to a new endpoint")

    # Increment 184: settings live in os.environ and a design on
    # another handler thread reads them mid-flight. When a new
    # key is supplied, drop the old key BEFORE switching
    # provider/base_url, so no reader can pair the old key with
    # the new endpoint; the brief keyless window falls back by
    # name instead of sending a key to the wrong endpoint.
    if api_key is not None:
        os.environ.pop("PARTI_LLM_API_KEY", None)
    os.environ["PARTI_LLM_PROVIDER"] = provider
    os.environ["PARTI_LLM_BASE_URL"] = resolved_url
    os.environ["PARTI_LLM_MODEL"] = resolved_model
    if api_key is not None:
        cleaned = api_key.strip()
        if cleaned:
            os.environ["PARTI_LLM_API_KEY"] = cleaned
    return {**get_llm_settings_status(),
            "api_key_cleared_reason": cleared_reason}


@dataclass
class DesignBrief:
    prompt: str
    site_width_m: Optional[float] = None
    site_depth_m: Optional[float] = None
    max_floors: Optional[int] = None
    preferred_style: Optional[str] = None
    preferred_typology: Optional[str] = None
    is_masterplan: Optional[bool] = None
    masterplan_layout: Optional[str] = None
    seed: int = 0
    use_llm: Optional[bool] = None   # None = auto if PARTI_LLM_* configured
    # Increment 86: caller-stated site facts for strategy
    # derivation. All optional; absent facts are named gaps in
    # the strategy receipt, never defaulted. site_neighbors=None
    # means not scanned, [] means scanned/none found.
    site_context: Optional[SiteContext] = None
    site_neighbors: Optional[list] = None
    entrance_edge: Optional[str] = None
    view_compass: Optional[str] = None
    terrain_drop_m: Optional[float] = None
    terrain_high_edge: Optional[str] = None
    # Increment 159: user-declared WP-9 external-asset mapping
    # (semantic -> UE asset path), carried to whichever compile
    # path this brief takes (single typology or masterplan).
    # None = no mapping declared, payload unchanged; an explicit
    # empty dict is a declared empty mapping (per-slot named
    # fallback), never a silent default.
    external_asset_mapping: Optional[dict] = None


@dataclass
class PartiDecision:
    source: str                  # "rule_planner" | "llm_planner"
    rationale: str
    example_program: str         # house | cafe | office | office2
    typology: str
    style_id: str
    is_masterplan: bool
    masterplan_layout: str
    site_width_m: float
    site_depth_m: float
    max_floors: int
    lock_notices: list = field(default_factory=list)
    capability_gaps: list = field(default_factory=list)
    # Increment 174: structured parallel record per gap --
    # {code, detail, scope?}. capability_gaps above stays the
    # human-readable text list (bespoke gaps carry their
    # building-name prefix there); the record keeps the code
    # (GapKind value or a named internal code) that the text
    # list used to drop, so gaps can be deduped by code
    # instead of reported as one inflated raw count (the
    # 2026-12-29 masterplan real run reported 60). Every gap
    # goes through add_capability_gap; a test pins that no
    # other site appends to capability_gaps directly.
    capability_gap_records: list = field(default_factory=list)

    def add_capability_gap(self, code, detail, scope=None,
                           text=None):
        record = {"code": code, "detail": detail}
        if scope is not None:
            record["scope"] = scope
        self.capability_gap_records.append(record)
        self.capability_gaps.append(
            text if text is not None else detail)

    def capability_gap_summary(self) -> dict:
        return summarize_capability_gap_records(
            self.capability_gap_records)
    # Every value the planner defaulted, clamped or substituted because
    # the brief did not state it (or stated something unknown), named
    # one by one. Empty only when the brief fully determined the plan.
    assumptions: list = field(default_factory=list)
    # Increment 84: critique gene self-audit of THIS design
    # (expressed/partial/gap listed separately, never merged into a
    # score) and the confirmation-gated proposals it produced.
    # Gap genes produce no proposal by construction; the guard in
    # ArchitectSession.design names any that ever would.
    gene_audit: Optional[dict] = None
    critique_proposals: list = field(default_factory=list)
    # Previous version's audit distilled for this round's proposal
    # context (partial genes are the actionable focus; gap genes
    # are carried as named capability gaps, never as fix offers).
    # None on a session's first design.
    proposal_context: Optional[dict] = None
    # Increment 85: when this design was selected from
    # design_candidates(), the full comparison (every candidate's
    # axes and separately-listed evaluation, the selection reason
    # as given, and why each other candidate was not selected).
    # Never a merged ranking. Increment 95: the selection is
    # session memory, carried into later rounds (like the gene
    # audit proposal_context) until a new selection supersedes
    # it or a rollback to a pre-selection version clears it;
    # None only when the session has no live selection.
    candidate_comparison: Optional[dict] = None
    # Increment 95: where candidate_comparison came from this
    # round -- {"origin": "selected_this_round" |
    # "carried_from_session" | "rollback_snapshot",
    # "source_version": int, "selected_candidate_id": str}.
    # A carried selection must never masquerade as a fresh
    # architect choice made this round. None iff no comparison.
    candidate_comparison_source: Optional[dict] = None
    # Increment 86: site-analysis strategy entries derived from
    # the brief's stated SiteContext/neighbour receipts, each
    # citing its basis. None when no SiteContext was supplied
    # (named in assumptions only then if other site facts were
    # given without a context to attach them to).
    site_strategies: Optional[dict] = None
    # Increment 89: the intent-scoped gene subset actually put in
    # the LLM prompt (selected/not-selected/conflict proposals),
    # so withheld gene knowledge is on the record. None when the
    # LLM was not consulted or the style has no gene set.
    gene_selection: Optional[dict] = None
    # Increment 135: the LLM masterplan composition actually
    # built from (layout, per-building intent + rationale,
    # capability gaps), or None when the fixed rule composition
    # ran. Rollback does not carry it: composition is not
    # re-derived, the fixed composition runs and is named.
    masterplan_composition: Optional[dict] = None
    # Increment 137: per-building interior-program provenance for
    # an LLM composition -- bespoke (single-building LLM
    # translation) vs template fallback named with its reason,
    # plus the LLM call count this design actually spent
    # (1 composition + 1 per building attempted). None when no
    # LLM composition ran.
    masterplan_building_programs: Optional[dict] = None
    # Increment 177: receipt for the style catalogue put in
    # the LLM composition prompt (compact culture-gene index
    # per style, index only -- see masterplan_llm). None when
    # no LLM composition was attempted; a fixed-composition
    # fallback marks consumed_by_fallback=False.
    masterplan_style_catalogue: Optional[dict] = None
    # Increment 178: receipt for the typology catalogue put in
    # the LLM composition prompt (spatial idea + engine limits
    # per typology, see typology.typology_catalogue). None when
    # no LLM composition was attempted; a fixed-composition
    # fallback marks consumed_by_fallback=False.
    masterplan_typology_catalogue: Optional[dict] = None
    # Increment 91: receipt for the site-strategy brief actually
    # put in the LLM prompt (strategy ids by status, chars,
    # entrance edge used and its source). None when the LLM was
    # not consulted or no SiteContext was supplied; the final
    # site_strategies receipt is re-derived after compilation
    # and can differ when the program entrance edge only became
    # known then -- that possibility is stated in the receipt.
    site_strategy_prompt: Optional[dict] = None
    # Increment 92: receipt for the iteration-context brief
    # actually put in the LLM prompt (previous gene audit
    # trimmed to the intent subset's partial focus, gap genes
    # in full, selected candidate + non-selection reasons,
    # metrics withheld). None when the LLM was not consulted
    # or the session had neither a previous audit nor a
    # candidate selection -- named in assumptions, not invented.
    iteration_context_prompt: Optional[dict] = None
    # Increment 98: per-proposal disposition of the gene
    # conflict proposals for this round -- addressed_by_name
    # (LLM named the proposal_id in capability_gaps),
    # unresolved_not_addressed (consulted but unnamed), or
    # not_consulted (rule/fallback/masterplan/rollback, named
    # by basis). Naming is not proof of a sound choice and no
    # proposal is auto-arbitrated. None only before design()
    # fills it; every completed design carries the receipt.
    conflict_disposition: Optional[dict] = None
    # Increment 99: per-entry disposition of the site-strategy
    # conflict/blocked entries for this round, same three states
    # as conflict_disposition. Checked against the entries
    # actually supplied to the LLM (pre-LLM derivation), not the
    # final re-derived receipt, which can differ. Proposed
    # entries need no naming and are listed uncounted. Unnamed
    # is no evidence faced, not proof ignored: naming is only
    # required when leaning on a conflict / needing a blocked
    # fact. None only before design() fills it.
    site_strategy_disposition: Optional[dict] = None
    # Increment 100: per-gene disposition of the previous
    # audit's partial focus genes. Unlike the two receipts
    # above, naming in capability_gaps is the not-deepened
    # signal (the brief instructs it only when the planner
    # cannot deepen the gene or leans on its missing part),
    # and consulted-but-unnamed is unnamed_no_evidence:
    # deepened-or-ignored cannot be distinguished because
    # gene capability is a static gene-set classification,
    # not a per-design measurement. Withheld / not-applied /
    # gap genes listed uncounted. None only before design()
    # fills it; every completed design carries the receipt.
    partial_focus_disposition: Optional[dict] = None
    # Increment 101: per-design expression check for THIS
    # design's partial genes -- emitted / not_emitted where a
    # compiled-scene emission signal is registered (sweep kind,
    # kit tag/role, loggia face marker), no_scene_signal where
    # no per-design measurement exists and only a planner
    # self-report channel could evidence deepening. Emission
    # is preset/typology driven: it evidences presence in this
    # design, never planner deepening, and does not rewrite
    # the partial-focus disposition. None only before design()
    # fills it; every completed design carries the receipt.
    partial_gene_expression: Optional[dict] = None
    # Increment 103: planner self-report channel for partial
    # genes (candidate p) -- the dedicated channel increment
    # 101 said the 68 no-scene-signal partial genes need. A
    # report is credited self_reported only for a partial gene
    # actually supplied to the LLM; gap/expressed/unknown/
    # not-supplied reports are named invalid, never credited.
    # Self-report is a claim with cited program evidence, not
    # a measurement, and rewrites neither the disposition nor
    # the emission receipt. None only before design() fills it.
    gene_deepening_self_report: Optional[dict] = None
    # Increment 117: scene-diff binding for those self-reports
    # (queue item 3, Mlin's rule: bind to a checkable scene
    # difference or credit nothing). Credited only when a
    # registered signal count strictly increased against the
    # previous snapshot's same-style expression receipt;
    # presence without a diff, no-signal genes, no baseline
    # and style-mismatched baselines are named uncredited.
    # Even a diff-bound increase does not prove the planner
    # caused it. None only before design() fills it.
    gene_self_report_scene_diff: Optional[dict] = None
    # Increment 115: deliberation trace -- the five-stage
    # reasoning chain (parti sketch -> candidates/losers -> site
    # & massing -> facade genes -> gaps/assumptions) assembled
    # from this record for same-screen presentation, one reason
    # per stage derived only from recorded fields, absent stages
    # named, no merged ranking. A presentation of the record,
    # not new reasoning. None only before design() fills it;
    # every completed design carries it.
    deliberation_trace: Optional[dict] = None
    # Increment 169: style/typology provenance. Prior = keyword
    # table / default / explicit preference / lock resolved
    # before any LLM call; llm_decision = the model's own
    # parti_decision choice + rationale when consulted on the
    # single-building path; final = what was built. A prior/LLM
    # disagreement is named in conflicts, never silently
    # overwritten either way; locks and explicit preferences
    # block applying the LLM value for that field.
    style_typology_decision: Optional[dict] = None


@dataclass
class LockedElement:
    element_id: str              # e.g. "typology", "style_id", "site", "room:living"
    kind: str                    # typology | style | site | room
    pinned_value: str
    reason: str = "user_locked"
    # Set when this lock replaced an existing lock on the same element,
    # so re-locking never silently discards the earlier pin.
    replaced_pinned_value: Optional[str] = None


@dataclass
class DesignSnapshot:
    version: int
    prompt: str
    decision: PartiDecision
    metrics_summary: dict
    degradation_count: int
    # Rollback re-derives the design; without the original seed it
    # could silently produce a different building.
    seed: int = 0
    # Increment 86: site-strategy inputs, carried so rollback
    # re-derives the same strategy receipt instead of silently
    # dropping it.
    site_context: Optional[SiteContext] = None
    site_neighbors: Optional[list] = None
    entrance_edge: Optional[str] = None
    view_compass: Optional[str] = None
    terrain_drop_m: Optional[float] = None
    terrain_high_edge: Optional[str] = None
    # Increment 159: declared external-asset mapping, carried so
    # rollback re-derives the same material payload instead of
    # silently dropping the user's mapping.
    external_asset_mapping: Optional[dict] = None


@dataclass
class DesignResult:
    session_id: str
    version: int
    decision: PartiDecision
    scene: HybridCompiledScene
    degradations: list = field(default_factory=list)

    def to_dict(self) -> dict:
        # Increment 119: the UE panel presents the deliberation
        # chain verbatim, so the response carries the rendered
        # same-screen text beside the structured trace. No
        # trace -> text is None and the status names the
        # absence; a malformed trace raises in the renderer
        # rather than shipping a half-rendered chain.
        trace = self.decision.deliberation_trace
        return {
            "session_id": self.session_id,
            "version": self.version,
            "decision": {
                **asdict(self.decision),
                # Increment 174: raw count + deduped-by-code
                # count side by side; neither replaces the
                # gap texts themselves.
                "capability_gap_summary": (
                    self.decision.capability_gap_summary()),
            },
            "deliberation_trace_text": (
                render_deliberation_trace(trace)
                if trace is not None else None),
            "deliberation_trace_text_status": (
                "rendered" if trace is not None
                else "absent_no_trace_named"),
            "scene": self.scene.to_dict(),
            "degradations": [asdict(d) for d in self.degradations],
        }


_STYLE_KEYWORDS = [
    ("neo_chinese", ("新中式", "中式", "唐风", "宋风", "徽派", "chinese", "tang")),
    ("kyoto_machiya", ("京都", "町屋", "日式", "和风", "茶室", "japanese", "kyoto", "machiya", "zen")),
    ("islamic_courtyard", ("伊斯兰", "清真", "马什拉比亚", "伊万", "islamic", "mashrabiya", "iwan", "riad")),
    ("gothic_stone", ("哥特", "飞扶壁", "玫瑰窗", "柳叶窗", "gothic", "lancet", "cathedral")),
    ("southeast_asian_tropical", ("东南亚", "热带", "高脚屋", "架空", "马来屋", "泰式", "巴厘", "stilt", "tropical", "rumah", "serambi")),
    ("art_deco_tower", ("装饰艺术", "退台塔楼", "克莱斯勒", "帝国大厦", "迈阿密", "流线型", "art deco", "deco", "streamline", "chrysler", "empire state")),
    ("mediterranean_villa", ("地中海", "托斯卡纳", "拱券", "南欧", "西班牙", "mediterranean", "tuscan", "villa", "arch")),
    # inc.73: 粗野/brutalist moved from ando_concrete to
    # brutalist_monolith; this row precedes ando so a brutalist
    # brief mentioning 混凝土/concrete still routes here, while
    # 清水混凝土/安藤/极简 stay with ando.
    ("brutalist_monolith", ("粗野", "巨构", "社会住宅", "马赛公寓", "巴比肯", "空中街道", "brutalist", "brutalism", "robin hood", "barbican", "unité", "béton brut", "beton brut")),
    ("ando_concrete", ("清水混凝土", "安藤", "极简", "混凝土", "ando", "concrete", "minimal")),
    ("classical", ("古典", "欧式", "新古典", "三段式", "法式", "classical", "neoclassical", "beaux", "european")),
    ("nordic_timber", ("北欧", "山地", "木屋", "雪山", "阿尔卑斯", "nordic", "scandinavian", "alpine", "timber", "cabin")),
    ("high_tech", ("高科技", "钢结构", "玻璃幕墙", "科技", "high tech", "high-tech", "curtain wall", "steel")),
]

_TYPOLOGY_KEYWORDS = [
    ("o_courtyard", ("四合院", "围合", "内庭院", "天井", "o_courtyard", "perimeter", "enclosed courtyard")),
    ("u_courtyard", ("三合院", "合院", "u形", "u-shaped", "u_courtyard", "courtyard")),
    ("l_wing", ("l形", "l-wing", "l_wing", "转角院", "corner court")),
    ("podium_tower", ("裙房", "塔楼", "综合体", "podium", "tower")),
    ("stepped_terrace", ("退台", "山地", "叠院", "露台", "terrace", "stepped", "hillside")),
    ("bar", ("条形", "长条", "板楼", "bar")),
]

_MASTERPLAN_KEYWORDS = (
    "建筑群", "园区", "街区", "聚落", "村落", "社区", "校园", "组团", "总图",
    "masterplan", "complex", "campus", "village", "block", "cluster", "compound",
)

_LAYOUT_KEYWORDS = [
    ("hillside_cluster", ("山地", "坡地", "山村", "hillside", "slope", "terraced village")),
    ("street_block", ("街区", "商业街", "沿街", "street", "block", "promenade")),
    ("courtyard_complex", ("院落群", "合院群", "园区", "广场", "campus", "complex", "plaza", "compound")),
]

_PROGRAM_KEYWORDS = [
    ("cafe", ("咖啡", "茶馆", "茶室", "餐吧", "cafe", "coffee", "tea house")),
    ("office2", ("两层办公", "双层办公", "总部", "工作室", "两层", "2层", "三层", "3层", "two-floor", "multi-floor")),
    ("office", ("办公", "写字楼", "office", "studio")),
    ("house", ("住宅", "别墅", "家", "民居", "四合院", "合院", "house", "villa", "residence", "home")),
]


def _match_first_opt(text: str, table: list[tuple[str, tuple[str, ...]]]) -> Optional[str]:
    """First keyword-table hit, or None when the brief said nothing."""
    low = text.lower()
    for value, kws in table:
        if any(k in low for k in kws):
            return value
    return None


def _extract_dimensions(
    text: str,
) -> tuple[Optional[float], Optional[float], Optional[int], list[str]]:
    """Parse site size / floors from the prompt, naming every clamp.

    Prompt-stated values outside the supported range are clamped to
    it, but each clamp is returned as a note so the decision can
    report it instead of silently designing a different building.
    """
    notes: list[str] = []
    # Match patterns like "24x20", "24*20", "24m x 18m"
    w_m = d_m = None
    m = re.search(r"(\d+(?:\.\d+)?)\s*[m米]?\s*[xX×\*]\s*(\d+(?:\.\d+)?)", text)
    if m:
        for label, raw in (("site width", m.group(1)), ("site depth", m.group(2))):
            value = float(raw)
            clamped = max(6.0, min(120.0, value))
            if clamped != value:
                notes.append(
                    f"{label}: prompt value {value:g}m clamped to {clamped:g}m "
                    "(supported prompt range 6-120m)")
            if label == "site width":
                w_m = clamped
            else:
                d_m = clamped

    floors = None
    fm = re.search(r"(\d+)\s*(?:层|floors?|storeys?|stories)", text.lower())
    if fm:
        stated = int(fm.group(1))
        floors = max(1, min(6, stated))
        if floors != stated:
            notes.append(
                f"max_floors: prompt value {stated} clamped to {floors} "
                "(supported prompt range 1-6)")
    elif any(k in text for k in ("两层", "二层", "双层")):
        floors = 2
    elif "三层" in text:
        floors = 3
    return w_m, d_m, floors, notes


def _validate_explicit_brief(brief: DesignBrief) -> None:
    """Explicit numeric fields must be usable as stated.

    A non-positive or non-finite site size / floor count is a caller
    error (the HTTP layer maps ValueError to 422), never something to
    quietly replace with a default site.
    """
    for label, value in (("site_width_m", brief.site_width_m),
                         ("site_depth_m", brief.site_depth_m)):
        if value is not None and (
                isinstance(value, bool)
                or not isinstance(value, (int, float))
                or not math.isfinite(value) or value <= 0):
            raise ValueError(f"{label} must be a positive finite number, got {value!r}")
    if brief.max_floors is not None and (
            isinstance(brief.max_floors, bool)
            or not isinstance(brief.max_floors, int)
            or brief.max_floors < 1):
        raise ValueError(f"max_floors must be a positive integer, got {brief.max_floors!r}")


def plan_from_brief(
    brief: DesignBrief,
    locks: Optional[dict[str, LockedElement]] = None,
) -> PartiDecision:
    """Deterministic architectural intent planner (honestly tagged rule_planner).

    Anything the brief does not determine — a defaulted style,
    typology, program, site size or floor count, a clamped prompt
    value, an unknown preference replaced by a keyword match or a
    default — is named in ``decision.assumptions``. The planner
    still always produces a plan; it just never pretends the brief
    asked for what it invented.
    """
    _validate_explicit_brief(brief)
    locks = locks or {}
    text = brief.prompt or ""
    low = text.lower()
    assumptions: list[str] = []

    is_mp = brief.is_masterplan
    if is_mp is None:
        is_mp = any(k in low for k in _MASTERPLAN_KEYWORDS)

    _prior_sources: dict = {}

    def _resolve(label: str, preferred: Optional[str], table, known,
                 default: str) -> str:
        if preferred:
            if preferred in known:
                _prior_sources[label] = "explicit_preferred"
                return preferred
            matched = _match_first_opt(text, table)
            if matched is not None:
                assumptions.append(
                    f"{label}: unknown preference {preferred!r} ignored; "
                    f"used prompt keyword match {matched!r}")
                _prior_sources[label] = (
                    "unknown_preference_keyword_match")
                return matched
            assumptions.append(
                f"{label}: unknown preference {preferred!r} ignored; "
                f"defaulted to {default!r}")
            _prior_sources[label] = "unknown_preference_default"
            return default
        matched = _match_first_opt(text, table)
        if matched is not None:
            _prior_sources[label] = "keyword_match"
            return matched
        assumptions.append(
            f"{label}: not stated in brief; defaulted to {default!r}")
        _prior_sources[label] = "default"
        return default

    mp_layout = _resolve("masterplan_layout", brief.masterplan_layout,
                         _LAYOUT_KEYWORDS, MASTERPLAN_LAYOUTS,
                         "courtyard_complex")
    if not is_mp:
        # Layout only takes effect for a masterplan; do not report a
        # default the plan never uses.
        assumptions = [a for a in assumptions
                       if not a.startswith("masterplan_layout:")]
    style_id = _resolve("style", brief.preferred_style, _STYLE_KEYWORDS,
                        PRESETS, "neo_chinese")
    typology = _resolve("typology", brief.preferred_typology,
                        _TYPOLOGY_KEYWORDS, TYPOLOGIES, "u_courtyard")

    example_prog = _match_first_opt(text, _PROGRAM_KEYWORDS)
    if example_prog is None:
        example_prog = "house"
        if not is_mp:
            assumptions.append(
                "program: not stated in brief; defaulted to 'house' "
                "example program")
    w_parsed, d_parsed, f_parsed, clamp_notes = _extract_dimensions(text)
    assumptions.extend(clamp_notes)
    default_w = 48.0 if is_mp else 14.0
    default_d = 42.0 if is_mp else 12.0
    site_w = brief.site_width_m if brief.site_width_m is not None else w_parsed
    if site_w is None:
        site_w = default_w
        assumptions.append(
            f"site width: not stated in brief; defaulted to {default_w:g}m")
    site_d = brief.site_depth_m if brief.site_depth_m is not None else d_parsed
    if site_d is None:
        site_d = default_d
        assumptions.append(
            f"site depth: not stated in brief; defaulted to {default_d:g}m")
    if brief.max_floors is not None:
        max_floors = brief.max_floors
    elif f_parsed is not None:
        max_floors = f_parsed
    else:
        max_floors = (2 if example_prog == "office2"
                      or typology in ("podium_tower", "stepped_terrace") else 1)
        assumptions.append(
            f"max_floors: not stated in brief; defaulted to {max_floors}")

    # Honour locked elements (never silently overwrite user locks!),
    # and name every lock this planner cannot honour instead of
    # dropping it on the floor.
    lock_notices: list[str] = []
    for element_id, lock in locks.items():
        if element_id == "typology":
            if lock.pinned_value not in TYPOLOGIES:
                lock_notices.append(
                    f"ignored locked typology {lock.pinned_value!r}: "
                    "not a known typology")
            elif lock.pinned_value != typology:
                lock_notices.append(
                    f"kept locked typology '{lock.pinned_value}' instead of "
                    f"'{typology}' ({lock.reason})")
                typology = lock.pinned_value
        elif element_id == "style_id":
            if lock.pinned_value not in PRESETS:
                lock_notices.append(
                    f"ignored locked style {lock.pinned_value!r}: "
                    "not a known style preset")
            elif lock.pinned_value != style_id:
                lock_notices.append(
                    f"kept locked style '{lock.pinned_value}' instead of "
                    f"'{style_id}' ({lock.reason})")
                style_id = lock.pinned_value
        elif element_id == "scope":
            if lock.pinned_value not in ("single", "masterplan"):
                lock_notices.append(
                    f"ignored locked scope {lock.pinned_value!r}: "
                    "expected 'single' or 'masterplan'")
            else:
                locked_mp = (lock.pinned_value == "masterplan")
                if locked_mp != is_mp:
                    lock_notices.append(
                        f"kept locked scope '{lock.pinned_value}' instead of "
                        f"'{'masterplan' if is_mp else 'single'}' ({lock.reason})")
                    is_mp = locked_mp
                    if brief.site_width_m is None and w_parsed is None:
                        site_w = 48.0 if is_mp else 14.0
                    if brief.site_depth_m is None and d_parsed is None:
                        site_d = 42.0 if is_mp else 12.0
        elif element_id == "program":
            _valid_programs = ("house", "cafe", "office", "office2")
            if lock.pinned_value not in _valid_programs:
                lock_notices.append(
                    f"ignored locked program {lock.pinned_value!r}: "
                    "not a known example program")
            elif lock.pinned_value != example_prog:
                lock_notices.append(
                    f"kept locked program '{lock.pinned_value}' instead of "
                    f"'{example_prog}' ({lock.reason})")
                example_prog = lock.pinned_value
        else:
            lock_notices.append(
                f"lock '{element_id}' ({lock.kind}={lock.pinned_value!r}) "
                "not applied: rule planner only honours "
                "scope/program/typology/style_id locks (capability gap)")

    rationale = (
        f"Parti: {'masterplan (' + mp_layout + ')' if is_mp else 'single building (' + typology + ')'} "
        f"using {style_id} tectonic grammar on a {site_w:.1f}x{site_d:.1f}m site ({max_floors}F)."
    )
    _locked = {}
    for _eid, _known in (("typology", TYPOLOGIES),
                         ("style_id", PRESETS)):
        _lock = locks.get(_eid)
        if _lock is not None and _lock.pinned_value in _known:
            _locked[_eid] = _lock.pinned_value
    style_typology_decision = {
        "schema": "parti-style-typology-decision-v1",
        "prior": {
            "style_id": style_id,
            "style_source": ("lock" if "style_id" in _locked
                             else _prior_sources.get("style")),
            "typology": typology,
            "typology_source": ("lock" if "typology" in _locked
                                else _prior_sources.get("typology")),
        },
        "explicit_preferred": {
            "style_id": (brief.preferred_style
                         if brief.preferred_style in PRESETS
                         else None),
            "typology": (brief.preferred_typology
                         if brief.preferred_typology in TYPOLOGIES
                         else None),
        },
        "locked": _locked,
        "llm_decision": None,
        "final": {"style_id": style_id, "typology": typology},
        "conflicts": [],
        "disposition": ("masterplan_prior_only_per_building_"
                        "composition_decides" if is_mp else
                        "rule_prior_no_llm_consulted"),
        "note": ("prior is the keyword-table/default/explicit/"
                 "lock resolution before any LLM call; only an "
                 "llm_decision recorded here evidences the model "
                 "choosing style/typology"),
    }
    return PartiDecision(
        source="rule_planner",
        rationale=rationale,
        example_program=example_prog,
        typology=typology,
        style_id=style_id,
        is_masterplan=bool(is_mp),
        masterplan_layout=mp_layout,
        site_width_m=round(site_w, 2),
        site_depth_m=round(site_d, 2),
        max_floors=max_floors,
        lock_notices=lock_notices,
        assumptions=assumptions,
        style_typology_decision=style_typology_decision,
    )


# --- Increment 85: multi-candidate parti reasoning -------------------
# One brief, 2-3 genuinely different strategies. Candidates differ on
# named axes (typology / masterplan layout / solver strategy / style
# gene set), are evaluated side by side with metrics listed
# separately, and are NEVER merged into a ranking or auto-selected:
# selection is the architect's explicit act, recorded with its
# reason and with why each other candidate was not selected.
# Locks are hard constraints on every candidate; departing from a
# brief-stated (unlocked) value is allowed only as a labelled
# exploration, named in that candidate's departures.

_TYPOLOGY_ALTERNATIVES = {
    "bar": ("l_wing", "u_courtyard"),
    "l_wing": ("u_courtyard", "bar"),
    "u_courtyard": ("o_courtyard", "bar"),
    "o_courtyard": ("u_courtyard", "l_wing"),
    "podium_tower": ("stepped_terrace", "bar"),
    "stepped_terrace": ("podium_tower", "l_wing"),
}

_LAYOUT_ALTERNATIVES = {
    "courtyard_complex": ("street_block", "hillside_cluster"),
    "street_block": ("courtyard_complex", "hillside_cluster"),
    "hillside_cluster": ("courtyard_complex", "street_block"),
    "single_plot": ("courtyard_complex", "street_block"),
}

# Contrasting gene sets for the exploratory candidate, used only
# when the brief did not state a style (a stated style is the
# architect's call; silently swapping it would misrepresent the
# brief, so the candidate then keeps the style and says so).
_STYLE_CONTRAST = {
    "neo_chinese": "kyoto_machiya", "kyoto_machiya": "neo_chinese",
    "classical": "ando_concrete", "ando_concrete": "classical",
    "mediterranean_villa": "nordic_timber",
    "nordic_timber": "mediterranean_villa",
    "high_tech": "brutalist_monolith",
    "brutalist_monolith": "high_tech",
    "islamic_courtyard": "mediterranean_villa",
    "gothic_stone": "classical",
    "southeast_asian_tropical": "kyoto_machiya",
    "art_deco_tower": "high_tech",
    "plain": "neo_chinese",
}


def _example_program(decision: PartiDecision) -> Program:
    """Example program re-sited on the decision site (shared by
    design() and candidate evaluation so both measure the same
    program the scene would be built from)."""
    examples = {"house": house, "cafe": cafe, "office": office,
                "office2": office_two_floor}
    base = examples[decision.example_program]()
    return Program(
        building_type=base.building_type,
        rooms=list(base.rooms),
        site=Site(width_m=decision.site_width_m,
                  depth_m=decision.site_depth_m,
                  entrance_edge=base.site.entrance_edge,
                  max_floors=decision.max_floors,
                  floor_height_m=base.site.floor_height_m),
        corridor_width_m=base.corridor_width_m,
        stair_core=base.stair_core,
    )


def _masterplan_spec(decision: PartiDecision) -> MasterplanSpec:
    return MasterplanSpec(
        name=f"parti_{decision.masterplan_layout}_{decision.style_id}",
        layout=decision.masterplan_layout,
        site_width_m=decision.site_width_m,
        site_depth_m=decision.site_depth_m,
        style_family=decision.style_id,
        building_programs=[
            ("Main Hall", office_two_floor(), decision.typology,
             decision.style_id),
            ("West Pavilion", house(), "l_wing", decision.style_id),
            ("East Tea House", cafe(), "bar", decision.style_id),
            ("South Gatehouse", office(), "bar", decision.style_id),
        ],
    )


def _gene_summary(style_id: str) -> dict:
    genes = genes_for_style(style_id)
    if genes is None:
        return {"style_id": style_id, "gene_set": None,
                "note": "no gene set for this style; none borrowed"}
    out = {"style_id": style_id,
           "gene_set": STYLE_GENE_SETS[style_id]}
    for cap in ("expressed", "partial", "gap"):
        out[f"{cap}_ids"] = [g.id for g in genes if g.capability == cap]
    return out



def _attach_site_strategies(brief: DesignBrief,
                            decision: PartiDecision,
                            degs: list,
                            entrance_edge: Optional[str],
                            entrance_source: str) -> None:
    """Increment 86: derive site strategies into the decision.

    Only from caller-stated facts. Site facts given without a
    SiteContext to attach them to are named and not used; a
    context whose plot differs from the decision site is named,
    never silently rescaled to fit the scene.
    """
    if brief.site_context is None:
        orphaned = [name for name, value in (
            ("site_neighbors", brief.site_neighbors),
            ("view_compass", brief.view_compass),
            ("terrain_drop_m", brief.terrain_drop_m),
            ("terrain_high_edge", brief.terrain_high_edge),
        ) if value is not None]
        if orphaned:
            note = (f"site strategy: {orphaned} supplied without "
                    "a site_context; not used (no plot/street/"
                    "north facts to attach them to)")
            decision.assumptions.append(note)
            degs.append(Degradation("capability_gap",
                                    "site_strategy", note))
        return
    result = derive_site_strategies(
        brief.site_context,
        neighbors=brief.site_neighbors,
        entrance_edge=entrance_edge,
        view_compass=brief.view_compass,
        terrain_drop_m=brief.terrain_drop_m,
        terrain_high_edge=brief.terrain_high_edge)
    decision.site_strategies = result.to_dict()
    degs.extend(result.degradations)
    statuses = {}
    for entry in result.strategies:
        statuses[entry.status] = statuses.get(entry.status, 0) + 1
    decision.assumptions.append(
        f"site strategy: {len(result.strategies)} entr"
        f"{'y' if len(result.strategies) == 1 else 'ies'} "
        f"derived from stated site receipts "
        f"(categories {result.to_dict()['categories']}, "
        f"statuses {statuses}); each cites its basis in "
        f"decision.site_strategies; entrance edge "
        f"{entrance_edge!r} ({entrance_source}); strategies are "
        "proposals for the architect, not auto-applied to the "
        "compiled geometry")
    ctx = brief.site_context
    if (abs(ctx.plot_width_m - decision.site_width_m) > 0.01
            or abs(ctx.plot_depth_m - decision.site_depth_m) > 0.01):
        note = (f"site strategy plot {ctx.plot_width_m:g}x"
                f"{ctx.plot_depth_m:g}m differs from decision "
                f"site {decision.site_width_m:g}x"
                f"{decision.site_depth_m:g}m; strategies argue "
                "from the stated plot, the scene was built on "
                "the decision site, neither was rescaled")
        decision.assumptions.append(note)
        degs.append(Degradation("capability_gap",
                                "site_strategy", note))


def _parti_decision_context(decision) -> str:
    """Catalogue + prior for the LLM style/typology decision
    (increment 169). Style lines carry the gene-set name so the
    choice is informed by cultural knowledge on record, not a
    bare id list; typologies are the solver's known set.

    Increment 176: each style line also carries the compact
    culture-gene index (gene names with dimension/engine
    capability). Before this, a model that overruled the keyword
    prior chose a style whose genes it had never seen in any
    form -- only the prior style's full gene brief was in the
    call. The index informs the choice (including which genes
    are engine ``gap``s) without pretending to be the full
    brief: principle/guidance/taboos for a newly chosen style
    are still not in this call, and the receipt says so."""
    rec = decision.style_typology_decision or {}
    lines = ["Styles (style_id: gene set; compact culture-gene "
             "index name[dimension/capability] -- index only, "
             "not the full gene brief; capability gap means the "
             "engine cannot express that gene yet):"]
    indexed_styles = []
    for sid in sorted(PRESETS):
        index = gene_index_line(sid)
        if index is None:
            lines.append(f"- {sid}: no gene set yet")
        else:
            indexed_styles.append(sid)
            lines.append(
                f"- {sid}: {STYLE_GENE_SETS[sid]}; {index}")
    if decision.style_typology_decision is not None:
        # Receipt for what the chooser actually saw; the caller
        # marks consumed_by_fallback=False if the call fails.
        decision.style_typology_decision["gene_index"] = {
            "supplied_to_llm_prompt": True,
            "basis": "compact_gene_index_only_not_full_brief",
            "styles_indexed": indexed_styles,
            "styles_without_gene_set": [
                sid for sid in sorted(PRESETS)
                if sid not in indexed_styles],
            "chars": sum(len(line) for line in lines),
            "note": ("full gene brief supplied only for the "
                     "prior style; a newly chosen style's "
                     "principle/guidance/taboos were not in "
                     "this call and gene self-reports for it "
                     "are not credited"),
        }
    # Increment 178: typologies carry their spatial idea and
    # engine limits, not bare ids (same catalogue the masterplan
    # composition prompt uses).
    _typology_text, _typology_receipt = typology_catalogue()
    lines.append(_typology_text)
    if decision.style_typology_decision is not None:
        decision.style_typology_decision[
            "typology_catalogue"] = _typology_receipt
    lines.append(
        "Keyword prior (check only, disagree by name in your "
        f"rationale when your judgement differs): style_id="
        f"{decision.style_id} ({rec.get('prior', {}).get('style_source')}), "
        f"typology={decision.typology} "
        f"({rec.get('prior', {}).get('typology_source')})")
    locked = rec.get("locked") or {}
    explicit = {k: v for k, v in
                (rec.get("explicit_preferred") or {}).items() if v}
    if locked:
        lines.append(f"Locked (hard constraint, repeat exactly): {locked}")
    if explicit:
        lines.append(
            f"Explicitly preferred by caller (hard constraint, "
            f"repeat exactly): {explicit}")
    return "\n".join(lines)


def _apply_llm_parti_decision(decision, choice,
                              invalid_errors=()) -> list:
    """Apply the LLM's style/typology choice field by field.

    Returns named conflict/blocked notes. Locks and explicit
    caller preferences are hard constraints: a differing LLM
    value is recorded and named, not applied. An unknown id is
    likewise named and the prior kept -- never substituted.
    Prior/LLM disagreement on an applied field is a conflict
    note, so neither side is silently overwritten."""
    rec = decision.style_typology_decision
    notes: list = []
    if invalid_errors:
        # Increment 170: malformed parti_decision, program kept.
        rec["llm_decision_errors"] = list(invalid_errors)
        rec["disposition"] = (
            "llm_decision_invalid_prior_retained_named")
        notes.append(
            "style/typology: LLM parti_decision was malformed ("
            + "; ".join(invalid_errors)
            + "); the LLM program itself was kept, keyword prior "
            f"style={decision.style_id!r} "
            f"typology={decision.typology!r} retained and NOT "
            "credited as an LLM choice")
        return notes
    if choice is None:
        rec["disposition"] = "llm_decision_absent_prior_retained_named"
        notes.append(
            "style/typology: LLM returned no parti_decision; "
            f"keyword prior style={decision.style_id!r} "
            f"typology={decision.typology!r} retained and NOT "
            "credited as an LLM choice")
        return notes
    chosen = {"style_id": choice.style_id,
              "typology": choice.typology}
    rec["llm_decision"] = {**chosen, "rationale": choice.rationale}
    known = {"style_id": PRESETS, "typology": TYPOLOGIES}
    applied, blocked, invalid = [], [], []
    for field_name in ("style_id", "typology"):
        value = chosen[field_name]
        prior = rec["prior"][field_name]
        hard = (rec["locked"].get(field_name)
                or rec["explicit_preferred"].get(field_name))
        if value not in known[field_name]:
            invalid.append(field_name)
            note = (f"style/typology: LLM chose unknown "
                    f"{field_name} {value!r}; prior {prior!r} "
                    "retained, no substitution invented")
            rec["conflicts"].append(note); notes.append(note)
        elif hard is not None and value != hard:
            blocked.append(field_name)
            note = (f"style/typology: LLM chose {field_name} "
                    f"{value!r} but {'locked' if field_name in rec['locked'] else 'explicitly preferred'} "
                    f"value {hard!r} is a hard constraint; kept "
                    f"{hard!r}, LLM choice recorded not applied")
            rec["conflicts"].append(note); notes.append(note)
        else:
            if value != prior:
                note = (f"style/typology: LLM {field_name} "
                        f"{value!r} disagrees with keyword prior "
                        f"{prior!r} "
                        f"({rec['prior']['style_source' if field_name == 'style_id' else 'typology_source']}); "
                        "LLM decision applied, disagreement named")
                rec["conflicts"].append(note); notes.append(note)
            applied.append(field_name)
            setattr(decision, field_name, value)
    rec["final"] = {"style_id": decision.style_id,
                    "typology": decision.typology}
    if invalid:
        rec["disposition"] = "llm_decision_invalid_prior_retained_named"
    elif blocked and len(applied) < 2:
        rec["disposition"] = (
            "llm_decision_partially_blocked_by_lock_or_explicit_named"
            if applied else
            "llm_decision_blocked_by_lock_or_explicit_named")
    elif rec["conflicts"]:
        rec["disposition"] = (
            "llm_decision_applied_conflicts_with_prior_named")
    else:
        rec["disposition"] = "llm_decision_applied_agrees_with_prior"
    notes.append(
        f"style/typology: LLM decided style={chosen['style_id']!r} "
        f"typology={chosen['typology']!r} "
        f"({choice.rationale}); final style={decision.style_id!r} "
        f"typology={decision.typology!r} "
        f"({rec['disposition']})")
    return notes



# Increment 219: session state export / restore. The state
# container (increment 218) gets a versioned JSON document form
# so a co-design session -- locks, snapshots with their decision
# records, design log, carried proposal/candidate memory --
# survives a backend restart instead of living only in process
# memory. Restore is strict: unknown or missing fields, a wrong
# schema tag, inconsistent versions and non-JSON values are
# rejected by name, never silently dropped or defaulted (the
# same no-silent-loss rule the endpoint registries enforce).
# The document carries no credentials: LLM settings live outside
# session state, and an injected key field is an unknown field.
# Boundary, stated plainly: snapshots store decision records,
# not LLM programs, so a restored session rolls back exactly
# like a live one -- re-derived deterministically, with the
# existing named degradation when the original was LLM-planned.
SESSION_STATE_SCHEMA = "parti-architect-session-state/v1"

_STATE_FIELDS = (
    "session_id", "version", "locks", "snapshots", "design_log",
    "evicted_versions", "last_proposal_context",
    "last_candidate_comparison", "last_candidate_source_version",
)


def _plain_json_copy(value, label):
    """Deep copy restricted to JSON-plain values, or raise named.

    Tuples become lists (JSON has no tuple); non-finite floats,
    non-string dict keys and arbitrary objects are rejected by
    name instead of being coerced into something the exporter
    never wrote.
    """
    if value is None or isinstance(value, (str, bool)):
        return value
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        if not math.isfinite(value):
            raise ValueError(
                f"{label} must be a finite number, got {value!r}")
        return value
    if isinstance(value, dict):
        out = {}
        for key, item in value.items():
            if not isinstance(key, str):
                raise ValueError(
                    f"{label} keys must be strings, got {key!r}")
            out[key] = _plain_json_copy(item, f"{label}.{key}")
        return out
    if isinstance(value, (list, tuple)):
        return [_plain_json_copy(item, f"{label}[{i}]")
                for i, item in enumerate(value)]
    raise ValueError(
        f"{label} must be a JSON-plain value, got "
        f"{type(value).__name__}")


def _exact_state_keys(obj, expected, label):
    if not isinstance(obj, dict):
        raise ValueError(f"{label} must be an object, got {obj!r}")
    unknown = sorted(set(obj) - set(expected))
    missing = sorted(set(expected) - set(obj))
    if unknown or missing:
        raise ValueError(
            f"{label}: unknown field(s) {unknown}, missing "
            f"field(s) {missing}; expected exactly "
            f"{sorted(expected)}")


def _state_str(value, label, *, allow_empty=False):
    if not isinstance(value, str) or (not allow_empty
                                      and not value):
        raise ValueError(
            f"{label} must be a "
            f"{'' if allow_empty else 'non-empty '}string, "
            f"got {value!r}")
    return value


def _state_int(value, label, *, minimum=None):
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{label} must be an integer, got {value!r}")
    if minimum is not None and value < minimum:
        raise ValueError(f"{label} must be >= {minimum}, got {value}")
    return value


def _state_num(value, label):
    if (isinstance(value, bool)
            or not isinstance(value, (int, float))
            or not math.isfinite(value)):
        raise ValueError(
            f"{label} must be a finite number, got {value!r}")
    return float(value)


def _state_opt_str(value, label):
    return None if value is None else _state_str(
        value, label, allow_empty=True)


_DECISION_STR_FIELDS = (
    "source", "rationale", "example_program", "typology",
    "style_id", "masterplan_layout")
_DECISION_LIST_FIELDS = (
    "lock_notices", "capability_gaps", "capability_gap_records",
    "assumptions", "critique_proposals")
_DECISION_OPT_DICT_FIELDS = (
    "gene_audit", "proposal_context", "candidate_comparison",
    "candidate_comparison_source", "site_strategies",
    "gene_selection", "masterplan_composition",
    "masterplan_building_programs", "masterplan_style_catalogue",
    "masterplan_typology_catalogue", "site_strategy_prompt",
    "iteration_context_prompt", "conflict_disposition",
    "site_strategy_disposition", "partial_focus_disposition",
    "partial_gene_expression", "gene_deepening_self_report",
    "gene_self_report_scene_diff", "deliberation_trace",
    "style_typology_decision")


def _decision_from_state_dict(raw, label):
    names = tuple(f.name for f in fields(PartiDecision))
    _exact_state_keys(raw, names, label)
    categorized = (
        set(_DECISION_STR_FIELDS) | set(_DECISION_LIST_FIELDS)
        | set(_DECISION_OPT_DICT_FIELDS)
        | {"is_masterplan", "site_width_m", "site_depth_m",
           "max_floors"})
    if categorized != set(names):
        # A future PartiDecision field must be categorized here
        # before it can ride the export; failing loudly beats
        # restoring it unvalidated.
        raise ValueError(
            f"{label}: decision field(s) "
            f"{sorted(set(names) - categorized)} are not "
            "categorized for session-state restore")
    kwargs = {}
    for name in _DECISION_STR_FIELDS:
        kwargs[name] = _state_str(
            raw[name], f"{label}.{name}", allow_empty=True)
    if not isinstance(raw["is_masterplan"], bool):
        raise ValueError(
            f"{label}.is_masterplan must be a boolean, got "
            f"{raw['is_masterplan']!r}")
    kwargs["is_masterplan"] = raw["is_masterplan"]
    kwargs["site_width_m"] = _state_num(
        raw["site_width_m"], f"{label}.site_width_m")
    kwargs["site_depth_m"] = _state_num(
        raw["site_depth_m"], f"{label}.site_depth_m")
    kwargs["max_floors"] = _state_int(
        raw["max_floors"], f"{label}.max_floors", minimum=1)
    for name in _DECISION_LIST_FIELDS:
        if not isinstance(raw[name], list):
            raise ValueError(
                f"{label}.{name} must be a list, got {raw[name]!r}")
        kwargs[name] = _plain_json_copy(raw[name], f"{label}.{name}")
    for name in _DECISION_OPT_DICT_FIELDS:
        value = raw[name]
        if value is not None and not isinstance(value, dict):
            raise ValueError(
                f"{label}.{name} must be an object or null, got "
                f"{value!r}")
        kwargs[name] = _plain_json_copy(value, f"{label}.{name}")
    return PartiDecision(**kwargs)


def _site_context_from_state_dict(raw, label):
    if raw is None:
        return None
    names = tuple(f.name for f in fields(SiteContext))
    _exact_state_keys(raw, names, label)
    setbacks_raw = raw["setbacks"]
    _exact_state_keys(
        setbacks_raw, ("south", "north", "east", "west"),
        f"{label}.setbacks")
    edges = raw["street_edges"]
    if (not isinstance(edges, list)
            or not all(isinstance(e, str) for e in edges)):
        raise ValueError(
            f"{label}.street_edges must be a list of edge "
            f"names, got {edges!r}")
    try:
        return SiteContext(
            plot_width_m=_state_num(
                raw["plot_width_m"], f"{label}.plot_width_m"),
            plot_depth_m=_state_num(
                raw["plot_depth_m"], f"{label}.plot_depth_m"),
            setbacks=Setbacks(**{
                edge: _state_num(
                    setbacks_raw[edge],
                    f"{label}.setbacks.{edge}")
                for edge in ("south", "north", "east", "west")}),
            street_edges=tuple(edges),
            north_offset_deg=_state_num(
                raw["north_offset_deg"],
                f"{label}.north_offset_deg"),
            preferred_main_orientation=_state_opt_str(
                raw["preferred_main_orientation"],
                f"{label}.preferred_main_orientation"),
            max_coverage=(None if raw["max_coverage"] is None
                          else _state_num(
                              raw["max_coverage"],
                              f"{label}.max_coverage")))
    except ValueError as exc:
        raise ValueError(f"{label}: {exc}") from exc


def _snapshot_from_state_dict(raw, label):
    names = tuple(f.name for f in fields(DesignSnapshot))
    _exact_state_keys(raw, names, label)
    if not isinstance(raw["metrics_summary"], dict):
        raise ValueError(
            f"{label}.metrics_summary must be an object, got "
            f"{raw['metrics_summary']!r}")
    neighbors = raw["site_neighbors"]
    if neighbors is not None and not isinstance(neighbors, list):
        raise ValueError(
            f"{label}.site_neighbors must be a list or null, "
            f"got {neighbors!r}")
    mapping = raw["external_asset_mapping"]
    if mapping is not None:
        if not isinstance(mapping, dict) or not all(
                isinstance(k, str) and k
                and isinstance(v, str)
                for k, v in mapping.items()):
            raise ValueError(
                f"{label}.external_asset_mapping must be an "
                "object of semantic -> UE asset path strings or "
                f"null, got {mapping!r}")
        mapping = dict(mapping)
    return DesignSnapshot(
        version=_state_int(raw["version"], f"{label}.version",
                           minimum=1),
        prompt=_state_str(raw["prompt"], f"{label}.prompt",
                          allow_empty=True),
        decision=_decision_from_state_dict(
            raw["decision"], f"{label}.decision"),
        metrics_summary=_plain_json_copy(
            raw["metrics_summary"], f"{label}.metrics_summary"),
        degradation_count=_state_int(
            raw["degradation_count"],
            f"{label}.degradation_count", minimum=0),
        seed=_state_int(raw["seed"], f"{label}.seed"),
        site_context=_site_context_from_state_dict(
            raw["site_context"], f"{label}.site_context"),
        site_neighbors=_plain_json_copy(
            neighbors, f"{label}.site_neighbors"),
        entrance_edge=_state_opt_str(
            raw["entrance_edge"], f"{label}.entrance_edge"),
        view_compass=_state_opt_str(
            raw["view_compass"], f"{label}.view_compass"),
        terrain_drop_m=(None if raw["terrain_drop_m"] is None
                        else _state_num(
                            raw["terrain_drop_m"],
                            f"{label}.terrain_drop_m")),
        terrain_high_edge=_state_opt_str(
            raw["terrain_high_edge"], f"{label}.terrain_high_edge"),
        external_asset_mapping=mapping)


@dataclass
class ArchitectSessionState:
    """All mutable state of one co-design session (increment 218).

    Mlin's 2026-12-31 queue, third item: extract the state
    container first, behaviour unchanged. ArchitectSession keeps
    the behaviour (pipeline stages, locking, rollback) and
    delegates every state attribute to this container, so the
    session's data has one named home that later steps (session
    merging, persistence) can address without reaching through
    the behaviour class. The instance RLock deliberately stays
    on ArchitectSession: it guards method execution, it is not
    design state.
    """

    session_id: str = "default"
    version: int = 0
    locks: dict[str, LockedElement] = field(default_factory=dict)
    snapshots: list[DesignSnapshot] = field(default_factory=list)
    design_log: list[dict] = field(default_factory=list)
    evicted_versions: list[int] = field(default_factory=list)
    last_proposal_context: Optional[dict] = None
    # Increment 95: last candidate selection, carried into
    # later rounds so the deepening round still sees why
    # this candidate was picked (it used to stop at the
    # selected round's decision record).
    last_candidate_comparison: Optional[dict] = None
    last_candidate_source_version: Optional[int] = None

    def to_dict(self) -> dict:
        """Versioned JSON-plain export of this state (inc. 219).

        Detached deep copy: mutating the document cannot reach
        back into the live session. Raises by name if any part
        of the state is not JSON-plain, rather than emitting a
        document restore would have to guess at.
        """
        doc = {"schema": SESSION_STATE_SCHEMA, **asdict(self)}
        return _plain_json_copy(doc, "session_state")

    @classmethod
    def from_dict(cls, raw) -> "ArchitectSessionState":
        """Strict restore of a ``to_dict`` document (inc. 219).

        Every field must be present and no other field may ride
        along; version bookkeeping must be self-consistent
        (snapshot versions strictly increasing and within the
        session version, evicted versions disjoint from live
        snapshots, snapshot count within the store cap --
        an over-cap document is rejected by name, never
        truncated to fit).
        """
        label = "session_state"
        _exact_state_keys(raw, ("schema",) + _STATE_FIELDS, label)
        if raw["schema"] != SESSION_STATE_SCHEMA:
            raise ValueError(
                f"{label}.schema must be "
                f"{SESSION_STATE_SCHEMA!r}, got {raw['schema']!r}")
        session_id = _state_str(
            raw["session_id"], f"{label}.session_id")
        version = _state_int(
            raw["version"], f"{label}.version", minimum=0)
        if not isinstance(raw["locks"], dict):
            raise ValueError(
                f"{label}.locks must be an object, got "
                f"{raw['locks']!r}")
        locks = {}
        for element_id, item in raw["locks"].items():
            item_label = f"{label}.locks[{element_id!r}]"
            _exact_state_keys(
                item,
                tuple(f.name for f in fields(LockedElement)),
                item_label)
            if item["element_id"] != element_id:
                raise ValueError(
                    f"{item_label}.element_id "
                    f"{item['element_id']!r} does not match its "
                    f"lock key {element_id!r}")
            locks[element_id] = LockedElement(
                element_id=element_id,
                kind=_state_str(item["kind"], f"{item_label}.kind"),
                pinned_value=_state_str(
                    item["pinned_value"],
                    f"{item_label}.pinned_value", allow_empty=True),
                reason=_state_str(
                    item["reason"], f"{item_label}.reason",
                    allow_empty=True),
                replaced_pinned_value=_state_opt_str(
                    item["replaced_pinned_value"],
                    f"{item_label}.replaced_pinned_value"))
        if not isinstance(raw["snapshots"], list):
            raise ValueError(
                f"{label}.snapshots must be a list, got "
                f"{raw['snapshots']!r}")
        if len(raw["snapshots"]) > MAX_SNAPSHOTS:
            raise ValueError(
                f"{label}.snapshots holds "
                f"{len(raw['snapshots'])} snapshots, over the "
                f"store cap {MAX_SNAPSHOTS}; refusing to "
                "truncate silently")
        snapshots = [
            _snapshot_from_state_dict(
                item, f"{label}.snapshots[{i}]")
            for i, item in enumerate(raw["snapshots"])]
        snap_versions = [snap.version for snap in snapshots]
        if snap_versions != sorted(set(snap_versions)):
            raise ValueError(
                f"{label}.snapshots versions must be strictly "
                f"increasing, got {snap_versions}")
        if snap_versions and snap_versions[-1] > version:
            raise ValueError(
                f"{label}.snapshots newest version "
                f"{snap_versions[-1]} exceeds session version "
                f"{version}")
        if not isinstance(raw["design_log"], list) or not all(
                isinstance(entry, dict)
                for entry in raw["design_log"]):
            raise ValueError(
                f"{label}.design_log must be a list of objects, "
                f"got {raw['design_log']!r}")
        if not isinstance(raw["evicted_versions"], list):
            raise ValueError(
                f"{label}.evicted_versions must be a list, got "
                f"{raw['evicted_versions']!r}")
        evicted = [
            _state_int(v, f"{label}.evicted_versions[{i}]",
                       minimum=1)
            for i, v in enumerate(raw["evicted_versions"])]
        if len(set(evicted)) != len(evicted):
            raise ValueError(
                f"{label}.evicted_versions has duplicates: "
                f"{evicted}")
        overlap = sorted(set(evicted) & set(snap_versions))
        if overlap:
            raise ValueError(
                f"{label}: version(s) {overlap} are both live "
                "snapshots and evicted")
        for name in ("last_proposal_context",
                     "last_candidate_comparison"):
            if raw[name] is not None and not isinstance(
                    raw[name], dict):
                raise ValueError(
                    f"{label}.{name} must be an object or null, "
                    f"got {raw[name]!r}")
        source_version = raw["last_candidate_source_version"]
        if source_version is not None:
            source_version = _state_int(
                source_version,
                f"{label}.last_candidate_source_version",
                minimum=1)
        return cls(
            session_id=session_id,
            version=version,
            locks=locks,
            snapshots=snapshots,
            design_log=_plain_json_copy(
                raw["design_log"], f"{label}.design_log"),
            evicted_versions=evicted,
            last_proposal_context=_plain_json_copy(
                raw["last_proposal_context"],
                f"{label}.last_proposal_context"),
            last_candidate_comparison=_plain_json_copy(
                raw["last_candidate_comparison"],
                f"{label}.last_candidate_comparison"),
            last_candidate_source_version=source_version)


def _state_property(name: str):
    """Delegate a session attribute to ``self.state.<name>``."""

    def getter(self):
        return getattr(self.state, name)

    def setter(self, value):
        setattr(self.state, name, value)

    return property(getter, setter)


class ArchitectSession:
    """Stateful co-design session with snapshots, locking, and rollback.

    Mutable state lives in ``self.state`` (ArchitectSessionState,
    increment 218); the attributes below delegate to it so every
    existing read/write (``session.version``, tests seeding
    ``session._last_candidate_comparison``) keeps working against
    the same single container.
    """

    session_id = _state_property("session_id")
    version = _state_property("version")
    locks = _state_property("locks")
    snapshots = _state_property("snapshots")
    design_log = _state_property("design_log")
    evicted_versions = _state_property("evicted_versions")
    _last_proposal_context = _state_property("last_proposal_context")
    _last_candidate_comparison = _state_property(
        "last_candidate_comparison")
    _last_candidate_source_version = _state_property(
        "last_candidate_source_version")

    def __init__(self, session_id: str = "default"):
        self.state = ArchitectSessionState(session_id=session_id)
        # Increment 184 (architecture queue P1-1): serializes the
        # public session methods below against concurrent HTTP
        # handler threads sharing this session.
        self._lock = threading.RLock()

    @_serialized_by_instance_lock
    def export_state_dict(self) -> dict:
        """Consistent export of the session state (inc. 219).

        Taken under the instance lock so a concurrent design
        cannot tear the document (version from one round,
        snapshots from the next).
        """
        return self.state.to_dict()

    @classmethod
    def from_state_dict(cls, raw) -> "ArchitectSession":
        """Rebuild a session from an exported document.

        Strict validation lives in
        ``ArchitectSessionState.from_dict``; a malformed
        document raises by name and no session is created.
        """
        state = ArchitectSessionState.from_dict(raw)
        session = cls(session_id=state.session_id)
        session.state = state
        return session

    @_serialized_by_instance_lock
    def lock(self, element_id: str, kind: str, pinned_value: str,
             reason: str = "user_locked") -> LockedElement:
        previous = self.locks.get(element_id)
        item = LockedElement(
            element_id=element_id, kind=kind,
            pinned_value=pinned_value, reason=reason,
            replaced_pinned_value=(previous.pinned_value
                                   if previous is not None else None))
        self.locks[element_id] = item
        self.design_log.append({
            "event": "lock", "element_id": element_id,
            "pinned_value": pinned_value, "reason": reason,
            "replaced_pinned_value": item.replaced_pinned_value,
        })
        return item

    @_serialized_by_instance_lock
    def unlock(self, element_id: str) -> bool:
        removed = self.locks.pop(element_id, None) is not None
        if removed:
            self.design_log.append({"event": "unlock", "element_id": element_id})
        return removed

    def _carry_session_context(self, decision, degs,
                               _rollback_of,
                               _candidate_comparison) -> None:
        """Design pipeline stage: carry session memory into a round.

        Increment 185 (architecture queue P1-2, first step):
        extracted verbatim from design() -- candidate-selection
        carry (increment 95), proposal-context carry (increment
        84) and the rollback re-derivation note. Mutates
        ``decision`` (assumptions / candidate_comparison /
        proposal_context) and appends to ``degs``; behaviour and
        wording are unchanged, only the seam is new so later
        stages can be extracted the same way.
        """
        # Candidate selection is session memory (increment 95):
        # a fresh selection this round, else the live selection
        # carried from the round that made it, else -- on
        # rollback -- whatever selection the target snapshot
        # itself carried (rolling back past a selection clears
        # it; the newest selection must not leak into a rewound
        # timeline). Origin is recorded by name either way.
        comparison = None
        comparison_origin = None
        comparison_source_version = None
        if _candidate_comparison is not None:
            comparison = _candidate_comparison
            comparison_origin = "selected_this_round"
            comparison_source_version = self.version + 1
        elif _rollback_of is not None:
            if _rollback_of.decision.candidate_comparison is not None:
                comparison = (
                    _rollback_of.decision.candidate_comparison)
                comparison_origin = "rollback_snapshot"
                prior_source = (
                    _rollback_of.decision
                    .candidate_comparison_source or {})
                comparison_source_version = prior_source.get(
                    "source_version", _rollback_of.version)
        elif self._last_candidate_comparison is not None:
            comparison = self._last_candidate_comparison
            comparison_origin = "carried_from_session"
            comparison_source_version = (
                self._last_candidate_source_version)
        if comparison is not None:
            # Deep copy: the remembered selection and every
            # snapshot carrying it must not mutate each other
            # through a shared dict.
            decision.candidate_comparison = copy.deepcopy(
                comparison)
            sel = comparison["selected_candidate_id"]
            decision.candidate_comparison_source = {
                "origin": comparison_origin,
                "source_version": comparison_source_version,
                "selected_candidate_id": sel,
            }
            if comparison_origin == "selected_this_round":
                lead = (f"candidate selection: architect "
                        f"selected {sel!r}")
            elif comparison_origin == "carried_from_session":
                lead = (f"candidate selection carried from "
                        f"version {comparison_source_version}: "
                        f"architect selected {sel!r} then, no "
                        f"new selection was made this round, and "
                        f"the current brief wins if it asks for "
                        f"a different direction; the selection "
                        f"was")
            else:
                lead = (f"candidate selection restored from "
                        f"rollback snapshot (selected in version "
                        f"{comparison_source_version}): architect "
                        f"selected {sel!r} then")
            decision.assumptions.append(
                f"{lead} "
                f"from {len(comparison['candidates'])} "
                f"candidates; selection reason "
                f"{comparison['selection_reason']!r} "
                f"({comparison['selection_reason_source']}); "
                f"full comparison and non-selection reasons are in "
                f"decision.candidate_comparison")

        # Carry the previous version's gene audit into this round
        # as proposal context (increment 84): partial genes are
        # where a design move can still deepen expression; gap
        # genes stay named capability gaps and are never re-offered
        # as proposals. A style change makes the old audit
        # inapplicable to the new style -- say so, do not apply it.
        if self._last_proposal_context is not None:
            ctx = self._last_proposal_context
            decision.proposal_context = ctx
            if ctx["style_id"] == decision.style_id:
                decision.assumptions.append(
                    f"proposal context: version {ctx['source_version']} "
                    f"gene audit carried in for style "
                    f"{decision.style_id!r}; partial gene(s) "
                    f"{ctx['partial_ids']} are the actionable focus, "
                    f"gap gene(s) {ctx['gap_ids']} remain engine "
                    f"capability gaps with no proposal offered")
            else:
                decision.assumptions.append(
                    f"proposal context: version {ctx['source_version']} "
                    f"gene audit was for style {ctx['style_id']!r}, "
                    f"this design uses {decision.style_id!r}; carried "
                    f"for the record, not applied to the new style")

        if _rollback_of is not None:
            # Rollback re-derives from the stored decision, it does not
            # restore a stored scene: say so, and name what can differ.
            decision.assumptions.append(
                f"rollback: re-derived deterministically from version "
                f"{_rollback_of.version} decision with its original seed "
                f"{_rollback_of.seed}; LLM not re-run, current locks applied")
            if _rollback_of.decision.source == "llm_planner":
                degs.append(Degradation(
                    "capability_gap", "rollback",
                    f"version {_rollback_of.version} was LLM-planned; its "
                    "program is not stored, so rollback rebuilt the "
                    "rule-planner example program instead"))

    def _build_disposition_receipts(
            self, brief, decision, degs, entrance_for_strategy,
            entrance_source, _llm_consulted, _llm_attempt_failed,
            _llm_gap_texts, _site_prompt_entries,
            _gene_selection_obj, _rollback_of) -> None:
        """Design pipeline stage: disposition receipts.

        Increment 186 (architecture queue P1-2, second step):
        extracted verbatim from design() -- site-strategy
        attach, then the site-strategy (increment 99),
        conflict-proposal (increment 98) and partial-focus
        (increment 100) disposition receipts. Mutates
        ``decision`` (site_strategies / the three disposition
        records / assumptions) and appends to ``degs``;
        behaviour and wording are unchanged, only the seam is
        new. The LLM-tracking locals design() accumulated are
        passed in by name; nothing computed here leaks back.
        """
        _attach_site_strategies(brief, decision, degs,
                                entrance_for_strategy,
                                entrance_source)

        # Increment 99: site-strategy disposition receipt. When
        # consulted (or attempted then failed), the entries
        # checked are the ones actually supplied to the LLM --
        # the final receipt re-derives after compilation and can
        # differ, and checking against it would credit/blame the
        # planner for entries it never saw. Otherwise the final
        # receipt's entries are enumerated as not_consulted.
        _final_site_entries = (
            (decision.site_strategies or {}).get("strategies", []))
        if _llm_consulted and _site_prompt_entries is not None:
            _site_disp_entries = _site_prompt_entries
            _site_disp_basis = (
                "llm_capability_gaps_checked_for_strategy_id")
            _site_consulted = True
        elif _llm_attempt_failed and _site_prompt_entries is not None:
            _site_disp_entries = _site_prompt_entries
            _site_disp_basis = (
                "llm_call_failed_rule_fallback_"
                "did_not_consume_site_strategies")
            _site_consulted = False
        elif _rollback_of is not None:
            _site_disp_entries = _final_site_entries
            _site_disp_basis = (
                "rollback_rederived_llm_not_rerun_"
                "original_disposition_not_carried")
            _site_consulted = False
        elif decision.is_masterplan:
            _site_disp_entries = _final_site_entries
            # Increment 136: a consulted masterplan with
            # site_context supplies strategies and is checked
            # above; reaching here consulted means no
            # site_context was given, named as such.
            _site_disp_basis = (
                "masterplan_llm_consulted_no_site_context_"
                "supplied" if _llm_consulted else
                "masterplan_llm_not_consulted")
            _site_consulted = False
        elif brief.site_context is None:
            _site_disp_entries = []
            _site_disp_basis = (
                "no_site_context_no_strategies_supplied")
            _site_consulted = False
        elif _llm_attempt_failed:
            _site_disp_entries = _final_site_entries
            _site_disp_basis = (
                "llm_call_failed_rule_fallback_"
                "did_not_consume_site_strategies")
            _site_consulted = False
        elif not brief.prompt.strip():
            _site_disp_entries = _final_site_entries
            _site_disp_basis = (
                "empty_prompt_no_strategies_supplied_to_llm")
            _site_consulted = False
        else:
            _site_disp_entries = _final_site_entries
            _site_disp_basis = "rule_planner_llm_not_consulted"
            _site_consulted = False
        decision.site_strategy_disposition = (
            site_strategy_disposition_receipt(
                _site_disp_entries, _llm_gap_texts,
                consulted=_site_consulted,
                basis=_site_disp_basis))
        _site_disp_counts = (
            decision.site_strategy_disposition["counts"])
        if sum(_site_disp_counts.values()):
            decision.assumptions.append(
                f"site strategy conflict/blocked entries: "
                f"{_site_disp_counts['addressed_by_name']} "
                f"addressed_by_name / "
                f"{_site_disp_counts['unresolved_not_addressed']} "
                f"unresolved_not_addressed / "
                f"{_site_disp_counts['not_consulted']} "
                f"not_consulted ({_site_disp_basis}); naming a "
                f"strategy id in capability_gaps is required "
                f"only when leaning on a conflict side or "
                f"needing a blocked fact, so unnamed is no "
                f"evidence faced, not proof ignored, and no "
                f"entry was auto-resolved")

        # Increment 98: conflict-proposal disposition receipt.
        # When no selection was supplied to an LLM (rule round,
        # masterplan, rollback), retrieval still runs here --
        # deterministically, for the record only -- so the
        # proposals the round did not face are enumerated as
        # not_consulted instead of invisible. gene_selection
        # stays None in those rounds: the planner did not
        # consult the subset, and this receipt must not imply
        # it did.
        if _gene_selection_obj is None and brief.prompt.strip():
            _gene_selection_obj = select_genes_for_intent(
                decision.style_id, brief.prompt)
        if _llm_consulted:
            _disp_basis = "llm_capability_gaps_checked_for_proposal_id"
        elif _llm_attempt_failed:
            _disp_basis = ("llm_call_failed_rule_fallback_"
                           "did_not_consume_proposals")
        elif _rollback_of is not None:
            _disp_basis = ("rollback_rederived_llm_not_rerun_"
                           "original_disposition_not_carried")
        elif decision.is_masterplan:
            _disp_basis = "masterplan_llm_not_consulted"
        elif not brief.prompt.strip():
            _disp_basis = "empty_prompt_no_selection_supplied"
        elif _gene_selection_obj is None:
            _disp_basis = "no_gene_set_for_style"
        else:
            _disp_basis = "rule_planner_llm_not_consulted"
        decision.conflict_disposition = (
            conflict_disposition_receipt(
                _gene_selection_obj.conflicts
                if _gene_selection_obj is not None else (),
                _llm_gap_texts,
                consulted=_llm_consulted,
                basis=_disp_basis))
        _disp_counts = decision.conflict_disposition["counts"]
        if sum(_disp_counts.values()):
            decision.assumptions.append(
                f"gene conflict proposals: "
                f"{_disp_counts['addressed_by_name']} "
                f"addressed_by_name / "
                f"{_disp_counts['unresolved_not_addressed']} "
                f"unresolved_not_addressed / "
                f"{_disp_counts['not_consulted']} not_consulted "
                f"({_disp_basis}); naming a proposal_id in "
                f"capability_gaps is not proof the choice was "
                f"sound, and no proposal was auto-arbitrated")

        # Increment 100: partial-focus disposition receipt.
        # When the iteration brief reached an LLM call (or an
        # attempted one), the focus checked is the trimmed set
        # actually supplied; otherwise the previous audit's
        # partial genes are enumerated untrimmed as
        # not_consulted (no subset trimming was performed for a
        # prompt that never happened), and a previous style's
        # partial genes are listed not-applied, never counted.
        _ctx = decision.proposal_context
        _receipt_pc = ((decision.iteration_context_prompt or {})
                       .get("proposal_context"))
        if _ctx is None:
            _pf_focus, _pf_withheld = [], []
            _pf_not_applied, _pf_gap = [], []
            _pf_consulted = False
            _pf_basis = ("no_previous_gene_audit_"
                         "no_partial_focus")
        elif _receipt_pc is not None and (
                _llm_consulted or _llm_attempt_failed):
            _pf_focus = _receipt_pc["partial_focus_ids"]
            _pf_gap = _receipt_pc["gap_ids"]
            if _receipt_pc["applied"]:
                _pf_withheld = _receipt_pc[
                    "partial_withheld_ids"]
                _pf_not_applied = []
            else:
                _pf_withheld = []
                _pf_not_applied = _receipt_pc[
                    "partial_withheld_ids"]
            _pf_consulted = _llm_consulted
            if _llm_consulted and _receipt_pc["applied"]:
                _pf_basis = ("llm_capability_gaps_checked_"
                             "for_partial_gene_id")
            elif _llm_consulted:
                _pf_basis = ("llm_consulted_previous_audit_"
                             "style_mismatch_not_applied")
            else:
                _pf_basis = ("llm_call_failed_rule_fallback_"
                             "did_not_consume_iteration_context")
        else:
            _pf_gap = _ctx["gap_ids"]
            _pf_withheld = []
            if _ctx["style_id"] == decision.style_id:
                _pf_focus = _ctx["partial_ids"]
                _pf_not_applied = []
                _pf_suffix = ""
            else:
                _pf_focus = []
                _pf_not_applied = _ctx["partial_ids"]
                _pf_suffix = ("_previous_audit_style_"
                              "mismatch_not_applied")
            _pf_consulted = False
            if _rollback_of is not None:
                _pf_basis = ("rollback_rederived_llm_not_"
                             "rerun_original_disposition_not_"
                             "carried" + _pf_suffix)
            elif decision.is_masterplan:
                _pf_basis = (
                    "masterplan_llm_consulted_iteration_"
                    "context_not_supplied" if _llm_consulted
                    else "masterplan_llm_not_consulted"
                ) + _pf_suffix
            elif not brief.prompt.strip():
                _pf_basis = ("empty_prompt_no_iteration_"
                             "context_supplied_to_llm"
                             + _pf_suffix)
            else:
                _pf_basis = ("rule_planner_llm_not_consulted"
                             + _pf_suffix)
        decision.partial_focus_disposition = (
            partial_focus_disposition_receipt(
                _pf_focus, _llm_gap_texts,
                consulted=_pf_consulted, basis=_pf_basis,
                withheld_ids=_pf_withheld,
                not_applied_ids=_pf_not_applied,
                gap_ids=_pf_gap))
        _pf_counts = decision.partial_focus_disposition["counts"]
        if sum(_pf_counts.values()):
            decision.assumptions.append(
                f"partial focus genes: "
                f"{_pf_counts['named_in_capability_gaps']} "
                f"named_in_capability_gaps / "
                f"{_pf_counts['unnamed_no_evidence']} "
                f"unnamed_no_evidence / "
                f"{_pf_counts['not_consulted']} not_consulted "
                f"({_pf_basis}); naming a partial gene in "
                f"capability_gaps reports it could not be "
                f"deepened or the program leans on its missing "
                f"part, and unnamed is deepened-or-ignored "
                f"indistinguishable (gene capability is a "
                f"static gene-set classification), so no "
                f"deepening is credited without evidence")

    def _finalize_design(
            self, brief, decision, degs, scene, metrics_summary,
            _llm_consulted, _llm_attempt_failed, _rollback_of,
            _llm_gene_reports, _supplied_partial_ids,
            _llm_composition_layout,
            _llm_composition_building_names,
            _llm_program_room_ids, _llm_program_adjacencies,
            _llm_program_daylight, _llm_program_areas,
            _llm_program_floors, _llm_program_entrance_edge,
            _llm_program_site) -> DesignResult:
        """Design pipeline stage: critique, audit, snapshot.

        Increment 187 (architecture queue P1-2, third step):
        extracted verbatim from design() -- the gene self-audit
        critique (increment 84), partial-gene expression and
        self-report receipts, deliberation trace, version bump,
        snapshot eviction/store and design log, returning the
        DesignResult. Mutates ``decision`` and ``degs`` and the
        session stores; behaviour and wording are unchanged,
        only the seam is new. The LLM-tracking locals design()
        accumulated are passed in by name. Runs under design()'s
        instance lock; no lock of its own.
        """
        # Gene self-audit closed loop (increment 84): every design
        # is critiqued against its style's culture genes and the
        # result lands in the decision record (snapshot + log) and
        # becomes the next round's proposal context. Scope honesty:
        # the audit covers the decision style and typology; for a
        # masterplan that is the Main Hall typology, not each
        # building separately -- named, not implied.
        report = run_architectural_critique(
            session_id=self.session_id,
            scene_name=scene.scene_name,
            typology=decision.typology,
            style_id=decision.style_id,
            degradations=[asdict(d) for d in degs],
        )
        decision.gene_audit = report.gene_audit
        gap_ids = [g["id"] for g in
                   (report.gene_audit or {}).get("gap", [])]
        kept_proposals = []
        for prop in report.proposals:
            # Guard, not decoration: a proposal naming a gap gene
            # would be a fake fix (no switch_style/adjust_seed can
            # close an engine capability gap). Drop and name it.
            named_gap = [gid for gid in gap_ids
                         if gid in prop.summary
                         or gid in str(prop.args)]
            if named_gap:
                degs.append(Degradation(
                    "capability_gap", "gene_audit",
                    f"critique proposal {prop.id!r} named gap "
                    f"gene(s) {named_gap} and was withheld: gap "
                    f"genes get no proposal"))
                continue
            kept_proposals.append(asdict(prop))
        decision.critique_proposals = kept_proposals
        # Increment 101: per-design partial-gene expression
        # check against the compiled scene. The gene audit
        # lists partial genes by static capability; this
        # receipt measures which of them actually emitted
        # their registered artefact in this design, which did
        # not, and which have no scene signal at all. It does
        # not credit the planner: emission is preset/typology
        # driven, and the disposition receipt above keeps its
        # unnamed_no_evidence state regardless.
        decision.partial_gene_expression = (
            partial_gene_expression_receipt(
                decision.style_id, scene, degs))
        _expr_counts = decision.partial_gene_expression[
            "counts"]
        if sum(_expr_counts.values()):
            decision.assumptions.append(
                f"partial gene expression in this design: "
                f"{_expr_counts['emitted']} emitted / "
                f"{_expr_counts['not_emitted']} not_emitted / "
                f"{_expr_counts['no_scene_signal']} "
                f"no_scene_signal (compiled-scene emission "
                f"signals only, scope per gene in "
                f"decision.partial_gene_expression; emission "
                f"is preset/typology driven and does not "
                f"credit the planner with deepening, "
                f"no_scene_signal genes could only be "
                f"evidenced by a planner self-report channel)")
        # Increment 103: validate the planner's partial-gene
        # self-reports against the genes actually supplied.
        # Basis mirrors the other disposition receipts; invalid
        # reports become named degradations so a fake claim
        # (gap gene, withheld gene) is visible, not filed away.
        if _llm_consulted and decision.is_masterplan:
            # Increment 139: the composition carries the
            # self-report channel; reports are checked against
            # the partial genes supplied to the composition
            # prompt and the composition actually output.
            _sr_basis = ("masterplan_llm_gene_deepening_"
                         "reports_checked_against_supplied_"
                         "partial_genes")
        elif _llm_consulted:
            _sr_basis = ("llm_gene_deepening_reports_checked_"
                         "against_supplied_partial_genes")
        elif _llm_attempt_failed:
            _sr_basis = ("llm_call_failed_rule_fallback_"
                         "made_no_self_reports")
        elif _rollback_of is not None:
            _sr_basis = ("rollback_rederived_llm_not_rerun_"
                         "original_self_reports_not_carried")
        elif decision.is_masterplan:
            _sr_basis = "masterplan_llm_not_consulted"
        elif not brief.prompt.strip():
            _sr_basis = "empty_prompt_no_genes_supplied_to_llm"
        else:
            _sr_basis = "rule_planner_llm_not_consulted"
        decision.gene_deepening_self_report = (
            gene_deepening_self_report_receipt(
                decision.style_id, _llm_gene_reports,
                consulted=_llm_consulted, basis=_sr_basis,
                supplied_partial_ids=(
                    _supplied_partial_ids
                    if _llm_consulted else None),
                program_room_ids=(
                    _llm_program_room_ids
                    if _llm_consulted else None),
                program_adjacencies=(
                    _llm_program_adjacencies
                    if _llm_consulted else None),
                program_daylight=(
                    _llm_program_daylight
                    if _llm_consulted else None),
                program_areas=(
                    _llm_program_areas
                    if _llm_consulted else None),
                program_floors=(
                    _llm_program_floors
                    if _llm_consulted else None),
                program_entrance_edge=(
                    _llm_program_entrance_edge
                    if _llm_consulted else None),
                program_site=(
                    _llm_program_site
                    if _llm_consulted else None),
                composition_layout=(
                    _llm_composition_layout
                    if _llm_consulted else None),
                composition_building_names=(
                    _llm_composition_building_names
                    if _llm_consulted else None)))
        _sr = decision.gene_deepening_self_report
        _sr_counts = _sr["counts"]
        # Increment 117: bind the claims to a scene diff
        # against the previous snapshot in this session (the
        # current design is not snapshotted yet, so
        # snapshots[-1] is genuinely the prior design). No
        # previous snapshot or a different style there means
        # unbound by name, never presence-as-credit.
        _prev_snap = self.snapshots[-1] if self.snapshots \
            else None
        decision.gene_self_report_scene_diff = (
            self_report_scene_diff_receipt(
                _sr, decision.partial_gene_expression,
                (_prev_snap.decision.partial_gene_expression
                 if _prev_snap is not None else None),
                baseline_basis=(
                    f"previous_snapshot_version_"
                    f"{_prev_snap.version}_style_"
                    f"{_prev_snap.decision.style_id}"
                    if _prev_snap is not None else
                    "no_previous_snapshot_in_session")))
        _diff = decision.gene_self_report_scene_diff
        if _sr["reports"]:
            decision.assumptions.append(
                f"gene self-report scene diff: "
                f"{_diff['counts']['scene_diff_credited']} "
                f"of {_diff['counts']['self_reported_total']} "
                f"self-reported claim(s) diff-bound "
                f"(baseline {_diff['baseline_basis']}; "
                f"per-claim states in "
                f"decision.gene_self_report_scene_diff); "
                f"presence without a diff, no-signal genes "
                f"and unbound baselines credit nothing, and "
                f"even a diff-bound increase does not prove "
                f"the planner caused it")
        for _row in _sr["reports"]:
            if _row["status"] != "self_reported":
                degs.append(Degradation(
                    "capability_gap", "gene_self_report",
                    f"gene deepening self-report for "
                    f"{_row['gene_id']!r} not credited "
                    f"({_row['status']}): {_row['reason']}"))
            # Increment 105: a credited claim whose evidence
            # cites a room the output program does not have,
            # or cites no room at all, is named -- the
            # self-report status itself is not rewritten and
            # a verified citation credits no deepening.
            _check = _row.get("evidence_room_check") or {}
            if (_row["status"] == "self_reported"
                    and _check.get("status") in (
                        "unknown_room_cited",
                        "no_room_citation")):
                degs.append(Degradation(
                    "capability_gap", "gene_self_report_evidence",
                    f"gene deepening self-report for "
                    f"{_row['gene_id']!r} evidence room check "
                    f"{_check['status']}: cited "
                    f"{_check.get('cited_room_ids')} against "
                    f"output program rooms "
                    f"{_sr.get('program_room_ids')} (unknown "
                    f"{_check.get('unknown_room_ids')}); claim "
                    f"recorded as self_reported, evidence not "
                    f"verified beyond room citations"))
            # Increment 106: a credited claim stating an
            # adjacency the output program does not declare
            # (or naming a room it does not have, or citing
            # one while no program could be named) is named
            # the same way. no_adjacency_citation is NOT
            # degraded: evidence may rest on area/daylight
            # instead of adjacency.
            _adj = _row.get("evidence_adjacency_check") or {}
            if (_row["status"] == "self_reported"
                    and _adj.get("status") in (
                        "undeclared_adjacency_cited",
                        "unknown_room_cited",
                        "program_unavailable")):
                degs.append(Degradation(
                    "capability_gap", "gene_self_report_evidence",
                    f"gene deepening self-report for "
                    f"{_row['gene_id']!r} evidence adjacency "
                    f"check {_adj['status']}: cited pairs "
                    f"{_adj.get('cited_pairs')} against output "
                    f"program declared adjacencies "
                    f"{_sr.get('program_adjacencies')} "
                    f"(undeclared "
                    f"{_adj.get('undeclared_pairs')}, unknown "
                    f"rooms {_adj.get('unknown_room_ids')}); "
                    f"claim recorded as self_reported, "
                    f"adjacency evidence not verified"))
            # Increment 107: a credited claim stating a
            # daylight value the output program does not
            # declare for that room (or naming a room it does
            # not have, or citing one while no program could
            # be named) is named the same way.
            # no_daylight_citation is NOT degraded: evidence
            # may rest on area/adjacency instead of daylight.
            _day = _row.get("evidence_daylight_check") or {}
            if (_row["status"] == "self_reported"
                    and _day.get("status") in (
                        "mismatched_daylight_cited",
                        "unknown_room_cited",
                        "program_unavailable")):
                degs.append(Degradation(
                    "capability_gap", "gene_self_report_evidence",
                    f"gene deepening self-report for "
                    f"{_row['gene_id']!r} evidence daylight "
                    f"check {_day['status']}: cited statements "
                    f"{_day.get('cited_statements')} against "
                    f"output program declared needs_daylight "
                    f"{_sr.get('program_daylight')} "
                    f"(mismatched "
                    f"{_day.get('mismatched_statements')}, "
                    f"unknown rooms "
                    f"{_day.get('unknown_room_ids')}); "
                    f"claim recorded as self_reported, "
                    f"daylight evidence not verified"))
            # Increment 108: a credited claim stating an
            # area the output program does not declare for
            # that room (within the predeclared tolerance),
            # or naming a room it does not have, or citing
            # one while no program could be named, is named
            # the same way. no_area_citation is NOT
            # degraded: evidence may rest on adjacency/
            # daylight instead of area.
            _area = _row.get("evidence_area_check") or {}
            if (_row["status"] == "self_reported"
                    and _area.get("status") in (
                        "mismatched_area_cited",
                        "unknown_room_cited",
                        "program_unavailable")):
                degs.append(Degradation(
                    "capability_gap", "gene_self_report_evidence",
                    f"gene deepening self-report for "
                    f"{_row['gene_id']!r} evidence area "
                    f"check {_area['status']}: cited statements "
                    f"{_area.get('cited_statements')} against "
                    f"output program declared target_area_m2 "
                    f"{_sr.get('program_areas')} "
                    f"(mismatched "
                    f"{_area.get('mismatched_statements')}, "
                    f"unknown rooms "
                    f"{_area.get('unknown_room_ids')}, "
                    f"tolerance {_area.get('tolerance')}); "
                    f"claim recorded as self_reported, "
                    f"area evidence not verified"))
            # Increment 109: a credited claim stating a
            # floor the output program does not declare for
            # that room (discrete, no tolerance), or naming
            # a room it does not have, or citing one while
            # no program could be named, is named the same
            # way. no_floor_citation is NOT degraded:
            # evidence may rest on adjacency/daylight/area
            # instead of floor.
            _floor = _row.get("evidence_floor_check") or {}
            if (_row["status"] == "self_reported"
                    and _floor.get("status") in (
                        "mismatched_floor_cited",
                        "unknown_room_cited",
                        "program_unavailable")):
                degs.append(Degradation(
                    "capability_gap", "gene_self_report_evidence",
                    f"gene deepening self-report for "
                    f"{_row['gene_id']!r} evidence floor "
                    f"check {_floor['status']}: cited statements "
                    f"{_floor.get('cited_statements')} against "
                    f"output program declared floor "
                    f"{_sr.get('program_floors')} "
                    f"(mismatched "
                    f"{_floor.get('mismatched_statements')}, "
                    f"unknown rooms "
                    f"{_floor.get('unknown_room_ids')}); "
                    f"claim recorded as self_reported, "
                    f"floor evidence not verified"))
            # Increment 110: a credited claim stating an
            # entrance edge the output program does not
            # declare (discrete, no tolerance), or citing
            # one while no program could be named, is named
            # the same way. no_entrance_edge_citation is NOT
            # degraded: evidence may rest on adjacency,
            # daylight, area or floor instead.
            _edge = _row.get(
                "evidence_entrance_edge_check") or {}
            if (_row["status"] == "self_reported"
                    and _edge.get("status") in (
                        "mismatched_entrance_edge_cited",
                        "program_unavailable")):
                degs.append(Degradation(
                    "capability_gap", "gene_self_report_evidence",
                    f"gene deepening self-report for "
                    f"{_row['gene_id']!r} evidence entrance "
                    f"edge check {_edge['status']}: cited "
                    f"statements "
                    f"{_edge.get('cited_statements')} against "
                    f"output program declared entrance edge "
                    f"{_sr.get('program_entrance_edge')!r} "
                    f"(mismatched "
                    f"{_edge.get('mismatched_statements')}); "
                    f"claim recorded as self_reported, "
                    f"entrance edge evidence not verified"))
            # Increment 111: a credited claim stating a
            # site width/depth outside the predeclared
            # tolerance or a floor count the output
            # program does not declare, or citing one
            # while no program could be named, is named
            # the same way. no_site_citation is NOT
            # degraded: evidence may rest on rooms,
            # adjacency, daylight, area, floor or
            # entrance edge instead.
            _site = _row.get("evidence_site_check") or {}
            if (_row["status"] == "self_reported"
                    and _site.get("status") in (
                        "mismatched_site_cited",
                        "program_unavailable")):
                degs.append(Degradation(
                    "capability_gap", "gene_self_report_evidence",
                    f"gene deepening self-report for "
                    f"{_row['gene_id']!r} evidence site "
                    f"check {_site['status']}: cited "
                    f"statements "
                    f"{_site.get('cited_statements')} against "
                    f"output program declared site "
                    f"{_sr.get('program_site')} "
                    f"(mismatched "
                    f"{_site.get('mismatched_statements')}); "
                    f"claim recorded as self_reported, "
                    f"site evidence not verified"))
        for _row in _sr["reports"]:
            _comp = _row.get("evidence_composition_check") or {}
            if (_row["status"] == "self_reported"
                    and _comp.get("status") in (
                        "unknown_building_cited",
                        "mismatched_layout_cited",
                        "no_composition_citation")):
                degs.append(Degradation(
                    "capability_gap", "gene_self_report_evidence",
                    f"gene deepening self-report for "
                    f"{_row['gene_id']!r} composition evidence "
                    f"check {_comp['status']}: cited layouts "
                    f"{_comp.get('cited_layouts')} / buildings "
                    f"{_comp.get('cited_buildings')} against "
                    f"output composition layout "
                    f"{_sr.get('composition_layout')!r} / "
                    f"buildings "
                    f"{_sr.get('composition_building_names')} "
                    f"(unknown "
                    f"{_comp.get('unknown_buildings')}, "
                    f"mismatched layouts "
                    f"{_comp.get('mismatched_layouts')}); claim "
                    f"recorded as self_reported, composition "
                    f"evidence not verified"))
        if _sr_counts["partial_total"] or _sr_counts[
                "invalid_reports"]:
            decision.assumptions.append(
                f"partial gene self-reports: "
                f"{_sr_counts['self_reported']} self_reported "
                f"({_sr_counts['self_reported_no_scene_signal']} "
                f"no_scene_signal / "
                f"{_sr_counts['self_reported_with_scene_signal']} "
                f"with scene signal) / "
                f"{_sr_counts['not_reported']} not_reported / "
                f"{_sr_counts['not_consulted']} not_consulted / "
                f"{_sr_counts['invalid_reports']} invalid "
                f"({_sr_basis}); self-report is the planner's "
                f"claim with cited program evidence in "
                f"decision.gene_deepening_self_report, not a "
                f"measurement (evidence room citations checked "
                f"separately: "
                f"{_sr['evidence_room_check_counts']}; "
                f"evidence adjacency statements checked "
                f"separately: "
                f"{_sr['evidence_adjacency_check_counts']}, "
                f"a verified pair proving only the "
                f"adjacent_to declaration; evidence daylight "
                f"statements checked separately: "
                f"{_sr['evidence_daylight_check_counts']}, "
                f"a verified statement proving only the "
                f"needs_daylight declaration; evidence area "
                f"statements checked separately: "
                f"{_sr['evidence_area_check_counts']}, "
                f"a verified statement proving only the "
                f"target_area_m2 declaration within the "
                f"predeclared tolerance; evidence floor "
                f"statements checked separately: "
                f"{_sr['evidence_floor_check_counts']}, "
                f"a verified statement proving only the "
                f"floor declaration exactly; evidence "
                f"entrance edge statements checked "
                f"separately: "
                f"{_sr['evidence_entrance_edge_check_counts']}, "
                f"a verified statement proving only the "
                f"site.entrance_edge declaration exactly; "
                f"evidence site value statements checked "
                f"separately: "
                f"{_sr['evidence_site_check_counts']}, "
                f"a verified statement proving only the "
                f"site width/depth declarations within the "
                f"predeclared tolerance and max_floors "
                f"exactly, crediting no "
                f"deepening; evidence_coverage lists the "
                f"seven faces side by side per report and "
                f"merges none of them"
                + (f"; composition evidence citations checked "
                   f"separately: "
                   f"{_sr['evidence_composition_check_counts']}, "
                   f"a verified citation proving only that the "
                   f"cited layout/buildings are in the output "
                   f"composition"
                   if "evidence_composition_check_counts" in _sr
                   else "")
                + f"), and no gene capability, disposition or "
                f"emission state was upgraded")
        if decision.is_masterplan:
            decision.assumptions.append(
                "gene audit scope: audited decision style "
                f"{decision.style_id!r} with Main Hall typology "
                f"{decision.typology!r}; other masterplan buildings "
                "were not audited separately")
        audit = report.gene_audit or {}
        self._last_proposal_context = {
            "source_version": self.version + 1,
            "style_id": decision.style_id,
            "gene_set": audit.get("gene_set"),
            "expressed_ids": [g["id"] for g in audit.get("expressed", [])],
            "partial_ids": [g["id"] for g in audit.get("partial", [])],
            "gap_ids": gap_ids,
            "gap_policy": ("gap genes are engine capability gaps; "
                           "no proposal is offered for them"),
            "proposal_ids": [p["id"] for p in kept_proposals],
        }

        self.version += 1
        # Remember (or clear) the live candidate selection for
        # the next round (increment 95). Clearing happens only
        # on rollback to a pre-selection snapshot, whose
        # decision carries no comparison.
        if decision.candidate_comparison is not None:
            self._last_candidate_comparison = copy.deepcopy(
                decision.candidate_comparison)
            self._last_candidate_source_version = (
                decision.candidate_comparison_source[
                    "source_version"])
        else:
            self._last_candidate_comparison = None
            self._last_candidate_source_version = None
        if len(self.snapshots) >= MAX_SNAPSHOTS:
            # Evict before snapshotting so the eviction is named in
            # this result (and its degradation count), not silent.
            evicted = self.snapshots.pop(0)
            self.evicted_versions.append(evicted.version)
            degs.append(Degradation(
                "capability_gap", "snapshot_store",
                f"snapshot version {evicted.version} evicted "
                f"(store cap {MAX_SNAPSHOTS}); it can no longer be "
                "rolled back to"))
        # Increment 115: assemble the deliberation trace last,
        # from the completed record (its own field still None in
        # the dict handed over, so the trace never contains
        # itself).
        decision.deliberation_trace = build_deliberation_trace(
            asdict(decision), prompt=brief.prompt,
            version=self.version,
            # Increment 207: degradations live on the result,
            # not the decision record; hand them over so the
            # 降级与假设 stage actually shows them.
            degradations=[asdict(deg) for deg in degs])
        snap = DesignSnapshot(
            version=self.version,
            prompt=brief.prompt,
            decision=decision,
            metrics_summary=metrics_summary,
            degradation_count=len(degs),
            seed=brief.seed,
            site_context=brief.site_context,
            site_neighbors=brief.site_neighbors,
            entrance_edge=brief.entrance_edge,
            view_compass=brief.view_compass,
            terrain_drop_m=brief.terrain_drop_m,
            terrain_high_edge=brief.terrain_high_edge,
            external_asset_mapping=copy.deepcopy(
                brief.external_asset_mapping),
        )
        self.snapshots.append(snap)

        self.design_log.append({
            "event": "design",
            "version": self.version,
            "prompt": brief.prompt,
            "rationale": decision.rationale,
            "lock_notices": decision.lock_notices,
            "assumptions": decision.assumptions,
            "gene_audit": decision.gene_audit,
            "critique_proposal_ids": [p["id"] for p in
                                      decision.critique_proposals],
            "proposal_context": decision.proposal_context,
            "candidate_comparison": decision.candidate_comparison,
            "candidate_comparison_source":
                decision.candidate_comparison_source,
            "site_strategies": decision.site_strategies,
            "site_strategy_prompt": decision.site_strategy_prompt,
            "iteration_context_prompt":
                decision.iteration_context_prompt,
            "partial_focus_disposition":
                decision.partial_focus_disposition,
            "partial_gene_expression":
                decision.partial_gene_expression,
            "gene_deepening_self_report":
                decision.gene_deepening_self_report,
            "gene_self_report_scene_diff":
                decision.gene_self_report_scene_diff,
            "deliberation_trace": decision.deliberation_trace,
        })
        return DesignResult(
            session_id=self.session_id,
            version=self.version,
            decision=decision,
            scene=scene,
            degradations=degs,
        )

    def _plan_single_building(
            self, brief, decision, degs, entrance_for_strategy,
            entrance_source, _solver_strategy):
        """Design pipeline stage: single-building plan/solve/compile.

        Increment 188 (architecture queue P1-2, fourth step):
        extracted verbatim from design()'s non-masterplan branch --
        LLM translation (or named rule fallback), typology solve
        and hybrid compile. Mutates ``decision`` and ``degs``;
        behaviour and wording are unchanged, only the seam is
        new. The LLM-tracking locals the later stages consume are
        returned by name in a dict (defaults identical to the
        ones design() initialised before the branch); scene,
        metrics and the entrance resolution ride along. Runs
        under design()'s instance lock; no lock of its own.
        """
        _gene_selection_obj = None
        _llm_consulted = False
        _llm_attempt_failed = False
        _llm_gap_texts: list = []
        _llm_gene_reports: list = []
        _supplied_partial_ids = None
        _llm_program_room_ids = None
        _llm_program_adjacencies = None
        _llm_program_daylight = None
        _llm_program_areas = None
        _llm_program_floors = None
        _llm_program_entrance_edge = None
        _llm_program_site = None
        _site_prompt_entries = None

        prog: Optional[Program] = None
        should_llm = brief.use_llm if brief.use_llm is not None else llm_configured()
        if should_llm and not brief.prompt.strip():
            degs.append(Degradation(
                "capability_gap", "llm_planner",
                "LLM planning requested but prompt is empty; "
                "deterministic rule planner used"))
        if should_llm and brief.prompt.strip():
            # Style culture genes for the resolved style go
            # into the LLM prompt as design knowledge; styles
            # without a gene set say so instead of borrowing
            # another style's. Recorded either way so the
            # decision shows what the AI architect consulted.
            # Increment 89: retrieve the intent-relevant gene
            # subset instead of stuffing the whole set; the
            # brief names withheld genes and any conflict
            # proposals, which are never auto-arbitrated.
            selection = select_genes_for_intent(
                decision.style_id, brief.prompt)
            _gene_selection_obj = selection
            if selection is not None:
                _supplied_partial_ids = [
                    g.id for g in selection.selected
                    if g.capability == "partial"]
            if selection is not None:
                style_context = selection.brief
                decision.gene_selection = selection.to_dict()
                decision.assumptions.append(
                    f"style genes: {selection.gene_set} "
                    f"intent-retrieved subset "
                    f"({len(selection.selected)} of "
                    f"{len(selection.selected) + len(selection.not_selected_ids)} "
                    f"genes, {len(style_context)} chars) "
                    f"supplied to the LLM prompt for style "
                    f"{decision.style_id!r}; not selected: "
                    f"{list(selection.not_selected_ids)}; "
                    f"{len(selection.conflicts)} conflict "
                    f"proposal(s) left unresolved for explicit "
                    f"choice")
            else:
                style_context = None
                decision.assumptions.append(
                    f"style genes: no gene set yet for style "
                    f"{decision.style_id!r}; LLM prompt carries "
                    f"no style culture context")
            # Increment 91: site strategies go into the LLM
            # prompt as receipt-cited design knowledge, not
            # only into the post-hoc decision record. Derived
            # pre-LLM from caller-stated facts only; the
            # entrance edge is the caller's if stated, else
            # honestly unknown here (the program's edge is
            # only known after translation, and the final
            # receipt re-derives with it -- named, not hidden).
            site_strategy_context = None
            if brief.site_context is not None:
                pre = derive_site_strategies(
                    brief.site_context,
                    neighbors=brief.site_neighbors,
                    entrance_edge=brief.entrance_edge,
                    view_compass=brief.view_compass,
                    terrain_drop_m=brief.terrain_drop_m,
                    terrain_high_edge=brief.terrain_high_edge)
                site_strategy_context = strategy_brief(pre)
                _site_prompt_entries = list(pre.strategies)
                by_status = {
                    st: [e.id for e in pre.strategies
                         if e.status == st]
                    for st in ("proposed", "conflict",
                               "blocked")}
                decision.site_strategy_prompt = {
                    "supplied_to_llm_prompt": True,
                    "chars": len(site_strategy_context),
                    "strategy_ids_by_status": by_status,
                    "entrance_edge_used": brief.entrance_edge,
                    "entrance_source": (
                        "caller-stated"
                        if brief.entrance_edge is not None
                        else "not stated before LLM call"),
                    "note": ("final decision.site_strategies "
                             "is re-derived after compilation "
                             "and may differ if the program "
                             "entrance edge differs from the "
                             "one used here; conflict/blocked "
                             "entries were not auto-resolved"),
                }
                decision.assumptions.append(
                    f"site strategies: {len(pre.strategies)} "
                    f"entr"
                    f"{'y' if len(pre.strategies) == 1 else 'ies'} "
                    f"({len(site_strategy_context)} chars, "
                    f"proposed {len(by_status['proposed'])}/"
                    f"conflict {len(by_status['conflict'])}/"
                    f"blocked {len(by_status['blocked'])}) "
                    f"supplied to the LLM prompt with basis "
                    f"and not_claimed; entrance edge "
                    f"{brief.entrance_edge!r} "
                    f"({decision.site_strategy_prompt['entrance_source']})")
            else:
                decision.assumptions.append(
                    "site strategies: no site_context supplied; "
                    "LLM prompt carries no site-strategy "
                    "context (none invented)")
            # Increment 92: previous-round memory (gene
            # audit proposal context + candidate selection)
            # goes into the prompt trimmed by the intent
            # subset, with a receipt -- it used to stop at
            # the decision record the LLM never reads.
            selected_gene_ids = (
                decision.gene_selection["selected_ids"]
                if decision.gene_selection is not None
                else None)
            iteration_context, iteration_receipt = (
                iteration_brief(
                    decision.proposal_context,
                    decision.candidate_comparison,
                    current_style_id=decision.style_id,
                    selected_gene_ids=selected_gene_ids,
                    candidate_source=(
                        decision
                        .candidate_comparison_source)))
            if iteration_receipt is not None:
                decision.iteration_context_prompt = (
                    iteration_receipt)
                decision.assumptions.append(
                    "iteration context: "
                    f"{iteration_receipt['sources']} "
                    f"({iteration_receipt['chars']} chars) "
                    "supplied to the LLM prompt trimmed by "
                    "the intent subset; gap genes in full, "
                    "expressed ids and candidate metrics "
                    "withheld to the decision record")
            else:
                decision.assumptions.append(
                    "iteration context: no previous gene "
                    "audit and no candidate selection in "
                    "this session; LLM prompt carries no "
                    "iteration context (none invented)")
            try:
                _prior_style_id = decision.style_id
                _translation = translate_description(
                    brief.prompt, style_context=style_context,
                    site_strategy_context=site_strategy_context,
                    iteration_context=iteration_context,
                    parti_decision_context=(
                        _parti_decision_context(decision)))
                llm_prog, gaps = _translation
                # Increment 103: a plain (program, gaps)
                # tuple from a fake transport carries no
                # reports -- recorded as no claim made,
                # never invented.
                _llm_gene_reports = list(getattr(
                    _translation, "gene_deepening_reports",
                    ()) or ())
                prog = llm_prog
                # Increment 169: apply the model's own
                # style/typology decision (or name its
                # absence) before anything compiles.
                for _note in _apply_llm_parti_decision(
                        decision,
                        getattr(_translation,
                                "parti_decision", None),
                        getattr(_translation,
                                "parti_decision_errors",
                                ()) or ()):
                    decision.assumptions.append(_note)
                if decision.style_id != _prior_style_id:
                    # Increment 200: the gene brief supplied
                    # was for the prior style; the chosen
                    # style had only its compact index
                    # (increment 176) in the deciding call.
                    # Re-supply the chosen style's intent-
                    # retrieved gene subset in exactly one
                    # extra call and rebuild the program
                    # under it, so the design -- not just
                    # the choice -- is informed by the
                    # chosen style's principle/guidance/
                    # taboos. Bounded: at most one extra
                    # call per single-building design, and
                    # the BYOK cap counts it (byok_eval).
                    # Any failure keeps the first program
                    # and names the gap; self-reports are
                    # credited only against genes actually
                    # supplied to the call that produced
                    # the kept program.
                    _resupply = {
                        "prior_style_id": _prior_style_id,
                        "chosen_style_id": decision.style_id,
                        "extra_calls": 0,
                        "max_extra_calls": 1,
                    }
                    decision.style_typology_decision[
                        "gene_resupply"] = _resupply
                    _reselection = select_genes_for_intent(
                        decision.style_id, brief.prompt)
                    _kept_first = None
                    if _reselection is None:
                        _resupply["status"] = (
                            "not_attempted_no_gene_set_for_"
                            "chosen_style")
                        _kept_first = (
                            f"chosen style "
                            f"{decision.style_id!r} has no "
                            "gene set yet, so there is no "
                            "full brief to re-supply and no "
                            "extra call was spent")
                    else:
                        _resupply["extra_calls"] = 1
                        try:
                            _second = translate_description(
                                brief.prompt,
                                style_context=(
                                    _reselection.brief),
                                site_strategy_context=(
                                    site_strategy_context),
                                iteration_context=None,
                                parti_decision_context=(
                                    "Style/typology already "
                                    "decided in the previous "
                                    "call under the compact "
                                    "gene index; this call "
                                    "re-supplies the chosen "
                                    "style's full gene subset. "
                                    "Repeat exactly: "
                                    f"style_id="
                                    f"{decision.style_id!r}, "
                                    f"typology="
                                    f"{decision.typology!r}. "
                                    "Do not choose a "
                                    "different style or "
                                    "typology."))
                        except (LlmConfigError,
                                LlmTransportError,
                                ProgramParseError) as _exc:
                            _resupply["status"] = (
                                "failed_first_program_kept_"
                                "named")
                            _resupply["error"] = str(_exc)
                            _kept_first = (
                                "the re-supply call failed "
                                f"({_exc})")
                        else:
                            _second_choice = getattr(
                                _second, "parti_decision",
                                None)
                            _second_errors = list(getattr(
                                _second,
                                "parti_decision_errors",
                                ()) or ())
                            if _second_errors:
                                _resupply[
                                    "second_decision_errors"
                                ] = _second_errors
                            if (_second_choice is not None
                                    and (_second_choice
                                         .style_id
                                         != decision.style_id
                                         or _second_choice
                                         .typology
                                         != decision
                                         .typology)):
                                _resupply["status"] = (
                                    "rejected_second_call_"
                                    "changed_decision_first_"
                                    "program_kept_named")
                                _resupply[
                                    "second_decision"] = {
                                        "style_id": (
                                            _second_choice
                                            .style_id),
                                        "typology": (
                                            _second_choice
                                            .typology),
                                    }
                                _kept_first = (
                                    "the re-supply call "
                                    "returned a different "
                                    "decision (style_id="
                                    f"{_second_choice.style_id!r}"
                                    ", typology="
                                    f"{_second_choice.typology!r}"
                                    ") instead of repeating "
                                    "the decided values, so "
                                    "its program was rejected "
                                    "whole, not partially "
                                    "adopted")
                            else:
                                _resupply["status"] = (
                                    "applied_second_program_"
                                    "under_chosen_style_"
                                    "genes")
                                _resupply["gene_set"] = (
                                    _reselection.gene_set)
                                _resupply[
                                    "selected_gene_ids"] = [
                                        g.id for g in
                                        _reselection.selected]
                                _resupply["chars"] = len(
                                    _reselection.brief)
                                _resupply[
                                    "second_decision"] = (
                                        "repeated_decided_"
                                        "values"
                                        if _second_choice
                                        is not None else
                                        "absent_named_program_"
                                        "kept")
                                _resupply[
                                    "iteration_context"] = (
                                        "withheld_prior_"
                                        "style_context_not_"
                                        "carried_into_resupply")
                                llm_prog, gaps = _second
                                prog = llm_prog
                                _llm_gene_reports = list(
                                    getattr(
                                        _second,
                                        "gene_deepening_"
                                        "reports", ())
                                    or ())
                                _supplied_partial_ids = [
                                    g.id for g in
                                    _reselection.selected
                                    if g.capability
                                    == "partial"]
                                decision.gene_selection = (
                                    _reselection.to_dict())
                                decision.gene_selection[
                                    "supplied_via"] = (
                                        "gene_resupply_"
                                        "second_call")
                                decision.assumptions.append(
                                    "style genes: LLM chose "
                                    f"style "
                                    f"{decision.style_id!r} "
                                    "over prior "
                                    f"{_prior_style_id!r} on "
                                    "the compact gene index; "
                                    "the chosen style's "
                                    f"{_reselection.gene_set} "
                                    "intent-retrieved subset "
                                    f"({len(_reselection.selected)}"
                                    " genes, "
                                    f"{len(_reselection.brief)}"
                                    " chars) was re-supplied "
                                    "in one extra call and "
                                    "the program was rebuilt "
                                    "under it (increment "
                                    "200); the first program "
                                    "was superseded, gene "
                                    "self-reports are checked "
                                    "against the re-supplied "
                                    "subset")
                    if _kept_first is not None:
                        _supplied_partial_ids = []
                        if decision.gene_selection is not None:
                            decision.gene_selection[
                                "consumed_for_final_style"
                            ] = False
                        _gap = (
                            "style genes: full brief "
                            "supplied was for prior style "
                            f"{_prior_style_id!r}; LLM "
                            "chose style "
                            f"{decision.style_id!r} -- "
                            "only its compact gene index "
                            "(names/dimension/capability, "
                            "increment 176) was in the "
                            "deciding call and its full "
                            "genes were not supplied to "
                            "the kept program because "
                            + _kept_first
                            + " -- gene self-reports not "
                            "credited, next round "
                            "supplies the chosen style's "
                            "genes")
                        decision.assumptions.append(_gap)
                        decision.add_capability_gap(
                            "style_genes_not_supplied_for_"
                            "llm_chosen_style", _gap)
                elif decision.style_typology_decision:
                    # Cap accounting evidence: no style
                    # change, no extra call spent.
                    decision.style_typology_decision[
                        "gene_resupply"] = {
                            "prior_style_id":
                                _prior_style_id,
                            "chosen_style_id":
                                decision.style_id,
                            "extra_calls": 0,
                            "max_extra_calls": 1,
                            "status": (
                                "not_needed_style_"
                                "unchanged"),
                        }
                _llm_program_room_ids = [r.id for r in
                                         llm_prog.rooms]
                _llm_program_adjacencies = {
                    r.id: list(r.adjacent_to)
                    for r in llm_prog.rooms}
                _llm_program_daylight = {
                    r.id: r.needs_daylight
                    for r in llm_prog.rooms}
                _llm_program_areas = {
                    r.id: r.target_area_m2
                    for r in llm_prog.rooms}
                _llm_program_floors = {
                    r.id: r.floor
                    for r in llm_prog.rooms}
                _llm_program_entrance_edge = (
                    llm_prog.site.entrance_edge)
                _llm_program_site = {
                    "width_m": llm_prog.site.width_m,
                    "depth_m": llm_prog.site.depth_m,
                    "max_floors":
                        llm_prog.site.max_floors}
                decision.source = "llm_planner"
                _llm_consulted = True
                _llm_gap_texts = [
                    text for g in gaps
                    for text in (g.detail, g.source_text)]
                for g in gaps:
                    decision.add_capability_gap(
                        g.kind.value, g.detail,
                        scope="single_building")
                # The LLM program carries its own site; if it differs
                # from the decision the brief determined, the scene
                # follows the LLM, not the decision — name the gap.
                site = prog.site
                if (abs(site.width_m - decision.site_width_m) > 0.01
                        or abs(site.depth_m - decision.site_depth_m) > 0.01
                        or site.max_floors != decision.max_floors):
                    note = (
                        f"llm program site {site.width_m:g}x"
                        f"{site.depth_m:g}m/{site.max_floors}F differs "
                        f"from decision site {decision.site_width_m:g}x"
                        f"{decision.site_depth_m:g}m/"
                        f"{decision.max_floors}F; scene built on the "
                        "LLM program site")
                    decision.assumptions.append(note)
                    decision.add_capability_gap(
                        "llm_program_site_differs_from_decision",
                        note)
                decision.assumptions.append(
                    "program: LLM-translated program used; example "
                    f"program {decision.example_program!r} not built")
                for g in gaps:
                    degs.append(Degradation("capability_gap", "llm_planner", g.detail))
            except (LlmConfigError, LlmTransportError, ProgramParseError) as exc:
                _llm_attempt_failed = True
                degs.append(Degradation(
                    "capability_gap", "llm_planner",
                    f"LLM planning unavailable ({exc}); fell back to deterministic rule_planner"))
                if decision.gene_selection is not None:
                    # Same honesty as the other prompt
                    # receipts (increment 97): the gene subset
                    # reached the attempted LLM call only; the
                    # fallback did not consume it.
                    decision.gene_selection[
                        "consumed_by_fallback"] = False
                    decision.assumptions.append(
                        "style genes: subset was supplied to "
                        "the attempted LLM call only; the "
                        "rule-planner fallback did not "
                        "consume it")
                if decision.site_strategy_prompt is not None:
                    # The brief reached the attempted LLM call
                    # only; the fallback did not consume it.
                    decision.site_strategy_prompt[
                        "consumed_by_fallback"] = False
                    decision.assumptions.append(
                        "site strategies: brief was supplied "
                        "to the attempted LLM call only; the "
                        "rule-planner fallback did not "
                        "consume it")
                if decision.iteration_context_prompt is not None:
                    decision.iteration_context_prompt[
                        "consumed_by_fallback"] = False
                    decision.assumptions.append(
                        "iteration context: brief was "
                        "supplied to the attempted LLM call "
                        "only; the rule-planner fallback "
                        "did not consume it")
                _gene_index = (
                    decision.style_typology_decision or {}
                ).get("gene_index")
                if _gene_index is not None:
                    _gene_index["consumed_by_fallback"] = False
                    decision.assumptions.append(
                        "style gene index: supplied to the "
                        "attempted LLM call only; the "
                        "rule-planner fallback did not "
                        "consume it")
                _typology_cat = (
                    decision.style_typology_decision or {}
                ).get("typology_catalogue")
                if _typology_cat is not None:
                    _typology_cat["consumed_by_fallback"] = False
                    decision.assumptions.append(
                        "typology catalogue: supplied to the "
                        "attempted LLM call only; the "
                        "rule-planner fallback did not "
                        "consume it")

        if prog is None:
            prog = _example_program(decision)
            decision.assumptions.append(
                f"program: rooms, entrance edge "
                f"({prog.site.entrance_edge}), floor height "
                f"({prog.site.floor_height_m:g}m), corridor width "
                f"and stair core inherited from the "
                f"{decision.example_program!r} example program; only "
                "site size and floor cap come from the brief")
        if entrance_for_strategy is None:
            entrance_for_strategy = prog.site.entrance_edge
            entrance_source = "program entrance edge"
        tp = solve_typology(prog, typology=decision.typology,
                            seed=brief.seed,
                            strategy=_solver_strategy)
        scene = compile_typology_hybrid(
            tp, dna=PRESETS[decision.style_id],
            scene_name=f"parti_{decision.typology}_{decision.style_id}",
            external_asset_mapping=brief.external_asset_mapping,
        )
        degs.extend(scene.degradations)
        metrics_summary = asdict(tp.metrics)
        return {
            "scene": scene,
            "metrics_summary": metrics_summary,
            "entrance_for_strategy": entrance_for_strategy,
            "entrance_source": entrance_source,
            "_gene_selection_obj": _gene_selection_obj,
            "_llm_consulted": _llm_consulted,
            "_llm_attempt_failed": _llm_attempt_failed,
            "_llm_gap_texts": _llm_gap_texts,
            "_llm_gene_reports": _llm_gene_reports,
            "_supplied_partial_ids": _supplied_partial_ids,
            "_llm_program_room_ids": _llm_program_room_ids,
            "_llm_program_adjacencies": _llm_program_adjacencies,
            "_llm_program_daylight": _llm_program_daylight,
            "_llm_program_areas": _llm_program_areas,
            "_llm_program_floors": _llm_program_floors,
            "_llm_program_entrance_edge":
                _llm_program_entrance_edge,
            "_llm_program_site": _llm_program_site,
            "_site_prompt_entries": _site_prompt_entries,
        }


    def _plan_masterplan(self, brief, decision, degs):
        """Design pipeline stage: masterplan plan/solve/compile.

        Increment 189 (architecture queue P1-2, fifth step):
        extracted verbatim from design()'s masterplan branch --
        LLM composition + bespoke per-building programs (or the
        named fixed composition), solve_masterplan and hybrid
        compile. Mutates ``decision`` and ``degs``; behaviour and
        wording are unchanged, only the seam is new. The
        LLM-tracking locals the later stages consume are returned
        by name in a dict (defaults identical to the ones
        design() initialised before the branch); scene and
        metrics ride along. Runs under design()'s instance lock;
        no lock of its own.
        """
        _gene_selection_obj = None
        _llm_consulted = False
        _llm_attempt_failed = False
        _llm_gap_texts: list = []
        _llm_gene_reports: list = []
        _supplied_partial_ids = None
        _llm_composition_layout = None
        _llm_composition_building_names = None
        _site_prompt_entries = None

        # Increment 135: the masterplan branch consults the
        # LLM (step 1 of LLM masterplan planning): it reasons
        # about layout + composition, solve_masterplan stays
        # the checking/executing layer. Failure falls back to
        # the fixed composition BY NAME; explicit use_llm=False
        # is the caller choosing the rule planner, no gap.
        llm_would_consult = (
            brief.use_llm if brief.use_llm is not None
            else llm_configured())
        composition = None
        if llm_would_consult and not brief.prompt.strip():
            gap_detail = (
                "LLM masterplan planning requested or "
                "auto-configured but prompt is empty; fixed "
                "rule composition used -- named capability "
                "gap, not a silent fallback")
            degs.append(Degradation(
                "capability_gap", "llm_planner", gap_detail))
            decision.add_capability_gap(
                "llm_masterplan_empty_prompt_fixed_composition",
                gap_detail)
        if llm_would_consult and brief.prompt.strip():
            selection = select_genes_for_intent(
                decision.style_id, brief.prompt)
            _gene_selection_obj = selection
            if selection is not None:
                _supplied_partial_ids = [
                    g.id for g in selection.selected
                    if g.capability == "partial"]
                style_context = selection.brief
                decision.gene_selection = selection.to_dict()
                decision.assumptions.append(
                    f"style genes: {selection.gene_set} "
                    f"intent-retrieved subset "
                    f"({len(selection.selected)} of "
                    f"{len(selection.selected) + len(selection.not_selected_ids)} "
                    f"genes, {len(style_context)} chars) "
                    f"supplied to the LLM masterplan prompt "
                    f"for style {decision.style_id!r}; not "
                    f"selected: "
                    f"{list(selection.not_selected_ids)}; "
                    f"{len(selection.conflicts)} conflict "
                    f"proposal(s) left unresolved for explicit "
                    f"choice")
            else:
                style_context = None
                decision.assumptions.append(
                    f"style genes: no gene set yet for style "
                    f"{decision.style_id!r}; LLM masterplan "
                    f"prompt carries no style culture context")
            # Increment 136: site strategies and iteration
            # context join the masterplan prompt (the
            # single-building prompt has carried both since
            # increments 91/92). Same derivation/receipts as
            # that path, so the disposition receipts below
            # check the entries actually supplied instead of
            # enumerating them not_consulted.
            site_strategy_context = None
            if brief.site_context is not None:
                pre = derive_site_strategies(
                    brief.site_context,
                    neighbors=brief.site_neighbors,
                    entrance_edge=brief.entrance_edge,
                    view_compass=brief.view_compass,
                    terrain_drop_m=brief.terrain_drop_m,
                    terrain_high_edge=brief.terrain_high_edge)
                site_strategy_context = strategy_brief(pre)
                _site_prompt_entries = list(pre.strategies)
                by_status = {
                    st: [e.id for e in pre.strategies
                         if e.status == st]
                    for st in ("proposed", "conflict",
                               "blocked")}
                decision.site_strategy_prompt = {
                    "supplied_to_llm_prompt": True,
                    "chars": len(site_strategy_context),
                    "strategy_ids_by_status": by_status,
                    "entrance_edge_used": brief.entrance_edge,
                    "entrance_source": (
                        "caller-stated"
                        if brief.entrance_edge is not None
                        else "not stated before LLM call"),
                    "note": ("final decision.site_strategies "
                             "is re-derived after compilation "
                             "and may differ if the entrance "
                             "edge differs from the one used "
                             "here; conflict/blocked entries "
                             "were not auto-resolved"),
                }
                decision.assumptions.append(
                    f"site strategies: {len(pre.strategies)} "
                    f"entr"
                    f"{'y' if len(pre.strategies) == 1 else 'ies'} "
                    f"({len(site_strategy_context)} chars, "
                    f"proposed {len(by_status['proposed'])}/"
                    f"conflict {len(by_status['conflict'])}/"
                    f"blocked {len(by_status['blocked'])}) "
                    f"supplied to the LLM masterplan prompt "
                    f"with basis and not_claimed; entrance "
                    f"edge {brief.entrance_edge!r} "
                    f"({decision.site_strategy_prompt['entrance_source']})")
            else:
                decision.assumptions.append(
                    "site strategies: no site_context supplied; "
                    "LLM masterplan prompt carries no "
                    "site-strategy context (none invented)")
            selected_gene_ids = (
                decision.gene_selection["selected_ids"]
                if decision.gene_selection is not None
                else None)
            iteration_context, iteration_receipt = (
                iteration_brief(
                    decision.proposal_context,
                    decision.candidate_comparison,
                    current_style_id=decision.style_id,
                    selected_gene_ids=selected_gene_ids,
                    candidate_source=(
                        decision
                        .candidate_comparison_source)))
            if iteration_receipt is not None:
                decision.iteration_context_prompt = (
                    iteration_receipt)
                decision.assumptions.append(
                    "iteration context: "
                    f"{iteration_receipt['sources']} "
                    f"({iteration_receipt['chars']} chars) "
                    "supplied to the LLM masterplan prompt "
                    "trimmed by the intent subset; gap genes "
                    "in full, expressed ids and candidate "
                    "metrics withheld to the decision record")
            else:
                decision.assumptions.append(
                    "iteration context: no previous gene "
                    "audit and no candidate selection in "
                    "this session; LLM masterplan prompt "
                    "carries no iteration context (none "
                    "invented)")
            # Increment 177: record the style catalogue
            # actually supplied to the composition call
            # (compact gene index per style), so the
            # per-building style choice shows what informed
            # it; the fallback below marks it not consumed.
            decision.masterplan_style_catalogue = (
                masterplan_style_catalogue()[1])
            decision.assumptions.append(
                "style catalogue: compact culture-gene "
                "index for "
                f"{len(decision.masterplan_style_catalogue['styles_indexed'])} "
                "styles supplied to the LLM masterplan "
                "prompt (index only, not the full gene "
                "brief; full brief in this call only for "
                f"resolved style {decision.style_id!r}, "
                "other assigned styles get their gene "
                "subset in the bespoke call)")
            # Increment 178: same for the typology
            # catalogue in the composition prompt.
            decision.masterplan_typology_catalogue = (
                typology_catalogue()[1])
            decision.assumptions.append(
                "typology catalogue: spatial idea and "
                "engine limits for "
                f"{len(decision.masterplan_typology_catalogue['typologies'])} "
                "typologies supplied to the LLM masterplan "
                "prompt (proportions are fixed solver "
                "fractions; tight-site degradations stay "
                "solver-named)")
            try:
                composition = translate_masterplan_description(
                    brief.prompt, decision.site_width_m,
                    decision.site_depth_m,
                    style_context=style_context,
                    site_strategy_context=site_strategy_context,
                    iteration_context=iteration_context)
            except (LlmConfigError, LlmTransportError,
                    ProgramParseError) as exc:
                _llm_attempt_failed = True
                gap_detail = (
                    f"LLM masterplan planning unavailable "
                    f"({exc}); fell back to fixed rule "
                    f"composition -- named, not silent")
                degs.append(Degradation(
                    "capability_gap", "llm_planner", gap_detail))
                decision.add_capability_gap(
                    "llm_masterplan_unavailable_fixed_composition",
                    gap_detail)
                if decision.gene_selection is not None:
                    decision.gene_selection[
                        "consumed_by_fallback"] = False
                if decision.site_strategy_prompt is not None:
                    decision.site_strategy_prompt[
                        "consumed_by_fallback"] = False
                    decision.assumptions.append(
                        "site strategies: brief was supplied "
                        "to the attempted LLM masterplan call "
                        "only; the fixed-composition fallback "
                        "did not consume it")
                if decision.iteration_context_prompt is not None:
                    decision.iteration_context_prompt[
                        "consumed_by_fallback"] = False
                    decision.assumptions.append(
                        "iteration context: brief was "
                        "supplied to the attempted LLM "
                        "masterplan call only; the "
                        "fixed-composition fallback did not "
                        "consume it")
                if decision.masterplan_style_catalogue is not None:
                    decision.masterplan_style_catalogue[
                        "consumed_by_fallback"] = False
                    decision.assumptions.append(
                        "style catalogue: compact gene "
                        "index was supplied to the attempted "
                        "LLM masterplan call only; the "
                        "fixed-composition fallback did not "
                        "consume it")
                if decision.masterplan_typology_catalogue is not None:
                    decision.masterplan_typology_catalogue[
                        "consumed_by_fallback"] = False
                    decision.assumptions.append(
                        "typology catalogue: supplied to the "
                        "attempted LLM masterplan call only; "
                        "the fixed-composition fallback did "
                        "not consume it")
        if composition is not None:
            _llm_consulted = True
            # Increment 139: composition self-reports enter
            # the same receipt as single-building ones,
            # checked against the partial genes supplied to
            # the composition prompt and the composition
            # actually output.
            _llm_gene_reports = list(
                composition.gene_deepening_reports)
            _llm_composition_layout = composition.layout
            _llm_composition_building_names = [
                b.name for b in composition.buildings]
            decision.source = "llm_planner"
            decision.masterplan_composition = (
                composition.to_dict())
            _llm_gap_texts = [
                text for g in composition.capability_gaps
                for text in (g.detail, g.source_text)]
            for g in composition.capability_gaps:
                decision.add_capability_gap(
                    g.kind.value, g.detail,
                    scope="masterplan_composition")
            for g in composition.capability_gaps:
                degs.append(Degradation(
                    "capability_gap", "llm_planner", g.detail))
            if composition.layout != decision.masterplan_layout:
                decision.assumptions.append(
                    f"masterplan_layout: LLM composition chose "
                    f"{composition.layout!r} over rule-resolved "
                    f"{decision.masterplan_layout!r}; scene "
                    f"built on the LLM layout")
                decision.masterplan_layout = composition.layout
            # Increment 137: bespoke per-building programs.
            # Each building goes through the single-building
            # LLM translation with its role in the complex;
            # a failure falls back to that building's
            # template BY NAME and never sinks the
            # composition. Calls spent: 1 composition + 1
            # per building (bounded, see masterplan_llm).
            bespoke = {}
            program_rows = []
            for b in composition.buildings:
                if b.style_id == decision.style_id:
                    b_context = style_context
                    # Increment 180: the partial genes this
                    # building's bespoke call actually saw
                    # (empty when no gene brief was supplied,
                    # never None-as-unknown: the caller knows).
                    b_supplied_partial_ids = (
                        list(_supplied_partial_ids or [])
                        if b_context is not None else [])
                else:
                    b_sel = select_genes_for_intent(
                        b.style_id, brief.prompt)
                    b_context = (b_sel.brief
                                 if b_sel is not None else None)
                    b_supplied_partial_ids = (
                        [g.id for g in b_sel.selected
                         if g.capability == "partial"]
                        if b_sel is not None else [])
                try:
                    translation = translate_description(
                        bespoke_building_brief(
                            composition, b, brief.prompt),
                        style_context=b_context)
                except (LlmConfigError, LlmTransportError,
                        ProgramParseError) as exc:
                    detail = (
                        f"{b.name}: bespoke program "
                        f"translation unavailable ({exc}); "
                        f"fell back to the "
                        f"{b.program_template!r} example "
                        f"template -- named, not silent")
                    degs.append(Degradation(
                        "capability_gap",
                        f"masterplan_llm:{b.name}", detail))
                    decision.add_capability_gap(
                        "bespoke_template_fallback_named",
                        "bespoke program translation "
                        f"unavailable ({exc}); fell back to "
                        f"the {b.program_template!r} example "
                        "template -- named, not silent",
                        scope=b.name, text=detail)
                    program_rows.append({
                        "name": b.name,
                        "source": "template_fallback_named",
                        "program_template": b.program_template,
                        "reason": str(exc)})
                    continue
                prog, prog_gaps = translation
                bespoke[b.name] = prog
                for g in prog_gaps:
                    detail = f"{b.name}: {g.detail}"
                    degs.append(Degradation(
                        "capability_gap",
                        f"masterplan_llm:{b.name}", detail))
                    decision.add_capability_gap(
                        g.kind.value, g.detail,
                        scope=b.name, text=detail)
                reports = getattr(
                    translation, "gene_deepening_reports", ())
                # Increment 180: disposition of bespoke gene
                # self-reports. Until now only their count
                # survived (gene_deepening_reports_
                # uncredited): the claim text, which gene,
                # and whether it was even a supplied partial
                # gene were dropped, so a report naming a
                # gap gene or a gene this building's call
                # never saw vanished silently -- the same
                # burial increment 179 fixed for
                # parti_decision. Classify with the same
                # receipt the single-building/composition
                # channels use, against the partial set this
                # building's call was actually supplied and
                # the program it actually output; keep the
                # reports verbatim in the row, name invalid
                # ones per building in assumptions, and keep
                # them uncredited (the composition channel
                # remains the credited one -- a supplied-
                # partial claim here is presented, not
                # scored, and never upgrades capability).
                try:
                    _gene_receipt = (
                        gene_deepening_self_report_receipt(
                            b.style_id, list(reports or ()),
                            consulted=True,
                            basis=(
                                "bespoke_gene_deepening_"
                                "reports_checked_against_"
                                "supplied_partial_genes_"
                                "uncredited"),
                            supplied_partial_ids=(
                                b_supplied_partial_ids),
                            program_room_ids=[
                                r.id for r in prog.rooms],
                            program_adjacencies={
                                r.id: list(r.adjacent_to)
                                for r in prog.rooms},
                            program_daylight={
                                r.id: r.needs_daylight
                                for r in prog.rooms},
                            program_areas={
                                r.id: r.target_area_m2
                                for r in prog.rooms},
                            program_floors={
                                r.id: r.floor
                                for r in prog.rooms},
                            program_entrance_edge=(
                                prog.site.entrance_edge),
                            program_site={
                                "width_m": prog.site.width_m,
                                "depth_m": prog.site.depth_m,
                                "max_floors":
                                    prog.site.max_floors}))
                    _gene_rows = []
                    for _row in _gene_receipt["reports"]:
                        _status = _row["status"]
                        if _status == "self_reported":
                            _status = (
                                "supplied_partial_uncredited")
                        _gene_rows.append({
                            "gene_id": _row["gene_id"],
                            "status": _status,
                            "deepening": _row["deepening"],
                            "program_evidence":
                                _row["program_evidence"],
                            "reason": _row["reason"],
                            "evidence_check_statuses": {
                                _k: _row[_k]["status"]
                                for _k in _row
                                if _k.startswith(
                                    "evidence_")
                                and _k.endswith("_check")
                                and isinstance(
                                    _row[_k], dict)},
                        })
                        if _status.startswith("invalid_"):
                            decision.assumptions.append(
                                f"bespoke gene self-report: "
                                f"{b.name} reported gene "
                                f"{_row['gene_id']!r} "
                                f"({_status}: "
                                f"{_row['reason']}); claim "
                                f"recorded in decision."
                                f"masterplan_building_"
                                f"programs, not credited")
                    _gene_disposition = {
                        "basis": _gene_receipt["basis"],
                        "style_id": b.style_id,
                        "supplied_partial_ids":
                            b_supplied_partial_ids,
                        "reports": _gene_rows,
                    }
                except ValueError as _gene_exc:
                    # Duplicate/malformed reports from a
                    # transport that bypassed the strict
                    # parser: name, never crash the design
                    # or silently drop the channel.
                    _gene_disposition = {
                        "basis": (
                            "bespoke_gene_deepening_"
                            "reports_malformed_named_"
                            "uncredited"),
                        "style_id": b.style_id,
                        "supplied_partial_ids":
                            b_supplied_partial_ids,
                        "reports": [],
                        "error": str(_gene_exc),
                    }
                    decision.assumptions.append(
                        f"bespoke gene self-report: {b.name} "
                        f"returned malformed "
                        f"gene_deepening_reports "
                        f"({_gene_exc}); bespoke program "
                        f"kept, no report credited")
                # Increment 179: disposition of a bespoke
                # parti_decision against the composition
                # decision. Until now the choice/errors sat
                # only inside program_rows -- a disagreement
                # with the composition (the second LLM call
                # second-guessing the first) never reached
                # assumptions, so the presenter saw a clean
                # composition while a building's own call had
                # argued for another style/typology. The
                # composition still wins; disagreement and
                # malformed decisions are now named per
                # building in assumptions, agreement counted
                # in the receipt without per-building noise,
                # and absence (the bespoke prompt carries no
                # parti_decision context, so omission is the
                # instructed behaviour) counted, not flagged.
                _choice = getattr(
                    translation, "parti_decision", None)
                _choice_errors = list(getattr(
                    translation, "parti_decision_errors", ())
                    or ())
                if _choice is not None:
                    _differing = [
                        {"field": field,
                         "composition_value": comp_value,
                         "bespoke_value": bespoke_value}
                        for field, comp_value, bespoke_value
                        in (("style_id", b.style_id,
                             _choice.style_id),
                            ("typology", b.typology,
                             _choice.typology))
                        if comp_value != bespoke_value]
                    _disposition = {
                        "status": (
                            "disagrees_with_composition_"
                            "not_applied" if _differing else
                            "agrees_with_composition_"
                            "not_applied"),
                        "composition_style_id": b.style_id,
                        "composition_typology": b.typology,
                        "differing_fields": _differing}
                    if _differing:
                        decision.assumptions.append(
                            f"bespoke parti_decision: {b.name} "
                            f"argued for "
                            + ", ".join(
                                f"{d['field']}="
                                f"{d['bespoke_value']!r} over "
                                f"composition "
                                f"{d['composition_value']!r}"
                                for d in _differing)
                            + f" (rationale: "
                            f"{_choice.rationale!r}); not "
                            f"applied -- composition decision "
                            f"kept, disagreement named here "
                            f"and in decision."
                            f"masterplan_building_programs")
                elif _choice_errors:
                    _disposition = {
                        "status":
                            "malformed_named_not_applied",
                        "composition_style_id": b.style_id,
                        "composition_typology": b.typology,
                        "differing_fields": []}
                    decision.assumptions.append(
                        f"bespoke parti_decision: {b.name} "
                        f"returned a malformed parti_decision "
                        f"({'; '.join(_choice_errors)}); not "
                        f"applied, bespoke program kept, "
                        f"composition decision kept")
                else:
                    _disposition = {
                        "status": "not_returned",
                        "composition_style_id": b.style_id,
                        "composition_typology": b.typology,
                        "differing_fields": []}
                program_rows.append({
                    "name": b.name,
                    "source": "llm_bespoke",
                    "program_template_replaced":
                        b.program_template,
                    "building_type": prog.building_type,
                    "room_ids": [r.id for r in prog.rooms],
                    "capability_gap_count": len(prog_gaps),
                    # Per-building self-reports ride along
                    # uncredited: they answer the bespoke
                    # prompt with that building's supplied
                    # set, so they are counted, never scored
                    # (the composition channel, increment
                    # 139, is the credited one).
                    "gene_deepening_reports_uncredited":
                        len(reports),
                    # Increment 180: verbatim reports with
                    # per-report disposition (see above);
                    # the count field above stays for
                    # receipt readers that only tally.
                    "gene_report_disposition":
                        _gene_disposition,
                    # Increment 169: composition already
                    # decided this building's style/typology;
                    # a bespoke parti_decision is recorded
                    # by name, never silently dropped or
                    # applied over the composition.
                    "parti_decision_not_applied": (
                        _choice.to_dict()
                        if _choice is not None else None),
                    # Increment 170: malformed bespoke
                    # parti_decision errors named, program
                    # kept (composition decided anyway).
                    "parti_decision_errors": _choice_errors,
                    # Increment 179: see disposition above.
                    "parti_decision_disposition":
                        _disposition})
            # Increment 179: disposition counts across the
            # bespoke rows that landed (template-fallback
            # rows carry no disposition -- no bespoke call
            # answered, and counting them as not_returned
            # would blur a named fallback into an omission).
            _disp_counts = {}
            for _row in program_rows:
                _disp = _row.get("parti_decision_disposition")
                if _disp is not None:
                    _disp_counts[_disp["status"]] = (
                        _disp_counts.get(_disp["status"], 0)
                        + 1)
            # Increment 180: gene-report disposition counts
            # across landed bespoke rows (template-fallback
            # rows excluded, same reasoning as above);
            # malformed channels count once per building.
            _gene_counts = {}
            for _row in program_rows:
                _gdisp = _row.get("gene_report_disposition")
                if _gdisp is None:
                    continue
                if "error" in _gdisp:
                    _gene_counts[
                        "malformed_named_uncredited"] = (
                        _gene_counts.get(
                            "malformed_named_uncredited",
                            0) + 1)
                for _grep in _gdisp["reports"]:
                    _gene_counts[_grep["status"]] = (
                        _gene_counts.get(
                            _grep["status"], 0) + 1)
            decision.masterplan_building_programs = {
                "schema":
                    "parti-masterplan-building-programs-v1",
                "llm_calls_spent":
                    1 + len(composition.buildings),
                "llm_calls_basis": (
                    "1 composition call + 1 bespoke-program "
                    "call per building attempted"),
                "parti_decision_disposition_counts":
                    _disp_counts,
                "parti_decision_disposition_basis": (
                    "bespoke parti_decision compared field "
                    "by field with the composition decision "
                    "for that building; never applied over "
                    "the composition; disagreement/malformed "
                    "named per building in assumptions, "
                    "agreement and instructed omission "
                    "counted here only; template-fallback "
                    "rows excluded"),
                "gene_report_disposition_counts":
                    _gene_counts,
                "gene_report_disposition_basis": (
                    "bespoke gene_deepening_reports "
                    "classified per building against the "
                    "partial genes that building's call was "
                    "supplied and the program it output; "
                    "supplied-partial claims presented "
                    "uncredited (composition channel is the "
                    "credited one), invalid reports named "
                    "per building in assumptions, verbatim "
                    "claims in each row's "
                    "gene_report_disposition; "
                    "template-fallback rows excluded"),
                "buildings": program_rows,
            }
            _agreed = _disp_counts.get(
                "agrees_with_composition_not_applied", 0)
            if _agreed:
                decision.assumptions.append(
                    f"bespoke parti_decision: {_agreed} "
                    f"building(s) returned a parti_decision "
                    f"agreeing with the composition "
                    f"style/typology; recorded not applied "
                    f"in decision."
                    f"masterplan_building_programs")
            _gene_ok = _gene_counts.get(
                "supplied_partial_uncredited", 0)
            if _gene_ok:
                decision.assumptions.append(
                    f"bespoke gene self-report: {_gene_ok} "
                    f"report(s) named a partial gene "
                    f"supplied to that building's call; "
                    f"claims presented uncredited in "
                    f"decision.masterplan_building_"
                    f"programs (composition channel remains "
                    f"the credited one)")
            decision.assumptions.append(
                f"masterplan composition: LLM-planned "
                f"{len(composition.buildings)} building(s) "
                f"({', '.join(b.name for b in composition.buildings)}); "
                f"rationale and per-building intent in "
                f"decision.masterplan_composition; interior "
                f"programs bespoke per building where the "
                f"translation landed, template fallback named "
                f"per building otherwise "
                f"(decision.masterplan_building_programs); "
                f"placement/spacing/coverage measured by "
                f"solve_masterplan")
            spec, spec_degs = composition_to_spec(
                composition, decision.site_width_m,
                decision.site_depth_m, decision.style_id,
                programs=bespoke)
            degs.extend(spec_degs)
        else:
            # Fixed composition: only Main Hall follows the
            # decision typology. Named, never implied to be
            # what the brief asked for.
            decision.assumptions.append(
                "masterplan composition: fixed 4-building "
                f"program (Main Hall={decision.typology}, "
                "West Pavilion=l_wing, East Tea House=bar, "
                "South Gatehouse=bar); only Main Hall follows "
                "the decision typology")
            spec = _masterplan_spec(decision)
        decision.assumptions.append(
            f"max_floors: decision value {decision.max_floors} "
            "not applied to masterplan buildings (each "
            "building program -- bespoke or template -- keeps "
            "its own floor cap)")
        mp = solve_masterplan(spec, seed=brief.seed)
        scene = compile_masterplan_hybrid(
            mp,
            external_asset_mapping=brief.external_asset_mapping)
        degs.extend(scene.degradations)
        metrics_summary = asdict(mp.metrics)

        return {
            "scene": scene,
            "metrics_summary": metrics_summary,
            "_gene_selection_obj": _gene_selection_obj,
            "_llm_consulted": _llm_consulted,
            "_llm_attempt_failed": _llm_attempt_failed,
            "_llm_gap_texts": _llm_gap_texts,
            "_llm_gene_reports": _llm_gene_reports,
            "_supplied_partial_ids": _supplied_partial_ids,
            "_llm_composition_layout": _llm_composition_layout,
            "_llm_composition_building_names":
                _llm_composition_building_names,
            "_site_prompt_entries": _site_prompt_entries,
        }


    @_serialized_by_instance_lock
    def design(self, brief: DesignBrief,
               _rollback_of: Optional[DesignSnapshot] = None,
               _candidate_comparison: Optional[dict] = None,
               _solver_strategy: str = "balanced") -> DesignResult:
        decision = plan_from_brief(brief, locks=self.locks)
        degs: list[Degradation] = []
        # Pipeline stage (increment 185): session-memory carry.
        self._carry_session_context(
            decision, degs, _rollback_of, _candidate_comparison)

        entrance_for_strategy = brief.entrance_edge
        entrance_source = "caller-stated"
        # Increment 98 disposition tracking: which selection (if
        # any) was supplied to an LLM call, whether that call
        # succeeded, and the gap texts it returned.
        _gene_selection_obj = None
        _llm_consulted = False
        _llm_attempt_failed = False
        _llm_gap_texts: list = []
        # Increment 103: self-reports returned by the LLM call
        # and the partial genes actually supplied to it (the
        # intent subset's partial genes); a report naming a
        # gene outside that set is invalid, not credited.
        _llm_gene_reports: list = []
        _supplied_partial_ids = None
        # Increment 139: layout/building names of the LLM
        # composition actually output, for the composition
        # evidence citation check; None off the masterplan path.
        _llm_composition_layout = None
        _llm_composition_building_names = None
        # Increment 105: room ids of the program the LLM
        # actually output, for the evidence room-citation
        # cross-check; None until an LLM program exists.
        _llm_program_room_ids = None
        # Increment 106: that program's declared adjacent_to
        # map, for the evidence adjacency-statement check.
        _llm_program_adjacencies = None
        # Increment 107: that program's declared
        # needs_daylight map, for the evidence
        # daylight-statement check.
        _llm_program_daylight = None
        # Increment 108: that program's declared
        # target_area_m2 map, for the evidence
        # area-statement check.
        _llm_program_areas = None
        # Increment 109: that program's declared floor map,
        # for the evidence floor-statement check.
        _llm_program_floors = None
        # Increment 110: that program's declared entrance
        # edge, for the evidence entrance-edge check.
        _llm_program_entrance_edge = None
        # Increment 111: that program's declared site
        # width/depth/max_floors, for the evidence
        # site-value check.
        _llm_program_site = None
        # Increment 99: entries actually supplied to the LLM
        # (pre-LLM derivation); None when no site_context was
        # supplied to an attempted LLM call.
        _site_prompt_entries = None
        if decision.is_masterplan:
            # Pipeline stage (increment 189): masterplan
            # plan/solve/compile; tracking locals return by name.
            _mp = self._plan_masterplan(brief, decision, degs)
            scene = _mp["scene"]
            metrics_summary = _mp["metrics_summary"]
            _gene_selection_obj = _mp["_gene_selection_obj"]
            _llm_consulted = _mp["_llm_consulted"]
            _llm_attempt_failed = _mp["_llm_attempt_failed"]
            _llm_gap_texts = _mp["_llm_gap_texts"]
            _llm_gene_reports = _mp["_llm_gene_reports"]
            _supplied_partial_ids = _mp["_supplied_partial_ids"]
            _llm_composition_layout = _mp["_llm_composition_layout"]
            _llm_composition_building_names = _mp[
                "_llm_composition_building_names"]
            _site_prompt_entries = _mp["_site_prompt_entries"]
        else:
            # Pipeline stage (increment 188): single-building
            # plan/solve/compile; tracking locals return by name.
            _single = self._plan_single_building(
                brief, decision, degs, entrance_for_strategy,
                entrance_source, _solver_strategy)
            scene = _single["scene"]
            metrics_summary = _single["metrics_summary"]
            entrance_for_strategy = _single["entrance_for_strategy"]
            entrance_source = _single["entrance_source"]
            _gene_selection_obj = _single["_gene_selection_obj"]
            _llm_consulted = _single["_llm_consulted"]
            _llm_attempt_failed = _single["_llm_attempt_failed"]
            _llm_gap_texts = _single["_llm_gap_texts"]
            _llm_gene_reports = _single["_llm_gene_reports"]
            _supplied_partial_ids = _single["_supplied_partial_ids"]
            _llm_program_room_ids = _single["_llm_program_room_ids"]
            _llm_program_adjacencies = _single[
                "_llm_program_adjacencies"]
            _llm_program_daylight = _single["_llm_program_daylight"]
            _llm_program_areas = _single["_llm_program_areas"]
            _llm_program_floors = _single["_llm_program_floors"]
            _llm_program_entrance_edge = _single[
                "_llm_program_entrance_edge"]
            _llm_program_site = _single["_llm_program_site"]
            _site_prompt_entries = _single["_site_prompt_entries"]

        # Pipeline stage (increment 186): disposition receipts.
        self._build_disposition_receipts(
            brief, decision, degs, entrance_for_strategy,
            entrance_source, _llm_consulted, _llm_attempt_failed,
            _llm_gap_texts, _site_prompt_entries,
            _gene_selection_obj, _rollback_of)

        # Pipeline stage (increment 187): critique, audit,
        # snapshot -- returns the DesignResult.
        return self._finalize_design(
            brief, decision, degs, scene, metrics_summary,
            _llm_consulted, _llm_attempt_failed, _rollback_of,
            _llm_gene_reports, _supplied_partial_ids,
            _llm_composition_layout,
            _llm_composition_building_names,
            _llm_program_room_ids, _llm_program_adjacencies,
            _llm_program_daylight, _llm_program_areas,
            _llm_program_floors, _llm_program_entrance_edge,
            _llm_program_site)

    @_serialized_by_instance_lock
    def design_candidates(self, brief: DesignBrief, count: int = 3,
                          selected_candidate_id: Optional[str] = None,
                          selection_reason: str = "") -> dict:
        """2-3 strategy candidates for one brief (increment 85).

        Without ``selected_candidate_id`` nothing is built and no
        version is created: the comparison is returned for the
        architect to choose from, and the system does not pick a
        winner (evaluations are listed separately, never merged).
        With a selection, that candidate goes through design()
        and the whole comparison -- selection reason as given
        plus a factual non-selection reason per other candidate --
        lands in the decision record. Candidates are evaluated
        at plan level (typology/masterplan solve + gene summary)
        on the rule-planner example program; the LLM is not
        consulted for candidate generation, named in the result.
        """
        if isinstance(count, bool) or count not in (2, 3):
            raise ValueError(
                f"candidate count must be 2 or 3, got {count!r}")
        base = plan_from_brief(brief, locks=self.locks)
        text = brief.prompt or ""
        style_stated = (
            (brief.preferred_style in PRESETS)
            or _match_first_opt(text, _STYLE_KEYWORDS) is not None
            or "style_id" in self.locks)
        typology_locked = "typology" in self.locks
        typ_alts = _TYPOLOGY_ALTERNATIVES.get(
            base.typology, ("bar", "l_wing"))
        layout_alts = _LAYOUT_ALTERNATIVES.get(
            base.masterplan_layout,
            ("courtyard_complex", "street_block"))
        contrast_style = (base.style_id if style_stated else
                          _STYLE_CONTRAST.get(base.style_id,
                                              base.style_id))
        specs = [
            ("cand_a_brief_faithful", "brief_faithful",
             base.typology, base.style_id, base.masterplan_layout,
             "balanced",
             "the brief as resolved by the planner, balanced "
             "solver strategy"),
            ("cand_b_spatial_alternative", "spatial_alternative",
             base.typology if typology_locked else typ_alts[0],
             base.style_id,
             layout_alts[0] if base.is_masterplan
             else base.masterplan_layout,
             "daylight",
             "different spatial organisation "
             + ("(masterplan layout) " if base.is_masterplan
                else "(typology) ")
             + "with daylight-first room ordering"),
            ("cand_c_compact_contrast", "compact_contrast",
             base.typology if typology_locked else typ_alts[1],
             contrast_style,
             layout_alts[1] if base.is_masterplan
             else base.masterplan_layout,
             "compact",
             "compact ordering"
             + ("; style kept because the brief stated it"
                if style_stated else
                "; contrasting style gene set, exploratory "
                "because the brief stated no style")),
        ][:count]

        candidates = []
        for cid, strategy_name, typ, style, layout, solver, why in specs:
            cand_decision = replace(
                base, typology=typ, style_id=style,
                masterplan_layout=layout)
            if base.is_masterplan:
                mp = solve_masterplan(_masterplan_spec(cand_decision),
                                      seed=brief.seed)
                metrics, cand_degs = asdict(mp.metrics), mp.degradations
            else:
                tp = solve_typology(_example_program(cand_decision),
                                    typology=typ, seed=brief.seed,
                                    strategy=solver)
                metrics, cand_degs = asdict(tp.metrics), tp.degradations
            axes = {"typology": typ, "style_id": style,
                    "masterplan_layout": layout if base.is_masterplan
                    else None,
                    "solver_strategy": None if base.is_masterplan
                    else solver}
            departures = []
            for axis, value, base_value in (
                    ("typology", typ, base.typology),
                    ("style_id", style, base.style_id),
                    ("masterplan_layout", layout,
                     base.masterplan_layout)):
                if value != base_value and (
                        axis != "masterplan_layout"
                        or base.is_masterplan):
                    departures.append(
                        f"{axis}: explores {value!r} instead of "
                        f"brief-resolved {base_value!r}; selectable "
                        f"only by explicit architect selection")
            candidates.append({
                "candidate_id": cid,
                "strategy": strategy_name,
                "rationale": why,
                "axes": axes,
                "departures_from_brief": departures,
                "lock_compliance": [
                    f"lock {eid}={lock.pinned_value!r} honoured"
                    for eid, lock in self.locks.items()
                    if (eid == "typology" and typ == lock.pinned_value)
                    or (eid == "style_id"
                        and style == lock.pinned_value)],
                # Listed separately on purpose: no merged ranking
                # is computed anywhere in this comparison.
                "evaluation": {
                    "metrics": metrics,
                    "degradation_count": len(cand_degs),
                    "degradation_kinds": sorted(
                        {d.kind for d in cand_degs}),
                    "gene_summary": _gene_summary(style),
                },
                "notes": [],
            })
        # Honest distinctness: axes differ by construction, but a
        # strategy change can still land on identical measured
        # outcomes -- say so instead of implying a proven
        # geometric difference.
        for i, cand in enumerate(candidates):
            for other in candidates[:i]:
                if (cand["evaluation"]["metrics"]
                        == other["evaluation"]["metrics"]
                        and cand["evaluation"]["degradation_kinds"]
                        == other["evaluation"]["degradation_kinds"]):
                    cand["notes"].append(
                        f"measured evaluation identical to "
                        f"{other['candidate_id']!r}; the axis "
                        f"difference did not change the measured "
                        f"outcome on this brief")

        # Increment 86: the site is the same for every
        # candidate, so its strategy receipt is shared context
        # for the choice, not a candidate differentiator.
        site_strategy_receipt = None
        if brief.site_context is not None:
            cand_entrance = brief.entrance_edge
            if cand_entrance is None and not base.is_masterplan:
                cand_entrance = _example_program(
                    base).site.entrance_edge
            site_strategy_receipt = derive_site_strategies(
                brief.site_context,
                neighbors=brief.site_neighbors,
                entrance_edge=cand_entrance,
                view_compass=brief.view_compass,
                terrain_drop_m=brief.terrain_drop_m,
                terrain_high_edge=brief.terrain_high_edge,
            ).to_dict()
        # Increment 160: a declared mapping is not a candidate
        # differentiator (candidates are plan-level), and before
        # selection nothing is built -- name that instead of
        # letting the declaration vanish from the comparison.
        _mapping = brief.external_asset_mapping
        if _mapping is None:
            mapping_receipt = {
                "status": "not_declared",
                "declared_semantics": [],
                "note": ("no external_asset_mapping declared; "
                         "kit starting parameters apply"),
            }
        elif not _mapping:
            mapping_receipt = {
                "status": "declared_empty_not_applied_named",
                "declared_semantics": [],
                "note": ("empty mapping declared; on selection "
                         "every slot is named fallback in the "
                         "application receipt"),
            }
        else:
            mapping_receipt = {
                "status": "declared_not_applied_awaiting_selection",
                "declared_semantics": sorted(_mapping),
                "note": ("mapping declared but not applied: "
                         "candidates are plan-level and nothing "
                         "is built until selection; it applies "
                         "only to the selected build, assets "
                         "declared unverified"),
            }
        comparison = {
            "external_asset_mapping": mapping_receipt,
            "site_strategies": site_strategy_receipt,
            "prompt": brief.prompt,
            "is_masterplan": base.is_masterplan,
            "candidates": candidates,
            "selected_candidate_id": selected_candidate_id,
            "selection_reason": selection_reason or None,
            "selection_reason_source": (
                "architect" if selection_reason else
                "not_provided"),
            "non_selection_reasons": {},
            "evaluation_basis": (
                "plan-level solve on the rule-planner example "
                "program plus style gene summary; LLM not "
                "consulted for candidate generation; metrics "
                "listed separately, no merged ranking computed, "
                "no candidate auto-selected"),
        }
        if selected_candidate_id is None:
            self.design_log.append({
                "event": "candidates_proposed",
                "candidate_ids": [c["candidate_id"]
                                  for c in candidates],
                "selected_candidate_id": None,
            })
            return {"status": "awaiting_architect_selection",
                    "comparison": comparison, "result": None}

        chosen = next((c for c in candidates
                       if c["candidate_id"] == selected_candidate_id),
                      None)
        if chosen is None:
            raise ValueError(
                f"unknown selected_candidate_id "
                f"{selected_candidate_id!r}; choose from "
                f"{[c['candidate_id'] for c in candidates]}")
        for cand in candidates:
            if cand["candidate_id"] == selected_candidate_id:
                continue
            ev = cand["evaluation"]
            comparison["non_selection_reasons"][
                cand["candidate_id"]] = (
                f"not selected by the architect; strategy "
                f"{cand['strategy']!r} axes {cand['axes']}, "
                f"degradations {ev['degradation_count']} "
                f"({ev['degradation_kinds']}), departures "
                f"{cand['departures_from_brief'] or 'none'}; "
                f"recorded from the comparison, not a system "
                f"ranking")
        variant = replace(
            brief,
            preferred_typology=chosen["axes"]["typology"],
            preferred_style=chosen["axes"]["style_id"],
            masterplan_layout=(chosen["axes"]["masterplan_layout"]
                               or brief.masterplan_layout),
            is_masterplan=base.is_masterplan)
        result = self.design(
            variant, _candidate_comparison=comparison,
            _solver_strategy=chosen["axes"]["solver_strategy"]
            or "balanced")
        if _mapping is not None:
            mapping_receipt["status"] = (
                "declared_applied_on_selection_declared_only"
                if _mapping
                else "declared_empty_applied_on_selection_declared_only")
            mapping_receipt["note"] = (
                "mapping declared-only applied to the selected "
                "build only; "
                "per-slot outcome in the scene "
                "external_asset_application receipt, assets "
                "declared unverified")
            # design() deep-copied the comparison into the
            # decision record before this status was known;
            # keep the record in step, named, not stale.
            if result.decision.candidate_comparison is not None:
                result.decision.candidate_comparison[
                    "external_asset_mapping"] = copy.deepcopy(
                        mapping_receipt)
        return {"status": "selected", "comparison": comparison,
                "result": result}

    @_serialized_by_instance_lock
    def version_status(self, target_version: int) -> str:
        """'available' | 'evicted' | 'unknown' — a failed rollback must
        be able to say which, not just 'not found'."""
        if any(s.version == target_version for s in self.snapshots):
            return "available"
        if target_version in self.evicted_versions:
            return "evicted"
        return "unknown"

    @_serialized_by_instance_lock
    def rollback(self, target_version: int) -> Optional[DesignResult]:
        for snap in self.snapshots:
            if snap.version == target_version:
                d = snap.decision
                brief = DesignBrief(
                    prompt=snap.prompt,
                    site_width_m=d.site_width_m,
                    site_depth_m=d.site_depth_m,
                    max_floors=d.max_floors,
                    preferred_style=d.style_id,
                    preferred_typology=d.typology,
                    is_masterplan=d.is_masterplan,
                    masterplan_layout=d.masterplan_layout,
                    seed=snap.seed,
                    site_context=snap.site_context,
                    site_neighbors=snap.site_neighbors,
                    entrance_edge=snap.entrance_edge,
                    view_compass=snap.view_compass,
                    terrain_drop_m=snap.terrain_drop_m,
                    terrain_high_edge=snap.terrain_high_edge,
                    external_asset_mapping=copy.deepcopy(
                        snap.external_asset_mapping),
                    # Never re-run the LLM on rollback: it is not
                    # deterministic and would silently rebuild a
                    # different building under the old version's name.
                    use_llm=False,
                )
                return self.design(brief, _rollback_of=snap)
        return None
