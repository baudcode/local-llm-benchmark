"""Test of a complete batch: preflight, one task with the built-in agent, grade, records and progress output."""

import io
import json
import shlex
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from llm_bench import paths
from llm_bench.agents.base import Limits, RunStats
from llm_bench.agents.builtin import BuiltinAgent
from llm_bench.agents.codex import CodexAgent
from llm_bench.budget import Budget
from llm_bench.models import AgentDef
from llm_bench.runlog import RunLog
from llm_bench.runs import run_batch
from llm_bench.tasks import check, load_task
from llm_bench.term import Painter
from tests.helpers import Endpoint, sandbox_works, tool_reply

TASK_TOML = 'topic = "demo"\ntitle = "Write 42"\nhuman_minutes = 1\ngrade_timeout_s = 30\noutputs = ["answer.txt"]\n'
PREFLIGHT = tool_reply("bash", {"command": "echo ok"}, 100)
SOLVE = [tool_reply("bash", {"command": "echo 42 > answer.txt"}, 700), tool_reply("finish", {}, 900)]


@unittest.skipUnless(sandbox_works(), "needs a working controller sandbox")
class RunBatchTest(unittest.TestCase):
    """A batch with a local endpoint that gives fixed replies."""

    def setUp(self) -> None:
        self.root = Path(tempfile.mkdtemp(prefix="bench-test-")).resolve()
        self.addCleanup(shutil.rmtree, self.root)
        task = self.root / "tasks" / "mini"
        for folder in ("workspace", "tests", "solution"):
            (task / folder).mkdir(parents=True)
        (task / "task.toml").write_text(TASK_TOML)
        (task / "instruction.md").write_text("Write 42 to answer.txt.\n")
        (task / "workspace" / "notes.txt").write_text("start file\n")
        (task / "tests" / "grade.sh").write_text('grep -q 42 "$1/answer.txt"\n')
        for name, folder in (("TASKS", "tasks"), ("RUNS", "runs"), ("WORK_ROOT", "cache")):
            patch = mock.patch.object(paths, name, self.root / folder)
            patch.start()
            self.addCleanup(patch.stop)
        self.agent = BuiltinAgent(AgentDef(name="builtin", kind="builtin"))
        self.out = io.StringIO()

    def batch(self, replies: list[dict[str, object]], context_tokens: int, quiet: bool = False, *, task_id: str = "mini") -> int:
        endpoint = Endpoint(replies, context_tokens)
        self.addCleanup(endpoint.close)
        log = RunLog(self.out, Painter(False), quiet, width=200)
        return run_batch([load_task(task_id)], endpoint.model, self.agent, Budget(max_minutes=10, max_steps=40), log)

    def test_progress_shows_each_stage_of_a_run(self) -> None:
        self.assertEqual(self.batch([PREFLIGHT, *SOLVE], 32768), 0)
        text = self.out.getvalue()
        work = next(line for line in text.splitlines() if "work folder" in line).split()[-1]
        self.assertEqual((Path(work) / "answer.txt").read_text().strip(), "42")
        expected = [
            "llm-bench run · model fake · agent builtin v7 · context 32,768 tokens",
            "1 run · limits for each run: 10 min, 40 replies",
            "▸ Preflight",
            "✔ agent and endpoint",
            "✔ agent overhead:",
            "✔ sandbox and task Python: 1 task",
            "▸ [1/1] mini · demo",
            "context        needs ",
            "work folder    " + str(self.root / "cache" / "fake" / "mini"),
            "transcript     " + str(self.root / "runs" / "fake" / "mini-"),
            "python         no task environment",
            "answer files   answer.txt",
            "budget         10 min, 40 replies",
            "· agent builtin started",
            "$ echo 42 > answer.txt  reply 1 · prompt 700 tokens",
            "↳ exit 0 · ",
            "finish  reply 2 · prompt 900 tokens",
            "↳ finished · ",
            "· agent stopped: finish · 2 replies · 1,600 prompt tokens · 20 completion tokens",
            "· grading with tests/grade.sh, limit 30 s",
            "✔ mini: PASS  checks 0/0  steps 2",
            "passed 1 of 1 valid runs, 0 not valid",
        ]
        position = 0
        for part in expected:
            found = text.find(part, position)
            self.assertNotEqual(found, -1, f"not found after position {position}: {part}\n{text}")
            position = found
        record = json.loads((self.root / "runs" / "fake" / "results.jsonl").read_text())
        self.assertEqual((record["agent_name"], record["passed"], record["invalid"]), ("builtin", True, ""))
        self.assertRegex(record["batch"], r"^\d{8}-\d{6}$")
        self.assertEqual((record["config_digest"], record["max_minutes"], record["max_steps"]), ("", 10, 40))
        self.assertEqual((record["time_limit_minutes"], record["token_limit"], record["time_factor"], record["tokens_per_minute"]), (10, None, None, 0))
        self.assertGreater(record["agent_overhead_tokens"], 0)

    def test_codex_receives_and_records_only_its_effective_limits(self) -> None:
        endpoint = Endpoint([], 32768)
        self.addCleanup(endpoint.close)
        agent = mock.Mock(spec=CodexAgent, name="codex")
        agent.name = "codex"
        agent.version.return_value = "test"
        agent.overhead_tokens.return_value = (100, True)

        def finish(space, model, limits, transcript, log):
            (space.workdir / "answer.txt").write_text("42")
            return RunStats(steps=1, stop_reason="finish")

        agent.run.side_effect = finish
        log = RunLog(self.out, Painter(False), True, width=200)
        budget = Budget(max_minutes=10, max_steps=40, tokens_per_minute=1000)
        with mock.patch("llm_bench.runs.preflight", return_value=[]):
            self.assertEqual(run_batch([load_task("mini")], endpoint.model, agent, budget, log), 0)
        self.assertEqual(agent.run.call_args.args[2], Limits(max_steps=None, max_minutes=10, context_tokens=32768, max_tokens=None))
        record = json.loads((paths.RUNS / "fake/results.jsonl").read_text())
        self.assertTrue(record["passed"])
        self.assertEqual((record["max_steps"], record["token_limit"], record["tokens_per_minute"]), (None, None, 0))

    def test_skip_record_has_the_batch_of_the_command(self) -> None:
        endpoint = Endpoint([PREFLIGHT], 1000)
        self.addCleanup(endpoint.close)
        self.assertEqual(run_batch([load_task("mini")], endpoint.model, self.agent, Budget(max_minutes=10, max_steps=40), RunLog(self.out, Painter(False), True, width=200), "abc123"), 0)
        record = json.loads((self.root / "runs" / "fake" / "results.jsonl").read_text())
        self.assertIn("skipped", record)
        self.assertRegex(record["batch"], r"^\d{8}-\d{6}$")
        self.assertEqual(record["config_digest"], "abc123")

    def test_task_that_does_not_fit_is_skipped_with_a_reason(self) -> None:
        self.assertEqual(self.batch([PREFLIGHT], 1000), 0)
        text = self.out.getvalue()
        self.assertIn("– mini: SKIPPED (needs ", text)
        self.assertIn("the model has 1,000)", text)
        self.assertNotIn("work folder", text)

    def test_unavailable_task_skips_preflight_and_records_the_reason(self) -> None:
        task_file = self.root / "tasks" / "mini" / "task.toml"
        task_file.write_text(TASK_TOML + 'skip_reason = "dataset download blocked"\n')
        with mock.patch("llm_bench.runs.server_context") as context, mock.patch("llm_bench.runs.preflight") as preflight:
            self.assertEqual(self.batch([], 0), 0)
        context.assert_not_called()
        preflight.assert_not_called()
        record = json.loads((self.root / "runs" / "fake" / "results.jsonl").read_text())
        self.assertEqual((record["skip_kind"], record["skipped"]), ("unavailable", "dataset download blocked"))
        self.assertFalse((self.root / "cache" / "fake").exists())

    def test_quiet_shows_the_header_the_result_and_the_summary(self) -> None:
        self.assertEqual(self.batch([PREFLIGHT, *SOLVE], 32768, quiet=True), 0)
        lines = self.out.getvalue().splitlines()
        self.assertEqual(len(lines), 4)
        self.assertIn("mini: PASS", lines[2])

    def test_preflight_problem_stops_the_batch(self) -> None:
        no_tool = {"choices": [{"message": {"role": "assistant", "content": "hello"}}], "usage": {}}
        self.assertEqual(self.batch([no_tool], 32768), 2)
        text = self.out.getvalue()
        self.assertIn("✘ endpoint: the model did not answer a tool-call request with a tool call", text)
        self.assertIn("preflight failed, no run started", text)
        self.assertNotIn("[1/1]", text)

    def test_check_then_run_with_optional_case_generation_environment(self) -> None:
        task_dir = paths.TASKS / "nan-analysis"
        shutil.copytree(paths.ROOT / "tasks" / task_dir.name, task_dir, ignore=shutil.ignore_patterns(".venv"))
        task = load_task(task_dir.name)
        self.assertTrue((task_dir / "tests/cases_src/pyproject.toml").is_file())
        self.assertTrue((task_dir / "tests/cases_src/uv.lock").is_file())
        self.assertTrue(check(task))
        self.assertFalse((task_dir / "tests/.venv").exists())
        self.assertFalse((task_dir / "tests/cases_src/.venv").exists())

        answers = (task_dir / "solution/answers.json").read_text()
        solve = tool_reply("bash", {"command": f"printf %s {shlex.quote(answers)} > answers.json"}, 700)
        self.assertEqual(self.batch([PREFLIGHT, solve, SOLVE[-1]], 32768, task_id=task.id), 0)
        self.assertIn("✔ nan-analysis: PASS", self.out.getvalue())
        record = json.loads((paths.RUNS / "fake/results.jsonl").read_text())
        self.assertEqual((record["passed"], record["invalid"]), (True, ""))
        self.assertFalse((task_dir / "tests/cases_src/.venv").exists())

    def test_missing_required_grader_environment_stops_the_batch(self) -> None:
        task_dir = paths.TASKS / "nan-fix"
        shutil.copytree(paths.ROOT / "tasks" / task_dir.name, task_dir, ignore=shutil.ignore_patterns(".venv"))
        self.assertTrue((task_dir / "tests/pyproject.toml").is_file())
        self.assertFalse((task_dir / "tests/.venv").exists())

        self.assertEqual(self.batch([PREFLIGHT], 32768, task_id=task_dir.name), 2)
        text = self.out.getvalue()
        self.assertIn("✘ nan-fix: the grader environment does not exist. Run `llm-bench check nan-fix` first.", text)
        self.assertIn("preflight failed, no run started", text)
        self.assertFalse((paths.RUNS / "fake/results.jsonl").exists())


if __name__ == "__main__":
    unittest.main()
