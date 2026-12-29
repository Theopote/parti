"""Increment 148: WP-6 C++ throttle mirror, compiled and run.

Until now every Parti C++ file was pinned by source assertions
only -- never compiled anywhere (the EdMode header says so). The
live-drag throttle (increment 141) is pure decision logic, so its
C++ mirror is dependency-free on purpose: this suite builds it
with the host C++ compiler and differential-tests it against the
Python contract on the same scripted inputs. Status names, due
flags, delta_since_last_due, next_due_at_ms and the cancel
inverse must agree step for step.

Named divergences, pinned here so they cannot drift silently:
Python raises ValueError on bad input; UE builds disable
exceptions, so the C++ returns an ``invalid_input`` receipt with
a named error and mutates nothing. The EdMode does not call the
header yet -- wiring and drag feel wait for Navi's UE 5.8.4
machine, and compiling here proves the logic, not the editor
integration. No host compiler: the compile tests skip by name,
the source pins still run.
"""
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from parti.sculpt import LiveRecompileThrottle

ROOT = Path(__file__).resolve().parents[1]
HEADER = (ROOT / "ue-plugin/Parti/Source/PartiEditor/Public"
          "/EditorModes/PartiLiveDragThrottle.h")
HEADER_TEXT = HEADER.read_text(encoding="utf-8")
EDMODE_H = (ROOT / "ue-plugin/Parti/Source/PartiEditor/Public"
            "/EditorModes/PartiSculptEdMode.h").read_text(
                encoding="utf-8")

# One scripted drag, run through both implementations. Steps:
# (kind, now_ms, delta, would_collapse)
SCRIPT = [
    ("offer", 0, 0.0, False),      # baseline: unchanged
    ("offer", 10, 1.0, False),     # leading edge due
    ("offer", 50, 2.0, False),     # interval suppressed
    ("offer", 60, -9.9, True),     # would collapse, never due
    ("offer", 120, 1.03, False),   # within min_delta_change
    ("offer", 200, 1.09, False),   # accumulated past threshold
    ("finish", 210, 1.12, False),  # trailing edge dues final
]
CANCEL_SCRIPT = [
    ("offer", 0, 1.0, False),
    ("offer", 200, 1.5, False),
    ("cancel", None, None, False),
]

HARNESS = r"""
#include <cstdio>
#include "PartiLiveDragThrottle.h"
using namespace PartiLiveDrag;
static void Print(const FThrottleReceipt& R) {
    std::printf("%s %d %.6f %.6f %d %d %d %.6f %.6f %s\n",
        ThrottleStatusName(R.Status), R.bDue ? 1 : 0,
        R.DeltaSinceLastDue, R.NextDueAtMs, R.Offered,
        R.DueCount, R.SuppressedCount, R.LiveDeltaAlreadyDue,
        R.InverseDeltaNeeded, R.Error);
}
int main() {
    FLiveRecompileThrottle T(100.0, 0.05);
    Print(T.Offer(0, 0.0));
    Print(T.Offer(10, 1.0));
    Print(T.Offer(50, 2.0));
    Print(T.Offer(60, -9.9, true));
    Print(T.Offer(120, 1.03));
    Print(T.Offer(200, 1.09));
    Print(T.Finish(210, 1.12));
    Print(T.Offer(300, 2.0));        // reuse after finish
    FLiveRecompileThrottle C(100.0);
    Print(C.Offer(0, 1.0));
    Print(C.Offer(200, 1.5));
    Print(C.Cancel());
    FLiveRecompileThrottle Bad(0.0); // zero interval refused
    Print(Bad.Offer(0, 1.0));
    FLiveRecompileThrottle Back(100.0);
    Print(Back.Offer(100, 1.0));
    Print(Back.Offer(50, 2.0));      // clock backwards
    Print(Back.Offer(150, 2.0));     // state unmutated, still due
    return 0;
}
"""


def _python_run(script, **kw):
    t = LiveRecompileThrottle(100, **kw)
    out = []
    for kind, now, delta, collapse in script:
        if kind == "offer":
            r = t.offer(now, delta, would_collapse=collapse)
        elif kind == "finish":
            r = t.finish(now, delta, would_collapse=collapse)
        else:
            r = t.cancel()
        out.append(r)
    return out


class TestCppThrottleMirror(unittest.TestCase):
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
                    "C++ throttle header failed to compile:\n"
                    + build.stderr)
            run = subprocess.run([str(exe)], capture_output=True,
                                 text=True, timeout=30)
            if run.returncode != 0:
                raise AssertionError("harness failed: "
                                     + run.stderr)
            cls.lines = [line.split(" ", 9) for line in
                         run.stdout.strip().splitlines()]

    def _require_compiled(self):
        if self.lines is None:
            self.skipTest("no host C++ compiler (g++/c++) found; "
                          "C++ mirror not compiled this run")

    def test_differential_against_python_contract(self):
        self._require_compiled()
        py = _python_run(SCRIPT, min_delta_change=0.05)
        self.assertEqual(len(py), 7)
        for receipt, fields in zip(py, self.lines[:7]):
            self.assertEqual(fields[0], receipt["status"])
            self.assertEqual(fields[1] == "1", receipt["due"])
            self.assertAlmostEqual(
                float(fields[2]),
                receipt["delta_since_last_due"], places=6)
            nxt = receipt["next_due_at_ms"]
            self.assertAlmostEqual(
                float(fields[3]), -1.0 if nxt is None else nxt,
                places=6)
            self.assertEqual(int(fields[4]), receipt["offered"])
            self.assertEqual(int(fields[5]), receipt["due_count"])
            self.assertEqual(int(fields[6]),
                             receipt["suppressed_count"])

    def test_cancel_inverse_matches_python(self):
        self._require_compiled()
        py = _python_run(CANCEL_SCRIPT)
        fields = self.lines[10]  # 7 script + reuse + 2 offers
        self.assertEqual(fields[0], "cancelled")
        self.assertAlmostEqual(float(fields[7]),
                               py[-1]["live_delta_already_due"])
        self.assertAlmostEqual(float(fields[8]),
                               py[-1]["inverse_delta_needed"])

    def test_bad_input_named_invalid_not_silent(self):
        self._require_compiled()
        reuse, zero, backwards, after = (
            self.lines[7], self.lines[11],
            self.lines[13], self.lines[14])
        for fields in (reuse, zero, backwards):
            self.assertEqual(fields[0], "invalid_input")
            self.assertEqual(fields[1], "0")  # never due
            self.assertTrue(fields[9].strip(),
                            "invalid receipt must name its cause")
        # The backwards-clock offer mutated nothing: the next
        # valid offer is judged against the last due delta (1.0)
        # and the last due time (100 ms), so 150 ms is interval-
        # suppressed with the full increment still owed.
        self.assertEqual(after[0], "suppressed_interval")
        self.assertAlmostEqual(float(after[2]), 1.0)

    def test_header_is_dependency_free_and_names_boundary(self):
        # No UE includes: that is what makes it compilable here.
        includes = [ln.strip() for ln in HEADER_TEXT.splitlines()
                    if ln.strip().startswith("#include")]
        self.assertEqual(includes, ["#include <cmath>"])
        self.assertIn("not compiled inside UE", HEADER_TEXT)
        self.assertIn("Since increment", HEADER_TEXT)  # 151 wiring
        self.assertIn("double-apply", HEADER_TEXT)

    def test_status_names_match_python_vocabulary(self):
        for name in ("due", "suppressed_would_collapse",
                     "suppressed_unchanged_delta",
                     "suppressed_interval", "due_final",
                     "not_needed_already_due", "cancelled"):
            self.assertIn(f'"{name}"', HEADER_TEXT)

    def test_edmode_wired_since_151_named(self):
        # Honest boundary: until the wiring increment lands, the
        # EdMode must not imply live recompile happens.
        self.assertIn("live recompile during the drag is",
                      EDMODE_H)
        self.assertNotIn("PartiLiveDragThrottle.h", EDMODE_H)


if __name__ == "__main__":
    unittest.main()
