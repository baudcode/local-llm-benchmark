"""Result page of a config in ``docs/results/``, and the leaderboard of all result pages."""

import json
import statistics
from collections import defaultdict
from dataclasses import asdict, dataclass
from pathlib import Path

from llm_bench import paths
from llm_bench.agents import uses_token_and_reply_limits
from llm_bench.experiments import Experiment, load_experiment
from llm_bench.models import DefinitionError, ModelDef
from llm_bench.privacy import findings
from llm_bench.report import agent_of
from llm_bench.tasks import Task, load_task, task_ids

SUMMARY_START = "<!-- llm-bench-summary "
SUMMARY_END = " -->"
NO_BATCH_NOTE = "These runs are from before a record stored its batch, so their limits are not verified."
READING_NOTES = [
    "- **Score** is the mean pass rate of available tasks. An available task with no valid run, including a context skip, counts as 0. Tasks skipped for availability are excluded.",
    "- **Agent time** is the time of the agent in one run, without the preflight and without grading. With more than one run of a task, it is the mean of the valid runs.",
    "- **Output (tok/s)** divides completion tokens by total agent wall time across valid runs with recorded output and duration. It includes tool calls and API latency.",
    "- **Decode (tok/s)** and **Prefill (tok/s)** use server timings where available in valid runs, weighted by time in each phase. Prefill counts newly processed prompt tokens. — means unavailable.",
]


@dataclass(frozen=True)
class RunRecord:
    """One run of a task, from a line of ``results.jsonl``."""

    task: str
    stamp: str
    passed: bool
    invalid: bool
    agent: str
    agent_version: str
    overhead_tokens: int
    reasoning_effort: str | None
    seconds: float
    steps: int
    prompt_tokens: int
    completion_tokens: int
    max_prompt_tokens: int
    checks_passed: int
    checks: int
    prefill_tokens: int = 0
    prefill_ms: float = 0.0
    decode_tokens: float = 0.0
    decode_ms: float = 0.0


@dataclass(frozen=True)
class TaskRow:
    """The runs of one task, as one row of the result page."""

    task: str
    topic: str
    result: str
    passed: int
    valid: int
    seconds: float
    steps: float
    prompt_tokens: float
    completion_tokens: float
    max_prompt_tokens: int
    checks: str
    unavailable_reason: str = ""


@dataclass(frozen=True)
class Summary:
    """The leaderboard row of a config. The result page stores it in its first line."""

    config: str
    description: str
    model_id: str
    agent: str
    reasoning_effort: str
    context_tokens: int
    runs: int
    max_steps: int | None
    max_minutes: float | None
    tasks: int
    score: float
    passed_runs: int
    valid_runs: int
    invalid_runs: int
    skipped_tasks: int
    agent_seconds: float
    prompt_tokens: int
    completion_tokens: int
    run_date: str
    batch: str = ""
    agent_overhead_tokens: int = 0
    output_tps: float | None = None
    decode_tps: float | None = None
    prefill_tps: float | None = None
    time_factor: float | None = None
    tokens_per_minute: int = 0


def _run_record(rec: dict[str, object]) -> RunRecord:
    """Build a run record from a JSON line."""
    stats, checks = rec["agent"], rec["checks"]
    return RunRecord(
        task=str(rec["task"]),
        stamp=str(rec["stamp"]),
        passed=bool(rec["passed"]),
        invalid=bool(rec.get("invalid")),
        agent=f"{agent_of(rec)} v{rec.get('agent_version', 1)}",
        agent_version=str(rec.get("agent_version", 1)),
        overhead_tokens=int(rec.get("agent_overhead_tokens", 0)),
        reasoning_effort=rec.get("reasoning_effort"),
        seconds=float(stats["seconds"]),
        steps=int(stats["steps"]),
        prompt_tokens=int(stats["prompt_tokens"]),
        completion_tokens=int(stats["completion_tokens"]),
        max_prompt_tokens=int(stats.get("max_prompt_tokens", 0)),
        checks_passed=sum(checks.values()),
        checks=len(checks),
        prefill_tokens=int(stats.get("prefill_tokens", 0)),
        prefill_ms=float(stats.get("prefill_ms", 0)),
        decode_tokens=float(stats.get("decode_tokens", 0)),
        decode_ms=float(stats.get("decode_ms", 0)),
    )


def _mean(values: list[float]) -> float:
    return statistics.fmean(values) if values else 0.0


def _verdict(runs: int, valid: int, passed: int, skipped: bool) -> str:
    """Return the result of a task from the counts of its runs."""
    if not runs:
        return "SKIPPED" if skipped else "not run"
    if not valid:
        return "INVALID"
    if passed == valid:
        return "PASS"
    return "partial" if passed else "fail"


def _task_row(task: Task, runs: list[RunRecord], skipped: bool, unavailable_reason: str = "") -> TaskRow:
    """Build the row of one task. The numbers are means of the valid runs, or of all runs when none is valid."""
    valid = [run for run in runs if not run.invalid]
    passed = sum(run.passed for run in valid)
    measured = valid or runs
    return TaskRow(
        task=task.id,
        topic=task.topic,
        result=_verdict(len(runs), len(valid), passed, skipped),
        passed=passed,
        valid=len(valid),
        seconds=_mean([run.seconds for run in measured]),
        steps=_mean([run.steps for run in measured]),
        prompt_tokens=_mean([run.prompt_tokens for run in measured]),
        completion_tokens=_mean([run.completion_tokens for run in measured]),
        max_prompt_tokens=max((run.max_prompt_tokens for run in measured), default=0),
        checks=f"{measured[-1].checks_passed}/{measured[-1].checks}" if measured else "",
        unavailable_reason=unavailable_reason if not runs else "",
    )


def _score(rows: list[TaskRow]) -> float:
    return sum(row.passed / row.valid for row in rows if row.valid) / max(1, sum(not row.unavailable_reason for row in rows))


def _date(stamp: str) -> str:
    """Return the date of a run stamp ``YYYYMMDD-...`` as ``YYYY-MM-DD``."""
    return f"{stamp[:4]}-{stamp[4:6]}-{stamp[6:8]}" if stamp[:8].isdigit() else stamp


def _rate(tokens: float, seconds: float) -> float | None:
    return tokens / seconds if seconds > 0 else None


def _format_rate(rate: float | None) -> str:
    return f"{rate:,.1f}" if rate is not None else "—"


def _summary(experiment: Experiment, rows: list[TaskRow], runs: list[RunRecord], batch: str) -> Summary:
    """Build the leaderboard row of a config."""
    model = experiment.model
    counts = uses_token_and_reply_limits(experiment.definitions.agent(model.agent).kind)
    budget = experiment.budget.effective(counts)
    valid = [run for run in runs if not run.invalid]
    with_output = [run for run in valid if run.seconds > 0 and run.completion_tokens > 0]
    return Summary(
        config=experiment.name,
        description=experiment.description,
        model_id=model.model_id,
        agent=", ".join(sorted({run.agent for run in runs})),
        reasoning_effort=model.reasoning_effort or "default",
        context_tokens=model.context_tokens,
        runs=experiment.runs,
        max_steps=budget.step_limit,
        max_minutes=budget.max_minutes,
        tasks=len(rows),
        score=_score(rows),
        passed_runs=sum(row.passed for row in rows),
        valid_runs=sum(row.valid for row in rows),
        invalid_runs=sum(run.invalid for run in runs),
        skipped_tasks=sum(row.result == "SKIPPED" for row in rows),
        agent_seconds=sum(row.seconds for row in rows if row.valid),
        prompt_tokens=sum(run.prompt_tokens for run in runs),
        completion_tokens=sum(run.completion_tokens for run in runs),
        run_date=_date(max(run.stamp for run in runs)),
        batch=batch,
        agent_overhead_tokens=max(run.overhead_tokens for run in runs),
        output_tps=_rate(sum(run.completion_tokens for run in with_output), sum(run.seconds for run in with_output)),
        decode_tps=_rate(sum(run.decode_tokens for run in valid), sum(run.decode_ms for run in valid) / 1000),
        time_factor=budget.time_factor if budget.max_minutes is None else None,
        tokens_per_minute=budget.token_rate,
        prefill_tps=_rate(sum(run.prefill_tokens for run in valid), sum(run.prefill_ms for run in valid) / 1000),
    )


def _endpoint(model: ModelDef) -> str:
    """Describe where the model runs, without a login or a key."""
    if model.codex_login:
        return "ChatGPT login of Codex"
    if model.llama:
        return f"managed llama.cpp, setup `{model.llama.setup.name}`"
    return "External API"


def _task_line(row: TaskRow) -> str:
    """Build the table line of one task."""
    if row.result in ("SKIPPED", "not run"):
        return f"| `{row.task}` | {row.topic} | {row.result} | | | | | | | |"
    return (
        f"| `{row.task}` | {row.topic} | {row.result} | {row.passed} of {row.valid} | {row.seconds:.0f} "
        f"| {row.steps:.0f} | {row.prompt_tokens:,.0f} | {row.completion_tokens:,.0f} | {row.max_prompt_tokens:,} | {row.checks} |"
    )


def _condition_lines(experiment: Experiment, summary: Summary) -> list[str]:
    """Build the table of the run conditions."""
    model = experiment.model
    context = f"{model.context_tokens:,} tokens" if model.context_tokens else "from the server"
    limits = experiment.budget.describe(time_only=not uses_token_and_reply_limits(experiment.definitions.agent(model.agent).kind))
    overhead = f"{summary.agent_overhead_tokens:,} tokens" if summary.agent_overhead_tokens else "not recorded"
    batch = f"`{summary.batch}`" if summary.batch else f"not recorded. {NO_BATCH_NOTE}"
    return [
        "| | |",
        "|---|---|",
        f"| Config | [`config/{experiment.name}.toml`](../../config/{experiment.name}.toml) |",
        f"| Model | `{model.model_id}` |",
        f"| Endpoint | {_endpoint(model)} |",
        f"| Reasoning level | {summary.reasoning_effort} |",
        f"| Agent | {summary.agent} |",
        f"| Agent overhead | {overhead} |",
        f"| Context | {context} |",
        f"| Tasks | {summary.tasks} |",
        f"| Runs of each task | {experiment.runs} |",
        f"| Limits of one run | {limits} |",
        f"| Date of the last run | {summary.run_date} |",
        f"| Batch | {batch} |",
    ]


def _total_lines(summary: Summary, rows: list[TaskRow]) -> list[str]:
    """Build the table of the totals."""
    ran = [row for row in rows if row.valid]
    largest = max(rows, key=lambda row: row.max_prompt_tokens)
    return [
        "| Measure | Value |",
        "|---|---:|",
        f"| Score | {summary.score:.0%} |",
        f"| Passed runs | {summary.passed_runs} of {summary.valid_runs} valid |",
        f"| Runs not valid | {summary.invalid_runs} |",
        f"| Tasks skipped | {summary.skipped_tasks} |",
        f"| Agent time, one run of each task | {summary.agent_seconds / 60:.1f} min |",
        f"| Median agent time of a task | {statistics.median([row.seconds for row in ran]) if ran else 0:.0f} s |",
        f"| Prompt tokens, all runs | {summary.prompt_tokens:,} |",
        f"| Completion tokens, all runs | {summary.completion_tokens:,} |",
        f"| Output (tok/s) | {_format_rate(summary.output_tps)} |",
        f"| Decode (tok/s) | {_format_rate(summary.decode_tps)} |",
        f"| Prefill (tok/s) | {_format_rate(summary.prefill_tps)} |",
        f"| Largest prompt of one reply | {largest.max_prompt_tokens:,} tokens (`{largest.task}`) |",
    ]


def _topic_lines(rows: list[TaskRow]) -> list[str]:
    """Build one table line for each topic."""
    groups: dict[str, list[TaskRow]] = defaultdict(list)
    for row in rows:
        groups[row.topic].append(row)
    lines = ["| Topic | Tasks | Score |", "|---|---:|---:|"]
    for topic, group in sorted(groups.items()):
        score = f"{_score(group):.0%}" if any(not row.unavailable_reason for row in group) else "—"
        lines.append(f"| {topic} | {len(group)} | {score} |")
    return lines


def _page(experiment: Experiment, summary: Summary, rows: list[TaskRow]) -> str:
    """Build the text of a result page. The first line holds the summary for the leaderboard."""
    name = experiment.name
    stored = json.dumps(asdict(summary)).replace(">", "\\u003e")
    lines = [f"{SUMMARY_START}{stored}{SUMMARY_END}", f"# Results of `{name}`", ""]
    lines += [experiment.description, ""] if experiment.description else []
    lines += [f"`llm-bench publish` wrote this page from `runs/{name}/results.jsonl`. Do not edit it. All configs: [leaderboard](../leaderboard.md).", ""]
    lines += ["To do the same experiment again:", "", "```sh", f"llm-bench run --config config/{name}.toml", f"llm-bench publish --config config/{name}.toml", "```", ""]
    lines += ["## Conditions", "", *_condition_lines(experiment, summary), ""]
    lines += ["## Totals", "", *_total_lines(summary, rows), ""]
    lines += [
        "## Tasks",
        "",
        "| Task | Topic | Result | Passed runs | Agent time (s) | Replies | Prompt tokens | Completion tokens | Largest prompt | Checks |",
        "|---|---|---|---|---:|---:|---:|---:|---:|---:|",
        *map(_task_line, rows),
        "",
    ]
    unavailable = [f"- `{row.task}`: {row.unavailable_reason}" for row in rows if row.unavailable_reason]
    if unavailable:
        lines += ["## Tasks skipped for availability", "", *unavailable, ""]
    lines += ["## By topic", "", *_topic_lines(rows), ""]
    lines += ["## How to read this page", "", *READING_NOTES]
    return "\n".join(lines) + "\n"


def _one_batch(experiment: Experiment, records: list[dict[str, object]], batch: str) -> tuple[list[dict[str, object]], str]:
    """Select the records of one batch that has the settings of the config.

    Args:
        experiment: The config.
        records: All lines of ``results.jsonl``.
        batch: Start stamp of the batch, or an empty string for the newest one.

    Returns:
        The records of the batch and its stamp. A file that has only records without a batch counts as one batch with an empty stamp.

    Raises:
        DefinitionError: No batch has the settings of the config, or the given batch is not one of them.
    """
    where = f"runs/{experiment.name}/results.jsonl"
    tagged = [rec for rec in records if rec.get("batch")]
    if not tagged and not batch:
        return records, ""
    stamps = sorted({str(rec["batch"]) for rec in tagged if rec.get("config_digest") == experiment.digest})
    if batch and batch not in stamps:
        raise DefinitionError(f"{where} has no batch {batch} with the settings of the config. Batches with these settings: {', '.join(stamps) or 'none'}")
    if not stamps:
        other = ", ".join(sorted({str(rec["batch"]) for rec in tagged}))
        raise DefinitionError(f"{where} has no batch with the settings of the config. Its batches ({other}) had other settings. Run the config again.")
    stamp = batch or stamps[-1]
    return [rec for rec in tagged if rec["batch"] == stamp], stamp


def _load_records(experiment: Experiment, batch: str) -> tuple[list[RunRecord], dict[str, str], str]:
    """Read runs, skip records and the stamp of one batch of a config."""
    results = paths.RUNS / experiment.name / "results.jsonl"
    if not results.exists():
        raise DefinitionError(f"{results} does not exist. Run the config first: llm-bench run --config config/{experiment.name}.toml")
    records, stamp = _one_batch(experiment, [json.loads(line) for line in results.read_text().splitlines() if line.strip()], batch)
    runs = [_run_record(rec) for rec in records if "skipped" not in rec]
    versions = sorted({run.agent_version for run in runs} - {experiment.agent_version})
    if experiment.agent_version and versions:
        raise DefinitionError(f"{results} has runs with the agent version {', '.join(versions)}, but the config needs version {experiment.agent_version}")
    other = sorted({run.reasoning_effort for run in runs if run.reasoning_effort not in (None, experiment.model.reasoning_effort)})
    if other:
        raise DefinitionError(f"{results} has runs with the reasoning level {', '.join(other)}, which is not the level of the config. Move these records before you publish.")
    skipped = {str(rec["task"]): str(rec["skipped"]) if rec.get("skip_kind") == "unavailable" else "" for rec in records if "skipped" in rec}
    return runs, skipped, stamp


def write_result_page(experiment: Experiment, batch: str = "") -> Path:
    """Write ``docs/results/<config>.md`` from the result records of one batch of a config.

    Args:
        experiment: A config in ``config/``.
        batch: Start stamp of the batch, or an empty string for the newest batch that has the settings of the config.

    Returns:
        Path of the written page.

    Raises:
        DefinitionError: The config is not in ``config/``, or it has no result records that fit it.
    """
    if experiment.path.resolve().parent != paths.CONFIGS.resolve():
        raise DefinitionError(f"publish needs a config in {paths.CONFIGS}, because the result page links to it")
    runs, skipped, stamp = _load_records(experiment, batch)
    by_task: dict[str, list[RunRecord]] = defaultdict(list)
    for run in runs:
        by_task[run.task].append(run)
    rows = [_task_row(load_task(task_id), by_task[task_id], task_id in skipped, skipped.get(task_id, "")) for task_id in task_ids(experiment.tasks)]
    counted = [run for row in rows for run in by_task[row.task]]
    if not counted:
        raise DefinitionError(f"runs/{experiment.name}/results.jsonl has no run of a task of the config")
    page = paths.RESULT_PAGES / f"{experiment.name}.md"
    page.parent.mkdir(parents=True, exist_ok=True)
    content = _page(experiment, _summary(experiment, rows, counted, stamp), rows)
    for source, text in (("config", experiment.path.read_text()), ("result page", content)):
        for issue in findings(text):
            raise DefinitionError(f"Privacy check failed in {source} at {issue}")
    page.write_text(content)
    return page


def read_summary(page: Path) -> Summary:
    """Read the summary that the first line of a result page holds.

    Raises:
        DefinitionError: The page has no summary of the current format.
    """
    first = page.read_text().split("\n", 1)[0]
    try:
        if not (first.startswith(SUMMARY_START) and first.endswith(SUMMARY_END)):
            raise ValueError("no summary line")
        data = json.loads(first[len(SUMMARY_START) : -len(SUMMARY_END)])
        if not isinstance(data, dict):
            raise TypeError("summary must be a JSON object")
        data.pop("speedup", None)  # Older result pages include this field.
        return Summary(**data)
    except (ValueError, TypeError) as exc:
        raise DefinitionError(f"{page} has no summary that the leaderboard can read ({exc}). Publish its config again.") from exc


def _leaderboard_line(rank: int, row: Summary) -> str:
    """Build the leaderboard line of one config."""
    last_run = row.run_date if row.batch else row.run_date + " \\*"
    return (
        f"| {rank} | [`{row.config}`](../config/{row.config}.toml) | `{row.model_id}` | {row.agent} | {row.reasoning_effort} | {row.score:.0%} "
        f"| {row.passed_runs} of {row.valid_runs} | {row.invalid_runs} | {row.skipped_tasks} of {row.tasks} | {row.agent_seconds / 60:.1f} min "
        f"| {row.prompt_tokens:,} | {row.completion_tokens:,} | {_format_rate(row.output_tps)} | {_format_rate(row.decode_tps)} | {_format_rate(row.prefill_tps)} "
        f"| {last_run} | [results](results/{row.config}.md) |"
    )


def write_leaderboard() -> Path:
    """Write ``docs/leaderboard.md`` from the result pages in ``docs/results/``.

    Returns:
        Path of the written leaderboard.
    """
    rows = sorted(map(read_summary, sorted(paths.RESULT_PAGES.glob("*.md"))), key=lambda row: (-row.score, row.config))
    lines = ["# Leaderboard", ""]
    lines += ["Configurations are ranked by score. Ties are ordered by config name. Compare scores directly when the configurations use the same tasks.", ""]
    lines += ["`llm-bench publish` wrote this page from the result pages in `docs/results/`. Do not edit it.", ""]
    lines += [
        (
            "| Rank | Config | Model | Agent | Reasoning | Score | Passed runs | Runs not valid | Tasks skipped | Agent time | Prompt tokens | Completion tokens | "
            "Output (tok/s) | Decode (tok/s) | Prefill (tok/s) | Last run | Results |"
        ),
        "|---:|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---|",
        *(_leaderboard_line(rank, row) for rank, row in enumerate(rows, 1)),
        "",
    ]
    lines += [f"\\* {NO_BATCH_NOTE}", ""] if any(not row.batch for row in rows) else []
    lines += ["## How to read this page", "", *READING_NOTES, "- **Config** links to the file that does the same experiment again. **Results** links to the page with each task.", ""]
    lines += [
        "## Add or update a row",
        "",
        "```sh",
        "llm-bench run --config config/<name>.toml      # writes runs/<name>/",
        "llm-bench publish --config config/<name>.toml  # writes docs/results/<name>.md and this page",
        "```",
    ]
    paths.LEADERBOARD.parent.mkdir(parents=True, exist_ok=True)
    paths.LEADERBOARD.write_text("\n".join(lines) + "\n")
    return paths.LEADERBOARD


def publish(config: Path | None, batch: str = "") -> list[Path]:
    """Write the result page of a config, when one is given, and then the leaderboard.

    Args:
        config: A config file in ``config/``, or None to write only the leaderboard.
        batch: Start stamp of the batch to publish, or an empty string for the newest batch of the config.

    Returns:
        Paths of the written files.
    """
    written = [write_result_page(load_experiment(config), batch)] if config else []
    return [*written, write_leaderboard()]
