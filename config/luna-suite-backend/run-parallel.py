import json
import platform
import sys
import time
from collections import Counter
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from dataclasses import replace

from llm_bench import paths, runs
from llm_bench.agents.base import Limits
from llm_bench.cli import endpoint, select
from llm_bench.context import context_need
from llm_bench.experiments import load_experiment
from llm_bench.runlog import RunLog
from llm_bench.tasks import load_task, task_ids
from llm_bench.term import Painter


# Adapted from the Muse Glimmer parallel launcher.
experiment = load_experiment(paths.CONFIGS / "luna-suite.toml")
model, agent = select(experiment.definitions, experiment.name, "")
if experiment.agent_version and agent.version() != experiment.agent_version:
    raise SystemExit(f"The experiment requires agent version {experiment.agent_version}")
limits = Limits(max_steps=experiment.max_steps, max_minutes=experiment.max_minutes,
                context_tokens=model.context_tokens)
log = RunLog(sys.stdout, Painter(False), width=160)
tasks = [load_task(task_id) for task_id in task_ids(experiment.tasks)]
tasks = [replace(task, skip_reason="Virtual shopping requires the built-in agent")
         if task.topic == "shopping" and not task.skip_reason else task for task in tasks]
log.header(model.name, agent.name, agent.version(), len(tasks) * experiment.runs, limits, model.reasoning_effort)
with endpoint(model) as active:
    if runs.preflight([task for task in tasks if not task.skip_reason], active, agent, log):
        sys.exit(2)
    records_path = paths.RUNS / model.name / "results.jsonl"
    records = [json.loads(line) for line in records_path.read_text().splitlines()] if records_path.exists() else []
    batches = {record["batch"] for record in records}
    if len(batches) > 1 or any(record["config_digest"] != experiment.digest for record in records):
        raise SystemExit("Existing results belong to a different experiment")
    batch = next(iter(batches), time.strftime("%Y%m%d-%H%M%S"))
    completed = Counter(record["task"] for record in records)
    tag = runs.BatchTag(batch, experiment.digest,
                        limits.max_minutes, limits.max_steps, agent.overhead_tokens(active)[0],
                        platform.platform(), runs.sandbox_backend())
    # Generate the aggregate report only after the workers have stopped.
    report = runs.report
    runs.report = lambda _: None
    jobs = []
    for task in tasks:
        need = context_need(task, active, agent).needed if not task.skip_reason else 0
        if task.skip_reason or need > limits.context_tokens:
            for _ in range(experiment.runs - completed[task.id]):
                runs.skip_task(task, active, agent, limits.context_tokens, log, tag, needed_tokens=need)
        else:
            jobs.append(task)
    jobs = [task for repetition in range(experiment.runs) for task in jobs
            if repetition >= completed[task.id]]
    print(f"Resuming batch {batch}: {len(records)} recorded attempts, {len(jobs)} runnable attempts remaining", flush=True)

    def perform(task):
        worker_log = RunLog(sys.stdout, Painter(False), quiet=True, width=160)
        print(f"START {task.id}", flush=True)
        return runs.run_model(task, active, agent, limits, worker_log, tag)

    outcomes = []
    with ThreadPoolExecutor(max_workers=2) as pool:
        remaining = iter(jobs)
        pending = {pool.submit(perform, next(remaining)) for _ in range(min(2, len(jobs)))}
        invalid_streak = 0
        while pending:
            done, pending = wait(pending, return_when=FIRST_COMPLETED)
            for future in done:
                result = future.result()
                outcomes.append(result)
                invalid_streak = invalid_streak + 1 if result is None else 0
            if invalid_streak >= runs.MAX_INVALID_IN_A_ROW:
                print("Stopping submission after consecutive invalid runs", flush=True)
                remaining = iter(())
            for _ in done:
                task = next(remaining, None)
                if task is not None:
                    pending.add(pool.submit(perform, task))
    report(model.name)
    print(f"Completed {len(outcomes)} of {len(jobs)} runnable attempts; {sum(x is True for x in outcomes)} passed; {sum(x is None for x in outcomes)} invalid", flush=True)
    sys.exit(0 if len(outcomes) == len(jobs) else 2)
