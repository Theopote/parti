"""Increment 150: WP-6 C++ live-drag pipeline mirror, compiled/run.

Same method as increments 148/149: the pipeline (increment 147)
composes throttle + gate with one reconciled ledger, so its C++
mirror includes the two sibling headers and this suite builds it
with the host C++ compiler and differential-tests it against
the Python contract on scripted drags -- suppressed offers,
rejected increments re-covered as a named divergence_correction
at finish, a correction itself rejected (loss reappears by
name), finish awaiting responses, cancel's single inverse (the
throttle's due-based inverse is an upper bound, never added),
duplicate responses not double-counting loss, would-collapse
finish submitting no correction. Status names and every ledger
field must agree step for step.

Named divergences, pinned: Python raises ValueError on bad
input; UE builds disable exceptions, so the C++ returns an
``invalid_input`` receipt with a named error and mutates
nothing. Python's prose notes become machine-readable fields
(correction submitted, final position reached/not reached,
cancelled in-flight unknown, throttle inverse upper bound).
The EdMode does not call the header yet -- wiring and drag feel
wait for Navi's UE 5.8.4 machine. No host compiler: the compile
tests skip by name, the source pins still run.
"""
import math
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from parti.sculpt import LiveDragPipeline

ROOT = Path(__file__).resolve().parents[1]
HEADER = (ROOT / "ue-plugin/Parti/Source/PartiEditor/Public"
          "/EditorModes/PartiLiveDragPipeline.h")
HEADER_TEXT = HEADER.read_text(encoding="utf-8")
EDMODE_H = (ROOT / "ue-plugin/Parti/Source/PartiEditor/Public"
            "/EditorModes/PartiSculptEdMode.h").read_text(
                encoding="utf-8")

# Scripted drags through both implementations. Steps:
# ("offer", now, delta[, collapse]) / ("complete", seq, outcome)
# / ("finish", now, delta[, collapse]) / ("cancel",)
SCRIPTS = [
    # A: suppressed offer, rejected due increment, finish
    # trailing edge + divergence correction, final reached.
    ("drag-1", 100, [
        ("offer", 0, 1.0),
        ("offer", 50, 2.0),
        ("complete", 1, "rejected"),
        ("finish", 60, 2.0),
        ("complete", 2, "applied"),
        ("complete", 3, "applied"),
        ("offer", 70, 3.0),      # after finish: invalid
        ("cancel",),             # after finish: invalid
    ]),
    # B: correction itself rejected; loss reappears named;
    # duplicate response does not double-count it.
    ("drag-2", 100, [
        ("offer", 0, 1.0),
        ("complete", 1, "failed"),
        ("finish", 10, 1.0),
        ("complete", 2, "rejected"),
        ("complete", 2, "rejected"),
    ]),
    # C: finish while in flight is awaiting, never complete.
    ("drag-3", 100, [
        ("offer", 0, 1.0),
        ("finish", 10, 3.0),
        ("complete", 1, "applied"),
        ("complete", 2, "applied"),
    ]),
    # D: cancel single inverse; late applied grows it by name.
    ("drag-4", 100, [
        ("offer", 0, 1.0),
        ("complete", 1, "applied"),
        ("offer", 150, 3.0),
        ("cancel",),
        ("complete", 2, "applied"),
        ("offer", 200, 4.0),     # cancelled: invalid
        ("finish", 200, 4.0),    # cancelled: invalid
        ("cancel",),             # already cancelled: invalid
    ]),
    # E: would-collapse finish submits no correction.
    ("drag-5", 100, [
        ("offer", 0, 1.0),
        ("complete", 1, "applied"),
        ("finish", 10, 5.0, True),
    ]),
    # F: bad input invalid and consumes nothing.
    ("drag-6", 100, [
        ("offer", 0, math.nan),
        ("offer", 0, 1.0),
        ("complete", 0, "applied"),
        ("complete", 1, "maybe"),
        ("complete", 1, "applied"),
    ]),
]

HARNESS = r"""
#include <cmath>
#include <cstdio>
#include "PartiLiveDragPipeline.h"
using namespace PartiLiveDrag;
static void Print(const FPipelineReceipt& R) {
    std::printf("%s %.6f %.6f %.6f %.6f %.6f %.6f %.6f %d "
                "%d %d %.6f %d %d %d %.6f %d %d %d %s %d %s %s "
                "%d %d %d %d %.6f %s\n",
        PipelineStatusName(R.Status), R.HandDelta,
        R.AppliedDeltaTotal, R.InFlightDelta, R.PendingDelta,
        R.UncommittedDelta, R.ThrottleRemainder, R.LostDelta,
        R.CorrectionsSubmitted, R.bHasSendNow ? 1 : 0,
        R.SendSeq, R.SendDelta, R.bHasSwapScene ? 1 : 0,
        R.bSwapScene ? 1 : 0, R.bHasInverseOwed ? 1 : 0,
        R.InverseOwed, R.bHasDrained ? 1 : 0,
        R.bDrained ? 1 : 0, R.bHasThrottleStatus ? 1 : 0,
        R.bHasThrottleStatus
            ? ThrottleStatusName(R.ThrottleStatus) : "-",
        R.GateStatusCount,
        R.GateStatusCount > 0
            ? GateStatusName(R.GateStatuses[0]) : "-",
        R.GateStatusCount > 1
            ? GateStatusName(R.GateStatuses[1]) : "-",
        R.bDivergenceCorrectionSubmitted ? 1 : 0,
        R.bFinalPositionReached ? 1 : 0,
        R.bFinalPositionNotReached ? 1 : 0,
        R.bCancelledInFlightUnknown ? 1 : 0,
        R.ThrottleInverseUpperBound, R.Error);
}
int main() {
    { FLiveDragPipeline P("drag-1", 100);
      Print(P.Offer(0, 1.0)); Print(P.Offer(50, 2.0));
      Print(P.Complete(1, "rejected"));
      Print(P.Finish(60, 2.0));
      Print(P.Complete(2, "applied"));
      Print(P.Complete(3, "applied"));
      Print(P.Offer(70, 3.0)); Print(P.Cancel()); }
    { FLiveDragPipeline P("drag-2", 100);
      Print(P.Offer(0, 1.0)); Print(P.Complete(1, "failed"));
      Print(P.Finish(10, 1.0));
      Print(P.Complete(2, "rejected"));
      Print(P.Complete(2, "rejected")); }
    { FLiveDragPipeline P("drag-3", 100);
      Print(P.Offer(0, 1.0)); Print(P.Finish(10, 3.0));
      Print(P.Complete(1, "applied"));
      Print(P.Complete(2, "applied")); }
    { FLiveDragPipeline P("drag-4", 100);
      Print(P.Offer(0, 1.0)); Print(P.Complete(1, "applied"));
      Print(P.Offer(150, 3.0)); Print(P.Cancel());
      Print(P.Complete(2, "applied"));
      Print(P.Offer(200, 4.0)); Print(P.Finish(200, 4.0));
      Print(P.Cancel()); }
    { FLiveDragPipeline P("drag-5", 100);
      Print(P.Offer(0, 1.0)); Print(P.Complete(1, "applied"));
      Print(P.Finish(10, 5.0, true)); }
    { FLiveDragPipeline P("drag-6", 100);
      Print(P.Offer(0, NAN)); Print(P.Offer(0, 1.0));
      Print(P.Complete(0, "applied"));
      Print(P.Complete(1, "maybe"));
      Print(P.Complete(1, "applied")); }
    { FLiveDragPipeline P("  ", 100);
      Print(P.Offer(0, 1.0)); }        // blank drag_id
    { FLiveDragPipeline P("drag-7", 0);
      Print(P.Offer(0, 1.0)); }        // zero interval
    return 0;
}
"""


def _python_run():
    """Receipts per script; ValueError -> invalid_input marker."""
    scripts = []
    for drag_id, interval, steps in SCRIPTS:
        p = LiveDragPipeline(drag_id, interval)
        out = []
        for step in steps:
            try:
                if step[0] == "offer":
                    out.append(p.offer(
                        step[1], step[2],
                        step[3] if len(step) > 3 else False))
                elif step[0] == "complete":
                    out.append(p.complete(step[1], step[2]))
                elif step[0] == "finish":
                    out.append(p.finish(
                        step[1], step[2],
                        step[3] if len(step) > 3 else False))
                else:
                    out.append(p.cancel())
            except ValueError:
                out.append({"status": "invalid_input"})
        scripts.append(out)
    return scripts


LEDGER_KEYS = ("hand_delta", "applied_delta_total",
               "in_flight_delta", "pending_delta",
               "uncommitted_delta", "throttle_remainder",
               "lost_delta")


class TestCppLiveDragPipelineMirror(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.compiler = shutil.which("g++") or shutil.which("c++")
        cls.lines = None
        if cls.compiler is None:
            return
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "harness.cpp"
            exe = Path(tmp) / "harness"
            src.write_text(HARNESS, encoding="utf-8")
            build = subprocess.run(
                [cls.compiler, "-std=c++17", "-Wall", "-Wextra",
                 "-Werror", "-I", str(HEADER.parent),
                 str(src), "-o", str(exe)],
                capture_output=True, text=True, timeout=120)
            if build.returncode != 0:
                raise AssertionError(
                    "C++ live-drag pipeline header failed to "
                    "compile:\n" + build.stderr)
            run = subprocess.run([str(exe)], capture_output=True,
                                 text=True, timeout=30)
            if run.returncode != 0:
                raise AssertionError("harness failed: "
                                     + run.stderr)
            cls.lines = [line.split(" ", 28) for line in
                         run.stdout.strip().splitlines()]

    def _require_compiled(self):
        if self.lines is None:
            self.skipTest("no host C++ compiler (g++/c++) found; "
                          "C++ mirror not compiled this run")

    def test_differential_against_python_contract(self):
        self._require_compiled()
        scripts = _python_run()
        total = sum(len(s) for s in scripts)
        self.assertEqual(len(self.lines), total + 2)
        idx = 0
        for receipts in scripts:
            last_ledger = [0.0] * 7
            for receipt in receipts:
                f = self.lines[idx]
                idx += 1
                self.assertEqual(f[0], receipt["status"],
                                 f"step {idx}")
                if receipt["status"] == "invalid_input":
                    self.assertTrue(f[28].strip(),
                                    "invalid must name cause")
                    # No state mutated: ledger is the last
                    # valid step's, field for field.
                    for i in range(7):
                        self.assertAlmostEqual(
                            float(f[1 + i]), last_ledger[i],
                            places=6)
                    continue
                led = receipt["ledger"]
                last_ledger = [led[k] for k in LEDGER_KEYS]
                for i, key in enumerate(LEDGER_KEYS):
                    self.assertAlmostEqual(float(f[1 + i]),
                                           led[key], places=6)
                self.assertEqual(
                    int(f[8]), receipt["corrections_submitted"])
                send = receipt["send_now"]
                self.assertEqual(f[9] == "1", send is not None)
                if send is not None:
                    self.assertEqual(int(f[10]), send["seq"])
                    self.assertAlmostEqual(float(f[11]),
                                           send["delta"],
                                           places=6)
                self.assertEqual(f[12] == "1",
                                 "swap_scene" in receipt)
                if "swap_scene" in receipt:
                    self.assertEqual(f[13] == "1",
                                     receipt["swap_scene"])
                self.assertEqual(f[14] == "1",
                                 "inverse_owed" in receipt)
                if "inverse_owed" in receipt:
                    self.assertAlmostEqual(
                        float(f[15]), receipt["inverse_owed"],
                        places=6)
                self.assertEqual(f[16] == "1",
                                 "drained" in receipt)
                if "drained" in receipt:
                    self.assertEqual(f[17] == "1",
                                     receipt["drained"])
                throttle = receipt["throttle"]
                self.assertEqual(f[18] == "1",
                                 throttle is not None)
                if throttle is not None:
                    self.assertEqual(f[19], throttle["status"])
                gate = receipt["gate"]
                if gate is None:
                    gate_statuses = []
                elif isinstance(gate, list):
                    gate_statuses = [g["status"] for g in gate]
                else:
                    gate_statuses = [gate["status"]]
                self.assertEqual(int(f[20]),
                                 len(gate_statuses))
                for i, status in enumerate(gate_statuses):
                    self.assertEqual(f[21 + i], status)

    def test_named_states_python_carries_as_notes(self):
        self._require_compiled()
        py = _python_run()
        flat = [r for s in py for r in s]
        # A finish (index 3): correction submitted, named.
        self.assertEqual(self.lines[3][23], "1")
        self.assertTrue(any("divergence_correction" in n
                            for n in flat[3]["notes"]))
        # A final complete (5): final position reached.
        self.assertEqual(self.lines[5][24], "1")
        self.assertEqual(self.lines[5][25], "0")
        # B correction rejected (11): NOT reached, by name.
        self.assertEqual(self.lines[11][24], "0")
        self.assertEqual(self.lines[11][25], "1")
        self.assertTrue(any("NOT reached" in n
                            for n in flat[11]["notes"]))
        # D cancel (20): in-flight unknown; throttle inverse
        # is the -3.0 upper bound, inverse_owed the gate's
        # single -1.0 -- never summed.
        cancel = self.lines[20]
        self.assertEqual(cancel[26], "1")
        self.assertAlmostEqual(float(cancel[27]), -3.0)
        self.assertAlmostEqual(float(cancel[15]), -1.0)
        self.assertTrue(any("must NOT be added" in n
                            for n in flat[20]["notes"]))
        # E collapse finish (27): no correction submitted.
        self.assertEqual(self.lines[27][23], "0")
        self.assertEqual(int(self.lines[27][8]), 0)

    def test_bad_construction_named_invalid(self):
        self._require_compiled()
        blank, zero_interval = self.lines[-2], self.lines[-1]
        for fields in (blank, zero_interval):
            self.assertEqual(fields[0], "invalid_input")
            self.assertTrue(fields[28].strip())
        with self.assertRaises(ValueError):
            LiveDragPipeline("  ", 100)
        with self.assertRaises(ValueError):
            LiveDragPipeline("drag-7", 0)

    def test_header_is_dependency_free_and_names_boundary(self):
        includes = [ln.strip() for ln in HEADER_TEXT.splitlines()
                    if ln.strip().startswith("#include")]
        self.assertEqual(
            includes,
            ['#include "PartiLiveDragThrottle.h"',
             '#include "PartiLiveSceneSwapGate.h"',
             "#include <map>"])
        self.assertIn("not compiled inside UE", HEADER_TEXT)
        self.assertIn("Since increment", HEADER_TEXT)  # 151 wiring
        self.assertIn("must NOT be added", HEADER_TEXT)

    def test_status_names_match_python_vocabulary(self):
        for name in ("due_submitted", "due_queued_pending",
                     "suppressed_named", "swap_scene",
                     "scene_kept_rejected", "scene_kept_failed",
                     "discarded_stale_response",
                     "discarded_cancelled_response",
                     "finished_awaiting_responses",
                     "finished_drained", "cancelled"):
            self.assertIn(f'"{name}"', HEADER_TEXT)

    def test_edmode_wired_since_151_named(self):
        self.assertIn("live recompile during the drag is",
                      EDMODE_H)
        self.assertIn("PartiLiveDragPipeline.h", EDMODE_H)  # 151


if __name__ == "__main__":
    unittest.main()
