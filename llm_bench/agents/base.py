"""Interface that each agent program gives to the harness."""

from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from llm_bench.models import ModelDef
from llm_bench.sandbox import Workspace

MAX_REPLY_TOKENS = 8192
PROMPT_MARGIN_TOKENS = 2500
WORK_RESERVE_TOKENS = 4000


@dataclass
class RunStats:
    """Counters of one agent run."""

    steps: int = 0
    tool_calls: int = 0
    prompt_tokens: int = 0
    completion_tokens: int = 0
    api_errors: int = 0
    stop_reason: str = ""
    seconds: float = 0.0
    max_prompt_tokens: int = 0
    cut_outputs: int = 0
    finish_rejections: int = 0
    budget_warning: bool = False
    prefill_tokens: int = 0
    prefill_ms: float = 0.0
    decode_tokens: float = 0.0
    decode_ms: float = 0.0


@dataclass(frozen=True)
class Reserve:
    """Context that an agent keeps free beside the task text, in tokens."""

    reply: int = MAX_REPLY_TOKENS
    work: int = WORK_RESERVE_TOKENS
    margin: int = PROMPT_MARGIN_TOKENS

    @property
    def total(self) -> int:
        """Return the sum of the three parts."""
        return self.reply + self.work + self.margin

    def formula(self) -> str:
        """Return the reserve part of the context formula."""
        return f"{self.work:,} work reserve + {self.reply:,} for one reply + {self.margin:,} margin"


DEFAULT_RESERVE = Reserve()


@dataclass(frozen=True)
class Limits:
    """Limits of one agent run."""

    max_steps: int
    max_minutes: float
    context_tokens: int


class Progress(Protocol):
    """Receiver of what an agent does during a run."""

    def action(self, text: str, detail: str = "") -> None:
        """The agent starts an action, for example a shell command."""

    def outcome(self, text: str, ok: bool = True) -> None:
        """The last action ended."""

    def note(self, text: str, warn: bool = False) -> None:
        """A message of the agent or about the run."""


class Silent:
    """Progress receiver that shows nothing."""

    def action(self, text: str, detail: str = "") -> None:
        """Ignore the action."""

    def outcome(self, text: str, ok: bool = True) -> None:
        """Ignore the outcome."""

    def note(self, text: str, warn: bool = False) -> None:
        """Ignore the note."""


class Agent(Protocol):
    """An agent program that does a task in a sandboxed work folder."""

    name: str
    reserve: Reserve
    preflight_need: str

    def version(self) -> str:
        """Return the version that the result records show."""

    def overhead_tokens(self, model: ModelDef) -> tuple[int, bool]:
        """Return the tokens that the agent sends before the task, and True when the count is exact."""

    def preflight(self, model: ModelDef, probe: Workspace) -> list[str]:
        """Check the agent with the endpoint. Return the problems found."""

    def run(self, space: Workspace, model: ModelDef, limits: Limits, transcript: Path, progress: Progress) -> RunStats:
        """Do the task of a work folder, report each action to ``progress`` and return the counters of the run."""


def outputs_note(space: Workspace) -> str:
    """Return the sentence that names the answer files, or an empty string."""
    return f"\nThe task is complete only when these files exist: {', '.join(space.outputs)}" if space.outputs else ""
