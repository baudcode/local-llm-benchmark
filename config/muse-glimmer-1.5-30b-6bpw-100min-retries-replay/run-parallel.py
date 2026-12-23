import platform
import sys
import time
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait

from llm_bench import paths, runs
from llm_bench.agents.base import Limits
from llm_bench.agents.builtin import BuiltinAgent
from llm_bench.context import context_need
from llm_bench.experiments import load_experiment
from llm_bench.runlog import RunLog
from llm_bench.tasks import load_task, task_ids
from llm_bench.term import Painter

# Adapted launcher for the original retry workload. Run grader checks first.
experiment = load_experiment(paths.CONFIGS / "muse-glimmer-1.5-30b-6bpw-100min-retries.toml")
model = experiment.model
agent = BuiltinAgent(experiment.definitions.agent(model.agent))
if agent.version() != experiment.agent_version:
    raise SystemExit(f"The experiment requires agent version {experiment.agent_version}")
limits = Limits(max_steps=experiment.max_steps, max_minutes=experiment.max_minutes,
                context_tokens=model.context_tokens)
log = RunLog(sys.stdout, Painter(False), width=160)
ids = task_ids(experiment.tasks)
tasks = [load_task(task_id) for task_id in dict.fromkeys(ids)]
log.header(model.name, agent.name, agent.version(), len(ids), limits, model.reasoning_effort)
if runs.preflight([task for task in tasks if not task.skip_reason], model, agent, log):
    sys.exit(2)

tag = runs.BatchTag(time.strftime('%Y%m%d-%H%M%S'), experiment.digest,
                    limits.max_minutes, limits.max_steps, agent.overhead_tokens(model)[0], platform.platform(), runs.sandbox_backend())
# Reports read transcripts that are still being written. Generate them after the workers finish.
report = runs.report
runs.report = lambda _: None
jobs = []
needs = {task.id: context_need(task, model, agent).needed if not task.skip_reason else 0 for task in tasks}
for task_id in ids:
    task = load_task(task_id)
    need = needs[task.id]
    if task.skip_reason or need > model.context_tokens:
        runs.skip_task(task, model, agent, model.context_tokens, log, tag, needed_tokens=need)
    else:
        jobs.append(task)

def perform(task):
    worker_log = RunLog(sys.stdout, Painter(False), quiet=True, width=160)
    print(f'START {task.id}', flush=True)
    return runs.run_model(task, model, agent, limits, worker_log, tag)

outcomes = []
with ThreadPoolExecutor(max_workers=6) as pool:
    remaining = iter(jobs)
    pending = {pool.submit(perform, next(remaining)) for _ in range(min(6, len(jobs)))}
    invalid_streak = 0
    while pending:
        done, pending = wait(pending, return_when=FIRST_COMPLETED)
        for future in done:
            result = future.result()
            outcomes.append(result)
            invalid_streak = invalid_streak + 1 if result is None else 0
        if invalid_streak >= runs.MAX_INVALID_IN_A_ROW:
            print('Stopping submission after consecutive invalid runs', flush=True)
            remaining = iter(())
        for _ in done:
            task = next(remaining, None)
            if task is not None:
                pending.add(pool.submit(perform, task))
report(model.name)
print(f'Completed {len(outcomes)} of {len(jobs)} runnable attempts; {sum(x is True for x in outcomes)} passed; {sum(x is None for x in outcomes)} invalid', flush=True)
sys.exit(0 if len(outcomes) == len(jobs) else 2)
