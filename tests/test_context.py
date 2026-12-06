"""Tests of the two views of the context need: the Markdown file and the terminal table."""

import unittest

from llm_bench import context, term

NEEDS = [
    context.ContextNeed(task="big-task", instruction=859, context_files=19453, workspace_text=22704, needed=41475, exact=True),
    context.ContextNeed(task="small-task", instruction=225, context_files=0, workspace_text=0, needed=21388, exact=True),
    context.ContextNeed(task="tight-task", instruction=847, context_files=10554, workspace_text=21534, needed=32564, exact=True),
]
TABLE = context.ContextTable(model="tsundere-12b", agent="codex", agent_version="0.173.0", context_tokens=32768, overhead=6583, needs=NEEDS)


class MarkdownTest(unittest.TestCase):
    """Text of the Markdown file."""

    def test_rows_are_sorted_by_need(self) -> None:
        lines = context.context_markdown(TABLE).splitlines()
        self.assertEqual(lines[0], "# Context need of each task for `tsundere-12b` with the agent `codex`")
        self.assertEqual(lines[2], "Model context: 32,768 tokens. Token counts: tokenizer of the endpoint.")
        self.assertEqual(lines[8], "| `small-task` | 225 | 0 | 0 | 21,388 | 65% | fits |")
        self.assertEqual(lines[10], "| `big-task` | 859 | 19,453 | 22,704 | 41,475 | 127% | DOES NOT FIT |")

    def test_estimate_is_named(self) -> None:
        table = context.ContextTable(model="m", agent="builtin", agent_version="6", context_tokens=1000, overhead=10, needs=[context.ContextNeed("t", 1, 1, 1, 100, False)])
        self.assertIn("estimate, 3 characters for each token", context.context_markdown(table))


class TerminalTest(unittest.TestCase):
    """Text of the terminal table."""

    def plain(self, width: int = 200) -> str:
        return context.render_context(TABLE, term.Painter(False), width)

    def test_plain_text_has_no_color_codes(self) -> None:
        self.assertNotIn("\x1b", self.plain())

    def test_header_names_the_model_the_agent_and_the_sizes(self) -> None:
        text = self.plain()
        for part in ("tsundere-12b", "codex v0.173.0", "32,768", "6,583"):
            self.assertIn(part, text)

    def test_verdict_and_share_of_each_row(self) -> None:
        rows = {line.split()[0]: line for line in self.plain().splitlines() if line.strip()}
        self.assertIn("✔ fits", rows["small-task"])
        self.assertIn(" 65%", rows["small-task"])
        self.assertIn("✔ fits", rows["tight-task"])
        self.assertIn("✘ DOES NOT FIT", rows["big-task"])
        self.assertIn("127%", rows["big-task"])

    def test_limit_line_is_between_the_tasks_that_fit_and_the_others(self) -> None:
        first = [line.split()[0] for line in self.plain().splitlines() if line.strip()]
        self.assertEqual(first[first.index("tight-task") : first.index("big-task") + 1], ["tight-task", "╌╌", "big-task"])
        self.assertIn("context limit 32,768 tokens", self.plain())

    def test_no_limit_line_when_all_tasks_fit(self) -> None:
        table = context.ContextTable(model="m", agent="builtin", agent_version="6", context_tokens=100000, overhead=10, needs=NEEDS)
        self.assertNotIn("context limit", context.render_context(table, term.Painter(False), 200))

    def test_summary_counts(self) -> None:
        self.assertIn("2 fit", self.plain())
        self.assertIn("1 does not fit", self.plain())

    def test_color_shows_the_distance_to_the_limit(self) -> None:
        rows = {term.strip(line).split()[0]: line for line in context.render_context(TABLE, term.Painter(True), 200).splitlines() if term.strip(line).strip()}
        self.assertIn("\x1b[32m", rows["small-task"])
        self.assertIn("\x1b[33m", rows["tight-task"])
        self.assertIn("\x1b[31", rows["big-task"])
        self.assertNotIn("\x1b[32m", rows["big-task"])

    def test_color_does_not_change_the_layout(self) -> None:
        colored = context.render_context(TABLE, term.Painter(True), 200)
        self.assertEqual(term.strip(colored), self.plain())

    def test_narrow_terminal_keeps_the_verdict(self) -> None:
        text = self.plain(90)
        self.assertNotIn("Workspace text", text)
        self.assertIn("✘ DOES NOT FIT", text)
        self.assertLessEqual(max(map(len, text.splitlines())), 90)


if __name__ == "__main__":
    unittest.main()
