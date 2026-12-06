"""Command line of the benchmark: check and grade tasks, and run them with a model and an agent."""

import argparse
import json
import shutil
import sys
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import asdict, dataclass, replace
from pathlib import Path

from llm_bench.agents import get_agent
from llm_bench.agents.base import Agent
from llm_bench.clean import clean
from llm_bench.context import measure_context, render_context, write_context_report
from llm_bench.experiments import DEFAULT_MAX_MINUTES, DEFAULT_MAX_STEPS, DEFAULT_RUNS, load_experiment
from llm_bench.leaderboard import publish
from llm_bench.llama import llama_endpoint
from llm_bench.login_proxy import with_endpoint
from llm_bench.models import DefinitionError, Definitions, ModelDef, load_definitions
from llm_bench.report import report
from llm_bench.runlog import RunLog
from llm_bench.runs import run_batch
from llm_bench.tasks import check, grade, load_task, prepare, task_ids
from llm_bench.term import Painter, is_terminal, use_color

PIPE_WIDTH = 200


def build_parser() -> argparse.ArgumentParser:
    """Build the argument parser with one sub-command for each action."""
    parser = argparse.ArgumentParser(prog="llm-bench", description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("list", help="Show each task.")
    sub.add_parser("models", help="Show each model and agent of models.toml.")
    sub.add_parser("check", help="Prove a task: the start state fails and the oracle passes.").add_argument("task")
    for name, text in (("prepare", "Copy the start files of a task to a work folder."), ("grade", "Grade a finished work folder.")):
        cmd = sub.add_parser(name, help=text)
        cmd.add_argument("task")
        cmd.add_argument("workdir", type=Path)
    run = sub.add_parser("run", help="Let an agent do tasks with a model.")
    run.add_argument("task", nargs="?", default="", help="all, one task id or a comma-separated list")
    run.add_argument("--model", action="append", default=[], help="Model name in models.toml. Repeat to run a sequence of models.")
    run.add_argument("--config", type=Path, help="Config file in config/. It sets the model, the tasks, the runs and the limits.")
    run.add_argument("--runs", type=int, help=f"Default: {DEFAULT_RUNS}.")
    run.add_argument("--max-steps", type=int, help=f"Default: {DEFAULT_MAX_STEPS}.")
    run.add_argument("--max-minutes", type=float, help=f"Default: {DEFAULT_MAX_MINUTES:g}.")
    run.add_argument("-q", "--quiet", action="store_true", help="Show only problems, the result of each run and the summary.")
    ctx = sub.add_parser("context", help="Write the context need of each task.")
    ctx.add_argument("--model", required=True, help="Model name in models.toml.")
    for cmd in (run, ctx):
        cmd.add_argument("--agent", default="", help="Agent name. Default: the agent of the model definition.")
        cmd.add_argument("--context-tokens", type=int, help="Override the context size for every managed llama.cpp model in this command.")
    sub.add_parser("report", help="Write the result table of a model.").add_argument("--model", required=True)
    publish_cmd = sub.add_parser("publish", help="Write the result page of a config to docs/results/, and the leaderboard.")
    publish_cmd.add_argument("--config", type=Path, help="Config file in config/. Without it, only the leaderboard is written.")
    clean_cmd = sub.add_parser("clean", help="Delete the work folders of earlier runs. Without --yes, only show them.")
    clean_cmd.add_argument("--model", default="", help="Clean only the work folders of this model.")
    clean_cmd.add_argument("--yes", action="store_true", help="Delete. Without it, the command only shows what it would delete.")
    return parser


def select(definitions: Definitions, model_name: str, agent_name: str, context_tokens: int | None = None) -> tuple[ModelDef, Agent]:
    """Resolve the model and the agent of a command from the definition file."""
    model = definitions.model(model_name)
    agent = definitions.agent(agent_name or model.agent)
    if model.codex_login and agent.kind != "codex":
        raise DefinitionError(f"model {model.name} uses a Codex login, which works only with an agent of the kind codex")
    if model.llama and context_tokens is not None:
        model = replace(model, llama=replace(model.llama, context_tokens=context_tokens))
    return model, get_agent(agent)


@contextmanager
def endpoint(model: ModelDef) -> Iterator[ModelDef]:
    """Resolve the model's endpoint for the duration of a command."""
    if model.llama:
        with llama_endpoint(model, model.llama) as active:
            yield active
    else:
        yield with_endpoint(model)


def show_models() -> int:
    """Print the models and agents of the definition file."""
    definitions = load_definitions()
    for model in definitions.models.values():
        size = (model.llama.context_tokens if model.llama else 0) or model.context_tokens
        context = f"{size:,}" if size else "from the server"
        effort = f"  reasoning effort {model.reasoning_effort}" if model.reasoning_effort else ""
        endpoint = model.base_url or f"ChatGPT login of {model.codex_login}"
        if model.llama:
            endpoint = f"llama.cpp on {model.llama.remote.ssh} ({model.llama.setup.name})"
        print(f"model {model.name:28} agent {model.agent:10} context {context:16} {endpoint}{effort}")
    for agent in definitions.agents.values():
        print(f"agent {agent.name:28} kind  {agent.kind:10} {agent.command}")
    return 0


def check_context_override(context_tokens: int | None, models: list[ModelDef]) -> None:
    """Validate a context override before starting any endpoints."""
    if context_tokens is None:
        return
    if context_tokens < 1:
        raise DefinitionError("--context-tokens must be a positive integer")
    if not any(model.llama for model in models):
        raise DefinitionError("--context-tokens requires a managed llama.cpp model")


def show_context(model_name: str, agent_name: str, context_tokens: int | None = None) -> int:
    """Measure the context need of each task, write the Markdown file and print the table.

    A terminal gets a table with colors and bars. A file or a pipe gets the Markdown text.
    """
    model, agent = select(load_definitions(), model_name, agent_name, context_tokens)
    check_context_override(context_tokens, [model])
    with endpoint(model) as active:
        table = measure_context(active, agent)
    path = write_context_report(table)
    if not is_terminal(sys.stdout):
        print(path.read_text())
        return 0
    paint = Painter(use_color(sys.stdout))
    print(render_context(table, paint, shutil.get_terminal_size().columns))
    print(paint(f"  Markdown table: {path}", "dim"))
    return 0


@dataclass(frozen=True)
class BatchPlan:
    """The models of a `run` command and the task batch that each of them does."""

    definitions: Definitions
    models: list[str]
    tasks: str
    runs: int
    max_steps: int
    max_minutes: float


def plan_batch(args: argparse.Namespace) -> BatchPlan:
    """Read the batch of a `run` command from a config file, or from the options and ``models.toml``."""
    options = {"a task": args.task, "--model": args.model, "--agent": args.agent, "--runs": args.runs, "--max-steps": args.max_steps, "--max-minutes": args.max_minutes}
    options["--context-tokens"] = args.context_tokens
    if args.config:
        given = [name for name, value in options.items() if value not in (None, "", [])]
        if given:
            raise DefinitionError(f"--config sets the full batch. Remove {', '.join(given)}, or change the config file.")
        experiment = load_experiment(args.config)
        return BatchPlan(experiment.definitions, [experiment.name], experiment.tasks, experiment.runs, experiment.max_steps, experiment.max_minutes)
    if not args.task or not args.model:
        raise DefinitionError("run needs a task and --model, or --config")
    runs = DEFAULT_RUNS if args.runs is None else args.runs
    max_steps = DEFAULT_MAX_STEPS if args.max_steps is None else args.max_steps
    max_minutes = DEFAULT_MAX_MINUTES if args.max_minutes is None else args.max_minutes
    return BatchPlan(load_definitions(), args.model, args.task, runs, max_steps, max_minutes)


def run_models(args: argparse.Namespace) -> int:
    """Run the same task batch for each selected model in order."""
    plan = plan_batch(args)
    selections = [select(plan.definitions, name, args.agent, args.context_tokens) for name in plan.models]
    check_context_override(args.context_tokens, [model for model, _ in selections])
    tasks = [load_task(t) for t in task_ids(plan.tasks) for _ in range(plan.runs)]
    width = shutil.get_terminal_size().columns if sys.stdout.isatty() else PIPE_WIDTH
    log = RunLog(sys.stdout, Painter(use_color(sys.stdout)), args.quiet, width)
    failed: list[str] = []
    for model, agent in selections:
        try:
            with endpoint(model) as active:
                status = run_batch(tasks, active, agent, plan.max_steps, plan.max_minutes, log)
        except DefinitionError as exc:
            if len(selections) == 1:
                raise
            log.problem(f"{model.name}: {exc}")
            status = 2
        if status:
            failed.append(model.name)
    if len(selections) > 1:
        log.summary(f"completed {len(selections) - len(failed)} of {len(selections)} model batches")
        if failed:
            log.problem(f"incomplete model batches: {', '.join(failed)}")
    return 2 if failed else 0


def dispatch(args: argparse.Namespace) -> int:
    """Run one command and return the exit code."""
    if args.command == "models":
        return show_models()
    if args.command == "context":
        return show_context(args.model, args.agent, args.context_tokens)
    if args.command == "clean":
        return clean(args.model, args.yes, sys.stdout)
    if args.command == "report":
        print(report(load_definitions().model(args.model).name))
        return 0
    if args.command == "publish":
        print(*publish(args.config), sep="\n")
        return 0
    if args.command == "run":
        return run_models(args)
    if args.command == "list":
        for task in map(load_task, task_ids("all")):
            print(f"{task.id:34} {task.topic:14} {task.human_minutes:4} min  {task.title}")
        return 0
    if args.command == "check":
        results = [check(load_task(task_id)) for task_id in task_ids(args.task)]
        return 0 if all(results) else 1
    task = load_task(args.task)
    if args.command == "prepare":
        args.workdir.mkdir(parents=True, exist_ok=True)
        prepare(task, args.workdir)
        return 0
    result = grade(task, args.workdir)
    print(json.dumps(asdict(result), indent=1))
    return 0 if result.passed else 1


def main() -> int:
    """Run the command line."""
    args = build_parser().parse_args()
    try:
        return dispatch(args)
    except DefinitionError as exc:
        raise SystemExit(f"error: {exc}") from exc
