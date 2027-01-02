"""BYOK LLM eval readiness, failure taxonomy, budget plan and archive
format (increments 113-114).

Navi redirected the queue on 2026-12-28 to Mlin's suggestion: prepare
the real BYOK ``llm`` eval run first. The run itself waits for Navi's
key; this module is everything that must exist *before* that key is
spent, so the first real run is bounded, classifiable and archivable
instead of improvised:

- :func:`byok_readiness` -- preflight over ``PARTI_LLM_*`` env only.
  It reports which variable *names* are missing and never a value:
  no key, no masked key, no base_url beyond its host. A missing or
  malformed configuration is ``blocked`` by name and no network call
  is made; the rule planner is never scored under an LLM label.
- :func:`classify_llm_failure` -- the four named failure classes
  (connection / auth / parse / discipline) plus ``config`` for
  preflight rejection before any call and ``unknown`` when the
  evidence does not support a class. Unknown is never guessed into
  a class.
- :func:`plan_byok_eval` -- call-count and cost caps declared
  *before* the run. The harness makes up to five design rounds
  per case (eval_harness provenance); a single-building round is
  one call plus at most one gene re-supply call when the LLM
  changes style (increment 200), a masterplan round is 1
  composition call + 1 bespoke
  call per building (at most 9, increment 137), so masterplan
  cases must be declared and costed separately -- a cap below
  the worst case blocks the plan by name --
  the case set is never silently truncated to fit a cap. Parti
  knows no provider pricing, so a cost cap is only checkable when
  the caller also declares a per-call cost ceiling; otherwise the
  cost side is named ``unverifiable`` rather than invented.
- :func:`select_byok_cases` -- explicit case-subset selection
  (increment 114): unknown/duplicate/empty ids refused by name,
  the cap is recomputed for the subset actually selected, and a
  blocked run archives in the same shape as a real one
  (:func:`build_blocked_byok_archive`) so the on-disk form can be
  checked before any key is spent.
- :func:`build_byok_archive` -- the archive shape for a real run:
  schema-versioned, labelled as a BYOK LLM result that must stay
  separate from the rule baseline (dimensions listed separately,
  never merged), failure classes counted separately, and a hard
  refusal to archive a non-llm result under an LLM label or any
  payload containing the configured key value.

Nothing here calls the network or reads a key value into any output.
"""
import json
import math
import os
import re
from urllib.parse import urlparse

from .llm import LlmConfig, LlmConfigError, LlmTransportError, \
    ProgramParseError

REQUIRED_ENV = ("PARTI_LLM_BASE_URL", "PARTI_LLM_API_KEY",
                "PARTI_LLM_MODEL")
# eval_harness provenance: llm mode makes up to five design
# rounds per case (first round, iteration round, candidate probe
# round + following round, site probe round). A single-building
# round is one BYOK call plus at most one gene re-supply call
# when the LLM changes style (increment 200: the chosen style's
# full gene subset re-supplied, program rebuilt, never more);
# a masterplan round since increment 137
# is 1 composition call + 1 bespoke-program call per building
# (composition bound 8), so a masterplan case's worst case is
# 5 rounds x 9 calls. Masterplan cases are declared explicitly
# to plan_byok_eval -- never assumed away.
MAX_DESIGN_ROUNDS_PER_CASE = 5
MAX_CALLS_PER_SINGLE_DESIGN = 2
MAX_CALLS_PER_CASE = (MAX_DESIGN_ROUNDS_PER_CASE
                      * MAX_CALLS_PER_SINGLE_DESIGN)
MAX_CALLS_PER_MASTERPLAN_DESIGN = 9
MAX_CALLS_PER_MASTERPLAN_CASE = (
    MAX_DESIGN_ROUNDS_PER_CASE * MAX_CALLS_PER_MASTERPLAN_DESIGN)
ARCHIVE_SCHEMA = "parti-byok-eval-archive-v1"
FAILURE_CATEGORIES = ("connection", "auth", "parse", "discipline",
                      "config", "unknown")
# Increment 175: the truncated-response markers are one list, read
# by both classify_llm_failure and the truncation accounting below.
# A fallback reason text carries "fell back to the rule planner"
# AND the transport cause in one line; classify checks the
# discipline marker first, so accounting must scan the truncation
# markers directly or every truncated fallback is invisible to it.
TRUNCATION_MARKERS = ("incompleteread", "incomplete read",
                      "connection dropped", "remotedisconnected",
                      "remote end closed", "badstatusline")


def _redact(text, env):
    key = (env or {}).get("PARTI_LLM_API_KEY", "") or ""
    if key and key in text:
        text = text.replace(key, "<redacted>")
    return text


def byok_readiness(env=None) -> dict:
    """Preflight the BYOK configuration without touching the network.

    Returns names and presence only -- never a key value (not even
    masked: an archive must carry no key material at all) and only
    the host part of the base_url. ``ready`` means a real run may be
    *planned*; it does not prove the endpoint or key works, which
    only the run itself can show.
    """
    env = os.environ if env is None else env
    missing = [name for name in REQUIRED_ENV
               if not (env.get(name, "") or "").strip()]
    provider = (env.get("PARTI_LLM_PROVIDER", "") or "").strip()
    base_url = (env.get("PARTI_LLM_BASE_URL", "") or "").strip()
    host = urlparse(base_url).netloc if base_url else ""
    receipt = {
        "status": "blocked",
        "required_env": list(REQUIRED_ENV),
        "missing_env": missing,
        "key_present": "PARTI_LLM_API_KEY" not in missing,
        "provider": provider or "openai_compatible",
        "provider_source": ("PARTI_LLM_PROVIDER" if provider
                            else "default (PARTI_LLM_PROVIDER unset)"),
        "model": (env.get("PARTI_LLM_MODEL", "") or "").strip() or None,
        "base_url_host": host or None,
        "network_called": False,
        "note": ("readiness checks configuration shape only; it does "
                 "not prove the endpoint accepts the key or model"),
    }
    if missing:
        receipt["blocked_reason"] = (
            "BYOK llm run blocked: missing " + ", ".join(missing)
            + " (Navi BYOK key via PARTI_LLM_* env only, never in "
              "the repo or logs); no case was run and the rule "
              "planner was not scored under an LLM label")
        return receipt
    try:
        LlmConfig.from_env(env)
    except LlmConfigError as exc:
        receipt["blocked_reason"] = _redact(
            "BYOK llm run blocked: configuration present but "
            f"invalid: {exc}; no case was run", env)
        return receipt
    receipt["status"] = "ready"
    receipt["blocked_reason"] = None
    return receipt


_HTTP_RE = re.compile(r"HTTP (\d{3})")


def classify_llm_failure(error) -> dict:
    """Classify one LLM-path failure into the named taxonomy.

    Accepts an exception or its text. Categories: ``connection``
    (unreachable, timeout, 429, 5xx), ``auth`` (401/403), ``parse``
    (model output or response shape broke the contract),
    ``discipline`` (the planner ran but broke a named discipline:
    silent fallback, un-named capability gaps, invalid self-report
    claims), ``config`` (rejected before any call: missing/invalid
    BYOK configuration, or an endpoint 4xx that most likely means
    model/endpoint mismatch -- named as likely, not proven), and
    ``unknown`` when nothing matches. The detail text is the
    caller's; this function adds no key material.
    """
    if isinstance(error, ProgramParseError):
        return {"category": "parse", "subcategory": "program_contract",
                "basis": "ProgramParseError: model output broke the "
                         "program contract"}
    if isinstance(error, LlmConfigError):
        return {"category": "config", "subcategory": "invalid_config",
                "basis": "LlmConfigError raised before any network "
                         "call"}
    text = str(error)
    low = text.lower()
    http = _HTTP_RE.search(text)
    if http:
        code = int(http.group(1))
        if code in (401, 403):
            return {"category": "auth",
                    "subcategory": f"http_{code}",
                    "basis": f"endpoint returned HTTP {code}"}
        if code == 429:
            return {"category": "connection",
                    "subcategory": "rate_limited",
                    "basis": "endpoint returned HTTP 429"}
        if code == 408 or code >= 500:
            return {"category": "connection",
                    "subcategory": f"http_{code}",
                    "basis": f"endpoint returned HTTP {code}"}
        return {"category": "config",
                "subcategory": f"http_{code}_request_rejected",
                "basis": f"endpoint returned HTTP {code}; most "
                         "likely model/endpoint mismatch, not proven "
                         "by the status alone"}
    if "output_truncated" in low:
        # Increment 234: provider cut the output at the token cap
        # (finish_reason=length). Checked before the discipline
        # marker because the fallback reason text carries both;
        # this is a parse-side failure, not a discipline breach.
        # Distinct from the connection truncation markers below.
        return {"category": "parse",
                "subcategory": "output_truncated",
                "basis": "LLM output cut at the output-token cap "
                         "(finish_reason=length); partial output "
                         "was not parsed"}
    if ("silent_fallback" in low or "silent fallback" in low
            or "fell back to the rule planner" in low):
        return {"category": "discipline",
                "subcategory": "silent_fallback",
                "basis": "llm mode produced a non-llm_planner source"}
    if ("invalid_not_partial" in low or "invalid_not_supplied" in low
            or "invalid_not_consulted" in low):
        return {"category": "discipline",
                "subcategory": "invalid_self_report",
                "basis": "gene deepening self-report claimed credit "
                         "outside the supplied partial set"}
    if any(marker in low for marker in TRUNCATION_MARKERS):
        # Increment 166: legacy archives carry the bare
        # "IncompleteRead: IncompleteRead(N bytes read)" text from
        # the 2026-12-29 extended run (15/16 cases); classify the
        # truncated-response connection failure by name instead of
        # unknown, for both old text and the new wrapped message.
        return {"category": "connection",
                "subcategory": "incomplete_read",
                "basis": "connection dropped mid-response; the "
                         "body was truncated (IncompleteRead)"}
    if ("could not reach" in low or "timed out" in low
            or "timeout" in low
            or ("connection" in low and "refused" in low)):
        return {"category": "connection",
                "subcategory": "unreachable",
                "basis": "transport could not reach the endpoint"}
    if ("non-json" in low or "not a json object" in low
            or "invalid program json" in low
            or "model output is empty" in low):
        return {"category": "parse",
                "subcategory": "response_shape",
                "basis": "endpoint/model output was not usable JSON "
                         "of the expected shape"}
    if isinstance(error, LlmTransportError):
        return {"category": "unknown",
                "subcategory": "transport_unclassified",
                "basis": "LlmTransportError without a recognized "
                         "status or shape marker; not guessed"}
    return {"category": "unknown", "subcategory": "unclassified",
            "basis": "no taxonomy marker matched; not guessed"}


def _positive_number(value, name):
    if (isinstance(value, bool)
            or not isinstance(value, (int, float))
            or not math.isfinite(value) or value <= 0):
        raise ValueError(f"{name} must be a positive number, "
                         f"got {value!r}")
    return value


def select_byok_cases(available_cases, requested_ids=None,
                      set_label="fixed_intent_set"):
    """Resolve an explicit case subset against the fixed intent set.

    ``requested_ids=None`` selects every available case (named as
    such in the receipt, not a silent default). A requested subset
    must be non-empty, duplicate-free and drawn from the available
    ids -- unknown ids are refused by name with the available list,
    never dropped. Selected cases keep fixed-intent-set order
    regardless of request order, so two runs naming the same subset
    in different orders archive identically.
    """
    available = list(available_cases)
    available_ids = [c.case_id for c in available]
    if len(set(available_ids)) != len(available_ids):
        raise ValueError(f"duplicate available case ids: "
                         f"{available_ids}")
    if requested_ids is None:
        return available, {
            # Increment 142: label names the actual set; the
            # default keeps v1 receipts byte-identical.
            "selection": f"all_{set_label}",
            "selected_case_ids": available_ids,
            "available_case_ids": available_ids,
            "note": ("no subset declared; the whole fixed intent "
                     "set is selected and the cap must cover it"),
        }
    requested = [str(i).strip() for i in requested_ids]
    if not requested or any(not i for i in requested):
        raise ValueError("case subset selection is empty; declare "
                         "at least one case id or omit the subset "
                         "to select the whole fixed intent set")
    if len(set(requested)) != len(requested):
        raise ValueError(f"duplicate requested case ids: {requested}")
    unknown = [i for i in requested if i not in available_ids]
    if unknown:
        raise ValueError(
            f"unknown eval case ids {unknown}; available ids are "
            f"{available_ids}; unknown ids are refused by name, "
            "never dropped silently")
    wanted = set(requested)
    selected = [c for c in available if c.case_id in wanted]
    return selected, {
        "selection": "explicit_subset",
        "selected_case_ids": [c.case_id for c in selected],
        "available_case_ids": available_ids,
        "note": ("explicit subset in fixed-intent-set order; the "
                 "call/cost cap is computed for this subset only, "
                 "and results cover these cases only -- not the "
                 f"whole {set_label}"),
    }


def plan_byok_eval(case_count, max_calls=None, max_cost=None,
                   declared_cost_per_call=None, currency=None,
                   case_ids=None, masterplan_case_count=0,
                   design_rounds_per_case=
                   MAX_DESIGN_ROUNDS_PER_CASE) -> dict:
    """Declare the call/cost caps for a real BYOK eval run.

    ``max_calls`` must be declared explicitly and cover the worst
    case: ``MAX_CALLS_PER_CASE`` per single-building case plus
    ``MAX_CALLS_PER_MASTERPLAN_CASE`` per declared masterplan
    case (increment 137: composition + per-building bespoke
    calls). ``design_rounds_per_case`` defaults to the intent
    harness's five rounds; the channel probe set (increment 236)
    declares one round per case, so its whole-set worst case is
    the predeclared 138 (v2 set, increment 253), not five times
    that. Below that the
    plan is blocked by name with the two
    honest options (raise the cap, or explicitly select fewer
    cases) -- cases are never dropped silently. A cost cap needs
    a caller-declared per-call ceiling and currency; Parti
    invents no provider pricing.
    """
    if (isinstance(case_count, bool)
            or not isinstance(case_count, int) or case_count <= 0):
        raise ValueError(f"case_count must be a positive int, "
                         f"got {case_count!r}")
    if case_ids is not None:
        case_ids = list(case_ids)
        if (len(case_ids) != case_count
                or len(set(case_ids)) != len(case_ids)
                or any(not isinstance(i, str) or not i.strip()
                       for i in case_ids)):
            raise ValueError(
                f"case_ids must be {case_count} unique non-empty "
                f"ids matching case_count, got {case_ids!r}")
    if (isinstance(masterplan_case_count, bool)
            or not isinstance(masterplan_case_count, int)
            or not 0 <= masterplan_case_count <= case_count):
        raise ValueError(
            f"masterplan_case_count must be an int between 0 and "
            f"case_count ({case_count}), got "
            f"{masterplan_case_count!r}")
    if (isinstance(design_rounds_per_case, bool)
            or not isinstance(design_rounds_per_case, int)
            or design_rounds_per_case <= 0):
        raise ValueError(
            f"design_rounds_per_case must be a positive int, "
            f"got {design_rounds_per_case!r}")
    max_per_case = (design_rounds_per_case
                    * MAX_CALLS_PER_SINGLE_DESIGN)
    max_per_masterplan_case = (
        design_rounds_per_case
        * MAX_CALLS_PER_MASTERPLAN_DESIGN)
    worst = (max_per_case
             * (case_count - masterplan_case_count)
             + max_per_masterplan_case
             * masterplan_case_count)
    plan = {
        "case_count": case_count,
        "case_ids": case_ids,
        "masterplan_case_count": masterplan_case_count,
        "design_rounds_per_case": design_rounds_per_case,
        "max_calls_per_case": max_per_case,
        "max_calls_per_masterplan_case":
            max_per_masterplan_case,
        "worst_case_calls": worst,
        "max_calls_declared": max_calls,
        "cost_cap_declared": max_cost,
        "declared_cost_per_call": declared_cost_per_call,
        "currency": currency,
        "worst_case_cost": None,
        "cost_status": "not_declared",
        "status": "blocked",
        "blocked_reasons": [],
        "note": (f"worst case assumes every one of the "
                 f"{design_rounds_per_case} design round(s) per "
                 "case consults the LLM; "
                 "single-building rounds cost 1 call plus at "
                 "most 1 gene re-supply call when the LLM "
                 "changes style (increment 200), "
                 "masterplan rounds cost 1 composition call + 1 "
                 "bespoke call per building (at most "
                 f"{MAX_CALLS_PER_MASTERPLAN_DESIGN} per design, "
                 "increment 137) and masterplan cases must be "
                 "declared via masterplan_case_count; a real run "
                 "may use fewer calls, never more than the cap "
                 "allows"),
    }
    if max_calls is None:
        plan["blocked_reasons"].append(
            "call cap not declared: a real BYOK run requires an "
            "explicit max_calls before the first call")
    else:
        _positive_number(max_calls, "max_calls")
        if not isinstance(max_calls, int):
            raise ValueError(f"max_calls must be an int, "
                             f"got {max_calls!r}")
        if max_calls < worst:
            plan["blocked_reasons"].append(
                f"max_calls {max_calls} is below the worst case "
                f"{worst} ({max_per_case} per single-building "
                f"case, {max_per_masterplan_case} per "
                f"masterplan case, {masterplan_case_count} of "
                f"{case_count} cases declared masterplan); raise "
                "the cap or explicitly select fewer cases -- the "
                "case set is never truncated silently to fit")
    if max_cost is not None:
        _positive_number(max_cost, "max_cost")
        if declared_cost_per_call is None or not currency:
            plan["cost_status"] = "unverifiable"
            plan["blocked_reasons"].append(
                "cost cap declared but unverifiable: Parti knows no "
                "provider pricing, so declare "
                "declared_cost_per_call and currency, or drop the "
                "cost cap and rely on the call cap alone")
        else:
            _positive_number(declared_cost_per_call,
                             "declared_cost_per_call")
            worst_cost = declared_cost_per_call * worst
            plan["worst_case_cost"] = worst_cost
            plan["cost_status"] = "declared"
            if worst_cost > max_cost:
                plan["blocked_reasons"].append(
                    f"worst-case cost {worst_cost} {currency} "
                    f"({declared_cost_per_call} per call x {worst} "
                    f"calls) exceeds max_cost {max_cost} {currency}")
    elif declared_cost_per_call is not None:
        _positive_number(declared_cost_per_call,
                         "declared_cost_per_call")
        plan["worst_case_cost"] = declared_cost_per_call * worst
        plan["cost_status"] = "estimated_no_cap"
    if not plan["blocked_reasons"]:
        plan["status"] = "ready"
    return plan


def connection_truncation_accounting(cases) -> dict:
    """Truncated-response rate for one llm-mode eval result
    (increment 175).

    The 2026-12-29 extended run lost 15 of 16 cases to
    IncompleteRead, yet no archive field carried that rate: the
    failures sat inside the ``connection`` class count (error
    cases only) or buried in fallback-reason text (increment
    170), so link health could not be compared across runs.
    This accounting names, per attempted case, whether recorded
    evidence shows a truncated response -- the case ``error``
    text, or a ``fallback_reasons`` line carrying a truncation
    marker beside the fallback wording -- and reports the count
    and rate over cases that actually attempted the LLM
    (not-consulted-by-design cases are excluded from the
    denominator and counted separately, never silently dropped
    or counted as attempts).

    Boundary: the rate is per attempted CASE, not per call. A
    case makes up to five design rounds (a masterplan round up
    to nine calls) and per-call truncation is not recorded, so
    this is a floor on link trouble, not a call failure rate; a
    truncation absorbed inside a later probe round without a
    recorded error or fallback line is not counted. Archives
    before increment 175 carry no such field and are not
    retroactively recomputed here.
    """
    truncated = []
    attempted = 0
    not_consulted = 0
    for case in cases or []:
        honesty = (case.get("dimensions") or {}).get(
            "honesty") or {}
        if honesty.get("not_consulted_by_design"):
            not_consulted += 1
            continue
        attempted += 1
        evidence = None
        if case.get("status") == "error" and case.get("error"):
            if classify_llm_failure(case["error"])[
                    "subcategory"] == "incomplete_read":
                evidence = "case_error"
        if evidence is None:
            for reason in honesty.get("fallback_reasons") or []:
                if any(marker in str(reason).lower()
                       for marker in TRUNCATION_MARKERS):
                    evidence = "fallback_reason"
                    break
        if evidence is not None:
            truncated.append({"case_id": case.get("case_id"),
                              "evidence": evidence})
    return {
        "truncated_case_count": len(truncated),
        "truncated_cases": truncated,
        "cases_attempted_llm": attempted,
        "not_consulted_by_design_excluded_count": not_consulted,
        "truncation_rate_per_attempted_case": (
            len(truncated) / attempted if attempted else None),
        "rate_basis": (
            "truncated cases / cases that attempted the LLM; "
            "per-case, not per-call -- a case makes up to five "
            "design rounds (masterplan round up to nine calls) "
            "and per-call truncation is not recorded, so the "
            "rate is a floor on link trouble, not a call "
            "failure rate; no attempted case means rate null, "
            "never zero"),
        "evidence_basis": (
            "recorded case error text classified incomplete_read, "
            "or a fallback_reasons line carrying a truncation "
            "marker; truncations absorbed inside later probe "
            "rounds without recorded evidence are not counted"),
    }


def build_byok_archive(result, readiness, plan, env=None,
                       recorded_at=None, selection=None) -> dict:
    """Shape a real BYOK eval result for archiving, refusing mislabels.

    The result must carry ``provenance.mode == 'llm'``; a rule-mode
    (or unlabelled) result is refused by name so the offline
    baseline can never be archived as an LLM result. Failure classes
    are counted separately from the per-dimension summary, which is
    carried through unmerged. If the configured key value appears
    anywhere in the payload the archive is refused outright.
    """
    if not isinstance(result, dict):
        raise ValueError("eval result must be a dict")
    provenance = result.get("provenance") or {}
    if provenance.get("mode") != "llm":
        raise ValueError(
            "refusing to archive as BYOK LLM result: provenance.mode "
            f"is {provenance.get('mode')!r}, not 'llm'; the rule "
            "baseline must never be archived under an LLM label")
    env = os.environ if env is None else env
    key = (env.get("PARTI_LLM_API_KEY", "") or "")
    if key and key in json.dumps(result, ensure_ascii=False):
        raise ValueError(
            "refusing to archive: payload contains the configured "
            "PARTI_LLM_API_KEY value; keys never enter an archive")
    counts = {category: 0 for category in FAILURE_CATEGORIES}
    discipline_cases = []
    not_consulted_cases = []
    for case in result.get("cases", []):
        if case.get("status") == "error" and case.get("error"):
            counts[classify_llm_failure(case["error"])
                   ["category"]] += 1
        honesty = (case.get("dimensions") or {}).get("honesty") or {}
        if honesty.get("silent_fallback_detected"):
            counts["discipline"] += 1
            discipline_cases.append(case.get("case_id"))
        # Increment 134/135: not-consulted-by-design (read from
        # the named degradation; masterplan rounds consult the
        # LLM since 135) is listed separately and never counts
        # as a discipline failure.
        if honesty.get("not_consulted_by_design"):
            not_consulted_cases.append(case.get("case_id"))
    return {
        "schema": ARCHIVE_SCHEMA,
        "label": ("BYOK LLM eval result (PARTI_LLM_*); keep separate "
                  "from the rule baseline, dimensions listed "
                  "separately, never merged into one score"),
        "recorded_at": recorded_at,
        "recorded_at_source": ("caller-supplied" if recorded_at
                               else "not recorded"),
        "readiness": readiness,
        "budget_plan": plan,
        "case_selection": selection,
        "eval_status": result.get("status"),
        "provenance": provenance,
        "failure_class_counts": counts,
        "connection_truncation": connection_truncation_accounting(
            result.get("cases", [])),
        "discipline_silent_fallback_cases": discipline_cases,
        "not_consulted_by_design_cases": not_consulted_cases,
        "summary_by_dimension": result.get("summary_by_dimension"),
        "cases": result.get("cases", []),
        "boundary": ("archive records what the run produced; a "
                     "blocked archive proves only that no case ran, "
                     "and readiness never proved the endpoint "
                     "accepts the key"),
    }


def build_blocked_byok_archive(readiness, plan, selection=None,
                               env=None, recorded_at=None) -> dict:
    """Archive shape for a run that never ran, same schema as a real
    archive so the on-disk form is checkable before a key exists.

    Refused when readiness and plan are both ready -- that state
    must either run or be named something else, never archived as
    blocked. ``cases`` is empty and every failure count is zero by
    construction: a blocked archive proves only that no case ran,
    and its provenance label says so, so it can never be read as an
    LLM result or mixed with the rule baseline.
    """
    if (readiness.get("status") == "ready"
            and plan.get("status") == "ready"):
        raise ValueError(
            "refusing blocked archive: readiness and budget plan "
            "are both ready; run the eval or name why not -- a "
            "ready state is never archived as blocked")
    env = os.environ if env is None else env
    key = (env.get("PARTI_LLM_API_KEY", "") or "")
    payload = json.dumps({"readiness": readiness, "plan": plan,
                          "selection": selection},
                         ensure_ascii=False)
    if key and key in payload:
        raise ValueError(
            "refusing to archive: payload contains the configured "
            "PARTI_LLM_API_KEY value; keys never enter an archive")
    reasons = []
    if readiness.get("blocked_reason"):
        reasons.append(readiness["blocked_reason"])
    reasons.extend(plan.get("blocked_reasons") or [])
    return {
        "schema": ARCHIVE_SCHEMA,
        "label": ("BLOCKED BYOK LLM eval -- no case was run; not an "
                  "LLM result and not the rule baseline"),
        "recorded_at": recorded_at,
        "recorded_at_source": ("caller-supplied" if recorded_at
                               else "not recorded"),
        "readiness": readiness,
        "budget_plan": plan,
        "case_selection": selection,
        "eval_status": "blocked",
        "blocked_reasons": reasons,
        "provenance": {
            "mode": "llm",
            "planner_label": ("BYOK LLM planner (PARTI_LLM_*) -- "
                              "blocked before any case ran"),
            "cases_run": 0,
        },
        "failure_class_counts": {category: 0
                                 for category in FAILURE_CATEGORIES},
        # Increment 175: same shape as a real archive; zero
        # attempted cases, so the rate is null -- a blocked run
        # never reads as a truncation-free run.
        "connection_truncation": connection_truncation_accounting(
            []),
        "discipline_silent_fallback_cases": [],
        "not_consulted_by_design_cases": [],
        "summary_by_dimension": None,
        "cases": [],
        "boundary": ("blocked archive proves only that no case "
                     "ran; it carries no LLM score and no rule "
                     "score, and readiness never proved the "
                     "endpoint accepts the key"),
    }


COMPARISON_SCHEMA = "parti-byok-provider-comparison-v1"


def _arm_identity(archive):
    readiness = archive.get("readiness") or {}
    return {
        "provider": readiness.get("provider"),
        "model": readiness.get("model"),
        "base_url_host": readiness.get("base_url_host"),
    }


def build_provider_comparison(archives, recorded_at=None) -> dict:
    """Side-by-side archive for a second-provider comparison
    (increment 143).

    Takes two or more ``parti-byok-eval-archive-v1`` archives and
    lays their per-dimension summaries and failure-class counts
    side by side -- never merged, no winner declared, no delta
    score invented. Comparability is checked, not assumed: arms
    must share the eval set version (selection receipt, falling
    back to provenance; a conflict between the two is named),
    the selected case ids, and the budget worst case. Any
    mismatch, missing field, or blocked arm makes the comparison
    ``not_comparable`` with each reason named -- the arms are
    still archived side by side so the gap is visible, but no
    reader can mistake it for a fair race. Two arms with the
    same provider+model+host identity are refused outright: a
    rerun of one provider is not a second provider. A blocked
    arm contributes no dimension summary and is never scored
    as zero.
    """
    archives = list(archives or [])
    if len(archives) < 2:
        raise ValueError(
            "provider comparison needs at least two BYOK archives; "
            f"got {len(archives)} -- one arm is a result, not a "
            "comparison")
    arms = []
    seen_identities = {}
    for index, archive in enumerate(archives):
        if not isinstance(archive, dict) \
                or archive.get("schema") != ARCHIVE_SCHEMA:
            raise ValueError(
                f"archive {index} is not a {ARCHIVE_SCHEMA} "
                "archive; refusing to compare unlabelled payloads")
        identity = _arm_identity(archive)
        label = (f"{identity['provider'] or 'provider_unknown'}"
                 f"/{identity['model'] or 'model_unknown'}"
                 f"@{identity['base_url_host'] or 'host_unknown'}")
        key = (identity["provider"], identity["model"],
               identity["base_url_host"])
        if all(key):
            if key in seen_identities:
                raise ValueError(
                    f"duplicate provider arm {label}: arms "
                    f"{seen_identities[key]} and {index} share "
                    "provider+model+host; a rerun of one provider "
                    "is not a second provider")
            seen_identities[key] = index
        selection = archive.get("case_selection") or {}
        provenance = archive.get("provenance") or {}
        plan = archive.get("budget_plan") or {}
        arms.append({
            "index": index,
            "label": label,
            "identity": identity,
            "identity_complete": all(key),
            "eval_status": archive.get("eval_status"),
            "recorded_at": archive.get("recorded_at"),
            "set_version_selection":
                selection.get("eval_set_version"),
            "set_version_provenance":
                provenance.get("eval_set_version"),
            "selected_case_ids":
                selection.get("selected_case_ids"),
            "worst_case_calls": plan.get("worst_case_calls"),
            "masterplan_case_count":
                plan.get("masterplan_case_count"),
            "failure_class_counts":
                archive.get("failure_class_counts"),
            # Increment 175: archives before 175 have no
            # truncation accounting; None is carried through
            # named, never read as a zero rate.
            "connection_truncation":
                archive.get("connection_truncation"),
            "summary_by_dimension":
                archive.get("summary_by_dimension"),
        })
    reasons = []
    for arm in arms:
        if not arm["identity_complete"]:
            reasons.append(
                f"arm {arm['index']} ({arm['label']}): provider "
                "identity incomplete (provider/model/host not all "
                "recorded); cannot prove it is a distinct provider")
        if arm["eval_status"] == "blocked" \
                or arm["summary_by_dimension"] is None:
            reasons.append(
                f"arm {arm['index']} ({arm['label']}): blocked / "
                "no dimension summary -- no case ran under this "
                "provider; it contributes no score, not a zero")
        sel, prov = (arm["set_version_selection"],
                     arm["set_version_provenance"])
        if sel and prov and sel != prov:
            reasons.append(
                f"arm {arm['index']} ({arm['label']}): set version "
                f"conflict -- selection says {sel!r}, provenance "
                f"says {prov!r}; neither is trusted for comparison")
        if not (sel or prov):
            reasons.append(
                f"arm {arm['index']} ({arm['label']}): eval set "
                "version not recorded; not assumed to match")
        if not arm["selected_case_ids"]:
            reasons.append(
                f"arm {arm['index']} ({arm['label']}): selected "
                "case ids not recorded; same-case-set unproven")
        if arm["worst_case_calls"] is None:
            reasons.append(
                f"arm {arm['index']} ({arm['label']}): budget "
                "worst case not recorded; same-cap unproven")
    def _distinct(field, transform=lambda v: v):
        return {transform(a[field]) for a in arms
                if a[field] is not None}
    versions = {a["set_version_selection"]
                or a["set_version_provenance"] for a in arms}
    versions.discard(None)
    if len(versions) > 1:
        reasons.append(
            f"eval set versions differ across arms: "
            f"{sorted(versions)}; results cover different case "
            "sets and are not a fair race")
    case_sets = _distinct("selected_case_ids", tuple)
    if len(case_sets) > 1:
        reasons.append(
            "selected case ids differ across arms; per-dimension "
            "counts cover different cases")
    caps = _distinct("worst_case_calls")
    if len(caps) > 1:
        reasons.append(
            f"budget worst-case calls differ across arms: "
            f"{sorted(caps)}; arms ran under different caps")
    dimensions = []
    for arm in arms:
        for dim in (arm["summary_by_dimension"] or {}):
            if dim not in dimensions:
                dimensions.append(dim)
    return {
        "schema": COMPARISON_SCHEMA,
        "label": ("BYOK provider comparison -- dimensions side by "
                  "side, never merged, no winner declared; a "
                  "not_comparable status means the arms did not "
                  "run the same race"),
        "recorded_at": recorded_at,
        "recorded_at_source": ("caller-supplied" if recorded_at
                               else "not recorded"),
        "status": "not_comparable" if reasons else "comparable",
        "not_comparable_reasons": reasons,
        "arms": [{k: v for k, v in arm.items()
                  if k != "summary_by_dimension"} for arm in arms],
        "dimensions_side_by_side": {
            dim: {arm["label"]: (arm["summary_by_dimension"]
                                 or {}).get(dim)
                  for arm in arms}
            for dim in dimensions},
        "failure_class_counts_side_by_side": {
            arm["label"]: arm["failure_class_counts"]
            for arm in arms},
        "connection_truncation_side_by_side": {
            arm["label"]: arm["connection_truncation"]
            for arm in arms},
        "merged_score": None,
        "winner": None,
        "boundary": ("comparable means same set version, same "
                     "selected cases and same worst-case cap on "
                     "paper; it does not prove identical prompts "
                     "across code versions, endpoint behaviour, "
                     "or that either provider reasons like an "
                     "architect -- read the dimensions, not a "
                     "verdict"),
    }
