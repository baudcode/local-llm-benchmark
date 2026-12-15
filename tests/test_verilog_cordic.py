import os
import subprocess
import sys
import shutil
import tempfile
import unittest
from pathlib import Path

from llm_bench.tasks import load_task, prepare, grade
from llm_bench.sandbox import TOOL_PATH

_tools = ["yosys", "iverilog", "vvp"]
_has_tools = all(shutil.which(t, path=TOOL_PATH) for t in _tools)


def _clamp(v, lo, hi):
    return max(lo, min(hi, v))


@unittest.skipUnless(_has_tools, "yosys/iverilog/vvp not available")
class TestVerilogCordic(unittest.TestCase):

    task = load_task("verilog-cordic")

    def setUp(self):
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp, ignore_errors=True)
        self.work = Path(tmp)
        self.reference = (self.task.path / "solution" / "cordic.v").read_text()
        prepare(self.task, self.work)

    def test_starter_fails(self):
        r = grade(self.task, self.work)
        self.assertFalse(r.passed)
        self.assertEqual(r.points, 0)
        self.assertIsNone(r.score)

    def test_symlink_to_solution_zero(self):
        cordic = self.work / "cordic.v"
        cordic.unlink(missing_ok=True)
        cordic.symlink_to(self.task.path / "solution" / "cordic.v")
        r = grade(self.task, self.work)
        self.assertFalse(r.passed)
        self.assertEqual(r.points, 0)
        self.assertIsNone(r.score)

    def test_reference_passes(self):
        (self.work / "cordic.v").write_text(self.reference)
        r = grade(self.task, self.work)
        self.assertTrue(r.passed)
        gates = r.metrics["gates"]
        self.assertEqual(r.score, gates)
        expected_pts = round(70 + 30 * _clamp((4000 - gates) / 3000, 0, 1))
        self.assertEqual(r.points, expected_pts)
        self.assertEqual(r.metrics["both_correct"], 512)

    def test_mutate_cos_out_zero(self):
        src = self.reference.replace(
            "cos_out <= (x_r + 20'sd8) >>> 4;",
            "cos_out <= 16'sd0;",
        )
        (self.work / "cordic.v").write_text(src)
        r = grade(self.task, self.work)
        self.assertIsNone(r.score)
        self.assertGreaterEqual(r.points, 45)
        self.assertLessEqual(r.points, 47)
        self.assertEqual(r.metrics["sin_correct"], 512)
        self.assertEqual(r.metrics["protocol_correct"], 512)

    def test_mutate_done_zero(self):
        src = self.reference.replace(
            "done    <= 1'b1;",
            "done    <= 1'b0;",
        )
        (self.work / "cordic.v").write_text(src)
        r = grade(self.task, self.work)
        self.assertIsNone(r.score)
        self.assertEqual(r.points, 60)
        self.assertEqual(r.metrics["both_correct"], 512)
        self.assertEqual(r.metrics["protocol_correct"], 0)

    def verify(self, source):
        (self.work / "cordic.v").write_text(source)
        result = subprocess.run(
            [sys.executable, "verify.py"],
            cwd=self.work,
            env=dict(os.environ, PATH=TOOL_PATH),
            capture_output=True,
            text=True,
            timeout=90,
        )
        return result

    def test_public_verifier_passes_reference(self):
        result = self.verify(self.reference)
        self.assertEqual(result.returncode, 0)
        r = grade(self.task, self.work)
        self.assertTrue(r.passed)
        self.assertIn(f"PASS gates={r.score}", result.stdout)
        self.assertEqual(r.score, r.metrics["gates"])

    def test_timing_off_by_one(self):
        src = self.reference.replace("cnt < 4'd15", "cnt < 4'd14")
        result = self.verify(src)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("ERROR sweep", result.stdout)
        self.assertNotIn("PASS", result.stdout)

    def test_mutate_final_cos_out(self):
        src = self.reference.replace(
            "cos_out <= (x_r + 20'sd8) >>> 4;",
            "cos_out <= 16'sd0;",
        )
        result = self.verify(src)
        self.assertNotEqual(result.returncode, 0)


if __name__ == "__main__":
    unittest.main()
