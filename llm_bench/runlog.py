"""Progress output of a run: the stages of the harness and each action of the agent."""

import time
from collections.abc import Callable
from typing import TextIO

from llm_bench.agents.base import Limits
from llm_bench.term import Painter

INDENT = "  "
LABEL_WIDTH = 15
CLOCK_WIDTH = 5
RESULT_MARKS = {"pass": ("✔", "green"), "fail": ("✘", "red"), "invalid": ("!", "yellow"), "skipped": ("–", "dim")}


def count(number: int, noun: str, plural: str = "") -> str:
    """Return a number with its noun, for example ``1 task``, ``3 tasks`` or ``2 replies``."""
    return f"{number:,} {noun if number == 1 else plural or noun + 's'}"


def one_line(text: str, room: int) -> str:
    """Put a text on one line and cut it to the room that the terminal has."""
    flat = " ".join(text.split())
    return flat if len(flat) <= room else flat[: max(room - 1, 1)] + "…"


class RunLog:
    """Prints where a run is. It is also the progress receiver of the agent."""

    def __init__(self, stream: TextIO, paint: Painter, quiet: bool = False, width: int = 120, clock: Callable[[], float] = time.monotonic) -> None:
        """Make a log.

        Args:
            stream: Where the lines go.
            paint: Painter of the output.
            quiet: Show only problems, the result of each run and the summary.
            width: Width of the terminal in cells; longer lines are cut.
            clock: Source of the time in seconds.
        """
        self.stream = stream
        self.paint = paint
        self.quiet = quiet
        self.width = width
        self.clock = clock
        self.task_start = clock()
        self.action_start = clock()

    def _print(self, line: str = "", always: bool = False) -> None:
        """Write one line immediately, so that a person sees it while the run continues."""
        if always or not self.quiet:
            print(line, file=self.stream, flush=True)

    def _elapsed(self) -> str:
        """Return the time since the task started, as minutes and seconds."""
        seconds = int(self.clock() - self.task_start)
        return f"{seconds // 60:02d}:{seconds % 60:02d}"

    def header(self, model: str, agent: str, version: str, runs: int, limits: Limits, effort: str = "") -> None:
        """Print what the batch runs and with which limits."""
        paint = self.paint
        dot = paint(" · ", "dim")
        facts = [f"model {paint(model, 'cyan', 'bold')}", f"agent {paint(f'{agent} v{version}', 'magenta', 'bold')}", f"context {limits.context_tokens:,} tokens"]
        if effort:
            facts.append(f"reasoning effort {paint(effort, 'bold')}")
        self._print(paint("llm-bench run", "bold") + dot + dot.join(facts), always=True)
        self._print(paint(f"{count(runs, 'run')} · limits for each run: {limits.max_minutes:g} min and {limits.max_steps} replies", "dim"), always=True)

    def stage(self, title: str) -> None:
        """Start a part of the batch that is not a task, for example the preflight."""
        self._print()
        self._print(self.paint(f"▸ {title}", "bold"))

    def task(self, index: int, total: int, task_id: str, topic: str) -> None:
        """Start a task and its clock."""
        self.task_start = self.clock()
        self._print()
        self._print(self.paint(f"▸ [{index}/{total}] ", "bold") + self.paint(task_id, "cyan", "bold") + self.paint(f" · {topic}", "dim"))

    def info(self, label: str, value: str) -> None:
        """Print one fact of the setup, for example the work folder."""
        self._print(f"{INDENT}{self.paint(label.ljust(LABEL_WIDTH), 'dim')}{value}")

    def passed(self, text: str) -> None:
        """Print a check that passed."""
        self._print(f"{INDENT}{self.paint('✔', 'green')} {text}")

    def problem(self, text: str) -> None:
        """Print a problem. Quiet mode shows it too."""
        self._print(f"{INDENT}{self.paint('✘', 'red', 'bold')} {self.paint(text, 'red')}", always=True)

    def action(self, text: str, detail: str = "") -> None:
        """Print an action that the agent starts now."""
        self.action_start = self.clock()
        room = self.width - len(INDENT) * 2 - CLOCK_WIDTH - (len(detail) + len(INDENT) if detail else 0)
        tail = INDENT + self.paint(detail, "dim") if detail else ""
        self._print(f"{INDENT}{self.paint(self._elapsed(), 'dim')}{INDENT}{one_line(text, room)}{tail}")

    def outcome(self, text: str, ok: bool = True) -> None:
        """Print the result of the last action and the time that it took."""
        pad = " " * (len(INDENT) * 2 + CLOCK_WIDTH)
        seconds = f" · {self.clock() - self.action_start:.1f} s"
        body = one_line(text, self.width - len(pad) - 2 - len(seconds)) + seconds
        self._print(pad + self.paint(f"↳ {body}", "dim" if ok else "red"))

    def note(self, text: str, warn: bool = False) -> None:
        """Print a message of the agent or about the run."""
        room = self.width - len(INDENT) * 2 - CLOCK_WIDTH - 2
        self._print(f"{INDENT}{self.paint(self._elapsed(), 'dim')}{INDENT}{self.paint('· ' + one_line(text, room), 'yellow' if warn else 'dim')}")

    def result(self, text: str, kind: str) -> None:
        """Print the result of one run: ``pass``, ``fail``, ``invalid`` or ``skipped``."""
        mark, style = RESULT_MARKS[kind]
        self._print(f"{INDENT}{self.paint(mark, style, 'bold')} {self.paint(text, style)}", always=True)

    def summary(self, text: str) -> None:
        """Print the last line of the batch."""
        self._print()
        self._print(self.paint(text, "bold"), always=True)
