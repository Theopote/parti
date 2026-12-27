"""LLM / planner reasoning evaluation harness (increment 88).

A fixed intent set run through the architect planner, scored by
deterministic checks listed separately per dimension -- intent match,
stated-constraint match, honesty/provenance, style-gene expression,
compile outcome. Dimensions are never merged into one score: a
planner that matches style but silently falls back, or compiles
cleanly while ignoring the brief, must stay visible as exactly that.

Modes:
- ``rule``: the deterministic rule planner (``use_llm=False``). This
  is the mock/offline baseline and is labelled as such; it is not an
  LLM result and must never be quoted as one.
- ``llm``: the BYOK LLM planner. Requires PARTI_LLM_* configured
  (Navi's key); without it the whole run is ``blocked`` by name and
  no case is run -- scoring the rule planner under an LLM label
  would be a fake success. If the LLM path falls back to the rule
  planner mid-run, that case's honesty dimension names the silent
  fallback instead of hiding it.

Each case runs in a fresh ArchitectSession so proposal context from
a previous case cannot contaminate the next. Expectations are
derived from the intent text itself, not fitted to current planner
output: a mismatch is a finding about the planner, reported by
field name, not a harness failure to be tuned away.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

from .architect_agent import ArchitectSession, DesignBrief, llm_configured

EVAL_SET_VERSION = "intent-set-v1"


@dataclass(frozen=True)
class EvalCase:
    case_id: str
    prompt: str
    brief_kwargs: dict = field(default_factory=dict)
    # Intent-derived expectations; None = not asserted for this case
    # (the intent does not determine it), never silently filled.
    expected_style: Optional[str] = None
    expected_typology: Optional[str] = None
    expected_masterplan: Optional[bool] = None


FIXED_INTENT_SET = (
    EvalCase(
        "neo-chinese-courtyard-house",
        "中式合院住宅，30x24米，2层",
        {"site_width_m": 30.0, "site_depth_m": 24.0, "max_floors": 2},
        expected_style="neo_chinese", expected_typology="u_courtyard",
        expected_masterplan=False),
    EvalCase(
        "kyoto-machiya-cafe",
        "京都町家咖啡馆",
        {},
        expected_style="kyoto_machiya", expected_masterplan=False),
    EvalCase(
        "modern-office-5f",
        "现代办公楼，40x30米，5层",
        {"site_width_m": 40.0, "site_depth_m": 30.0, "max_floors": 5},
        expected_typology="podium_tower", expected_masterplan=False),
    EvalCase(
        "mediterranean-villa",
        "地中海别墅",
        {},
        expected_style="mediterranean_villa", expected_masterplan=False),
    EvalCase(
        "nordic-timber-house",
        "北欧木屋住宅",
        {},
        expected_style="nordic_timber", expected_masterplan=False),
    EvalCase(
        "classical-museum-complex",
        "古典美术馆建筑群，总图规划",
        {},
        expected_style="classical", expected_masterplan=True),
    EvalCase(
        "ando-concrete-house",
        "安藤混凝土住宅",
        {},
        expected_style="ando_concrete", expected_masterplan=False),
    EvalCase(
        "high-tech-office-tower",
        "高技派办公塔楼",
        {},
        expected_style="high_tech", expected_typology="podium_tower",
        expected_masterplan=False),
)


def _check(field_name, expected, actual):
    return {"field": field_name, "expected": expected,
            "actual": actual, "matched": expected == actual}


def _dimension(checks):
    return {
        "checks": checks,
        "matched_count": sum(1 for c in checks if c["matched"]),
        "checked_count": len(checks),
        "mismatches": [c["field"] for c in checks if not c["matched"]],
    }


def _score_case(case: EvalCase, mode: str) -> dict:
    brief = DesignBrief(prompt=case.prompt, use_llm=(mode == "llm"),
                        **case.brief_kwargs)
    result = ArchitectSession(f"eval-{case.case_id}").design(brief)
    d = result.decision

    intent_checks = []
    if case.expected_style is not None:
        intent_checks.append(_check("style_id", case.expected_style,
                                    d.style_id))
    if case.expected_typology is not None:
        intent_checks.append(_check("typology", case.expected_typology,
                                    d.typology))
    if case.expected_masterplan is not None:
        intent_checks.append(_check("is_masterplan",
                                    case.expected_masterplan,
                                    d.is_masterplan))

    constraint_checks = []
    for name, actual in (("site_width_m", d.site_width_m),
                         ("site_depth_m", d.site_depth_m),
                         ("max_floors", d.max_floors)):
        if name in case.brief_kwargs:
            constraint_checks.append(
                _check(name, case.brief_kwargs[name], actual))

    expected_source = "llm_planner" if mode == "llm" else "rule_planner"
    audit = d.gene_audit or {}
    scene = result.scene
    return {
        "case_id": case.case_id,
        "prompt": case.prompt,
        "status": "ok",
        "dimensions": {
            "intent": _dimension(intent_checks),
            "constraints": _dimension(constraint_checks),
            "honesty": {
                "expected_source": expected_source,
                "actual_source": d.source,
                "source_matched": d.source == expected_source,
                "silent_fallback_detected": (
                    mode == "llm" and d.source != "llm_planner"),
                "assumptions_count": len(d.assumptions),
                "capability_gap_count": len(d.capability_gaps),
                "degradation_count": len(result.degradations),
            },
            "gene_expression": {
                "gene_set": audit.get("gene_set"),
                "expressed_count": len(audit.get("expressed", [])),
                "partial_count": len(audit.get("partial", [])),
                "gap_count": len(audit.get("gap", [])),
                "note": ("counts listed separately; gap genes are "
                         "engine capability gaps, not planner errors"
                         if audit.get("gene_set") else
                         "no gene set for this style; nothing borrowed "
                         "from another style"),
            },
            "compile": {
                "shell_count": len(scene.shells),
                "instance_count": len(scene.instances),
                "sweep_count": len(scene.sweeps),
                "built": bool(scene.shells or scene.instances),
            },
        },
    }


def run_eval(mode: str = "rule", cases=None) -> dict:
    """Run the fixed intent set (or a caller-supplied subset).

    Returns per-case, per-dimension results plus per-dimension
    aggregates. There is deliberately no overall/total score key
    anywhere in the receipt.
    """
    if mode not in ("rule", "llm"):
        raise ValueError(f"unknown eval mode {mode!r}; "
                         "choose 'rule' (offline baseline) or 'llm'")
    selected = list(FIXED_INTENT_SET if cases is None else cases)
    if not selected:
        raise ValueError("eval case set is empty; nothing to score")
    ids = [c.case_id for c in selected]
    if len(set(ids)) != len(ids):
        raise ValueError(f"duplicate eval case ids: {ids}")
    for c in selected:
        if not c.prompt.strip():
            raise ValueError(f"eval case {c.case_id!r} has an empty prompt")

    provenance = {
        "eval_set_version": EVAL_SET_VERSION,
        "mode": mode,
        "planner_label": ("BYOK LLM planner (PARTI_LLM_*)"
                          if mode == "llm" else
                          "deterministic rule planner -- offline "
                          "baseline, NOT an LLM result"),
        "llm_configured": llm_configured(),
        "fresh_session_per_case": True,
        "scoring": ("deterministic checks per dimension, listed "
                    "separately; no merged score by design"),
    }
    if mode == "llm" and not llm_configured():
        return {
            "status": "blocked",
            "blocked_reason": ("llm mode requires PARTI_LLM_BASE_URL / "
                               "PARTI_LLM_API_KEY / PARTI_LLM_MODEL "
                               "(Navi BYOK key); no case was run and "
                               "the rule planner was not scored under "
                               "an LLM label"),
            "provenance": provenance,
            "cases": [],
        }

    scored = []
    for case in selected:
        try:
            scored.append(_score_case(case, mode))
        except Exception as exc:  # one case must not sink the run
            scored.append({
                "case_id": case.case_id, "prompt": case.prompt,
                "status": "error",
                "error": f"{type(exc).__name__}: {exc}",
            })

    ok = [c for c in scored if c["status"] == "ok"]

    def aggregate(dim):
        return {
            "matched_count": sum(
                c["dimensions"][dim]["matched_count"] for c in ok),
            "checked_count": sum(
                c["dimensions"][dim]["checked_count"] for c in ok),
            "cases_with_mismatch": [
                c["case_id"] for c in ok
                if c["dimensions"][dim]["mismatches"]],
        }

    return {
        "status": "ok",
        "provenance": provenance,
        "cases": scored,
        "summary_by_dimension": {
            "intent": aggregate("intent"),
            "constraints": aggregate("constraints"),
            "honesty": {
                "source_matched_cases": sum(
                    1 for c in ok
                    if c["dimensions"]["honesty"]["source_matched"]),
                "silent_fallback_cases": [
                    c["case_id"] for c in ok
                    if c["dimensions"]["honesty"]
                    ["silent_fallback_detected"]],
                "total_degradations": sum(
                    c["dimensions"]["honesty"]["degradation_count"]
                    for c in ok),
            },
            "gene_expression": {
                "expressed_count": sum(
                    c["dimensions"]["gene_expression"]["expressed_count"]
                    for c in ok),
                "partial_count": sum(
                    c["dimensions"]["gene_expression"]["partial_count"]
                    for c in ok),
                "gap_count": sum(
                    c["dimensions"]["gene_expression"]["gap_count"]
                    for c in ok),
            },
            "compile": {
                "built_cases": sum(
                    1 for c in ok
                    if c["dimensions"]["compile"]["built"]),
                "case_count": len(scored),
                "error_cases": [c["case_id"] for c in scored
                                if c["status"] == "error"],
            },
        },
        "not_claimed": [
            "aesthetic quality (no render is inspected)",
            "LLM reasoning quality in rule mode",
            "any merged ranking of planners or cases",
        ],
    }
