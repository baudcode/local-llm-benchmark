"""Run this four-worker experiment or rebuild its report from public measurements."""

import argparse
import json
import platform
import sys
import tempfile
from collections import Counter
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from pathlib import Path
from threading import Lock
from unittest.mock import patch

from llm_bench import budget, paths, runs
from llm_bench.agents import builtin
from llm_bench.cli import select
from llm_bench.context import context_need
from llm_bench.experiments import load_experiment
from llm_bench.leaderboard import publish
from llm_bench.runlog import RunLog
from llm_bench.tasks import load_task, task_ids
from llm_bench.term import Painter

HERE = Path(__file__).resolve().parent
CONFIG = HERE.with_name(HERE.name.removesuffix("-backend") + ".toml")
WORKERS = 4


def verify(experiment, tasks):
    """Check the recorded suite and publish from a temporary copy, separate from local attempts."""
    source = HERE / "recorded-results.jsonl"
    records = [json.loads(line) for line in source.read_text().splitlines()]
    expected = Counter({task.id: experiment.runs for task in tasks})
    if Counter(r["task"] for r in records) != expected or len({r["stamp"] for r in records}) != len(records):
        raise ValueError("Unexpected task counts or duplicate attempts")
    digest = experiment.digest
    limits = {task.id: experiment.budget.limits(task, experiment.model.context_tokens) for task in tasks}
    for record in records:
        limit = limits[record["task"]]
        if record["passed"] != all(record["checks"].values()):
            raise ValueError(f"Grade disagrees with checks at {record['stamp']}")
        if (record["config_digest"] != digest or record["invalid"]
                or record["time_limit_minutes"] != limit.max_minutes or record["token_limit"] != limit.max_tokens
                or record["context_tokens"] != limit.context_tokens or record["agent_name"] != experiment.model.agent):
            raise ValueError(f"Unexpected settings at {record['stamp']}")
    (batch,) = {record["batch"] for record in records}
    with tempfile.TemporaryDirectory() as tmp, patch.object(paths, "RUNS", Path(tmp)):
        dest = paths.RUNS / experiment.name
        dest.mkdir()
        (dest / "results.jsonl").write_bytes(source.read_bytes())
        print(*publish(CONFIG, batch), sep="\n")


def replay(experiment, tasks):
    model, agent = select(experiment.definitions, experiment.name, None)
    if agent.version() != experiment.agent_version:
        raise SystemExit(f"Expected agent version {experiment.agent_version}")
    run_budget = experiment.budget.effective(agent.uses_token_and_reply_limits)
    log = RunLog(sys.stdout, Painter(False))
    log.header(model.name, agent.name, agent.version(), len(tasks) * experiment.runs,
               model.context_tokens, run_budget.describe(), model.reasoning_effort)
    if (paths.RUNS / model.name / "results.jsonl").exists():
        raise SystemExit("Use a fresh results directory for this batch")
    if runs.preflight(tasks, model, agent, log):
        raise SystemExit(2)
    tag = runs.BatchTag.of(run_budget, experiment.digest, agent.overhead_tokens(model)[0],
                           platform.platform(), runs.sandbox_backend())
    for task in tasks:
        if task.skip_reason or context_need(task, model, agent).needed > model.context_tokens:
            raise SystemExit(f"Cannot run {task.id} with the recorded settings")

    output_lock = Lock()

    class WorkerLog(RunLog):
        def _print(self, line="", always=False):
            with output_lock:
                super()._print(line, always)

    def perform(task):
        progress = WorkerLog(sys.stdout, Painter(False), quiet=True, width=160)
        with output_lock:
            print(f"START {task.id}", flush=True)
        limits = run_budget.limits(task, model.context_tokens)
        return runs.run_model(task, model, agent, limits, progress, tag)

    # Render once when all four workers have closed their files.
    queue = iter(tasks * experiment.runs)
    invalid = 0
    with patch.object(runs, "report", return_value=None), ThreadPoolExecutor(max_workers=WORKERS) as pool:
        pending = {pool.submit(perform, next(queue)) for _ in range(WORKERS)}
        while pending:
            done, pending = wait(pending, return_when=FIRST_COMPLETED)
            for future in done:
                invalid = invalid + 1 if future.result() is None else 0
                if invalid >= runs.MAX_INVALID_IN_A_ROW:
                    raise SystemExit("Consecutive invalid attempts")
            for _ in done:
                task = next(queue, None)
                if task is not None:
                    pending.add(pool.submit(perform, task))
    print(runs.report(model.name))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["verify", "run", "publish"])
    action = parser.parse_args().action

    # Apply the same floor to the digest, task limits and report.
    budget.MIN_TASK_MINUTES = 20.0
    experiment = load_experiment(CONFIG)
    tasks = [load_task(name) for name in task_ids(experiment.tasks)]
    if action == "verify":
        verify(experiment, tasks)
    elif action == "publish":
        print(*publish(CONFIG), sep="\n")
    else:
        request_reply = builtin.request_reply

        def required_reply(url, body, *args, **kwargs):
            if url.endswith("/chat/completions") and body.get("tools"):
                body = {**body, "tool_choice": "required"}
            return request_reply(url, body, *args, **kwargs)

        with patch.object(builtin, "request_reply", required_reply):
            replay(experiment, tasks)


if __name__ == "__main__":
    main()
