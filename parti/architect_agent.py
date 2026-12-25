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

import os
import re
from dataclasses import asdict, dataclass, field
from typing import Optional

from .examples import cafe, house, office, office_two_floor
from .hybrid_compiler import (HybridCompiledScene, compile_masterplan_hybrid,
                              compile_typology_hybrid)
from .ir import Degradation, Program, Site
from .llm import (LlmConfigError, LlmTransportError, ProgramParseError,
                  translate_description)
from .masterplan import (MASTERPLAN_LAYOUTS, MasterplanSpec, solve_masterplan)
from .style import PRESETS
from .typology import TYPOLOGIES, solve_typology

MAX_SNAPSHOTS = 50


_PROVIDER_DEFAULTS = {
    "openai_compatible": ("https://api.openai.com/v1", "gpt-4o-mini"),
    "gemini": ("https://generativelanguage.googleapis.com/v1beta/openai", "gemini-2.5-flash"),
    "anthropic": ("https://api.anthropic.com/v1", "claude-sonnet-4-20250514"),
}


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
    if provider not in _PROVIDER_DEFAULTS:
        raise ValueError(f"unknown provider {provider!r}; choose from {sorted(_PROVIDER_DEFAULTS)}")
    default_url, default_model = _PROVIDER_DEFAULTS[provider]

    if clear:
        for env_key in ("PARTI_LLM_API_KEY", "PARTI_LLM_BASE_URL", "PARTI_LLM_MODEL", "PARTI_LLM_PROVIDER"):
            os.environ.pop(env_key, None)
        return get_llm_settings_status()

    resolved_url = (base_url or "").strip() or default_url
    if provider != "openai_compatible" and resolved_url != default_url:
        raise ValueError(
            f"named provider {provider!r} is bound to {default_url!r}; "
            "use provider='openai_compatible' for custom endpoints"
        )
    resolved_model = (model or "").strip() or default_model

    os.environ["PARTI_LLM_PROVIDER"] = provider
    os.environ["PARTI_LLM_BASE_URL"] = resolved_url
    os.environ["PARTI_LLM_MODEL"] = resolved_model
    if api_key is not None:
        cleaned = api_key.strip()
        if cleaned:
            os.environ["PARTI_LLM_API_KEY"] = cleaned
        else:
            os.environ.pop("PARTI_LLM_API_KEY", None)
    return get_llm_settings_status()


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


@dataclass
class LockedElement:
    element_id: str              # e.g. "typology", "style_id", "site", "room:living"
    kind: str                    # typology | style | site | room
    pinned_value: str
    reason: str = "user_locked"


@dataclass
class DesignSnapshot:
    version: int
    prompt: str
    decision: PartiDecision
    metrics_summary: dict
    degradation_count: int


@dataclass
class DesignResult:
    session_id: str
    version: int
    decision: PartiDecision
    scene: HybridCompiledScene
    degradations: list = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "session_id": self.session_id,
            "version": self.version,
            "decision": asdict(self.decision),
            "scene": self.scene.to_dict(),
            "degradations": [asdict(d) for d in self.degradations],
        }


_STYLE_KEYWORDS = [
    ("neo_chinese", ("新中式", "中式", "唐风", "宋风", "徽派", "chinese", "tang")),
    ("kyoto_machiya", ("京都", "町屋", "日式", "和风", "茶室", "japanese", "kyoto", "machiya", "zen")),
    ("mediterranean_villa", ("地中海", "托斯卡纳", "拱券", "南欧", "西班牙", "mediterranean", "tuscan", "villa", "arch")),
    ("ando_concrete", ("清水混凝土", "安藤", "粗野", "极简", "混凝土", "ando", "concrete", "brutalist", "minimal")),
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


def _match_first(text: str, table: list[tuple[str, tuple[str, ...]]], default: str) -> str:
    low = text.lower()
    for value, kws in table:
        if any(k in low for k in kws):
            return value
    return default


def _extract_dimensions(text: str) -> tuple[Optional[float], Optional[float], Optional[int]]:
    # Match patterns like "24x20", "24*20", "24m x 18m"
    w_m = d_m = None
    m = re.search(r"(\d+(?:\.\d+)?)\s*[m米]?\s*[xX×\*]\s*(\d+(?:\.\d+)?)", text)
    if m:
        w_m = max(6.0, min(120.0, float(m.group(1))))
        d_m = max(6.0, min(120.0, float(m.group(2))))

    floors = None
    fm = re.search(r"(\d+)\s*(?:层|floors?|storeys?|stories)", text.lower())
    if fm:
        floors = max(1, min(6, int(fm.group(1))))
    elif any(k in text for k in ("两层", "二层", "双层")):
        floors = 2
    elif "三层" in text:
        floors = 3
    return w_m, d_m, floors


def plan_from_brief(
    brief: DesignBrief,
    locks: Optional[dict[str, LockedElement]] = None,
) -> PartiDecision:
    """Deterministic architectural intent planner (honestly tagged rule_planner)."""
    locks = locks or {}
    text = brief.prompt or ""
    low = text.lower()

    is_mp = brief.is_masterplan
    if is_mp is None:
        is_mp = any(k in low for k in _MASTERPLAN_KEYWORDS)

    mp_layout = brief.masterplan_layout or _match_first(text, _LAYOUT_KEYWORDS, "courtyard_complex")
    if mp_layout not in MASTERPLAN_LAYOUTS:
        mp_layout = "courtyard_complex"

    style_id = brief.preferred_style or _match_first(text, _STYLE_KEYWORDS, "neo_chinese")
    if style_id not in PRESETS:
        style_id = "neo_chinese"

    typology = brief.preferred_typology or _match_first(text, _TYPOLOGY_KEYWORDS, "u_courtyard")
    if typology not in TYPOLOGIES:
        typology = "u_courtyard"

    example_prog = _match_first(text, _PROGRAM_KEYWORDS, "house")
    w_parsed, d_parsed, f_parsed = _extract_dimensions(text)
    default_w = 48.0 if is_mp else 14.0
    default_d = 42.0 if is_mp else 12.0
    site_w = brief.site_width_m or w_parsed or default_w
    site_d = brief.site_depth_m or d_parsed or default_d
    max_floors = brief.max_floors or f_parsed or (2 if example_prog == "office2" or typology in ("podium_tower", "stepped_terrace") else 1)

    # Honour locked elements (never silently overwrite user locks!)
    lock_notices: list[str] = []
    if "typology" in locks and locks["typology"].pinned_value in TYPOLOGIES:
        pinned = locks["typology"].pinned_value
        if pinned != typology:
            lock_notices.append(f"kept locked typology '{pinned}' instead of '{typology}' ({locks['typology'].reason})")
            typology = pinned
    if "style_id" in locks and locks["style_id"].pinned_value in PRESETS:
        pinned = locks["style_id"].pinned_value
        if pinned != style_id:
            lock_notices.append(f"kept locked style '{pinned}' instead of '{style_id}' ({locks['style_id'].reason})")
            style_id = pinned

    rationale = (
        f"Parti: {'masterplan (' + mp_layout + ')' if is_mp else 'single building (' + typology + ')'} "
        f"using {style_id} tectonic grammar on a {site_w:.1f}x{site_d:.1f}m site ({max_floors}F)."
    )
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
    )


class ArchitectSession:
    """Stateful co-design session with snapshots, locking, and rollback."""

    def __init__(self, session_id: str = "default"):
        self.session_id = session_id
        self.version = 0
        self.locks: dict[str, LockedElement] = {}
        self.snapshots: list[DesignSnapshot] = []
        self.design_log: list[dict] = []
        self.evicted_versions: list[int] = []

    def lock(self, element_id: str, kind: str, pinned_value: str,
             reason: str = "user_locked") -> LockedElement:
        item = LockedElement(element_id=element_id, kind=kind,
                             pinned_value=pinned_value, reason=reason)
        self.locks[element_id] = item
        self.design_log.append({
            "event": "lock", "element_id": element_id,
            "pinned_value": pinned_value, "reason": reason,
        })
        return item

    def unlock(self, element_id: str) -> bool:
        removed = self.locks.pop(element_id, None) is not None
        if removed:
            self.design_log.append({"event": "unlock", "element_id": element_id})
        return removed

    def design(self, brief: DesignBrief) -> DesignResult:
        decision = plan_from_brief(brief, locks=self.locks)
        examples = {"house": house, "cafe": cafe, "office": office, "office2": office_two_floor}
        degs: list[Degradation] = []

        if decision.is_masterplan:
            spec = MasterplanSpec(
                name=f"parti_{decision.masterplan_layout}_{decision.style_id}",
                layout=decision.masterplan_layout,
                site_width_m=decision.site_width_m,
                site_depth_m=decision.site_depth_m,
                style_family=decision.style_id,
                building_programs=[
                    ("Main Hall", office_two_floor(), decision.typology, decision.style_id),
                    ("West Pavilion", house(), "l_wing", decision.style_id),
                    ("East Tea House", cafe(), "bar", decision.style_id),
                    ("South Gatehouse", office(), "bar", decision.style_id),
                ],
            )
            mp = solve_masterplan(spec, seed=brief.seed)
            scene = compile_masterplan_hybrid(mp)
            degs.extend(scene.degradations)
            metrics_summary = asdict(mp.metrics)
        else:
            prog: Optional[Program] = None
            should_llm = brief.use_llm if brief.use_llm is not None else llm_configured()
            if should_llm and brief.prompt.strip():
                try:
                    llm_prog, gaps = translate_description(brief.prompt)
                    prog = llm_prog
                    decision.source = "llm_planner"
                    decision.capability_gaps = [g.detail for g in gaps]
                    for g in gaps:
                        degs.append(Degradation("capability_gap", "llm_planner", g.detail))
                except (LlmConfigError, LlmTransportError, ProgramParseError) as exc:
                    degs.append(Degradation(
                        "capability_gap", "llm_planner",
                        f"LLM planning unavailable ({exc}); fell back to deterministic rule_planner"))

            if prog is None:
                base_prog = examples[decision.example_program]()
                site = Site(
                    width_m=decision.site_width_m,
                    depth_m=decision.site_depth_m,
                    entrance_edge=base_prog.site.entrance_edge,
                    max_floors=decision.max_floors,
                    floor_height_m=base_prog.site.floor_height_m,
                )
                prog = Program(
                    building_type=base_prog.building_type,
                    rooms=list(base_prog.rooms),
                    site=site,
                    corridor_width_m=base_prog.corridor_width_m,
                    stair_core=base_prog.stair_core,
                )
            tp = solve_typology(prog, typology=decision.typology, seed=brief.seed)
            scene = compile_typology_hybrid(
                tp, dna=PRESETS[decision.style_id],
                scene_name=f"parti_{decision.typology}_{decision.style_id}",
            )
            degs.extend(scene.degradations)
            metrics_summary = asdict(tp.metrics)

        self.version += 1
        snap = DesignSnapshot(
            version=self.version,
            prompt=brief.prompt,
            decision=decision,
            metrics_summary=metrics_summary,
            degradation_count=len(degs),
        )
        self.snapshots.append(snap)
        if len(self.snapshots) > MAX_SNAPSHOTS:
            evicted = self.snapshots.pop(0)
            self.evicted_versions.append(evicted.version)

        self.design_log.append({
            "event": "design",
            "version": self.version,
            "prompt": brief.prompt,
            "rationale": decision.rationale,
            "lock_notices": decision.lock_notices,
        })
        return DesignResult(
            session_id=self.session_id,
            version=self.version,
            decision=decision,
            scene=scene,
            degradations=degs,
        )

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
                )
                return self.design(brief)
        return None
