"""Increment 149: WP-6 C++ scene-swap gate mirror, compiled/run.

Same method as increment 148 (throttle): the gate (increment
146) is pure decision logic, so its C++ mirror is
dependency-free on purpose and this suite builds it with the
host C++ compiler and differential-tests it against the Python
contract on one scripted drag -- pending accumulation (never
replace), stale/duplicate discards, rejected/failed scene-kept
promotion, pending-to-zero, cancel dropping pending by name and
the cancelled in-flight inverse growing when its late applied
response arrives. Status names and every ledger field must
agree step for step.

Named divergences, pinned so they cannot drift silently: Python
raises ValueError on bad input; UE builds disable exceptions,
so the C++ returns an ``invalid_input`` receipt with a named
error and mutates nothing (a bad seq/outcome never consumes
the in-flight request). Python's prose notes become
machine-readable fields (pending-accumulated-to-zero, dropped
pending, cancelled seq). The EdMode does not call the header
yet -- wiring and drag feel wait for Navi's UE 5.8.4 machine,
and compiling here proves the logic, not the editor
integration. No host compiler: the compile tests skip by name,
the source pins still run.
"""
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from parti.sculpt import LiveSceneSwapGate

ROOT = Path(__file__).resolve().parents[1]
HEADER = (ROOT / "ue-plugin/Parti/Source/PartiEditor/Public"
          "/EditorModes/PartiLiveSceneSwapGate.h")
HEADER_TEXT = HEADER.read_text(encoding="utf-8")
EDMODE_H = (ROOT / "ue-plugin/Parti/Source/PartiEditor/Public"
            "/EditorModes/PartiSculptEdMode.h").read_text(
                encoding="utf-8")

# One scripted drag through both implementations. Steps:
# ("submit", delta) / ("complete", seq, outcome) / ("cancel",)
SCRIPT = [
    ("submit", 0.0),            # zero: not sent, not queued
    ("submit", 1.0),            # seq 1 send_now
    ("submit", 2.0),            # queued pending
    ("submit", 3.0),            # accumulates to 5, never replaces
    ("complete", 99, "applied"),   # stale: never swaps
    ("complete", 1, "applied"),    # swap, promote 5 as seq 2
    ("complete", 1, "applied"),    # duplicate: discarded
    ("complete", 2, "rejected"),   # scene kept, nothing pending
    ("submit", 0.5),            # seq 3
    ("submit", 2.0),
    ("submit", -2.0),           # pending back to zero
    ("complete", 3, "failed"),  # kept; zero pending named
    ("submit", 1.25),           # seq 4
    ("complete", 4, "applied"),    # swap; applied total 2.25
    ("submit", 2.0),            # seq 5 in flight at cancel
    ("submit", 0.5),            # pending, dropped unsent
    ("cancel",),                # inverse -2.25, seq 5 unknown
    ("complete", 5, "applied"),    # discarded; inverse -4.25
]

HARNESS = r"""
#include <cmath>
#include <cstdio>
#include "PartiLiveSceneSwapGate.h"
using namespace PartiLiveDrag;
static void Print(const FGateReceipt& R) {
    std::printf("%s %d %.6f %d %d %.6f %.6f %d %d %d %d %d "
                "%d %d %.6f %d %.6f %d %d %s\n",
        GateStatusName(R.Status), R.InFlightSeq, R.PendingDelta,
        R.PendingCount, R.AppliedSceneSeq, R.AppliedDeltaTotal,
        R.InverseOwed, R.Submitted, R.CoalescedPending,
        R.DiscardedResponses, R.bHasSwapScene ? 1 : 0,
        R.bSwapScene ? 1 : 0, R.bHasSendNow ? 1 : 0, R.SendSeq,
        R.SendDelta, R.bPendingAccumulatedToZero ? 1 : 0,
        R.DroppedPendingDelta, R.DroppedPendingCount,
        R.CancelledSeq, R.Error);
}
int main() {
    FLiveSceneSwapGate G("drag-1");
    Print(G.Submit(0.0));
    Print(G.Submit(1.0));
    Print(G.Submit(2.0));
    Print(G.Submit(3.0));
    Print(G.Complete(99, "applied"));
    Print(G.Complete(1, "applied"));
    Print(G.Complete(1, "applied"));
    Print(G.Complete(2, "rejected"));
    Print(G.Submit(0.5));
    Print(G.Submit(2.0));
    Print(G.Submit(-2.0));
    Print(G.Complete(3, "failed"));
    Print(G.Submit(1.25));
    Print(G.Complete(4, "applied"));
    Print(G.Submit(2.0));
    Print(G.Submit(0.5));
    Print(G.Cancel());
    Print(G.Complete(5, "applied"));
    Print(G.Submit(1.0));       // cancelled gate refuses
    Print(G.Cancel());          // already cancelled
    FLiveSceneSwapGate Blank("  ");
    Print(Blank.Submit(1.0));   // blank drag_id refused
    FLiveSceneSwapGate Bad("drag-2");
    Print(Bad.Submit(NAN));
    Print(Bad.Submit(1.0));
    Print(Bad.Complete(0, "applied"));    // bad seq
    Print(Bad.Complete(1, "maybe"));      // unclassified
    Print(Bad.Complete(1, "failed"));     // not consumed above
    return 0;
}
"""


def _python_run(script):
    g = LiveSceneSwapGate("drag-1")
    out = []
    for step in script:
        if step[0] == "submit":
            out.append(g.submit(step[1]))
        elif step[0] == "complete":
            out.append(g.complete(step[1], step[2]))
        else:
            out.append(g.cancel())
    return out


class TestCppSceneSwapGateMirror(unittest.TestCase):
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
                    "C++ scene-swap gate header failed to "
                    "compile:\n" + build.stderr)
            run = subprocess.run([str(exe)], capture_output=True,
                                 text=True, timeout=30)
            if run.returncode != 0:
                raise AssertionError("harness failed: "
                                     + run.stderr)
            cls.lines = [line.split(" ", 19) for line in
                         run.stdout.strip().splitlines()]

    def _require_compiled(self):
        if self.lines is None:
            self.skipTest("no host C++ compiler (g++/c++) found; "
                          "C++ mirror not compiled this run")

    def test_differential_against_python_contract(self):
        self._require_compiled()
        py = _python_run(SCRIPT)
        self.assertEqual(len(py), len(SCRIPT))
        for receipt, f in zip(py, self.lines[:len(SCRIPT)]):
            self.assertEqual(f[0], receipt["status"])
            self.assertEqual(
                int(f[1]), -1 if receipt["in_flight_seq"] is None
                else receipt["in_flight_seq"])
            self.assertAlmostEqual(float(f[2]),
                                   receipt["pending_delta"],
                                   places=6)
            self.assertEqual(int(f[3]), receipt["pending_count"])
            self.assertEqual(
                int(f[4]),
                -1 if receipt["applied_scene_seq"] is None
                else receipt["applied_scene_seq"])
            self.assertAlmostEqual(
                float(f[5]), receipt["applied_delta_total"],
                places=6)
            self.assertAlmostEqual(float(f[6]),
                                   receipt["inverse_owed"],
                                   places=6)
            self.assertEqual(int(f[7]), receipt["submitted"])
            self.assertEqual(int(f[8]),
                             receipt["coalesced_pending"])
            self.assertEqual(int(f[9]),
                             receipt["discarded_responses"])
            # Swap verdict present exactly where Python has one.
            self.assertEqual(f[10] == "1",
                             "swap_scene" in receipt)
            if "swap_scene" in receipt:
                self.assertEqual(f[11] == "1",
                                 receipt["swap_scene"])
            send = receipt["send_now"]
            self.assertEqual(f[12] == "1", send is not None)
            if send is not None:
                self.assertEqual(int(f[13]), send["seq"])
                self.assertAlmostEqual(float(f[14]),
                                       send["delta"], places=6)
                self.assertEqual(send["coalesce_key"], "drag-1")

    def test_named_states_python_carries_as_notes(self):
        self._require_compiled()
        py = _python_run(SCRIPT)
        zero = self.lines[11]   # complete(3, failed)
        self.assertEqual(zero[15], "1")
        self.assertTrue(any("accumulated to zero" in n
                            for n in py[11]["notes"]))
        cancel = self.lines[16]
        self.assertAlmostEqual(float(cancel[16]), 0.5)
        self.assertEqual(int(cancel[17]), 1)
        self.assertEqual(int(cancel[18]), 5)
        self.assertTrue(any("dropped unsent" in n
                            for n in py[16]["notes"]))
        self.assertTrue(any("outcome is unknown" in n
                            for n in py[16]["notes"]))

    def test_bad_input_named_invalid_and_never_consumes(self):
        self._require_compiled()
        base = len(SCRIPT)
        reuse_submit, reuse_cancel, blank = (
            self.lines[base], self.lines[base + 1],
            self.lines[base + 2])
        nan_submit, bad_seq, unclassified, after = (
            self.lines[base + 3], self.lines[base + 5],
            self.lines[base + 6], self.lines[base + 7])
        for fields in (reuse_submit, reuse_cancel, blank,
                       nan_submit, bad_seq, unclassified):
            self.assertEqual(fields[0], "invalid_input")
            self.assertTrue(fields[19].strip(),
                            "invalid receipt must name its cause")
        # Bad seq/outcome did not consume seq 1: it still
        # completes, as scene-kept-failed.
        self.assertEqual(after[0], "scene_kept_failed")
        self.assertEqual(after[11], "0")  # no swap

    def test_header_is_dependency_free_and_names_boundary(self):
        includes = [ln.strip() for ln in HEADER_TEXT.splitlines()
                    if ln.strip().startswith("#include")]
        self.assertEqual(includes, ["#include <cmath>",
                                    "#include <cstring>",
                                    "#include <string>"])
        self.assertIn("not compiled inside UE", HEADER_TEXT)
        self.assertIn("Since increment", HEADER_TEXT)  # 151 wiring
        self.assertIn("never replace", HEADER_TEXT)

    def test_status_names_match_python_vocabulary(self):
        for name in ("send_now", "queued_pending_accumulated",
                     "noop_zero_delta_not_sent", "swap_scene",
                     "scene_kept_rejected", "scene_kept_failed",
                     "discarded_stale_response",
                     "discarded_cancelled_response", "cancelled"):
            self.assertIn(f'"{name}"', HEADER_TEXT)

    def test_edmode_wired_since_151_named(self):
        self.assertIn("live recompile during the drag is",
                      EDMODE_H)
        self.assertNotIn("PartiLiveSceneSwapGate.h", EDMODE_H)


if __name__ == "__main__":
    unittest.main()
