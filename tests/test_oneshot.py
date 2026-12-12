"""Tests of the agent without tools, with a local endpoint that gives fixed replies."""

import shutil
import tempfile
import unittest
from pathlib import Path

from llm_bench.agents import get_agent, oneshot
from llm_bench.agents.base import Limits
from llm_bench.models import AgentDef
from llm_bench.sandbox import Workspace
from tests.helpers import Endpoint
from tests.test_builtin import Recorder


def text_reply(content: str, prompt_tokens: int = 500) -> dict[str, object]:
    """Build a Chat Completions reply with text and no tool call."""
    return {"choices": [{"message": {"role": "assistant", "content": content}}], "usage": {"prompt_tokens": prompt_tokens, "completion_tokens": 40}}


class ReplyFilesTest(unittest.TestCase):
    """Files that the agent finds in a reply."""

    def test_file_lines_with_fenced_blocks(self) -> None:
        content = "Here is the export.\n\nFILE: export.py\n```python\nimport torch\n```\n\nFILE: `notes/a.txt`\n```\nx\n```\n"
        self.assertEqual(oneshot.reply_files(content, ("export.py",)), [("export.py", "import torch\n"), ("notes/a.txt", "x\n")])

    def test_markdown_decorated_file_line(self) -> None:
        self.assertEqual(oneshot.reply_files("**FILE: answer.json**\n```json\n{}\n```", ()), [("answer.json", "{}\n")])

    def test_last_block_is_the_only_answer_file_without_file_lines(self) -> None:
        content = 'Example:\n```json\n{"a": 1}\n```\nAnswer:\n```json\n{"run_1": true}\n```'
        self.assertEqual(oneshot.reply_files(content, ("answer.json",)), [("answer.json", '{"run_1": true}\n')])

    def test_no_guess_with_more_than_one_answer_file(self) -> None:
        self.assertEqual(oneshot.reply_files("```\nx\n```", ("a.txt", "b.txt")), [])

    def test_no_files_in_plain_text(self) -> None:
        self.assertEqual(oneshot.reply_files("I cannot do this.", ("answer.json",)), [])


class RunTest(unittest.TestCase):
    """One request from the prompt to the written files."""

    def setUp(self) -> None:
        self.root = Path(tempfile.mkdtemp(prefix="bench-test-"))
        self.addCleanup(shutil.rmtree, self.root)
        (self.root / "INSTRUCTION.md").write_text("Write answer.json from data.csv.")
        (self.root / "data.csv").write_text("epoch,loss\n1,0.5\n")
        (self.root / "blob.bin").write_bytes(b"\xff\xfe\x00\x01")
        self.space = Workspace(self.root, None, ("answer.json",))
        self.limits = Limits(max_steps=1, max_minutes=10, context_tokens=32768)

    def run_with(self, content: str) -> tuple[Endpoint, Recorder, oneshot.RunStats]:
        endpoint = Endpoint([text_reply(content)])
        self.addCleanup(endpoint.close)
        recorder = Recorder()
        agent = get_agent(AgentDef(name="oneshot", kind="oneshot"))
        stats = agent.run(self.space, endpoint.model, self.limits, self.root.parent / f"{self.root.name}.jsonl", recorder)
        self.addCleanup((self.root.parent / f"{self.root.name}.jsonl").unlink, missing_ok=True)
        return endpoint, recorder, stats

    def test_request_has_the_task_and_files_and_no_tools(self) -> None:
        endpoint, _, _ = self.run_with("FILE: answer.json\n```\n{}\n```")
        request = endpoint.requests[0]
        self.assertNotIn("tools", request)
        prompt = request["messages"][1]["content"]
        self.assertIn("Write answer.json from data.csv.", prompt)
        self.assertIn("FILE: data.csv\n```\nepoch,loss\n1,0.5\n\n```", prompt)
        self.assertIn("not shown because they are too large or not text: blob.bin", prompt)
        self.assertIn("answer.json", prompt.splitlines()[-1])

    def test_reply_files_are_written_and_the_run_finishes(self) -> None:
        _, recorder, stats = self.run_with('FILE: answer.json\n```json\n{"ok": true}\n```')
        self.assertEqual((self.root / "answer.json").read_text(), '{"ok": true}\n')
        self.assertEqual((stats.steps, stats.tool_calls, stats.stop_reason, stats.prompt_tokens), (1, 1, "finish", 500))
        self.assertEqual(recorder.events[0], ("action", "write answer.json (13 characters) | reply 1 · prompt 500 tokens", True))

    def test_reply_without_the_answer_file_is_a_valid_failed_run(self) -> None:
        _, recorder, stats = self.run_with("I do not know.")
        self.assertEqual((stats.steps, stats.tool_calls, stats.stop_reason), (1, 0, "missing_outputs"))
        self.assertFalse((self.root / "answer.json").exists())
        self.assertIn(("note", "these answer files do not exist: answer.json", False), recorder.events)

    def test_path_outside_the_work_folder_is_refused(self) -> None:
        _, recorder, _ = self.run_with("FILE: ../escape.txt\n```\nx\n```")
        self.assertFalse((self.root.parent / "escape.txt").exists())
        self.assertIn(("outcome", "error: the path is outside the work folder", False), recorder.events)

    def test_preflight_needs_only_a_text_reply(self) -> None:
        agent = oneshot.OneshotAgent(AgentDef(name="oneshot", kind="oneshot"))
        good = Endpoint([text_reply("ok")])
        self.addCleanup(good.close)
        self.assertEqual(agent.preflight(good.model, self.space), [])
        empty = Endpoint([text_reply("")])
        self.addCleanup(empty.close)
        self.assertEqual(agent.preflight(empty.model, self.space), ["endpoint: the model did not answer a chat request with text"])


class ReserveTest(unittest.TestCase):
    """Context that the agent keeps free."""

    def test_oneshot_reserves_less_than_the_tool_agents(self) -> None:
        tool_agent = get_agent(AgentDef(name="builtin", kind="builtin"))
        agent = get_agent(AgentDef(name="oneshot", kind="oneshot"))
        self.assertEqual((agent.reserve.reply, agent.reserve.work, agent.reserve.margin), (2048, 0, 256))
        self.assertEqual(tool_agent.reserve.total, 8192 + 4000 + 2500)
        self.assertEqual(agent.reserve.formula(), "0 work reserve + 2,048 for one reply + 256 margin")

    def test_request_asks_for_at_most_the_reserved_reply(self) -> None:
        endpoint = Endpoint([text_reply("ok")])
        self.addCleanup(endpoint.close)
        oneshot.chat(endpoint.model, [{"role": "user", "content": "x"}])
        self.assertEqual(endpoint.requests[0]["max_tokens"], 2048)


if __name__ == "__main__":
    unittest.main()
