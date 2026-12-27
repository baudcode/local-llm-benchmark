"""Command line of the benchmark: check and grade tasks, and run them with a model and an agent."""

import argparse
import json
import shutil
import sys
from collections.abc import Iterator
from contextlib import contextmanager, nullcontext
from dataclasses import asdict, dataclass, replace
from pathlib import Path

from llm_bench import paths
from llm_bench.agents import get_agent
from llm_bench.agents.base import Agent
from llm_bench.budget import DEFAULT_TIME_FACTOR, DEFAULT_TOKENS_PER_MINUTE, MIN_TASK_MINUTES, Budget
from llm_bench.clean import clean
from llm_bench.context import measure_context, render_context, write_context_report
from llm_bench.experiments import DEFAULT_RUNS, batch_digest, load_experiment
from llm_bench.leaderboard import publish
from llm_bench.llama import llama_endpoint
from llm_bench.login_proxy import with_endpoint
from llm_bench.models import DefinitionError, Definitions, ModelDef, check_model_alias, check_setup_name, load_definitions, responses_model, save_responses_model
from llm_bench.report import report
from llm_bench.runlog import RunLog
from llm_bench.runs import run_batch
from llm_bench.sandbox import SandboxError
from llm_bench.tasks import check, grade, load_task, prepare, task_ids
from llm_bench.term import Painter, is_terminal, use_color

PIPE_WIDTH = 200
DEFAULT_ENDPOINT_CONTEXT = 32768


def build_parser() -> argparse.ArgumentParser:
    """Build the argument parser with one sub-command for each action."""
    parser = argparse.ArgumentParser(prog="llm-bench", description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("list", help="Show each task.")
    sub.add_parser("models", help="Show each model and agent of models.toml.")
    setup = sub.add_parser("setup", help="Register a running Responses API endpoint.")
    setup.add_argument("model", help="Local model alias.")
    setup.add_argument("--endpoint", "--base-url", help="API base URL or full /responses URL. Prompts when omitted.")
    setup.add_argument("--model-id", help="Model ID served by the endpoint. Defaults to the alias.")
    setup.add_argument("--context-tokens", type=int, default=DEFAULT_ENDPOINT_CONTEXT, help=f"Model context window. Default: {DEFAULT_ENDPOINT_CONTEXT}.")
    setup.add_argument("--api-key-env", default="", help="Name of the environment variable holding the API key.")
    setup.add_argument("--agent", choices=("builtin", "codex"), default="codex", help="Default agent for this model (default: codex).")
    sub.add_parser("check", help="Prove a task: the start state fails and the oracle passes.").add_argument("task")
    for name, text in (("prepare", "Copy the start files of a task to a work folder."), ("grade", "Grade a finished work folder.")):
        cmd = sub.add_parser(name, help=text)
        cmd.add_argument("task")
        cmd.add_argument("workdir", type=Path)
    run = sub.add_parser("run", help="Let an agent do tasks with a model.")
    run.add_argument("task", nargs="?", default="", help="all, one task id or a comma-separated list")
    run.add_argument("--model", action="append", default=[], help="Configured model name. Repeat to run a sequence, or use one result alias with --endpoint.")
    run.add_argument("--config", type=Path, help="Config file in config/. It sets the model, the tasks, the runs and the limits.")
    run.add_argument("--runs", type=int, help=f"Default: {DEFAULT_RUNS}.")
    run.add_argument("--time-factor", type=float, help=f"Time limit of a task: its human_minutes (or agent_minutes) times this factor, at least {MIN_TASK_MINUTES:g} min. Default: {DEFAULT_TIME_FACTOR:g}.")
    run.add_argument("--max-minutes", type=float, help="The same time limit for each task, in place of the task time. Turns the default token limit off.")
    run.add_argument("--tokens-per-minute", type=int, help=f"Token limit of the built-in agent for each minute of the time limit; 0 turns it off. Default: {DEFAULT_TOKENS_PER_MINUTE:,} with task times, off with --max-minutes.")
    run.add_argument("--max-steps", type=int, help="Reply limit of the built-in agent; 0 turns it off. Default: no limit with task times, 80 with --max-minutes.")
    run.add_argument("-q", "--quiet", action="store_true", help="Show only problems, the result of each run and the summary.")
    run.add_argument("--no-sandbox", action="store_true", help="Run without Bubblewrap on a Linux controller.")
    ctx = sub.add_parser("context", help="Write the context need of each task.")
    ctx.add_argument("--model", help="Configured model name, or result alias with --endpoint.")
    for cmd in (run, ctx):
        cmd.add_argument("--agent", default="", help="Agent name. Default: the agent of the model definition.")
        cmd.add_argument("--endpoint", "--base-url", help="Use a running API without saving a profile. Graff uses Chat Completions. Other agents default to Responses.")
        cmd.add_argument("--model-id", help="Served model ID with --endpoint. Defaults to the alias, or 'direct'.")
        cmd.add_argument("--api-key-env", help="Environment variable holding the API key for --endpoint.")
        cmd.add_argument("--context-tokens", type=int, help=f"Declare the endpoint context (default: {DEFAULT_ENDPOINT_CONTEXT}) or override managed llama.cpp context.")
    sub.add_parser("report", help="Write the result table of a model.").add_argument("--model", required=True)
    publish_cmd = sub.add_parser("publish", help="Write the result page of a config to docs/results/, and the leaderboard.")
    publish_cmd.add_argument("--config", type=Path, help="Config file in config/. Without it, only the leaderboard is written.")
    publish_cmd.add_argument("--batch", default="", help="Start stamp of the batch to publish. Default: the newest batch of the config.")
    clean_cmd = sub.add_parser("clean", help="Delete the work folders of earlier runs. Without --yes, only show them.")
    clean_cmd.add_argument("--model", default="", help="Clean only the work folders of this model.")
    clean_cmd.add_argument("--yes", action="store_true", help="Delete. Without it, the command only shows what it would delete.")
    return parser


def select(definitions: Definitions, model_name: str, agent_name: str, context_tokens: int | None = None) -> tuple[ModelDef, Agent]:
    """Resolve the model and the agent of a command from the definition file."""
    model = definitions.model(model_name)
    agent = definitions.agent(agent_name or model.agent)
    if model.codex_login and agent.kind == "graff":
        raise DefinitionError(f"model {model.name}: Graff needs a Chat Completions endpoint")
    if model.codex_login and agent.kind != "codex" and model.api != "responses":
        raise DefinitionError(f"model {model.name} uses a Codex login, which requires the Responses API for the built-in agent")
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
            remote = model.llama.remote
            host = remote.ssh or f"unconfigured remote ({model.llama.remote_name or 'default'})"
            endpoint = f"llama.cpp on {host} ({model.llama.setup.name})"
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


def command_models(args: argparse.Namespace, names: list[str]) -> tuple[Definitions, list[str]]:
    """Resolve saved models or construct a one-off Responses endpoint profile."""
    if args.endpoint is None:
        if args.model_id is not None or args.api_key_env is not None:
            raise DefinitionError("--model-id and --api-key-env require --endpoint")
        return load_definitions(), names
    if len(names) > 1:
        raise DefinitionError("--endpoint accepts at most one --model alias")
    name = names[0] if names else "direct"
    model_id = name if args.model_id is None else args.model_id
    context_tokens = DEFAULT_ENDPOINT_CONTEXT if args.context_tokens is None else args.context_tokens
    model = responses_model(name, args.endpoint, model_id, context_tokens, args.api_key_env or "")
    definitions = load_definitions(use_local_hardware=False, use_local_models=False)
    return Definitions({name: model}, definitions.agents), [name]


def show_context(args: argparse.Namespace) -> int:
    """Measure the context need of each task, write the Markdown file and print the table.

    A terminal gets a table with colors and bars. A file or a pipe gets the Markdown text.
    """
    if args.model is None and args.endpoint is None:
        raise DefinitionError("context needs --model or --endpoint")
    definitions, names = command_models(args, [args.model] if args.model is not None else [])
    override = args.context_tokens if args.endpoint is None else None
    model, agent = select(definitions, names[0], args.agent, override)
    check_context_override(override, [model])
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
    budget: Budget
    agent_version: str = ""


def plan_batch(args: argparse.Namespace) -> BatchPlan:
    """Read the batch of a `run` command from a config file, or from the options and ``models.toml``."""
    options = {"a task": args.task, "--model": args.model, "--agent": args.agent, "--runs": args.runs, "--max-steps": args.max_steps, "--max-minutes": args.max_minutes}
    options |= {"--time-factor": args.time_factor, "--tokens-per-minute": args.tokens_per_minute}
    options["--context-tokens"] = args.context_tokens
    if args.config:
        given = [name for name, value in options.items() if value not in (None, "", [])]
        given += [option for option, value in (("--endpoint", args.endpoint), ("--model-id", args.model_id), ("--api-key-env", args.api_key_env)) if value is not None]
        if given:
            raise DefinitionError(f"--config sets the full batch. Remove {', '.join(given)}, or change the config file.")
        experiment = load_experiment(args.config)
        return BatchPlan(experiment.definitions, [experiment.name], experiment.tasks, experiment.runs, experiment.budget, experiment.agent_version)
    if not args.task or (not args.model and args.endpoint is None):
        raise DefinitionError("run needs a task and either --model or --endpoint, or --config")
    runs = DEFAULT_RUNS if args.runs is None else args.runs
    time_factor = DEFAULT_TIME_FACTOR if args.time_factor is None else args.time_factor
    budget = Budget(time_factor, args.max_minutes, args.max_steps, args.tokens_per_minute)
    try:
        budget.check()
    except ValueError as exc:
        raise DefinitionError(f"run: {exc}") from exc
    definitions, names = command_models(args, args.model)
    return BatchPlan(definitions, names, args.task, runs, budget)


def check_agent_version(plan: BatchPlan, agent: Agent) -> None:
    """Stop when the config names an agent version and a different version is installed."""
    if plan.agent_version and agent.version() != plan.agent_version:
        raise DefinitionError(f"the config needs version {plan.agent_version} of the agent {agent.name}, but version {agent.version()} is installed")


def run_models(args: argparse.Namespace) -> int:
    """Run the same task batch for each selected model in order."""
    if args.no_sandbox and not sys.platform.startswith("linux"):
        raise DefinitionError("--no-sandbox is only available on Linux")
    plan = plan_batch(args)
    override = args.context_tokens if args.endpoint is None else None
    selections = [select(plan.definitions, name, args.agent, override) for name in plan.models]
    check_context_override(override, [model for model, _ in selections])
    ids = task_ids(plan.tasks)
    try:
        tasks = [load_task(task_id) for task_id in ids]
    except ValueError as exc:
        raise DefinitionError(str(exc)) from exc
    runs = [task for task in tasks for _ in range(plan.runs)]
    needs_endpoint = any(not task.skip_reason for task in runs)
    width = shutil.get_terminal_size().columns if sys.stdout.isatty() else PIPE_WIDTH
    log = RunLog(sys.stdout, Painter(use_color(sys.stdout)), args.quiet, width)
    failed: list[str] = []
    for model, agent in selections:
        try:
            if needs_endpoint:
                check_agent_version(plan, agent)
            kind = plan.definitions.agent(args.agent or model.agent).kind
            budget = plan.budget.effective(getattr(agent, "uses_token_and_reply_limits", False))
            try:
                for task in tasks:
                    budget.limits(task, model.context_tokens)
            except ValueError as exc:
                raise DefinitionError(str(exc)) from exc
            digest = batch_digest(model, kind, ids, plan.runs, plan.budget)
            with endpoint(model) if needs_endpoint else nullcontext(model) as active:
                status = run_batch(runs, active, agent, budget, log, digest, sandbox=not args.no_sandbox)
        except (DefinitionError, SandboxError) as exc:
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
    if args.command == "setup":
        url = args.endpoint
        if url is None:
            check_setup_name(args.model)
            try:
                url = input("Responses API URL: ")
            except EOFError as exc:
                raise DefinitionError("pass --endpoint with the Responses API URL") from exc
        path = save_responses_model(args.model, url, args.model_id if args.model_id is not None else args.model, args.context_tokens, args.api_key_env, args.agent)
        print(f"Saved {path}")
        return 0
    if args.command == "models":
        return show_models()
    if args.command == "context":
        return show_context(args)
    if args.command == "clean":
        return clean(args.model, args.yes, sys.stdout)
    if args.command == "report":
        definitions = load_definitions()
        if args.model not in definitions.models:
            check_model_alias(args.model)
            if not (paths.RUNS / args.model / "results.jsonl").is_file():
                definitions.model(args.model)
        print(report(args.model))
        return 0
    if args.command == "publish":
        print(*publish(args.config, args.batch), sep="\n")
        return 0
    if args.command == "run":
        return run_models(args)
    if args.command == "list":
        for task in map(load_task, task_ids("all")):
            status = f" [SKIPPED: {task.skip_reason}]" if task.skip_reason else ""
            print(f"{task.id:34} {task.topic:14} {task.human_minutes:4} min  {task.title}{status}")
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
    except (DefinitionError, SandboxError) as exc:
        raise SystemExit(f"error: {exc}") from exc
