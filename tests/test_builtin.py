"""Tests of the built-in agent with a local endpoint that gives fixed replies."""

import dataclasses
import json
import shutil
import tempfile
import unittest
from pathlib import Path

from llm_bench.agents import builtin
from llm_bench.agents.base import Limits
from llm_bench.models import AgentDef
from llm_bench.sandbox import Workspace
from tests.helpers import Endpoint, tool_reply


class Recorder:
    """Keeps the progress calls of an agent."""

    def __init__(self) -> None:
        self.events: list[tuple[str, str, bool]] = []

    def action(self, text: str, detail: str = "") -> None:
        self.events.append(("action", f"{text} | {detail}", True))

    def outcome(self, text: str, ok: bool = True) -> None:
        self.events.append(("outcome", text, ok))

    def note(self, text: str, warn: bool = False) -> None:
        self.events.append(("note", text, not warn))


class DescribeTest(unittest.TestCase):
    """Short texts for the tool calls and their results."""

    def test_calls(self) -> None:
        self.assertEqual(builtin.describe_call("bash", {"command": "ls -la"}), "$ ls -la")
        self.assertEqual(builtin.describe_call("write_file", {"path": "a.py", "content": "12345"}), "write a.py (5 characters)")
        self.assertEqual(builtin.describe_call("edit_file", {"path": "a.py", "old_text": "x", "new_text": "y"}), "edit a.py")
        self.assertEqual(builtin.describe_call("finish", {}), "finish")

    def test_bash_results(self) -> None:
        self.assertEqual(builtin.describe_result("bash", "hello\n[exit code 0]"), ("exit 0", True))
        self.assertEqual(builtin.describe_result("bash", "Traceback\nValueError: bad\n\n[exit code 1]"), ("exit 1 · ValueError: bad", False))
        self.assertEqual(builtin.describe_result("bash", "partial\n[time limit of 120 s reached, command stopped]"), ("time limit of 120 s reached", False))

    def test_file_results(self) -> None:
        self.assertEqual(builtin.describe_result("write_file", "wrote 5 characters to a.py"), ("wrote 5 characters to a.py", True))
        self.assertEqual(builtin.describe_result("edit_file", "error: a.py is not a file"), ("error: a.py is not a file", False))


class ImageTest(unittest.TestCase):
    """Image path validation and history accounting."""

    def test_paths(self) -> None:
        with tempfile.TemporaryDirectory() as tmp, tempfile.TemporaryDirectory() as other:
            root = Path(tmp)
            (root / "ok.png").write_bytes(b"x")
            self.assertEqual(builtin._image_path(root, "ok.png"), (root / "ok.png").resolve())
            for name in ("missing.png", str(root / "ok.png"), "../outside.png"):
                with self.subTest(name=name), self.assertRaises(ValueError):
                    builtin._image_path(root, name)
            outside = Path(other) / "outside.png"
            outside.write_bytes(b"x")
            (root / "link.png").symlink_to(outside)
            with self.assertRaises(ValueError):
                builtin._image_path(root, "link.png")

    def test_history_excludes_base64(self) -> None:
        def message(payload: str) -> dict[str, object]:
            return {"role": "user", "content": [
                {"type": "text", "text": "look at this"},
                {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{payload}"}},
            ]}
        self.assertEqual(builtin.history_chars([message("AAAA")]), builtin.history_chars([message("BBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBB")]))


class RunTest(unittest.TestCase):
    """One agent run from the first reply to finish."""

    def setUp(self) -> None:
        self.root = Path(tempfile.mkdtemp(prefix="bench-test-"))
        self.addCleanup(shutil.rmtree, self.root)
        self.space = Workspace(self.root, None, ("answer.txt",))
        self.limits = Limits(max_steps=40, max_minutes=10, context_tokens=32768)

    def run_with(self, replies: list[dict[str, object]]) -> tuple[Recorder, builtin.RunStats]:
        endpoint = Endpoint(replies)
        self.addCleanup(endpoint.close)
        recorder = Recorder()
        agent = builtin.BuiltinAgent(AgentDef(name="builtin", kind="builtin"))
        stats = agent.run(self.space, endpoint.model, self.limits, self.root / "transcript.jsonl", recorder)
        return recorder, stats

    def test_request_has_the_reasoning_effort_only_when_the_definition_has_one(self) -> None:
        plain = Endpoint([tool_reply("finish", {}, 1)])
        self.addCleanup(plain.close)
        builtin.chat(plain.model, [{"role": "user", "content": "x"}])
        self.assertNotIn("reasoning_effort", plain.requests[0])
        effort = Endpoint([tool_reply("finish", {}, 1)])
        self.addCleanup(effort.close)
        builtin.chat(dataclasses.replace(effort.model, reasoning_effort="low"), [{"role": "user", "content": "x"}])
        self.assertEqual(effort.requests[0]["reasoning_effort"], "low")

    def test_token_limit_stops_the_run(self) -> None:
        self.limits = Limits(max_steps=None, max_minutes=10, context_tokens=32768, max_tokens=2200)
        echo = tool_reply("bash", {"command": "echo hi"}, 1000)
        recorder, stats = self.run_with([echo, echo, echo, tool_reply("finish", {}, 1000)])
        self.assertEqual((stats.stop_reason, stats.steps), ("token_limit", 3))
        self.assertTrue(stats.budget_warning)
        self.assertTrue(any(kind == "note" and "tokens are left" in text for kind, text, _ in recorder.events))

    def test_token_usage_warning_is_once_per_run_with_a_token_limit(self) -> None:
        write = tool_reply("write_file", {"path": "answer.txt", "content": "42"}, 1000)
        del write["usage"]
        finish = tool_reply("finish", {}, 900)
        finish["usage"]["completion_tokens"] = None
        for limit in (None, 2200):
            with self.subTest(limit=limit):
                self.limits = dataclasses.replace(self.limits, max_tokens=limit)
                recorder, stats = self.run_with([write, finish])
                self.assertEqual((stats.stop_reason, stats.prompt_tokens, stats.completion_tokens), ("finish", 900, 0))
                warnings = [event for event in recorder.events if "incomplete token usage" in event[1]]
                self.assertEqual(len(warnings), int(limit is not None))
                if warnings:
                    self.assertFalse(warnings[0][2])

    def test_without_a_reply_limit_the_run_continues(self) -> None:
        self.limits = Limits(max_steps=None, max_minutes=10, context_tokens=32768)
        echo = tool_reply("bash", {"command": "echo hi"}, 100)
        answer = tool_reply("write_file", {"path": "answer.txt", "content": "42"}, 100)
        _, stats = self.run_with([answer] + [echo] * 44 + [tool_reply("finish", {}, 100)])
        self.assertEqual((stats.stop_reason, stats.steps, stats.budget_warning), ("finish", 46, False))

    def test_budget_left_uses_the_larger_of_3_minutes_and_15_percent_of_the_time(self) -> None:
        limits = Limits(max_steps=None, max_minutes=60, context_tokens=32768)
        stats = builtin.RunStats()
        self.assertEqual(builtin.budget_left(limits, stats, 50 * 60), "")
        self.assertEqual(builtin.budget_left(limits, stats, 52 * 60), "8 minutes")
        short = Limits(max_steps=None, max_minutes=10, context_tokens=32768)
        self.assertEqual(builtin.budget_left(short, stats, 6 * 60), "")
        self.assertEqual(builtin.budget_left(short, stats, 7.5 * 60), "2 minutes")

    def test_token_warning_comes_before_one_large_prompt_can_pass_the_limit(self) -> None:
        limits = Limits(max_steps=None, max_minutes=60, context_tokens=32768, max_tokens=100000)
        stats = builtin.RunStats(prompt_tokens=60000, max_prompt_tokens=25000)
        self.assertEqual(builtin.budget_left(limits, stats, 60), "59 minutes or 40,000 tokens")
        self.assertEqual(builtin.budget_left(limits, builtin.RunStats(prompt_tokens=60000, max_prompt_tokens=10000), 60), "")

    def test_budget_left_names_each_limit_of_the_run(self) -> None:
        limits = Limits(max_steps=20, max_minutes=60, context_tokens=32768, max_tokens=10000)
        stats = builtin.RunStats(steps=12, prompt_tokens=8000, completion_tokens=600)
        self.assertEqual(builtin.budget_left(limits, stats, 60), "59 minutes or 8 replies or 1,400 tokens")
        warning = builtin.budget_warning(self.space, "8 minutes")
        self.assertEqual(warning, "Warning: approximately 8 minutes are left. The task needs these answer files: answer.txt. Save your result now, then call finish.")

    def test_progress_shows_each_tool_call_and_its_result(self) -> None:
        recorder, stats = self.run_with([tool_reply("write_file", {"path": "answer.txt", "content": "42"}, 700), tool_reply("finish", {}, 900)])
        self.assertEqual(stats.stop_reason, "finish")
        self.assertEqual((self.root / "answer.txt").read_text(), "42")
        self.assertEqual(
            recorder.events,
            [
                ("action", "write answer.txt (2 characters) | reply 1 · prompt 700 tokens", True),
                ("outcome", "wrote 2 characters to answer.txt", True),
                ("action", "finish | reply 2 · prompt 900 tokens", True),
                ("outcome", "finished", True),
            ],
        )

    def test_responses_round_trips_tool_calls_and_usage(self) -> None:
        replies = []
        for call_id, name, args in (
            ("call_1", "write_file", {"path": "answer.txt", "content": "42"}),
            ("call_2", "finish", {}),
        ):
            replies.append({
                "output": [{"type": "function_call", "id": f"fc_{call_id}", "call_id": call_id, "name": name, "arguments": json.dumps(args)}],
                "usage": {"input_tokens": 400, "output_tokens": 20},
            })
        endpoint = Endpoint(replies)
        self.addCleanup(endpoint.close)
        model = dataclasses.replace(endpoint.model, api="responses", reasoning_effort="low")
        agent = builtin.BuiltinAgent(AgentDef(name="builtin", kind="builtin"))
        stats = agent.run(self.space, model, self.limits, self.root / "transcript.jsonl", Recorder())

        self.assertEqual(stats.stop_reason, "finish")
        self.assertEqual((stats.prompt_tokens, stats.completion_tokens), (800, 40))
        self.assertEqual((self.root / "answer.txt").read_text(), "42")
        self.assertEqual(endpoint.requests[0]["reasoning"], {"effort": "low"})
        self.assertEqual(endpoint.requests[0]["tools"][0]["name"], "bash")
        call, result = endpoint.requests[1]["input"][-2:]
        self.assertEqual((call["type"], call["call_id"]), ("function_call", "call_1"))
        self.assertEqual(result, {"type": "function_call_output", "call_id": "call_1", "output": "wrote 2 characters to answer.txt"})

    def test_run_collects_server_timings_when_available(self) -> None:
        replies = [
            tool_reply("write_file", {"path": "answer.txt", "content": "42"}, 700)
            | {"timings": {"cache_n": 600, "prompt_n": 100, "prompt_ms": 200.0, "predicted_per_second": 40.0, "predicted_ms": 500.0}},
            tool_reply("finish", {}, 900) | {"timings": {"prompt_n": 10, "prompt_ms": "invalid", "predicted_per_second": 10.0, "predicted_ms": 1000.0}},
        ]
        _, stats = self.run_with(replies)
        self.assertEqual(stats.stop_reason, "finish")
        self.assertEqual((stats.prefill_tokens, stats.prefill_ms), (100, 200.0))
        self.assertEqual((stats.decode_tokens, stats.decode_ms), (30.0, 1500.0))

    def test_progress_shows_a_refused_finish_and_a_reply_without_a_tool_call(self) -> None:
        text_only = {"choices": [{"message": {"role": "assistant", "content": "I am done."}}], "usage": {"prompt_tokens": 500, "completion_tokens": 5}}
        replies = [tool_reply("finish", {}, 400), text_only, tool_reply("write_file", {"path": "answer.txt", "content": "1"}, 600), tool_reply("finish", {}, 700)]
        recorder, stats = self.run_with(replies)
        self.assertEqual(stats.finish_rejections, 1)
        self.assertIn(("outcome", "refused: these answer files do not exist: answer.txt", False), recorder.events)
        self.assertIn(("note", "reply 2 has no tool call: I am done.", False), recorder.events)


if __name__ == "__main__":
    unittest.main()
