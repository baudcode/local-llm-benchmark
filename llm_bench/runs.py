"""Run tasks with a model and an agent, and decide if each run measures the model."""

import json
import platform
import time
from dataclasses import asdict, dataclass, replace
from datetime import datetime
from pathlib import Path

from llm_bench.agents.builtin import BuiltinAgent
from llm_bench.feedback import Feedback
from llm_bench import paths
from llm_bench.agents.base import Agent, Limits, RunStats
from llm_bench.budget import Budget
from llm_bench.clean import remove
from llm_bench.context import context_need
from llm_bench.models import ModelDef, server_context
from llm_bench.report import report
from llm_bench.runlog import RunLog, count
from llm_bench.sandbox import Workspace, make_run_tmp, run_bash, sandbox_backend, sandbox_problem, stage_flutter_cache
from llm_bench.tasks import Task, grade, prepare

MAX_INVALID_IN_A_ROW = 2


@dataclass(frozen=True)
class BatchTag:
    """Identity and limits of one batch. Each record of the batch stores these fields.

    ``max_minutes`` is None when the time limit comes from each task. Each run record has the limits of its own run
    in ``time_limit_minutes`` and ``token_limit``.
    """

    batch: str
    config_digest: str
    max_minutes: float | None
    max_steps: int | None
    agent_overhead_tokens: int
    controller_platform: str = ""
    sandbox_backend: str = ""
    time_factor: float | None = None
    tokens_per_minute: int = 0

    @classmethod
    def of(cls, budget: Budget, digest: str, overhead: int, controller: str = "", backend: str = "") -> "BatchTag":
        """Build the tag of a batch that starts now."""
        factor = budget.time_factor if budget.max_minutes is None else None
        return cls(time.strftime("%Y%m%d-%H%M%S"), digest, budget.max_minutes, budget.step_limit, overhead, controller, backend, factor, budget.token_rate)


def invalid_reason(stats: RunStats, grader_exit: int, context_tokens: int) -> str:
    """Return why a run does not measure the model, or an empty string for a valid run."""
    if stats.stop_reason == "api_error":
        return "the endpoint returned errors"
    if stats.stop_reason == "agent_error":
        return "the agent program stopped with an error"
    if stats.steps == 0 and not stats.partial_reply:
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


def preflight(tasks: list[Task], model: ModelDef, agent: Agent, log: RunLog, *, sandbox: bool = True) -> list[str]:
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
    problem = sandbox_problem(sandbox)
    if problem:
        log.problem(problem)
        return [problem]
    log.info("endpoint", model.base_url)
    log.info("agent check", f"one request with the agent {agent.name}; the model must answer with a tool call")
    start = time.time()
    problems = agent.preflight(model, Workspace(probe.resolve(), sandbox=sandbox))
    if not problems:
        log.passed(f"agent and endpoint ({time.time() - start:.1f} s)")
        log.passed(f"agent overhead: {agent.overhead_tokens(model)[0]:,} tokens")
    unique = list({task.id: task for task in tasks}.values())
    check_name = "sandbox" if sandbox else "workspace"
    log.info(f"{check_name} check", f"write test and task Python for {count(len(unique), 'task')} in {probe}")
    before = len(problems)
    for task in unique:
        env_dir = task_env(task)
        space = Workspace(probe.resolve(), env_dir, sandbox=sandbox)
        command = "touch probe.txt && ls probe.txt" + (" && python -c 'print(1)'" if env_dir else "")
        if "[exit code 0]" not in run_bash(command, space, 60):
            problems.append(f"{task.id}: could not write the work folder or run the task Python")
        if (task.path / "tests" / "pyproject.toml").exists() and not env_dir:
            problems.append(f"{task.id}: the grader environment does not exist. Run `llm-bench check {task.id}` first.")
    if len(problems) == before:
        log.passed(f"{check_name} and task Python: {count(len(unique), 'task')}")
    for problem in problems:
        log.problem(problem)
    return problems


def run_model(task: Task, model: ModelDef, agent: Agent, limits: Limits, log: RunLog, tag: BatchTag) -> bool | None:
    """Let an agent do one task with a model in a sandboxed work folder, then grade it.

    Args:
        task: The task to run.
        model: Model of the run.
        agent: Agent of the run.
        limits: Time limit (without grading), token and reply limits, and context size.
        log: Progress output; it shows the folders, each action of the agent and the grade.
        tag: Identity of the batch; the record stores it.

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
    log.info("work folder", str(workdir))
    log.info("transcript", str(transcript))
    log.info("python", str(env_dir) if env_dir else "no task environment")
    log.info("answer files", ", ".join(task.outputs) or "none; the task changes files that exist")
    extra = (f", {limits.max_tokens:,} tokens" if limits.max_tokens else "") + (f", {limits.max_steps} replies" if limits.max_steps else "")
    log.info("budget", f"{limits.max_minutes:g} min" + extra)
    log.note(f"agent {agent.name} started")
    try:
        sandbox = tag.sandbox_backend != "none"
        flutter_cache = stage_flutter_cache(tmp) if sandbox and task.topic.startswith("flutter-") else None
        space = Workspace(workdir.resolve(), env_dir, task.outputs, tmp, flutter_cache, sandbox, images=task.images)
        if task.topic == "regex" and isinstance(agent, BuiltinAgent):
            space.feedback = Feedback(task.id.removeprefix("regex-"))
        if task.topic == "shopping":
            from llm_bench.shopping import session_for
            space.shopping = session_for(task.id, space.workdir)
        stats = agent.run(space, model, limits, transcript, log)
    finally:
        remove(tmp)
    log.note(
        f"agent stopped: {stats.stop_reason} · {count(stats.steps, 'reply', 'replies')} · {stats.prompt_tokens:,} prompt tokens · {stats.completion_tokens:,} completion tokens · {stats.seconds:.0f} s"
    )
    log.note(f"grading with tests/grade.sh, limit {task.grade_timeout_s} s")
    result = grade(task, workdir)
    if space.feedback is not None:
        space.feedback.finalize(workdir, result, transcript)
    invalid = invalid_reason(stats, result.exit_code, limits.context_tokens)
    record = {"task": task.id, "topic": task.topic, "model": model.name, "stamp": stamp, "passed": result.passed and not invalid, "invalid": invalid, "checks": result.checks}
    if result.score is not None and not invalid:
        record["score"] = result.score
    if result.points is not None and not invalid:
        record["points"] = result.points
    if result.metrics is not None and not invalid:
        record["metrics"] = result.metrics
    record |= {
        "reasoning_effort": model.reasoning_effort,
        "agent_name": agent.name,
        "agent_version": agent.version(),
        "agent": asdict(stats),
        "workdir": str(workdir),
        "transcript": transcript.name,
        "log_tail": result.log_tail[-1200:],
    }
    record |= asdict(tag)
    record |= {"context_tokens": limits.context_tokens, "time_limit_minutes": limits.max_minutes, "token_limit": limits.max_tokens}
    if model.remote_session:
        record["remote_session"] = model.remote_session
    with (out / "results.jsonl").open("a") as handle:
        handle.write(json.dumps(record) + "\n")
    report(model.name)
    failed = [name for name, passed in result.checks.items() if not passed]
    if failed:
        log.note(f"checks that did not pass: {', '.join(failed)}", warn=True)
    verdict = f"INVALID ({invalid})" if invalid else "PASS" if result.passed else "fail"
    text = f"{task.id}: {verdict}  checks {sum(result.checks.values())}/{len(result.checks)}  steps {stats.steps}  {stats.seconds:.0f} s  stop={stats.stop_reason}"
    if "score" in record:
        text += f"  score={record['score']}"
    if "points" in record:
        text += f"  points={record['points']}"
    log.result(text, "invalid" if invalid else "pass" if result.passed else "fail")
    return None if invalid else result.passed


def skip_task(task: Task, model: ModelDef, agent: Agent, context_tokens: int, log: RunLog, tag: BatchTag, *, needed_tokens: int = 0) -> None:
    """Record a task availability or context limit without running the task."""
    out = paths.RUNS / model.name
    out.mkdir(parents=True, exist_ok=True)
    reason = task.skip_reason or f"needs {needed_tokens:,} tokens, the model has {context_tokens:,}"
    record = {"task": task.id, "topic": task.topic, "model": model.name, "agent_name": agent.name, "stamp": time.strftime("%Y%m%d-%H%M%S"), "skipped": reason}
    record.update({"skip_kind": "unavailable"} if task.skip_reason else {"needed_tokens": needed_tokens})
    record |= asdict(tag)
    if context_tokens:
        record["context_tokens"] = context_tokens
    if model.remote_session:
        record["remote_session"] = model.remote_session
    with (out / "results.jsonl").open("a") as handle:
        handle.write(json.dumps(record) + "\n")
    report(model.name)
    log.result(f"{task.id}: SKIPPED ({reason})", "skipped")


def run_batch(tasks: list[Task], model: ModelDef, agent: Agent, budget: Budget, log: RunLog, digest: str = "", *, sandbox: bool = True) -> int:
    """Run tasks in sequence and show the progress. Stop when the setup looks broken.

    Args:
        tasks: Tasks of the batch, with one entry for each run.
        model: Model of the batch, with its endpoint resolved.
        agent: Agent of the batch.
        budget: Time, token and reply limits; the time limit of a run does not include grading.
        log: Progress output.
        digest: Hash of the settings of the batch; `publish` compares it with the config.

    Returns:
        0 when the batch is complete, 2 when the preflight failed or the stop rule stopped the batch.
    """
    if not getattr(agent, "supports_images", False):
        tasks = [
            replace(task, skip_reason=f"agent {agent.name} does not support image inputs")
            if task.images and not task.skip_reason else task
            for task in tasks
        ]
    if not isinstance(agent, BuiltinAgent):
        tasks = [
            replace(task, skip_reason="Virtual shopping requires the built-in agent")
            if task.topic == "shopping" and not task.skip_reason else task
            for task in tasks
        ]
    counts = getattr(agent, "uses_token_and_reply_limits", False)
    budget = budget.effective(counts)
    runnable = [task for task in tasks if not task.skip_reason]
    if not runnable:
        tag = BatchTag.of(budget, digest, 0)
        for task in tasks:
            skip_task(task, model, agent, model.context_tokens, log, tag)
        log.summary("all selected tasks are skipped")
        return 0
    context_tokens = server_context(model)
    limits = {task.id: budget.limits(task, context_tokens) for task in runnable}
    log.header(model.name, agent.name, agent.version(), len(tasks), context_tokens, budget.describe(time_only=not counts), model.reasoning_effort)
    backend = sandbox_backend(sandbox)
    log.info("sandbox", backend)
    if preflight(runnable, model, agent, log, sandbox=sandbox):
        log.summary("preflight failed, no run started")
        return 2
    tag = BatchTag.of(budget, digest, agent.overhead_tokens(model)[0], platform.platform(), backend)
    outcomes: list[bool | None] = []
    for index, task in enumerate(tasks, 1):
        log.task(index, len(tasks), task.id, task.topic)
        if task.skip_reason:
            skip_task(task, model, agent, context_tokens, log, tag)
            continue
        need = context_need(task, model, agent)
        log.info("context", f"needs {need.needed:,} of {context_tokens:,} tokens ({need.needed / context_tokens:.0%})")
        if need.needed > context_tokens:
            skip_task(task, model, agent, context_tokens, log, tag, needed_tokens=need.needed)
            continue
        outcomes.append(run_model(task, model, agent, limits[task.id], log, tag))
        if outcomes[-MAX_INVALID_IN_A_ROW:] == [None] * MAX_INVALID_IN_A_ROW:
            log.problem(f"stopped: {MAX_INVALID_IN_A_ROW} runs in a row are not valid. Correct the setup before you continue.")
            return 2
    valid = [o for o in outcomes if o is not None]
    log.summary(f"passed {sum(valid)} of {len(valid)} valid runs, {len(outcomes) - len(valid)} not valid, results in {paths.RUNS / model.name / 'RESULTS.md'}")
    return 0
