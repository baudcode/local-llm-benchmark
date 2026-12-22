"""Tests of the result page of a config and of the leaderboard."""

import json
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from llm_bench import leaderboard, paths
from llm_bench.experiments import load_experiment
from llm_bench.models import DefinitionError

TASKS = {"t1": "config", "t2": "sql"}
FOLDERS = {"RUNS": "runs", "TASKS": "tasks", "CONFIGS": "config", "RESULT_PAGES": "docs/results", "LEADERBOARD": "docs/leaderboard.md", "MODELS_FILE": "models.toml"}


def record(task: str, passed: bool = True, invalid: str = "", seconds: float = 60.0, stamp: str = "20261205-120000", effort: str = "") -> dict[str, object]:
    """Build a result record of one run."""
    stats = {"steps": 4, "prompt_tokens": 1000, "completion_tokens": 100, "max_prompt_tokens": 500, "stop_reason": "finish", "seconds": seconds}
    record = {"task": task, "topic": TASKS[task], "model": "m", "stamp": stamp, "passed": passed, "invalid": invalid, "checks": {"a": passed, "b": True}}
    return record | {"reasoning_effort": effort, "agent_name": "codex", "agent_version": "0.1", "agent": stats}


def tagged(rec: dict[str, object], batch: str, digest: str) -> dict[str, object]:
    """Add the batch fields that `run` writes to a record."""
    return rec | {"batch": batch, "config_digest": digest, "max_minutes": 20.0, "max_steps": 80, "agent_overhead_tokens": 1234}


class LeaderboardTest(unittest.TestCase):
    """Published results of configs with two tasks of 5 human minutes each."""

    def setUp(self) -> None:
        self.root = Path(tempfile.mkdtemp(prefix="bench-test-"))
        self.addCleanup(shutil.rmtree, self.root)
        for name, topic in TASKS.items():
            (self.root / "tasks" / name).mkdir(parents=True)
            (self.root / "tasks" / name / "task.toml").write_text(f'topic = "{topic}"\ntitle = "A task"\nhuman_minutes = 5\n')
        (self.root / "config").mkdir()
        for target, folder in FOLDERS.items():
            patch = mock.patch.object(paths, target, self.root / folder)
            patch.start()
            self.addCleanup(patch.stop)

    def publish(self, name: str, *records: dict[str, object], run: str = "") -> leaderboard.Summary:
        config = self.root / "config" / f"{name}.toml"
        config.write_text(f'{run}[models.{name}]\nbase_url = "http://127.0.0.1:8082/v1"\n')
        (self.root / "runs" / name).mkdir(parents=True, exist_ok=True)
        (self.root / "runs" / name / "results.jsonl").write_text("".join(json.dumps(rec) + "\n" for rec in records))
        leaderboard.publish(config)
        return leaderboard.read_summary(paths.RESULT_PAGES / f"{name}.md")

    def test_score_and_agent_time_of_one_pass_and_one_fail(self) -> None:
        summary = self.publish("m", record("t1", seconds=60.0), record("t2", passed=False, seconds=30.0))
        self.assertEqual((summary.score, summary.passed_runs, summary.valid_runs, summary.tasks), (0.5, 1, 2, 2))
        self.assertEqual(summary.agent_seconds, 90.0)
        self.assertEqual((summary.agent, summary.reasoning_effort, summary.run_date), ("codex v0.1", "default", "2026-12-05"))
        page = (paths.RESULT_PAGES / "m.md").read_text()
        self.assertIn("| `t1` | config | PASS | 1 of 1 | 60 | 4 |", page)
        self.assertIn("| `t2` | sql | fail | 0 of 1 | 30 | 4 |", page)
        self.assertIn("../../config/m.toml", page)
        self.assertNotIn("127.0.0.1", page)

    def test_private_skip_reason_blocks_page(self):
        skip = {"task": "t2", "skipped": "/home/example/data missing", "skip_kind": "unavailable"}
        with self.assertRaisesRegex(DefinitionError, "Privacy check failed"):
            self.publish("m", record("t1"), skip)
        self.assertFalse((paths.RESULT_PAGES / "m.md").exists())

    def test_task_without_valid_run_counts_as_zero(self) -> None:
        skip = {"task": "t2", "topic": "sql", "model": "m", "stamp": "20261205-120001", "skipped": "needs 9 tokens, the model has 8", "agent_name": "codex"}
        summary = self.publish("m", record("t1"), skip)
        self.assertEqual((summary.score, summary.skipped_tasks, summary.valid_runs), (0.5, 1, 1))
        self.assertIn("| `t2` | sql | SKIPPED |", (paths.RESULT_PAGES / "m.md").read_text())

    def test_invalid_run_is_not_in_the_score(self) -> None:
        summary = self.publish("m", record("t1"), record("t2", passed=False, invalid="the endpoint returned errors"))
        self.assertEqual((summary.score, summary.invalid_runs, summary.valid_runs), (0.5, 1, 1))
        self.assertIn("| `t2` | sql | INVALID |", (paths.RESULT_PAGES / "m.md").read_text())

    def test_availability_skip_is_outside_the_score(self) -> None:
        skip = {"task": "t2", "skipped": "dataset unavailable", "skip_kind": "unavailable"}
        summary = self.publish("m", record("t1"), skip)
        self.assertEqual((summary.score, summary.skipped_tasks, summary.valid_runs), (1.0, 1, 1))
        page = (paths.RESULT_PAGES / "m.md").read_text()
        self.assertIn("| `t2` | sql | SKIPPED |", page)
        self.assertIn("- `t2`: dataset unavailable", page)

    def test_more_runs_of_a_task_give_its_pass_rate(self) -> None:
        summary = self.publish("m", record("t1", seconds=40.0), record("t1", passed=False, seconds=80.0), record("t2"), record("t2"), run="[run]\nruns = 2\n")
        self.assertEqual((summary.score, summary.passed_runs, summary.valid_runs), (0.75, 3, 4))
        self.assertIn("| `t1` | config | partial | 1 of 2 | 60 |", (paths.RESULT_PAGES / "m.md").read_text())

    def test_token_rates_use_total_measured_time_from_valid_runs(self) -> None:
        first = record("t1", seconds=10.0)
        second = record("t1", seconds=20.0)
        invalid = record("t2", invalid="endpoint error", seconds=1.0)
        untimed = record("t2", seconds=30.0)
        first["agent"].update(prefill_tokens=100, prefill_ms=1000, decode_tokens=20, decode_ms=1000)
        second["agent"].update(prefill_tokens=800, prefill_ms=2000, decode_tokens=70, decode_ms=2000)
        invalid["agent"].update(prefill_tokens=900, prefill_ms=100, decode_tokens=90, decode_ms=100)
        summary = self.publish("m", first, second, untimed, invalid, run="[run]\nruns = 2\n")
        self.assertAlmostEqual(summary.output_tps, 5.0)
        self.assertEqual((summary.decode_tps, summary.prefill_tps), (30.0, 300.0))
        self.assertIn("| 5.0 | 30.0 | 300.0 |", paths.LEADERBOARD.read_text())

    def test_only_the_tasks_of_the_config_count(self) -> None:
        summary = self.publish("m", record("t1"), record("t2", passed=False), run='[run]\ntasks = "t1"\n')
        self.assertEqual((summary.score, summary.tasks, summary.valid_runs), (1.0, 1, 1))
        self.assertNotIn("`t2`", (paths.RESULT_PAGES / "m.md").read_text())

    def test_description_cannot_end_the_summary_comment(self) -> None:
        summary = self.publish("m", record("t1"), record("t2"), run='[run]\ndescription = "a --> b"\n')
        self.assertEqual(summary.description, "a --> b")
        self.assertEqual((paths.RESULT_PAGES / "m.md").read_text().split("\n", 1)[0].count("-->"), 1)

    def digest(self, name: str = "m", run: str = "") -> str:
        config = self.root / "config" / f"{name}.toml"
        config.write_text(f'{run}[models.{name}]\nbase_url = "http://127.0.0.1:8082/v1"\n')
        return load_experiment(config).digest

    def test_records_without_batch_are_published_as_not_verified(self) -> None:
        summary = self.publish("m", record("t1"), record("t2"))
        self.assertEqual((summary.batch, summary.agent_overhead_tokens), ("", 0))
        self.assertIn("| Batch | not recorded.", (paths.RESULT_PAGES / "m.md").read_text())
        board = paths.LEADERBOARD.read_text()
        self.assertIn("| 2026-12-05 \\* |", board)
        self.assertIn("\\* These runs are from before a record stored its batch", board)

    def test_only_the_newest_batch_of_the_config_counts(self) -> None:
        digest = self.digest()
        old = [tagged(record(task, passed=False), "20261205-100000", digest) for task in TASKS]
        new = [tagged(record(task, stamp="20261206-110000"), "20261206-110000", digest) for task in TASKS]
        summary = self.publish("m", record("t1", passed=False), *old, *new)
        self.assertEqual((summary.score, summary.valid_runs, summary.batch, summary.agent_overhead_tokens), (1.0, 2, "20261206-110000", 1234))
        page = (paths.RESULT_PAGES / "m.md").read_text()
        self.assertIn("| Batch | `20261206-110000` |", page)
        self.assertIn("| Agent overhead | 1,234 tokens |", page)
        self.assertNotIn("\\*", paths.LEADERBOARD.read_text())

    def test_batch_option_selects_an_older_batch(self) -> None:
        digest = self.digest()
        old = [tagged(record(task, passed=False), "20261205-100000", digest) for task in TASKS]
        new = [tagged(record(task), "20261206-110000", digest) for task in TASKS]
        self.publish("m", *old, *new)
        leaderboard.publish(self.root / "config" / "m.toml", "20261205-100000")
        summary = leaderboard.read_summary(paths.RESULT_PAGES / "m.md")
        self.assertEqual((summary.score, summary.batch), (0.0, "20261205-100000"))
        with self.assertRaisesRegex(DefinitionError, "no batch 20261201-000000 with the settings of the config. Batches with these settings: 20261205-100000, 20261206-110000"):
            leaderboard.publish(self.root / "config" / "m.toml", "20261201-000000")

    def test_batch_with_other_settings_is_not_published(self) -> None:
        other = self.digest(run="[run]\nmax_minutes = 60\n")
        with self.assertRaisesRegex(DefinitionError, r"no batch with the settings of the config. Its batches \(20261206-110000\) had other settings"):
            self.publish("m", *[tagged(record(task), "20261206-110000", other) for task in TASKS])

    def test_batch_that_stopped_early_shows_the_missing_task(self) -> None:
        summary = self.publish("m", tagged(record("t1"), "20261206-110000", self.digest()))
        self.assertEqual(summary.score, 0.5)
        self.assertIn("| `t2` | sql | not run |", (paths.RESULT_PAGES / "m.md").read_text())

    def test_agent_version_of_the_config_must_agree_with_the_runs(self) -> None:
        with self.assertRaisesRegex(DefinitionError, "runs with the agent version 0.1, but the config needs version 0.2"):
            self.publish("m", record("t1"), record("t2"), run='[run]\nagent_version = "0.2"\n')
        self.publish("m", record("t1"), record("t2"), run='[run]\nagent_version = "0.1"\n')

    def test_leaderboard_has_the_best_score_first(self) -> None:
        self.publish("half", record("t1"), record("t2", passed=False))
        self.publish("full", record("t1"), record("t2"))
        rows = [line for line in paths.LEADERBOARD.read_text().splitlines() if line.startswith(("| 1 |", "| 2 |"))]
        self.assertIn("[`full`](../config/full.toml)", rows[0])
        self.assertIn("[results](results/full.md)", rows[0])
        self.assertIn("[`half`](../config/half.toml)", rows[1])

    def test_publish_without_config_writes_the_leaderboard_again(self) -> None:
        self.publish("alpha", record("t1"), record("t2"))
        self.publish("beta", record("t1", seconds=30.0), record("t2", seconds=30.0))
        page = paths.RESULT_PAGES / "beta.md"
        first, rest = page.read_text().split("\n", 1)
        summary = json.loads(first[len(leaderboard.SUMMARY_START) : -len(leaderboard.SUMMARY_END)])
        summary["speedup"] = 10.0
        for field in ("output_tps", "decode_tps", "prefill_tps"):
            del summary[field]
        page.write_text(f"{leaderboard.SUMMARY_START}{json.dumps(summary)}{leaderboard.SUMMARY_END}\n{rest}")
        paths.LEADERBOARD.unlink()
        self.assertEqual(leaderboard.publish(None), [paths.LEADERBOARD])
        board = paths.LEADERBOARD.read_text()
        self.assertIn("| 1 | [`alpha`](../config/alpha.toml)", board)
        self.assertIn("| 2 | [`beta`](../config/beta.toml)", board)
        self.assertIn("| — | — | — |", board)
        for output in (board, page.read_text()):
            self.assertNotIn("Human estimate", output)
            self.assertNotIn("Speed-up", output)

    def test_page_without_summary_is_an_error(self) -> None:
        paths.RESULT_PAGES.mkdir(parents=True)
        (paths.RESULT_PAGES / "manual.md").write_text("# Results\n")
        with self.assertRaisesRegex(DefinitionError, "manual.md has no summary"):
            leaderboard.write_leaderboard()

    def test_config_must_be_in_the_config_folder(self) -> None:
        other = self.root / "m.toml"
        other.write_text('[models.m]\nbase_url = "http://127.0.0.1:8082/v1"\n')
        with self.assertRaisesRegex(DefinitionError, "publish needs a config in"):
            leaderboard.publish(other)

    def test_config_without_records_is_an_error(self) -> None:
        config = self.root / "config" / "m.toml"
        config.write_text('[models.m]\nbase_url = "http://127.0.0.1:8082/v1"\n')
        with self.assertRaisesRegex(DefinitionError, "Run the config first"):
            leaderboard.publish(config)

    def test_records_of_a_different_reasoning_level_are_an_error(self) -> None:
        with self.assertRaisesRegex(DefinitionError, "reasoning level high"):
            self.publish("m", record("t1", effort="high"))


if __name__ == "__main__":
    unittest.main()
