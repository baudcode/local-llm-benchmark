"""Tests of the Codex adapter that need no Codex program."""

import json
import shutil
import tempfile
import tomllib
import unittest
from pathlib import Path

from llm_bench.agents import codex
from llm_bench.agents.base import Limits
from llm_bench.models import AgentDef, ModelDef
from llm_bench.sandbox import Workspace
from tests.helpers import sandbox_works

FIXTURE = Path(__file__).parent / "fixtures" / "codex_rollout.jsonl"
LOCAL = ModelDef(name="local", base_url="http://127.0.0.1:8082/v1", model_id="local-12b")
HOSTED = ModelDef(name="hosted", base_url="https://gateway.example/v1", model_id="m", api_key_env="BENCH_TEST_KEY")


class ConfigTest(unittest.TestCase):
    """Text of the Codex ``config.toml``."""

    def test_local_model(self) -> None:
        config = tomllib.loads(codex.config_text(LOCAL, 32768))
        self.assertEqual(config["model"], "local-12b")
        self.assertEqual(config["model_context_window"], 32768)
        self.assertIs(config["allow_login_shell"], False)
        provider = config["model_providers"][config["model_provider"]]
        self.assertEqual(provider["base_url"], "http://127.0.0.1:8082/v1")
        self.assertEqual(provider["wire_api"], "responses")
        self.assertNotIn("env_key", provider)

    def test_reasoning_effort_is_set_only_when_the_definition_has_one(self) -> None:
        self.assertNotIn("model_reasoning_effort", tomllib.loads(codex.config_text(LOCAL, 32768)))
        model = ModelDef(name="m", base_url="http://h/v1", model_id="m", reasoning_effort="high")
        self.assertEqual(tomllib.loads(codex.config_text(model, 32768))["model_reasoning_effort"], "high")

    def test_api_key_variable(self) -> None:
        config = tomllib.loads(codex.config_text(HOSTED, 200000))
        provider = config["model_providers"][config["model_provider"]]
        self.assertEqual(provider["env_key"], "BENCH_TEST_KEY")


class ShellTest(unittest.TestCase):
    """Shell start file and command lines."""

    def test_profile_puts_the_task_python_first(self) -> None:
        space = Workspace(Path("/work"), Path("/task/tests/.venv"))
        text = codex.shell_profile(space)
        self.assertTrue(text.startswith('export PATH="/task/tests/.venv/bin:'))

    def test_exec_command(self) -> None:
        argv = codex.exec_argv(["/bin/codex"], Path("/work"), "do it")
        self.assertEqual(argv[:2], ["/bin/codex", "exec"])
        self.assertIn("--json", argv)
        self.assertIn("--dangerously-bypass-approvals-and-sandbox", argv)
        self.assertEqual(argv[-3:], ["-C", "/work", "do it"])

    def test_resume_command(self) -> None:
        argv = codex.resume_argv(["/bin/codex"], "write a.txt")
        self.assertEqual(argv[:3], ["/bin/codex", "exec", "resume"])
        self.assertEqual(argv[-2:], ["--last", "write a.txt"])

    def test_exec_command_attaches_task_image(self) -> None:
        argv = codex.exec_argv(["/bin/codex"], Path("/work"), "do it", ("spectra.png",))
        index = argv.index("--image")
        self.assertEqual(argv[index:index + 3], ["--image", "/work/spectra.png", "-C"])

    def test_prompt_names_the_answer_files(self) -> None:
        space = Workspace(Path("/work"), None, ("answer.json",))
        self.assertIn("answer.json", codex.first_prompt(space))
        self.assertIn("INSTRUCTION.md", codex.first_prompt(space))


class UsageTest(unittest.TestCase):
    """Counters from the session files of a Codex home."""

    def setUp(self) -> None:
        self.home = Path(tempfile.mkdtemp(prefix="bench-test-"))
        self.addCleanup(shutil.rmtree, self.home)

    def test_counts_each_response_one_time(self) -> None:
        day = self.home / "sessions" / "2026" / "12" / "04"
        day.mkdir(parents=True)
        shutil.copy(FIXTURE, day / "rollout-a.jsonl")
        self.assertEqual(FIXTURE.read_text().count('"token_count"'), 6)
        usage = codex.read_usage(self.home)
        self.assertEqual(usage.steps, 4)
        self.assertEqual(usage.tool_calls, 3)
        self.assertEqual(usage.prompt_tokens, 29840)
        self.assertEqual(usage.completion_tokens, 278)
        self.assertEqual(usage.max_prompt_tokens, 7651)
        self.assertEqual(usage.first_prompt_tokens, 7274)

    def test_home_without_session(self) -> None:
        usage = codex.read_usage(self.home)
        self.assertEqual(usage.steps, 0)


class Recorder:
    """Keeps the progress calls of an agent."""

    def __init__(self) -> None:
        self.events: list[tuple[str, str, bool]] = []

    def action(self, text: str, detail: str = "") -> None:
        self.events.append(("action", text, True))

    def outcome(self, text: str, ok: bool = True) -> None:
        self.events.append(("outcome", text, ok))

    def note(self, text: str, warn: bool = False) -> None:
        self.events.append(("note", text, not warn))


def started(command: str) -> dict[str, object]:
    return {"type": "item.started", "item": {"type": "command_execution", "command": command, "exit_code": None, "status": "in_progress"}}


def completed(command: str, exit_code: int) -> dict[str, object]:
    return {"type": "item.completed", "item": {"type": "command_execution", "command": command, "aggregated_output": "x", "exit_code": exit_code}}


class EventTest(unittest.TestCase):
    """Progress from the JSON events of ``codex exec``."""

    def test_command_without_the_shell_wrapper(self) -> None:
        self.assertEqual(codex.shell_text("/bin/zsh -c 'cat INSTRUCTION.md'"), "cat INSTRUCTION.md")
        self.assertEqual(codex.shell_text("/bin/zsh -lc 'ls | head -3'"), "ls | head -3")
        self.assertEqual(codex.shell_text("ls -la"), "ls -la")
        self.assertEqual(codex.shell_text("echo 'not closed"), "echo 'not closed")

    def test_command_start_and_end(self) -> None:
        self.assertEqual(codex.describe_event(started("/bin/zsh -c 'flutter test'")), codex.StreamEvent("action", "$ flutter test"))
        self.assertEqual(codex.describe_event(completed("/bin/zsh -c 'flutter test'", 0)), codex.StreamEvent("outcome", "exit 0"))
        self.assertEqual(codex.describe_event(completed("/bin/zsh -c 'flutter test'", 1)), codex.StreamEvent("outcome", "exit 1", ok=False))

    def test_messages_and_errors(self) -> None:
        message = {"type": "item.completed", "item": {"type": "agent_message", "text": "I will read the file.\n\nThen I will edit it."}}
        error = {"type": "item.completed", "item": {"type": "error", "message": "Model metadata not found.\nMore text"}}
        failed = {"type": "turn.failed", "error": {"message": "stream error"}}
        self.assertEqual(codex.describe_event(message), codex.StreamEvent("note", "message: I will read the file. Then I will edit it."))
        self.assertEqual(codex.describe_event(error), codex.StreamEvent("note", "Codex: Model metadata not found.", ok=False))
        self.assertEqual(codex.describe_event(failed), codex.StreamEvent("note", "Codex turn failed: stream error", ok=False))

    def test_turn_end_has_the_token_counts(self) -> None:
        event = {"type": "turn.completed", "usage": {"input_tokens": 90963, "output_tokens": 2283}}
        self.assertEqual(codex.describe_event(event), codex.StreamEvent("note", "turn complete · 90,963 input tokens · 2,283 output tokens"))

    def test_events_without_progress(self) -> None:
        for event in ({"type": "thread.started"}, {"type": "turn.started"}, {"type": "item.completed", "item": {"type": "reasoning", "text": "x"}}):
            self.assertIsNone(codex.describe_event(event))

    def test_other_item_types_show_their_name(self) -> None:
        event = {"type": "item.started", "item": {"type": "file_change", "status": "in_progress"}}
        self.assertEqual(codex.describe_event(event), codex.StreamEvent("action", "file change"))


@unittest.skipUnless(sandbox_works(), "needs a working controller sandbox")
class FakeCodexTest(unittest.TestCase):
    """The adapter with a program that writes the events and the session file of a short Codex run."""

    def setUp(self) -> None:
        self.root = Path(tempfile.mkdtemp(prefix="bench-test-")).resolve()
        self.addCleanup(shutil.rmtree, self.root)
        (self.root / "work").mkdir()
        shutil.copy(FIXTURE, self.root / "work" / "rollout.jsonl")
        events = [
            {"type": "thread.started"},
            started("/bin/zsh -c 'echo 42 > answer.txt'"),
            completed("/bin/zsh -c 'echo 42 > answer.txt'", 0),
            {"type": "turn.completed", "usage": {"input_tokens": 10, "output_tokens": 2}},
        ]
        script = ["#!/bin/bash", 'if [ "$1" = "--version" ]; then echo "codex-cli 9.9.9"; exit 0; fi']
        script += [f"echo {json.dumps(json.dumps(events[0]))}", f"echo {json.dumps(json.dumps(events[1]))}", "echo 42 > answer.txt"]
        script += [f"echo {json.dumps(json.dumps(event))}" for event in events[2:]]
        script += ['mkdir -p "$CODEX_HOME/sessions/2026/12/05"', 'cp rollout.jsonl "$CODEX_HOME/sessions/2026/12/05/rollout-a.jsonl"']
        self.program = self.root / "codex"
        self.program.write_text("\n".join(script) + "\n")
        self.program.chmod(0o755)
        self.space = Workspace(self.root / "work", None, ("answer.txt",))
        self.agent = codex.CodexAgent(AgentDef(name="codex", kind="codex", command=str(self.program)))

    def test_run_streams_the_events_and_counts_the_session(self) -> None:
        recorder = Recorder()
        transcript = self.root / "transcript.jsonl"
        stats = self.agent.run(self.space, LOCAL, Limits(max_steps=80, max_minutes=1, context_tokens=32768), transcript, recorder)
        self.assertEqual(self.agent.version(), "9.9.9")
        self.assertEqual((self.space.workdir / "answer.txt").read_text().strip(), "42")
        self.assertEqual((stats.stop_reason, stats.steps, stats.prompt_tokens), ("finish", 4, 29840))
        self.assertIn(("action", "$ echo 42 > answer.txt", True), recorder.events)
        self.assertIn(("outcome", "exit 0", True), recorder.events)
        self.assertIn(("note", "turn complete · 10 input tokens · 2 output tokens", True), recorder.events)
        self.assertTrue(any(kind == "note" and "Codex home" in text for kind, text, _ in recorder.events))
        self.assertIn("token_usage_record", transcript.read_text())


if __name__ == "__main__":
    unittest.main()
