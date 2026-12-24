"""Time and token budget of each task run.

By default each task gets its human time (``human_minutes``, or ``agent_minutes`` when the task sets it) multiplied by
``time_factor``, and at least ``MIN_TASK_MINUTES``. A token limit that scales with the time budget protects paid
endpoints. A fixed ``max_minutes`` gives each task the same time, as before: then the reply limit is 80 unless
``max_steps`` is set (0 turns it off), and the token limit is off unless ``tokens_per_minute`` is set.
"""

import math
from dataclasses import dataclass, replace
from sys import float_info

from llm_bench.agents.base import Limits
from llm_bench.tasks import Task

DEFAULT_TIME_FACTOR = 1.0
MIN_TASK_MINUTES = 10.0
DEFAULT_TOKENS_PER_MINUTE = 100_000
FIXED_BUDGET_MAX_STEPS = 80


@dataclass(frozen=True)
class Budget:
    """Limits of the runs of one batch.

    Attributes:
        time_factor: Multiplier of the task time. Not used when ``max_minutes`` is set.
        max_minutes: The same time limit for each task, or None for a time limit from the task.
        max_steps: Reply limit of the built-in agent. None gives the default: no limit for a task budget,
            ``FIXED_BUDGET_MAX_STEPS`` for a fixed ``max_minutes``. 0 turns the limit off.
        tokens_per_minute: Prompt and completion tokens for each minute of the budget. None gives the default:
            ``DEFAULT_TOKENS_PER_MINUTE`` for a task budget, no limit for a fixed ``max_minutes``. 0 turns the limit off.
    """

    time_factor: float = DEFAULT_TIME_FACTOR
    max_minutes: float | None = None
    max_steps: int | None = None
    tokens_per_minute: int | None = None

    def check(self) -> None:
        """Raise ValueError when a value is not valid."""
        if not 0 < self.time_factor <= float_info.max:
            raise ValueError("time_factor must be a finite positive number")
        if self.max_minutes is not None and not 0 < self.max_minutes <= float_info.max:
            raise ValueError("max_minutes must be a finite positive number")
        if self.max_steps is not None and (type(self.max_steps) is not int or self.max_steps < 0):
            raise ValueError("max_steps must be 0 or a positive integer")
        if self.tokens_per_minute is not None and (type(self.tokens_per_minute) is not int or self.tokens_per_minute < 0):
            raise ValueError("tokens_per_minute must be 0 or a positive integer")

    def effective(self, uses_token_and_reply_limits: bool) -> "Budget":
        """Return the budget with any limits the agent ignores disabled."""
        return self if uses_token_and_reply_limits else replace(self, max_steps=0, tokens_per_minute=0)

    @property
    def step_limit(self) -> int | None:
        """Return the reply limit of a run, or None for no reply limit."""
        if self.max_steps is not None:
            return self.max_steps or None
        return FIXED_BUDGET_MAX_STEPS if self.max_minutes is not None else None

    @property
    def token_rate(self) -> int:
        """Return the tokens for each minute of the budget; 0 means no token limit."""
        if self.tokens_per_minute is not None:
            return self.tokens_per_minute
        return 0 if self.max_minutes is not None else DEFAULT_TOKENS_PER_MINUTE

    def minutes(self, task: Task) -> float:
        """Return the time limit of one run of a task, without grading."""
        self.check()
        if self.max_minutes is not None:
            minutes = float(self.max_minutes)
        else:
            base = task.agent_minutes or task.human_minutes
            try:
                scaled = base * float(self.time_factor)
            except OverflowError as exc:
                raise ValueError(f"{task.id}: derived time limit in minutes must be finite") from exc
            if not math.isfinite(scaled):
                raise ValueError(f"{task.id}: derived time limit in minutes must be finite")
            minutes = max(MIN_TASK_MINUTES, scaled)
        if not math.isfinite(minutes * 60):
            raise ValueError(f"{task.id}: derived time limit in seconds must be finite")
        return minutes

    def limits(self, task: Task, context_tokens: int) -> Limits:
        """Return the limits of one run of a task."""
        minutes = self.minutes(task)
        max_tokens = None
        if self.token_rate:
            try:
                tokens = minutes * self.token_rate
            except OverflowError as exc:
                raise ValueError(f"{task.id}: derived token limit must be finite") from exc
            if not math.isfinite(tokens):
                raise ValueError(f"{task.id}: derived token limit must be finite")
            max_tokens = int(tokens)
        return Limits(max_steps=self.step_limit, max_minutes=minutes, context_tokens=context_tokens, max_tokens=max_tokens)

    def digest_fields(self, tasks: list[Task]) -> dict[str, object]:
        """Return the settings that change the results. A fixed budget without new settings gives the fields of before.

        Args:
            tasks: Tasks of the batch. With a task budget, the time limit of each task is in the fields, so a change
                of ``human_minutes`` or ``agent_minutes`` changes the digest.
        """
        self.check()
        fields: dict[str, object] = {"max_steps": self.step_limit, "max_minutes": None if self.max_minutes is None else float(self.max_minutes)}
        if self.max_minutes is None:
            fields["time_factor"] = float(self.time_factor)
            fields["task_minutes"] = {task.id: self.minutes(task) for task in tasks}
        if self.token_rate:
            fields["tokens_per_minute"] = self.token_rate
        return fields

    def describe(self, time_only: bool = False) -> str:
        """Return the limits as text, for the run log and the result pages.

        Args:
            time_only: Show only the time limit, for an agent that does not use the token and reply limits.
        """
        parts = [f"{self.max_minutes:g} min" if self.max_minutes is not None else f"human time × {self.time_factor:g} (at least {MIN_TASK_MINUTES:g} min)"]
        if time_only:
            return parts[0]
        if self.token_rate:
            parts.append(f"{self.token_rate:,} tokens per minute")
        parts.append(f"{self.step_limit} replies" if self.step_limit else "no reply limit")
        return ", ".join(parts)
