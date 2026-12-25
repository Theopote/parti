"""Increment 45 contracts: provider retry, terrain honesty,
degradations presentation.

- Transient provider failures retry bounded times and the receipt
  counts actual attempts; non-transient failures never retry;
  exhausted retries name every attempt.
- Public-space elevation comes from the terrain (never hardcoded
  0.0), clamping / flat-paving-on-slope are named, and interior
  terrain peaks count in the footprint range.
- /v1/compile and /v1/masterplan carry degradations at top level,
  identical to scene.degradations, so envelope-only clients cannot
  miss them.
"""
import unittest

from parti.examples import house
from parti.llm import LlmConfigError, LlmTransportError
from parti.masterplan import MasterplanSpec, TerrainGrid, solve_masterplan
from parti.providers import (
    HttpProvider, ProviderConfig, ProviderReply,
    ProviderTransportError, run_agent_directive)
from parti.ir import BuildingPlan
from parti.server import handle_compile_request, handle_masterplan_request
from parti.solver import solve
from parti.tools import ToolSession

GEMINI_OK = {"candidates": [{"content": {"parts": [{"text": "hi"}]}}]}


def cfg(**kw):
    base = dict(provider="gemini", model="m", api_key="k",
                retry_backoff_s=0.5)
    base.update(kw)
    return ProviderConfig(**base)


class TestProviderRetry(unittest.TestCase):
    def test_transient_failure_retries_then_succeeds_receipted(self):
        calls = {"n": 0}
        sleeps = []

        def flaky(url, headers, payload, timeout):
            calls["n"] += 1
            if calls["n"] < 3:
                raise ProviderTransportError(
                    "could not reach provider endpoint: timed out",
                    retryable=True)
            return GEMINI_OK

        provider = HttpProvider(cfg(), transport=flaky,
                                sleeper=sleeps.append)
        reply = provider.complete("s", "u")
        self.assertEqual(reply.text, "hi")
        self.assertEqual(reply.attempts, 3)
        self.assertEqual(len(reply.retry_notes), 2)
        self.assertEqual(sleeps, [0.5, 1.0])  # exponential backoff
        self.assertEqual(provider.calls, 3)

    def test_retry_after_honored_and_capped(self):
        sleeps = []
        state = {"n": 0}

        def limited(url, headers, payload, timeout):
            state["n"] += 1
            if state["n"] == 1:
                raise ProviderTransportError(
                    "provider endpoint returned HTTP 429: slow down",
                    retryable=True, status=429, retry_after_s=999.0)
            return GEMINI_OK

        reply = HttpProvider(cfg(), transport=limited,
                             sleeper=sleeps.append).complete("s", "u")
        self.assertEqual(reply.attempts, 2)
        self.assertEqual(sleeps, [30.0])  # capped, not 999s

    def test_non_transient_never_retries(self):
        calls = {"n": 0}

        def bad_request(url, headers, payload, timeout):
            calls["n"] += 1
            raise ProviderTransportError(
                "provider endpoint returned HTTP 400: bad",
                retryable=False, status=400)

        with self.assertRaises(ProviderTransportError):
            HttpProvider(cfg(), transport=bad_request,
                         sleeper=lambda s: None).complete("s", "u")
        self.assertEqual(calls["n"], 1)

    def test_unclassified_transport_error_not_retried_on_guess(self):
        calls = {"n": 0}

        def plain(url, headers, payload, timeout):
            calls["n"] += 1
            raise LlmTransportError("mystery failure")

        with self.assertRaises(LlmTransportError):
            HttpProvider(cfg(), transport=plain,
                         sleeper=lambda s: None).complete("s", "u")
        self.assertEqual(calls["n"], 1)

    def test_exhausted_retries_name_every_attempt(self):
        def down(url, headers, payload, timeout):
            raise ProviderTransportError(
                "could not reach provider endpoint: refused",
                retryable=True)

        with self.assertRaises(ProviderTransportError) as ctx:
            HttpProvider(cfg(max_retries=2), transport=down,
                         sleeper=lambda s: None).complete("s", "u")
        self.assertIn("gave up after 3 attempt(s)", str(ctx.exception))
        self.assertIn("attempt 1 failed", str(ctx.exception))
        self.assertIn("attempt 2 failed", str(ctx.exception))

    def test_max_retries_zero_opts_out(self):
        calls = {"n": 0}

        def down(url, headers, payload, timeout):
            calls["n"] += 1
            raise ProviderTransportError("timed out", retryable=True)

        with self.assertRaises(ProviderTransportError):
            HttpProvider(cfg(max_retries=0), transport=down,
                         sleeper=lambda s: None).complete("s", "u")
        self.assertEqual(calls["n"], 1)

    def test_config_rejects_bad_timeout_and_retry_budget(self):
        for kw in (dict(timeout_s=0), dict(timeout_s=-1),
                   dict(timeout_s=float("inf")), dict(timeout_s=True),
                   dict(max_retries=-1), dict(max_retries=6),
                   dict(max_retries=1.5), dict(retry_backoff_s=-0.1)):
            with self.assertRaises(LlmConfigError, msg=str(kw)):
                cfg(**kw)

    def test_directive_receipt_counts_actual_attempts(self):
        prog = house()
        session = ToolSession(plan=BuildingPlan(
            program=prog, plan=solve(prog)))
        reply = ProviderReply(text="done", attempts=3,
                              retry_notes=["attempt 1 failed",
                                           "attempt 2 failed"])

        class Stub:
            def complete(self, system, user, images=None):
                return reply

        out = run_agent_directive(session, "查一下", Stub())
        self.assertEqual(out["provider_calls"], 3)
        self.assertEqual(out["provider_attempts"], 3)
        self.assertEqual(len(out["retry_notes"]), 2)


SLOPED = TerrainGrid(
    cell_size_m=10.0,
    heights_m=tuple(tuple(float(y * 5) for _ in range(5))
                    for y in range(5)))


def mp_spec(layout, terrain=SLOPED):
    return MasterplanSpec(
        name="t", layout=layout, site_width_m=48.0, site_depth_m=42.0,
        terrain=terrain,
        building_programs=[("A", house(), "bar", "")])


class TestTerrainHonesty(unittest.TestCase):
    def test_public_space_elevation_from_terrain_not_zero(self):
        mp = solve_masterplan(mp_spec("street_block"))
        by_id = {p.id: p for p in mp.public_spaces}
        # Promenade centre y=2m on a 0.5m-per-metre slope -> 1.0m;
        # rear garden sits higher. Neither may be the old 0.0.
        self.assertAlmostEqual(by_id["promenade"].elevation_m, 1.0)
        self.assertGreater(by_id["rear_garden"].elevation_m, 5.0)

    def test_flat_paving_on_slope_named(self):
        mp = solve_masterplan(mp_spec("street_block"))
        named = [d for d in mp.degradations
                 if "paving is emitted flat" in d.detail]
        self.assertTrue(named)
        self.assertTrue(all(d.kind == "capability_gap" for d in named))

    def test_flat_terrain_public_space_quiet_and_level(self):
        flat_high = TerrainGrid(heights_m=((7.0, 7.0), (7.0, 7.0)))
        mp = solve_masterplan(mp_spec("street_block", flat_high))
        for p in mp.public_spaces:
            self.assertEqual(p.elevation_m, 7.0)
        self.assertEqual(
            [d for d in mp.degradations
             if "edge-clamped" in d.detail
             or "paving is emitted flat" in d.detail], [])

    def test_interior_peak_counts_in_footprint_range(self):
        peak = TerrainGrid(
            cell_size_m=10.0,
            heights_m=((0.0, 0.0, 0.0),
                       (0.0, 9.0, 0.0),
                       (0.0, 0.0, 0.0)))
        # All four corners level, centre sample peaks at 9m.
        self.assertEqual(peak.footprint_elevation_range(0, 0, 20, 20),
                         (0.0, 9.0))


class TestDegradationPresentation(unittest.TestCase):
    def assert_top_level_mirrors_scene(self, out):
        self.assertIn("degradations", out)
        self.assertEqual(out["degradations"],
                         out["scene"]["degradations"])
        self.assertEqual(out["degradation_count"],
                         len(out["degradations"]))

    def test_compile_top_level_degradations(self):
        out = handle_compile_request({"example": "house"})
        self.assert_top_level_mirrors_scene(out)
        self.assertGreater(out["degradation_count"], 0)

    def test_masterplan_top_level_degradations_carry_terrain(self):
        out = handle_masterplan_request({
            "layout": "street_block",
            "terrain": {"cell_size_m": 10,
                        "heights_m": [[y * 5] * 5 for y in range(5)]}})
        self.assert_top_level_mirrors_scene(out)
        details = " ".join(d["detail"] for d in out["degradations"])
        self.assertIn("terrain drop", details)


if __name__ == "__main__":
    unittest.main()
