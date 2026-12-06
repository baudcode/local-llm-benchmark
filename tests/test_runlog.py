"""Tests of the progress output of a run."""

import io
import unittest

from llm_bench.agents.base import Limits
from llm_bench.runlog import RunLog, count
from llm_bench.term import Painter, strip


class Clock:
    """A clock that the test moves."""

    def __init__(self) -> None:
        self.now = 100.0

    def __call__(self) -> float:
        return self.now


class RunLogTest(unittest.TestCase):
    """Lines that show where a run is."""

    def setUp(self) -> None:
        self.out = io.StringIO()
        self.clock = Clock()
        self.log = RunLog(self.out, Painter(False), width=60, clock=self.clock)

    def lines(self) -> list[str]:
        return self.out.getvalue().splitlines()

    def test_header_names_the_model_the_agent_and_the_limits(self) -> None:
        self.log.header("tsundere-12b", "codex", "0.173.0", 20, Limits(max_steps=80, max_minutes=20, context_tokens=32768))
        text = self.out.getvalue()
        for part in ("tsundere-12b", "codex v0.173.0", "32,768", "20 runs", "20 min", "80 replies"):
            self.assertIn(part, text)

    def test_header_shows_the_reasoning_effort_when_the_model_has_one(self) -> None:
        limits = Limits(max_steps=80, max_minutes=20, context_tokens=32768)
        self.log.header("m", "codex", "1", 1, limits)
        self.assertNotIn("effort", self.out.getvalue())
        self.log.header("m", "codex", "1", 1, limits, "high")
        self.assertIn("reasoning effort high", self.out.getvalue())

    def test_count_uses_the_singular_for_one(self) -> None:
        self.assertEqual([count(1, "task"), count(3, "task"), count(1, "reply", "replies"), count(2, "reply", "replies")], ["1 task", "3 tasks", "1 reply", "2 replies"])

    def test_task_header_has_the_position(self) -> None:
        self.log.task(3, 20, "nan-fix", "training-debug")
        self.assertIn("[3/20] nan-fix · training-debug", self.out.getvalue())

    def test_info_lines_are_aligned(self) -> None:
        self.log.info("work folder", "/tmp/work")
        self.log.info("python", "system")
        first, second = self.lines()
        self.assertEqual(first.index("/tmp/work"), second.index("system"))

    def test_action_shows_the_time_since_the_task_started(self) -> None:
        self.log.task(1, 1, "t", "topic")
        self.clock.now += 65
        self.log.action("$ flutter test", "reply 4")
        self.clock.now += 2.5
        self.log.outcome("exit 1", ok=False)
        action, outcome = self.lines()[-2:]
        self.assertIn("01:05", action)
        self.assertIn("$ flutter test", action)
        self.assertIn("reply 4", action)
        self.assertIn("exit 1", outcome)
        self.assertIn("2.5 s", outcome)

    def test_long_command_with_more_lines_becomes_one_short_line(self) -> None:
        self.log.task(1, 1, "t", "topic")
        self.log.action("$ python - <<'EOF'\nimport json\n" + "print(1)\n" * 40)
        line = self.lines()[-1]
        self.assertLessEqual(len(line), 60)
        self.assertIn("$ python - <<'EOF' import json", line)
        self.assertTrue(line.endswith("…"))

    def test_quiet_keeps_only_results(self) -> None:
        log = RunLog(self.out, Painter(False), quiet=True, width=60, clock=self.clock)
        log.stage("Preflight")
        log.passed("sandbox")
        log.task(1, 1, "t", "topic")
        log.info("work folder", "/tmp/work")
        log.action("$ ls")
        log.outcome("exit 0")
        log.note("agent stopped")
        self.assertEqual(self.out.getvalue(), "")
        log.problem("no endpoint")
        log.result("t: PASS  checks 1/1", "pass")
        self.assertEqual(len(self.lines()), 2)

    def test_result_mark_and_color(self) -> None:
        log = RunLog(self.out, Painter(True), width=60, clock=self.clock)
        log.result("t: PASS", "pass")
        log.result("t: fail", "fail")
        log.result("t: INVALID (x)", "invalid")
        log.result("t: SKIPPED (y)", "skipped")
        passed, failed, invalid, skipped = self.lines()
        self.assertIn("\x1b[32", passed)
        self.assertIn("\x1b[31", failed)
        self.assertIn("\x1b[33", invalid)
        self.assertEqual([strip(line).split()[0] for line in (passed, failed, invalid, skipped)], ["✔", "✘", "!", "–"])


if __name__ == "__main__":
    unittest.main()
