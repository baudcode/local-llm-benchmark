"""Context that each task needs with a model and an agent, as a Markdown file and as a terminal table."""

import textwrap
import zipfile
from dataclasses import dataclass
from pathlib import Path

from llm_bench import paths
from llm_bench.agents.base import IMAGE_TOKENS, PROMPT_MARGIN_TOKENS, Agent
from llm_bench.models import DEFAULT_REPLY_TOKENS, ModelDef, count_tokens, server_context
from llm_bench.tasks import Task, load_task, task_ids
from llm_bench.term import Column, Painter, bar, flow, render_table, visible_len

WORK_RESERVE_TOKENS = 4000
TEXT_SUFFIXES = {".md", ".py", ".rs", ".toml", ".yaml", ".yml", ".json", ".csv", ".log", ".txt", ".sql", ".dart", ".arb", ".sh"}
BAR_CELLS = 16
TIGHT_SHARE = 0.8
INDENT = "  "
COLUMNS = [
    Column("Task"),
    Column("Instruction", "right", drop_order=2),
    Column("Context files", "right", drop_order=1),
    Column("Workspace text", "right", drop_order=3),
    Column("Needed", "right"),
    Column("Share of context"),
    Column("Verdict"),
]


@dataclass
class ContextNeed:
    """Input size of one task, in tokens of the model under test."""

    task: str
    instruction: int
    context_files: int
    workspace_text: int
    needed: int
    exact: bool


@dataclass
class ContextTable:
    """Context need of each task for one model and one agent."""

    model: str
    agent: str
    agent_version: str
    context_tokens: int
    overhead: int
    needs: list[ContextNeed]
    max_reply_tokens: int = DEFAULT_REPLY_TOKENS

    @property
    def source(self) -> str:
        """Say what counted the tokens."""
        return "tokenizer of the endpoint" if all(need.exact for need in self.needs) else "estimate, 3 characters for each token"

    def sorted_needs(self) -> list[ContextNeed]:
        """Return the tasks, smallest need first."""
        return sorted(self.needs, key=lambda need: need.needed)


def read_workspace_file(task: Task, name: str) -> str:
    """Read a work folder file; ``app.zip:path`` reads a member of a zip in the work folder."""
    if ":" in name:
        archive, member = name.split(":", 1)
        with zipfile.ZipFile(task.path / "workspace" / archive) as handle:
            return handle.read(member).decode(errors="replace")
    return (task.path / "workspace" / name).read_text(errors="replace")


def workspace_text(task: Task) -> str:
    """Return all text of the work folder, with the text members of its zip files."""
    parts = []
    for path in sorted((task.path / "workspace").rglob("*")):
        if path.suffix == ".zip":
            with zipfile.ZipFile(path) as handle:
                parts += [handle.read(n).decode(errors="replace") for n in handle.namelist() if Path(n).suffix in TEXT_SUFFIXES]
        elif path.is_file() and path.suffix in TEXT_SUFFIXES:
            parts.append(path.read_text(errors="replace"))
    return "\n".join(parts)


def context_need(task: Task, model: ModelDef, agent: Agent) -> ContextNeed:
    """Measure the context that a task needs.

    The need is the sum of the agent overhead (the tokens that the agent sends before the task), the
    instruction, the files that the model must hold together (``context_files`` in ``task.toml``), a
    reserve for commands and their outputs, one full reply, and a safety margin. Data files that a
    program must process, for example a metrics table, are not context files.

    Args:
        task: The task to measure.
        model: Model whose endpoint counts the tokens.
        agent: Agent whose overhead is part of the need.

    Returns:
        The token counts of the task.
    """
    overhead, exact = agent.overhead_tokens(model)
    instruction, _ = count_tokens((task.path / "instruction.md").read_text(), model)
    files, _ = count_tokens("\n".join(read_workspace_file(task, name) for name in task.context_files), model)
    everything, _ = count_tokens(workspace_text(task), model)
    image_count = len(getattr(task, "images", []) or [])
    needed = overhead + instruction + files + image_count * IMAGE_TOKENS + WORK_RESERVE_TOKENS + model.max_reply_tokens + PROMPT_MARGIN_TOKENS
    return ContextNeed(task=task.id, instruction=instruction, context_files=files, workspace_text=everything, needed=needed, exact=exact and not image_count)


def measure_context(model: ModelDef, agent: Agent) -> ContextTable:
    """Measure the context need of each task of the benchmark."""
    context_tokens = server_context(model)
    overhead, _ = agent.overhead_tokens(model)
    needs = [context_need(load_task(task_id), model, agent) for task_id in task_ids("all")]
    return ContextTable(model=model.name, agent=agent.name, agent_version=agent.version(), context_tokens=context_tokens, overhead=overhead, needs=needs, max_reply_tokens=model.max_reply_tokens)


def context_markdown(table: ContextTable) -> str:
    """Build the Markdown text of a context table."""
    lines = [f"# Context need of each task for `{table.model}` with the agent `{table.agent}`", "", f"Model context: {table.context_tokens:,} tokens. Token counts: {table.source}.", ""]
    lines += [f"Needed = agent overhead + instruction + files to hold together + {WORK_RESERVE_TOKENS:,} work reserve + {table.max_reply_tokens:,} for one reply + {PROMPT_MARGIN_TOKENS:,} margin + {IMAGE_TOKENS:,} per image.", ""]
    lines += ["| Task | Instruction | Files to hold together | All text in the work folder | Needed | Share of context | Verdict |", "|---|---:|---:|---:|---:|---:|---|"]
    for need in table.sorted_needs():
        verdict = "fits" if need.needed <= table.context_tokens else "DOES NOT FIT"
        lines.append(f"| `{need.task}` | {need.instruction:,} | {need.context_files:,} | {need.workspace_text:,} | {need.needed:,} | {need.needed / table.context_tokens:.0%} | {verdict} |")
    return "\n".join(lines) + "\n"


def write_context_report(table: ContextTable) -> Path:
    """Write a context table to ``runs/<model>/CONTEXT.md``, or ``CONTEXT-<agent>.md`` for other agents."""
    out = paths.RUNS / table.model
    out.mkdir(parents=True, exist_ok=True)
    path = out / ("CONTEXT.md" if table.agent == "builtin" else f"CONTEXT-{table.agent}.md")
    path.write_text(context_markdown(table))
    return path


def _level(share: float) -> str:
    """Return the color for a share of the context: green with room, yellow when tight, red when too large."""
    if share > 1:
        return "red"
    return "yellow" if share >= TIGHT_SHARE else "green"


def _number(value: int, paint: Painter) -> str:
    """Format a token count; zero is dim."""
    return paint("0", "dim") if value == 0 else f"{value:,}"


def _row(need: ContextNeed, context_tokens: int, paint: Painter) -> list[str]:
    """Build the cells of one task."""
    share = need.needed / context_tokens
    level = _level(share)
    fits = share <= 1
    return [
        paint(need.task, "cyan") if fits else paint(need.task, "red"),
        _number(need.instruction, paint),
        _number(need.context_files, paint),
        _number(need.workspace_text, paint),
        paint(f"{need.needed:,}", level, "bold"),
        f"{bar(share, BAR_CELLS, paint, level)} {paint(f'{share:>4.0%}', level)}",
        paint("✔ fits", "green") if fits else paint("✘ DOES NOT FIT", "red", "bold"),
    ]


def _limit_line(context_tokens: int, width: int, paint: Painter) -> str:
    """Build the rule between the tasks that fit and the tasks that do not."""
    label = f"╌╌ context limit {context_tokens:,} tokens "
    return paint(label + "╌" * (width - len(label)), "red", "dim")


def render_context(table: ContextTable, paint: Painter, width: int) -> str:
    """Build the terminal view of a context table.

    Args:
        table: The measured context need of each task.
        paint: Painter of the output; without color the layout is the same.
        width: Width of the terminal in cells. A narrow terminal gets fewer columns.

    Returns:
        A title, a table with one bar for each task, and a summary.
    """
    dot = paint(" · ", "dim")
    facts = [
        f"{paint('model', 'dim')} {paint(table.model, 'cyan', 'bold')}",
        f"{paint('agent', 'dim')} {paint(f'{table.agent} v{table.agent_version}', 'magenta', 'bold')}",
        f"{paint('context', 'dim')} {paint(f'{table.context_tokens:,}', 'bold')} tokens",
        f"{paint('agent overhead', 'dim')} {paint(f'{table.overhead:,}', 'bold')} tokens",
    ]
    rows = [_row(need, table.context_tokens, paint) for need in table.sorted_needs()]
    fit = sum(need.needed <= table.context_tokens for need in table.needs)
    large = len(table.needs) - fit
    summary = paint(f"✔ {fit} fit", "green", "bold") + dot + paint(f"✘ {large} {'does' if large == 1 else 'do'} not fit", "red" if large else "dim", "bold")
    formula = f"Needed = agent overhead + instruction + context files + {WORK_RESERVE_TOKENS:,} work reserve + {table.max_reply_tokens:,} for one reply + {PROMPT_MARGIN_TOKENS:,} margin + {IMAGE_TOKENS:,} per image"
    inner = width - len(INDENT)
    lines = ["", paint("Context need of each task", "bold"), *flow(facts, dot, inner), ""]
    body = render_table(COLUMNS, rows, paint, inner)
    if 0 < fit < len(rows):
        body.insert(2 + fit, _limit_line(table.context_tokens, visible_len(body[0]), paint))
    lines += body
    lines += ["", summary, *(paint(line, "dim") for line in textwrap.wrap(formula, inner)), paint(f"Token counts: {table.source}", "dim")]
    return "\n".join(INDENT + line if line else "" for line in lines)
