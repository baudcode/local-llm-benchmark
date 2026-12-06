"""Command line of the benchmark: check and grade tasks, and run them with a model and an agent."""

import argparse
import json
import shutil
import sys
from dataclasses import asdict
from pathlib import Path

from llm_bench.agents import get_agent
from llm_bench.agents.base import Agent
from llm_bench.clean import clean
from llm_bench.login_proxy import with_endpoint
from llm_bench.context import measure_context, render_context, write_context_report
from llm_bench.models import DefinitionError, ModelDef, load_definitions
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
    run.add_argument("task", help="all, one task id or a comma-separated list")
    run.add_argument("--runs", type=int, default=1)
    run.add_argument("--max-steps", type=int, default=80)
    run.add_argument("--max-minutes", type=float, default=20)
    run.add_argument("-q", "--quiet", action="store_true", help="Show only problems, the result of each run and the summary.")
    ctx = sub.add_parser("context", help="Write the context need of each task.")
    for cmd in (run, ctx):
        cmd.add_argument("--model", required=True, help="Model name in models.toml.")
        cmd.add_argument("--agent", default="", help="Agent name. Default: the agent of the model definition.")
    sub.add_parser("report", help="Write the result table of a model.").add_argument("--model", required=True)
    clean_cmd = sub.add_parser("clean", help="Delete the work folders of earlier runs. Without --yes, only show them.")
    clean_cmd.add_argument("--model", default="", help="Clean only the work folders of this model.")
    clean_cmd.add_argument("--yes", action="store_true", help="Delete. Without it, the command only shows what it would delete.")
    return parser


def select(model_name: str, agent_name: str) -> tuple[ModelDef, Agent]:
    """Resolve the model and the agent of a command from the definition file."""
    definitions = load_definitions()
    model = definitions.model(model_name)
    agent = definitions.agent(agent_name or model.agent)
    if model.codex_login and agent.kind != "codex":
        raise DefinitionError(f"model {model.name} uses a Codex login, which works only with an agent of the kind codex")
    return with_endpoint(model), get_agent(agent)


def show_models() -> int:
    """Print the models and agents of the definition file."""
    definitions = load_definitions()
    for model in definitions.models.values():
        context = f"{model.context_tokens:,}" if model.context_tokens else "from the server"
        effort = f"  reasoning effort {model.reasoning_effort}" if model.reasoning_effort else ""
        endpoint = model.base_url or f"ChatGPT login of {model.codex_login}"
        print(f"model {model.name:28} agent {model.agent:10} context {context:16} {endpoint}{effort}")
    for agent in definitions.agents.values():
        print(f"agent {agent.name:28} kind  {agent.kind:10} {agent.command}")
    return 0


def show_context(model_name: str, agent_name: str) -> int:
    """Measure the context need of each task, write the Markdown file and print the table.

    A terminal gets a table with colors and bars. A file or a pipe gets the Markdown text.
    """
    table = measure_context(*select(model_name, agent_name))
    path = write_context_report(table)
    if not is_terminal(sys.stdout):
        print(path.read_text())
        return 0
    paint = Painter(use_color(sys.stdout))
    print(render_context(table, paint, shutil.get_terminal_size().columns))
    print(paint(f"  Markdown table: {path}", "dim"))
    return 0


def dispatch(args: argparse.Namespace) -> int:
    """Run one command and return the exit code."""
    if args.command == "models":
        return show_models()
    if args.command == "context":
        return show_context(args.model, args.agent)
    if args.command == "clean":
        return clean(args.model, args.yes, sys.stdout)
    if args.command == "report":
        print(report(load_definitions().model(args.model).name))
        return 0
    if args.command == "run":
        model, agent = select(args.model, args.agent)
        tasks = [load_task(t) for t in task_ids(args.task) for _ in range(args.runs)]
        width = shutil.get_terminal_size().columns if sys.stdout.isatty() else PIPE_WIDTH
        log = RunLog(sys.stdout, Painter(use_color(sys.stdout)), args.quiet, width)
        return run_batch(tasks, model, agent, args.max_steps, args.max_minutes, log)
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
