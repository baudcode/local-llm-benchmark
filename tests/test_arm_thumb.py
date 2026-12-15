import tempfile
import unittest
from pathlib import Path

from llm_bench.tasks import load_task, grade, prepare

task = load_task("arm-thumb-loop")


@unittest.skipUnless((task.path / "tests" / ".venv").exists(), "no venv")
class TestUdivmod(unittest.TestCase):
    def test_grades(self):
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp) / "work"
            prepare(task, work)
            div = work / "div.S"
            starter = "udivmod:"
            oracle = (task.path / "solution" / "div.S").read_text()
            broken = oracle.replace("mvns r0, r0", "movs r0, #0")
            cases = [("muls r0,r1,r0", 0), ("mov r8,r0", 0), ("push {r0}", 0),
                     ("loop:\nb loop", 5), ("bx lr", None)]
            for body, points in cases:
                with self.subTest(body=body[:20]):
                    div.write_text(starter + "\n" + body + "\n")
                    res = grade(task, work)
                    self.assertIsNone(res.score)
                    if points is not None:
                        self.assertEqual(res.points, points)
                    else:
                        self.assertTrue(15 <= res.points <= 59)
            with self.subTest(body="broken"):
                div.write_text(broken)
                res = grade(task, work)
                self.assertIsNone(res.score)
                self.assertTrue(55 <= res.points <= 60)
            div.write_text(oracle)
            self.assertEqual(grade(task, work).score, 98607)

    def test_hand_encoded_thumb_programs(self):
        import ast
        import subprocess

        def run(hex_program, inputs):
            source = (
                "import runner\n"
                "print(repr(runner.run(bytes.fromhex({!r}), {!r})))\n"
            ).format(hex_program.replace(" ", ""), inputs)
            completed = subprocess.run(
                [str(task.path / 'tests/.venv/bin/python'), '-B', '-c', source],
                cwd=task.path.parent / 'arm-thumb-udivmod' / 'workspace',
                check=True,
                capture_output=True,
                text=True,
            )
            return ast.literal_eval(completed.stdout.strip().splitlines()[-1])

        # cmp r0, #0 ; beq return ; movs r0, #1 ; bx lr
        self.assertEqual(
            run("00 28 00 d0 01 20 70 47", [(0, 3), (5, 7)]),
            [(0, 3, 5), (1, 7, 5)],
        )

        # bx lr alone: immediate return, 2 cycles
        self.assertEqual(run("70 47", [(0, 3)]), [(0, 3, 2)])

        # b .+2 (unconditional branch to the next instruction) ; bx lr -> 4 cycles
        self.assertEqual(run("ff e7 70 47", [(0, 3)]), [(0, 3, 4)])



class TestDivisionStages(unittest.TestCase):
    def test_stages(self):
        for name in ("arm-thumb-cases", "arm-thumb-align", "arm-thumb-loop"):
            with self.subTest(task=name):
                task = load_task(name)
                if not (task.path / "tests" / ".venv").exists():
                    self.skipTest("missing tests/.venv")
                with tempfile.TemporaryDirectory() as tmp:
                    work = Path(tmp) / "work"
                    prepare(task, work)
                    self.assertEqual(grade(task, work).points, 0)
                    oracle = (task.path / "solution" / "div.S").read_text()
                    (work / "div.S").write_text(oracle)
                    good = grade(task, work)
                    self.assertTrue(good.passed)
                    self.assertEqual(good.metrics["num_correct"], 510)
                    self.assertGreater(good.score, 0)
                    starter = (task.path / "workspace" / "div.S").read_text()
                    (work / "div.S").write_text(starter + "\nbx lr\n")
                    bad = grade(task, work)
                    self.assertFalse(bad.passed)
                    self.assertGreaterEqual(bad.points, 5)
                    self.assertLessEqual(bad.points, 60)
                    self.assertIsNone(bad.score)



if __name__ == "__main__":
    unittest.main()
