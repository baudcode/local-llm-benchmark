"""Result table of a model, with the runs of each agent kept separate."""

import json
import time
from pathlib import Path

from llm_bench import paths
from llm_bench.tasks import load_task, task_ids

MAX_MINUTES_NOTE = "the time column shows the time used of the time limit of the run. By default the time limit of a task is its human time, at least 10 min. Runs from before the task time limits had 20 min and 80 replies unless the run command changed it"
HEADER_NOTE = (
    "The Agent column is the agent program and its version; `builtin` is `llm_bench/agents/builtin.py`. The column Finish refused counts the times "
    "the agent got the message that an answer file was missing; +warn means the model got the budget warning. Cut outputs counts the tool outputs "
    "that the agent shortened. INVALID rows do not measure the model and are not in the totals."
)


def agent_of(record: dict[str, object]) -> str:
    """Return the agent of a result record. A record without a name is from the built-in agent."""
    return str(record.get("agent_name", "builtin"))


def _running_rows(out: Path, done: set[str]) -> list[str]:
    """Build table rows for transcripts that have no result yet."""
    rows = []
    for transcript in sorted(out.glob("*.jsonl")):
        if transcript.name == "results.jsonl" or transcript.name in done:
            continue
        lines = [json.loads(line) for line in transcript.read_text().splitlines() if line.strip()]
        usage = [line.get("usage") or {} for line in lines if "step" in line]
        task_id = transcript.stem.rsplit("-", 2)[0]
        prompt = sum(int(u.get("prompt_tokens", 0)) for u in usage)
        completion = sum(int(u.get("completion_tokens", 0)) for u in usage)
        rows.append(f"| `{task_id}` | | running | | {len(usage)} | {prompt:,} | {completion:,} | | | | | |")
    return rows


def _record_row(rec: dict[str, object]) -> str:
    """Build the table row of one run."""
    stats = rec["agent"]
    checks = f"{sum(rec['checks'].values())}/{len(rec['checks'])}"
    limit = rec.get("time_limit_minutes")
    minutes = f"{stats['seconds'] / 60:.1f} of {limit:g} min" if limit else f"{stats['seconds'] / 60:.1f} min"
    result = "INVALID" if rec.get("invalid") else "PASS" if rec["passed"] else "fail"
    helped = f"{stats.get('finish_rejections', 0)}{' +warn' if stats.get('budget_warning') else ''}"
    agent = f"{agent_of(rec)} v{rec.get('agent_version', 1)}"
    return (
        f"| `{rec['task']}` | {rec['topic']} | {result} | {checks} | {stats['steps']} | {stats['prompt_tokens']:,} | {stats['completion_tokens']:,} | {minutes} "
        f"| {rec.get('invalid') or stats['stop_reason']} | {helped} | {stats.get('cut_outputs', '?')} | {agent} |"
    )


def _total_line(agent: str, records: list[dict[str, object]]) -> str:
    """Build the total of the runs of one agent."""
    valid = [rec for rec in records if not rec.get("invalid")]
    passed = sum(rec["passed"] for rec in valid)
    prompt = sum(rec["agent"]["prompt_tokens"] for rec in records)
    completion = sum(rec["agent"]["completion_tokens"] for rec in records)
    minutes = sum(rec["agent"]["seconds"] for rec in records) / 60
    return f"**Total, `{agent}`:** {passed} of {len(valid)} valid runs passed, {len(records) - len(valid)} runs not valid. {prompt:,} prompt tokens, {completion:,} completion tokens, {minutes:.0f} min agent time."


def _topic_rows(records: list[dict[str, object]]) -> list[str]:
    """Build one row for each topic and agent, from the valid runs."""
    valid = [rec for rec in records if not rec.get("invalid")]
    rows = []
    for topic, agent in sorted({(rec["topic"], agent_of(rec)) for rec in valid}):
        group = [rec for rec in valid if (rec["topic"], agent_of(rec)) == (topic, agent)]
        rows.append(f"| {topic} | {agent} | {sum(rec['passed'] for rec in group)} | {len(group)} |")
    return rows


def report(model: str) -> Path:
    """Write the result table of a model to ``runs/<model>/RESULTS.md``.

    Args:
        model: Model name, which is also the folder name in ``runs/``.

    Returns:
        Path of the written table.
    """
    out = paths.RUNS / model
    results_file = out / "results.jsonl"
    everything = [json.loads(line) for line in results_file.read_text().splitlines()] if results_file.exists() else []
    records = [rec for rec in everything if "skipped" not in rec]
    ran = {(rec["task"], agent_of(rec)) for rec in records}
    skipped = {(rec["task"], agent_of(rec)): rec for rec in everything if "skipped" in rec}
    skipped = {key: rec for key, rec in skipped.items() if key not in ran or rec.get("skip_kind") == "unavailable"}
    lines = [f"# Results of `{model}`", "", f"Updated: {time.strftime('%Y-%m-%d %H:%M:%S')}. Limit: {MAX_MINUTES_NOTE}. {HEADER_NOTE}", ""]
    lines += [
        "| Task | Topic | Result | Checks | Replies | Prompt tokens | Completion tokens | Time | Stop reason | Finish refused | Cut outputs | Agent |",
        "|---|---|---|---|---:|---:|---:|---:|---|---|---:|---|",
    ]
    lines += [_record_row(rec) for rec in records]
    running = _running_rows(out, {rec["transcript"] for rec in records})
    lines += running
    lines += [f"| `{task}` | {rec['topic']} | SKIPPED | | | | | | {rec['skipped']} | | | {agent} |" for (task, agent), rec in skipped.items()]
    started = {rec["task"] for rec in records} | {row.split("`")[1] for row in running} | {task for task, _ in skipped}
    for task_id in task_ids("all"):
        if task_id in started:
            continue
        task = load_task(task_id)
        status = "SKIPPED" if task.skip_reason else "not run"
        lines.append(f"| `{task_id}` | {task.topic} | {status} | | | | | | {task.skip_reason} | | | |")
    lines.append("")
    for agent in sorted({agent_of(rec) for rec in records}):
        lines += [_total_line(agent, [rec for rec in records if agent_of(rec) == agent]), ""]
    scored = sorted((rec for rec in records if rec.get("passed") and "score" in rec),
                    key=lambda rec: (rec["task"], rec["score"], rec["stamp"]))
    if scored:
        lines += ["## Scored runs", "", "Lower scores are better within each task.", "",
                  "| Task | Agent | Run | Score |", "|---|---|---|---:|"]
        lines += [
            f"| `{rec['task']}` | {agent_of(rec)} | {rec['stamp']} | {rec['score']} |"
            for rec in scored
        ]
        lines.append("")
    if skipped:
        for unavailable, heading in ((False, "Tasks that do not fit this model"), (True, "Tasks skipped for availability")):
            notes = [f"- `{task}` ({agent}): {rec['skipped']}" for (task, agent), rec in skipped.items() if (rec.get("skip_kind") == "unavailable") == unavailable]
            if notes:
                lines += [f"## {heading}", "", *notes, ""]
    lines += ["## By topic", "", "| Topic | Agent | Passed | Runs |", "|---|---|---:|---:|"]
    lines += _topic_rows(records)
    table = out / "RESULTS.md"
    out.mkdir(parents=True, exist_ok=True)
    table.write_text("\n".join(lines) + "\n")
    return table
