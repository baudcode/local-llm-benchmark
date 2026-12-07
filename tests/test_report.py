"""Tests of the result table and the run validity rules."""

import json
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from llm_bench import paths, report, runs
from llm_bench.agents.base import RunStats

STATS = {"steps": 5, "tool_calls": 4, "prompt_tokens": 1000, "completion_tokens": 100, "api_errors": 0, "stop_reason": "finish", "seconds": 60.0}
OLD = {"task": "t1", "topic": "config", "model": "m", "stamp": "1", "passed": True, "invalid": "", "checks": {"a": True}, "agent_version": 6, "agent": STATS, "transcript": "t1-1.jsonl"}
NEW = {**OLD, "stamp": "2", "passed": False, "agent_name": "codex", "agent_version": "0.173.0", "transcript": "t1-2.jsonl"}
SKIP = {"task": "t1", "topic": "config", "model": "m", "stamp": "3", "skipped": "needs 9 tokens, the model has 8", "agent_name": "codex"}
TASK_TOML = 'topic = "config"\ntitle = "A task"\nhuman_minutes = 5\n'


class ReportTest(unittest.TestCase):
    """Result table of a model with records of two agents."""

    def setUp(self) -> None:
        root = Path(tempfile.mkdtemp(prefix="bench-test-"))
        self.addCleanup(shutil.rmtree, root)
        for name in ("t1", "t2"):
            (root / "tasks" / name).mkdir(parents=True)
            (root / "tasks" / name / "task.toml").write_text(TASK_TOML)
        self.out = root / "runs" / "m"
        self.out.mkdir(parents=True)
        for target in ("RUNS", "TASKS"):
            patch = mock.patch.object(paths, target, root / target.lower())
            patch.start()
            self.addCleanup(patch.stop)

    def write(self, *records: dict[str, object]) -> str:
        (self.out / "results.jsonl").write_text("".join(json.dumps(rec) + "\n" for rec in records))
        return report.report("m").read_text()

    def test_record_without_agent_name_is_builtin(self) -> None:
        self.assertEqual(report.agent_of(OLD), "builtin")
        self.assertEqual(report.agent_of(NEW), "codex")

    def test_agent_column(self) -> None:
        text = self.write(OLD, NEW)
        self.assertIn("| builtin v6 |", text)
        self.assertIn("| codex v0.173.0 |", text)

    def test_totals_are_separate_for_each_agent(self) -> None:
        text = self.write(OLD, NEW)
        self.assertIn("**Total, `builtin`:** 1 of 1 valid runs passed", text)
        self.assertIn("**Total, `codex`:** 0 of 1 valid runs passed", text)
        self.assertIn("| config | builtin | 1 | 1 |", text)
        self.assertIn("| config | codex | 0 | 1 |", text)

    def test_skip_applies_to_its_agent_only(self) -> None:
        text = self.write(OLD, SKIP)
        self.assertIn("| `t1` | config | SKIPPED |", text)
        self.assertIn("- `t1` (codex): needs 9 tokens", text)
        self.assertIn("| `t2` | config | not run |", text)

    def test_running_row_counts_reply_lines_only(self) -> None:
        lines = [{"step": 1, "usage": {"prompt_tokens": 10, "completion_tokens": 2}}, {"type": "item.completed"}, {"api_error": "x"}]
        (self.out / "t2-20261205-120000.jsonl").write_text("".join(json.dumps(line) + "\n" for line in lines))
        text = self.write(OLD)
        self.assertIn("| `t2` | | running | | 1 | 10 | 2 |", text)


    def test_scored_runs_rank_passing_mappings_only(self) -> None:
        text = self.write({**OLD, "score": 96}, {**NEW, "score": 50},
                          {**NEW, "stamp": "3", "score": 72, "passed": True})
        scores = text.split("## Scored runs", 1)[1]
        self.assertLess(scores.index("| 72 |"), scores.index("| 96 |"))
        self.assertNotIn("| 50 |", scores)


class InvalidTest(unittest.TestCase):
    """Rules that say when a run does not measure the model."""

    def test_valid_run(self) -> None:
        self.assertEqual(runs.invalid_reason(RunStats(steps=3, stop_reason="finish", max_prompt_tokens=100), 0, 1000), "")

    def test_agent_error(self) -> None:
        self.assertIn("agent program", runs.invalid_reason(RunStats(steps=3, stop_reason="agent_error"), 1, 1000))

    def test_no_reply(self) -> None:
        self.assertIn("no reply", runs.invalid_reason(RunStats(steps=0, stop_reason="finish"), 1, 1000))


if __name__ == "__main__":
    unittest.main()
