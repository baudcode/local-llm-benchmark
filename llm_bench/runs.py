"""Run tasks with a model and an agent, and decide if each run measures the model."""

import json
import time
from dataclasses import asdict
from datetime import datetime
from pathlib import Path

from llm_bench import paths
from llm_bench.agents.base import Agent, Limits, RunStats
from llm_bench.clean import remove
from llm_bench.context import ContextNeed, context_need
from llm_bench.models import ModelDef, server_context
from llm_bench.report import report
from llm_bench.runlog import RunLog, count
from llm_bench.sandbox import Workspace, make_run_tmp, run_bash
from llm_bench.tasks import Task, grade, prepare

MAX_INVALID_IN_A_ROW = 2


def invalid_reason(stats: RunStats, grader_exit: int, context_tokens: int) -> str:
    """Return why a run does not measure the model, or an empty string for a valid run."""
    if stats.stop_reason == "api_error":
        return "the endpoint returned errors"
    if stats.stop_reason == "agent_error":
        return "the agent program stopped with an error"
    if stats.steps == 0:
        return "the model gave no reply"
    if stats.max_prompt_tokens > 0.95 * context_tokens:
        return f"the prompt reached {stats.max_prompt_tokens} of {context_tokens} context tokens"
    if grader_exit == 124:
        return "the grader reached its time limit"
    return ""


def task_env(task: Task) -> Path | None:
    """Return the pinned Python environment of a task, when it exists."""
    env_dir = task.path / "tests" / ".venv"
    return env_dir if (env_dir / "bin" / "python").exists() else None


def preflight(tasks: list[Task], model: ModelDef, agent: Agent, log: RunLog) -> list[str]:
    """Check the agent, the endpoint and the sandbox of each task before a run starts.

    Args:
        tasks: Tasks that the run will do.
        model: Model of the run.
        agent: Agent of the run.
        log: Progress output; it shows each check.

    Returns:
        Problems found. An empty list means the run can start.
    """
    probe = paths.WORK_ROOT / "preflight" / "work"
    probe.mkdir(parents=True, exist_ok=True)
    log.stage("Preflight")
    log.info("endpoint", model.base_url)
    log.info("agent check", f"one request with the agent {agent.name}; the model must answer with a tool call")
    start = time.time()
    problems = agent.preflight(model, Workspace(probe.resolve()))
    if not problems:
        log.passed(f"agent and endpoint ({time.time() - start:.1f} s)")
        log.passed(f"agent overhead: {agent.overhead_tokens(model)[0]:,} tokens")
    unique = list({task.id: task for task in tasks}.values())
    log.info("sandbox check", f"write test and task Python for {count(len(unique), 'task')} in {probe}")
    before = len(problems)
    for task in unique:
        env_dir = task_env(task)
        space = Workspace(probe.resolve(), env_dir)
        command = "touch probe.txt && ls probe.txt" + (" && python -c 'print(1)'" if env_dir else "")
        if "[exit code 0]" not in run_bash(command, space, 60):
            problems.append(f"{task.id}: the sandbox cannot write the work folder or run the task Python")
        if (task.path / "tests" / "pyproject.toml").exists() and not env_dir:
            problems.append(f"{task.id}: the grader environment does not exist. Run `llm-bench check {task.id}` first.")
    if len(problems) == before:
        log.passed(f"sandbox and task Python: {count(len(unique), 'task')}")
    for problem in problems:
        log.problem(problem)
    return problems


def run_model(task: Task, model: ModelDef, agent: Agent, limits: Limits, log: RunLog) -> bool | None:
    """Let an agent do one task with a model in a sandboxed work folder, then grade it.

    Args:
        task: The task to run.
        model: Model of the run.
        agent: Agent of the run.
        limits: Reply limit, time limit (without grading) and context size.
        log: Progress output; it shows the folders, each action of the agent and the grade.

    Returns:
        True or False for the grade of a valid run, None when the run is not valid.
    """
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    workdir = paths.WORK_ROOT / model.name / task.id / stamp / "work"
    workdir.mkdir(parents=True)
    prepare(task, workdir)
    out = paths.RUNS / model.name
    out.mkdir(parents=True, exist_ok=True)
    transcript = out / f"{task.id}-{stamp}.jsonl"
    env_dir = task_env(task)
    tmp = make_run_tmp()
    space = Workspace(workdir.resolve(), env_dir, task.outputs, tmp)
    log.info("work folder", str(workdir))
    log.info("transcript", str(transcript))
    log.info("python", str(env_dir) if env_dir else "no task environment")
    log.info("answer files", ", ".join(task.outputs) or "none; the task changes files that exist")
    log.note(f"agent {agent.name} started")
    try:
        stats = agent.run(space, model, limits, transcript, log)
    finally:
        remove(tmp)
    log.note(
        f"agent stopped: {stats.stop_reason} · {count(stats.steps, 'reply', 'replies')} · {stats.prompt_tokens:,} prompt tokens · {stats.completion_tokens:,} completion tokens · {stats.seconds:.0f} s"
    )
    log.note(f"grading with tests/grade.sh, limit {task.grade_timeout_s} s")
    result = grade(task, workdir)
    invalid = invalid_reason(stats, result.exit_code, limits.context_tokens)
    record = {"task": task.id, "topic": task.topic, "model": model.name, "stamp": stamp, "passed": result.passed and not invalid, "invalid": invalid, "checks": result.checks}
    record |= {
        "reasoning_effort": model.reasoning_effort,
        "agent_name": agent.name,
        "agent_version": agent.version(),
        "agent": asdict(stats),
        "workdir": str(workdir),
        "transcript": transcript.name,
        "log_tail": result.log_tail[-1200:],
    }
    if model.remote_session:
        record["remote_session"] = model.remote_session
        record["context_tokens"] = limits.context_tokens
    with (out / "results.jsonl").open("a") as handle:
        handle.write(json.dumps(record) + "\n")
    report(model.name)
    failed = [name for name, passed in result.checks.items() if not passed]
    if failed:
        log.note(f"checks that did not pass: {', '.join(failed)}", warn=True)
    verdict = f"INVALID ({invalid})" if invalid else "PASS" if result.passed else "fail"
    text = f"{task.id}: {verdict}  checks {sum(result.checks.values())}/{len(result.checks)}  steps {stats.steps}  {stats.seconds:.0f} s  stop={stats.stop_reason}"
    log.result(text, "invalid" if invalid else "pass" if result.passed else "fail")
    return None if invalid else result.passed


def skip_task(task: Task, model: ModelDef, agent: Agent, need: ContextNeed, context_tokens: int, log: RunLog) -> None:
    """Record that a task does not fit the context of the model with this agent, without a run."""
    out = paths.RUNS / model.name
    out.mkdir(parents=True, exist_ok=True)
    reason = f"needs {need.needed:,} tokens, the model has {context_tokens:,}"
    record = {"task": task.id, "topic": task.topic, "model": model.name, "agent_name": agent.name, "stamp": time.strftime("%Y%m%d-%H%M%S"), "skipped": reason, "needed_tokens": need.needed}
    if model.remote_session:
        record["remote_session"] = model.remote_session
        record["context_tokens"] = context_tokens
    with (out / "results.jsonl").open("a") as handle:
        handle.write(json.dumps(record) + "\n")
    report(model.name)
    log.result(f"{task.id}: SKIPPED ({reason})", "skipped")


def run_batch(tasks: list[Task], model: ModelDef, agent: Agent, max_steps: int, max_minutes: float, log: RunLog) -> int:
    """Run tasks in sequence and show the progress. Stop when the setup looks broken."""
    context_tokens = server_context(model)
    limits = Limits(max_steps=max_steps, max_minutes=max_minutes, context_tokens=context_tokens)
    log.header(model.name, agent.name, agent.version(), len(tasks), limits, model.reasoning_effort)
    if preflight(tasks, model, agent, log):
        log.summary("preflight failed, no run started")
        return 2
    outcomes: list[bool | None] = []
    for index, task in enumerate(tasks, 1):
        log.task(index, len(tasks), task.id, task.topic)
        need = context_need(task, model, agent)
        log.info("context", f"needs {need.needed:,} of {context_tokens:,} tokens ({need.needed / context_tokens:.0%})")
        if need.needed > context_tokens:
            skip_task(task, model, agent, need, context_tokens, log)
            continue
        outcomes.append(run_model(task, model, agent, limits, log))
        if outcomes[-MAX_INVALID_IN_A_ROW:] == [None] * MAX_INVALID_IN_A_ROW:
            log.problem(f"stopped: {MAX_INVALID_IN_A_ROW} runs in a row are not valid. Correct the setup before you continue.")
            return 2
    valid = [o for o in outcomes if o is not None]
    log.summary(f"passed {sum(valid)} of {len(valid)} valid runs, {len(outcomes) - len(valid)} not valid, results in {paths.RUNS / model.name / 'RESULTS.md'}")
    return 0
