import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock as progress
from llm_bench.agents.builtin import handle_reply
from llm_bench.sandbox import Workspace

from llm_bench.regex_grade import assess, read_answer, earned_points
from llm_bench.regex_cases import cases, WEIGHTS
from llm_bench.feedback import Feedback
from llm_bench.tasks import load_task
from llm_bench.sandbox import sandbox_problem
from llm_bench.report import tier_rows


class TestReferenceSolutions(unittest.TestCase):
    """For each kind, the reference solution must pass all public and hidden checks."""

    def test_reference_solutions_pass_all_checks(self):
        for kind in WEIGHTS:
            with self.subTest(kind=kind):
                if kind == "monitor" and sandbox_problem(True):
                    self.skipTest("sandbox unavailable")
                task = load_task(f"regex-{kind}")
                source = read_answer(kind, task.path / "solution")
                result, feedback_str = assess(kind, source, public=False)
                checks = result["checks"]
                self.assertTrue(
                    all(checks.values()),
                    f"Reference solution for {kind} failed checks: {checks}",
                )
                public_result, _ = assess(kind, source, public=True)
                self.assertTrue(all(public_result["checks"].values()))
                self.assertEqual(result["points"], 100)
                self.assertEqual(feedback_str, "")


class TestCaseIntegrity(unittest.TestCase):
    """Structural integrity of the case definitions."""

    def test_distinct_case_ids(self):
        for kind in WEIGHTS:
            with self.subTest(kind=kind):
                all_cases = cases(kind, public=True) + cases(kind, public=False)
                ids = [c["id"] for c in all_cases]
                self.assertEqual(
                    len(ids), len(set(ids)),
                    f"Duplicate case IDs in {kind}: {ids}",
                )

    def test_hidden_group_keys_match_weights(self):
        for kind in WEIGHTS:
            with self.subTest(kind=kind):
                hidden = cases(kind, public=False)
                groups = {c["group"] for c in hidden}
                self.assertEqual(
                    groups, set(WEIGHTS[kind].keys()),
                    f"Hidden groups for {kind} don't match WEIGHTS keys",
                )

    def test_public_total_54(self):
        total = 0
        for kind in WEIGHTS:
            total += len(cases(kind, public=True))
        self.assertEqual(total, 54)


class TestScoring(unittest.TestCase):
    """Scoring edge cases."""

    def test_invalid_bre_scores_zero(self):
        result, _ = assess("bre", "[")
        self.assertEqual(result["points"], 0)

    def test_invalid_python_raw_scores_zero(self):
        result, _ = assess("raw", r"[")
        self.assertEqual(result["points"], 0)

    def test_no_match_ere_scores_zero(self):
        result, _ = assess("ere", "xyzzy_no_match_99999")
        self.assertEqual(result["points"], 0)

    def test_captures_partial_3_of_7_gets_30(self):
        expected = {f"g{i}": f"val{i}" for i in range(7)}
        matching_keys = ["g0", "g1", "g2"]
        actual = {k: expected[k] for k in matching_keys}
        checks = [(False, actual, "")]
        points = earned_points("captures", [{"group": "valid", "expected": expected}], checks)
        self.assertEqual(points["valid"], 30)


class TestFeedbackWorkflow(unittest.TestCase):
    """Full Feedback lifecycle: wrong submissions, correct submission, finalize."""

    def test_feedback_full_lifecycle(self):
        kind = "bre"
        task = load_task(f"regex-{kind}")
        ref_source = read_answer(kind, task.path / "solution")

        with tempfile.TemporaryDirectory() as tmpdir:
            workdir = Path(tmpdir)
            pattern_file = workdir / "pattern.txt"

            fb = Feedback(kind)

            # First submission: wrong answer
            pattern_file.write_text("bad")
            done, text = fb.submit(workdir, final=True)
            self.assertFalse(done)
            self.assertIn("=", text)
            self.assertEqual(text.count("input="), 1)

            # Second submission: still wrong
            done2, text2 = fb.submit(workdir)
            self.assertFalse(done2)
            self.assertTrue(len(text2) > 0)

            # Write reference solution
            pattern_file.write_text(ref_source)
            done3, text3 = fb.submit(workdir)
            self.assertTrue(done3)

            # Finalize with reference result
            ref_result, _ = assess(kind, ref_source)
            ref_checks = ref_result["checks"]
            grade = SimpleNamespace(
                points=100,
                passed=True,
                checks=ref_checks,
                metrics={},
            )
            transcript = workdir / "r.jsonl"
            fb.finalize(workdir, grade, transcript)

            tiers = grade.metrics["tiers"]
            self.assertEqual(tiers["initial"], 0)
            self.assertEqual(tiers["first_repair"], 0)
            self.assertEqual(tiers["best"], 100)
            self.assertEqual(tiers["final"], 100)
            self.assertEqual(tiers["solved_at"], 3)
            self.assertEqual(tiers["submissions"], 3)

            # Check .submissions.json exists and is valid
            subs_file = workdir / "r.submissions.json"
            self.assertTrue(subs_file.exists())
            subs_data = json.loads(subs_file.read_text())
            self.assertIsInstance(subs_data, list)
            self.assertEqual(len(subs_data), 3)


    def test_explicit_final(self):
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            fb = Feedback("bre")
            (work / "pattern.txt").write_text("bad")
            self.assertFalse(fb.submit(work, final=True)[0])
            (work / "pattern.txt").write_text("good")
            self.assertTrue(fb.submit(work, final=True)[0])

    def test_final_only(self):
        record = {
            "stamp": "2024-01-01T00:00:00Z",
            "passed": True,
            "metrics": {
                "tiers": {
                    "final": 100,
                    "submissions": 2,
                    "solved_at": None
                }
            }
        }
        self.assertIn("Final only", tier_rows([record])[4])


class TestNoSubmissions(unittest.TestCase):
    """Finalize with no submissions produces sensible defaults."""

    def test_no_submissions(self):
        kind = "bre"
        task = load_task(f"regex-{kind}")
        ref_source = read_answer(kind, task.path / "solution")
        ref_result, _ = assess(kind, ref_source)

        with tempfile.TemporaryDirectory() as tmpdir:
            workdir = Path(tmpdir)
            fb = Feedback(kind)
            grade = SimpleNamespace(
                points=ref_result["points"],
                passed=True,
                checks=ref_result["checks"],
                metrics={},
            )
            transcript = workdir / "r.jsonl"
            fb.finalize(workdir, grade, transcript)

            tiers = grade.metrics["tiers"]
            self.assertEqual(tiers["submissions"], 0)
            self.assertIsNone(tiers["initial"])
            self.assertIsNone(tiers["first_repair"])
            self.assertEqual(tiers["final"], ref_result["points"])


class TestRollbackOnTimeout(unittest.TestCase):
    """Regressions are detected when a perfect solution is rolled back."""

    def test_rollback_from_perfect_to_invalid(self):
        kind = "bre"
        task = load_task(f"regex-{kind}")
        ref_source = read_answer(kind, task.path / "solution")

        with tempfile.TemporaryDirectory() as tmpdir:
            workdir = Path(tmpdir)
            pattern_file = workdir / "pattern.txt"

            fb = Feedback(kind)

            # Submit correct solution
            pattern_file.write_text(ref_source)
            fb.submit(workdir)

            # Simulate timeout: overwrite with invalid
            pattern_file.write_text("[")

            # Finalize with zero-score result (timeout scenario)
            grade = SimpleNamespace(points=0, passed=False, checks={}, metrics={})
            transcript = workdir / "r.jsonl"
            fb.finalize(workdir, grade, transcript)

            tiers = grade.metrics["tiers"]
            self.assertGreater(tiers["best"], 0)
            self.assertEqual(tiers["final"], 0)
            self.assertGreater(tiers["lost"], 0)
            self.assertGreater(tiers["regressions"], 0)


    def test_report(self):
        record = {
            "metrics": {
                "tiers": {
                    "initial": 50,
                    "best": 100,
                    "final": 100,
                    "submissions": 2,
                    "solved_at": 2,
                }
            },
            "task": "regex-ere",
            "stamp": "stamp",
        }
        markdown = "\n".join(tier_rows([record]))
        self.assertIn("First repair", markdown)
        self.assertIn("50", markdown)
        self.assertIn("100", markdown)
        invalid = {"metrics": {}, "task": "bad", "stamp": "x"}
        self.assertEqual(tier_rows([invalid]), [])


class TestRegexIntegration(unittest.TestCase):

    def test_public_private_inputs_disjoint(self):
        for kind in WEIGHTS:
            public_inputs = {row['input'] for row in cases(kind, public=True)}
            private_inputs = {row['input'] for row in cases(kind, public=False)}
            self.assertEqual(
                public_inputs & private_inputs,
                set(),
                f"Overlap found for kind={kind}: {public_inputs & private_inputs}",
            )

    def test_handle_reply_rejects_bad_pattern(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            workdir = Path(tmpdir)
            space = Workspace(workdir)
            space.feedback = Feedback("bre")

            bad_file = workdir / "pattern.txt"
            bad_file.write_text("[invalid(")

            stats = SimpleNamespace(finish_rejections=0, tool_calls=0, cut_outputs=0)
            mock_progress = progress()
            messages = []

            tool_calls_first = [
                {
                    "id": "call_001",
                    "type": "function",
                    "function": {
                        "name": "finish",
                        "arguments": json.dumps({"summary": "try"}),
                    },
                }
            ]
            message_first = {
                "role": "assistant",
                "content": None,
                "tool_calls": tool_calls_first,
            }
            handle_reply(message_first, messages, space, stats, mock_progress, detail=False)

            tool_calls_second = [
                {
                    "id": "call_002",
                    "type": "function",
                    "function": {
                        "name": "finish",
                        "arguments": json.dumps({"summary": "final"}),
                    },
                }
            ]
            message_second = {
                "role": "assistant",
                "content": None,
                "tool_calls": tool_calls_second,
            }
            handle_reply(message_second, messages, space, stats, mock_progress, detail=False)

            self.assertEqual(stats.finish_rejections, 1)

            tool_messages = [m for m in messages if m.get("role") == "tool"]
            self.assertGreaterEqual(len(tool_messages), 2)

            first_content = tool_messages[0]["content"]
            self.assertIn("input=", first_content)


if __name__ == "__main__":
    unittest.main()
