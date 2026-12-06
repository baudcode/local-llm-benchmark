"""Tests of the terminal colors, bars and tables."""

import io
import os
import unittest
from unittest import mock

from llm_bench import term


class Tty(io.StringIO):
    """A text stream that says it is a terminal."""

    def isatty(self) -> bool:
        return True


class ColorTest(unittest.TestCase):
    """Rules that say when the output has colors."""

    def test_painter_without_color_returns_the_text(self) -> None:
        self.assertEqual(term.Painter(False)("fits", "green", "bold"), "fits")

    def test_painter_with_color_adds_codes_that_have_no_width(self) -> None:
        text = term.Painter(True)("fits", "green", "bold")
        self.assertTrue(text.startswith("\x1b[32;1m"))
        self.assertTrue(text.endswith("\x1b[0m"))
        self.assertEqual(term.visible_len(text), 4)

    def test_terminal_has_color(self) -> None:
        with mock.patch.dict(os.environ, {"TERM": "xterm-256color"}, clear=True):
            self.assertTrue(term.use_color(Tty()))
            self.assertFalse(term.use_color(io.StringIO()))

    def test_no_color_variable_wins(self) -> None:
        with mock.patch.dict(os.environ, {"NO_COLOR": "1", "FORCE_COLOR": "1"}, clear=True):
            self.assertFalse(term.use_color(Tty()))

    def test_force_color_variable(self) -> None:
        with mock.patch.dict(os.environ, {"FORCE_COLOR": "1"}, clear=True):
            self.assertTrue(term.use_color(io.StringIO()))
            self.assertTrue(term.is_terminal(io.StringIO()))


class FlowTest(unittest.TestCase):
    """Parts that go on the next line when the terminal is narrow."""

    def test_wide_terminal_gets_one_line(self) -> None:
        self.assertEqual(term.flow(["aaa", "bbb", "ccc"], " · ", 80), ["aaa · bbb · ccc"])

    def test_narrow_terminal_gets_more_lines(self) -> None:
        self.assertEqual(term.flow(["aaa", "bbb", "ccc"], " · ", 10), ["aaa · bbb", "ccc"])

    def test_color_codes_have_no_width(self) -> None:
        paint = term.Painter(True)
        self.assertEqual(len(term.flow([paint("aaa", "red"), paint("bbb", "red")], " · ", 9)), 1)


class BarTest(unittest.TestCase):
    """Bar that shows a share of a limit."""

    def test_half(self) -> None:
        self.assertEqual(term.bar(0.5, 10, term.Painter(False), "green"), "█████░░░░░")

    def test_part_of_a_cell(self) -> None:
        self.assertEqual(term.bar(0.25, 10, term.Painter(False), "green"), "██▌░░░░░░░")

    def test_more_than_the_limit_fills_the_bar(self) -> None:
        self.assertEqual(term.bar(1.27, 10, term.Painter(False), "red"), "██████████")

    def test_width_is_constant(self) -> None:
        for share in (0, 0.01, 0.333, 0.99, 1, 2):
            self.assertEqual(term.visible_len(term.bar(share, 16, term.Painter(True), "green")), 16)


class TableTest(unittest.TestCase):
    """Table with aligned columns."""

    COLUMNS = [term.Column("Task"), term.Column("Tokens", "right"), term.Column("Extra", "right", drop_order=2), term.Column("Note", drop_order=1)]
    ROWS = [["short", "1", "22", "a"], ["a-longer-task-name", "12,345", "3", "bbbb"]]

    def test_lines_have_the_same_width(self) -> None:
        paint = term.Painter(True)
        rows = [[paint(cell, "cyan") for cell in row] for row in self.ROWS]
        lines = term.render_table(self.COLUMNS, rows, paint, 200)
        self.assertEqual(len(lines), 4)
        self.assertEqual(len({term.visible_len(line) for line in lines}), 1)

    def test_right_alignment(self) -> None:
        lines = term.render_table(self.COLUMNS, self.ROWS, term.Painter(False), 200)
        self.assertIn("short                    1", lines[2])
        self.assertIn("a-longer-task-name  12,345", lines[3])

    def test_narrow_terminal_drops_the_columns_in_order(self) -> None:
        wide = term.render_table(self.COLUMNS, self.ROWS, term.Painter(False), 200)
        medium = term.render_table(self.COLUMNS, self.ROWS, term.Painter(False), term.visible_len(wide[0]) - 1)
        narrow = term.render_table(self.COLUMNS, self.ROWS, term.Painter(False), 30)
        self.assertIn("Extra", wide[0])
        self.assertNotIn("Extra", medium[0])
        self.assertIn("Note", medium[0])
        self.assertNotIn("Note", narrow[0])
        self.assertIn("Tokens", narrow[0])


if __name__ == "__main__":
    unittest.main()
