"""Experiment configs in ``config/``: one model and the options of its task batch, to run the same experiment again."""

import hashlib
import json
import tomllib
from dataclasses import dataclass
from pathlib import Path
from sys import float_info

from llm_bench import paths
from llm_bench.agents import uses_token_and_reply_limits
from llm_bench.budget import DEFAULT_TIME_FACTOR, FIXED_BUDGET_MAX_STEPS, Budget
from llm_bench.models import DEFAULT_REPLY_TOKENS, DefinitionError, Definitions, ModelDef, load_definitions, parse_definitions
from llm_bench.tasks import load_task, task_ids

DEFAULT_RUNS = 1
RUN_KEYS = {"description", "tasks", "runs", "max_steps", "max_minutes", "time_factor", "tokens_per_minute", "agent_version"}


def batch_digest(model: ModelDef, agent_kind: str, tasks: list[str], runs: int, budget: Budget) -> str:
    """Return a short hash of the settings that change the results of a batch.

    Args:
        model: Model definition as the file has it, before the harness resolves its endpoint.
        agent_kind: Kind of the agent program.
        tasks: Task ids of the batch.
        runs: Number of runs of each task.
        budget: Time, token and reply limits of the runs.

    Returns:
        Twelve hexadecimal characters. Two batches with the same digest had the same settings. A fixed budget
        (``max_minutes`` and ``max_steps``, no new keys) gives the same digest as before the task budgets existed.
    """
    llama = model.llama
    launch = {"setup": [llama.setup.name, *llama.setup.args], "model": llama.hf_repo or llama.model_path, "args": llama.args, "context_tokens": llama.context_tokens} if llama else None
    settings = {"model_id": model.model_id, "base_url": model.base_url, "codex_login": bool(model.codex_login), "context_tokens": model.context_tokens, "llama": launch}
    counts = uses_token_and_reply_limits(agent_kind)
    task_defs = [load_task(task) for task in tasks if (paths.TASKS / task / "task.toml").is_file()]
    limits = budget.effective(counts).digest_fields(task_defs)
    if not counts and budget.max_minutes is not None:
        # Published fixed-budget Codex batches used this value in their digest.
        limits["max_steps"] = FIXED_BUDGET_MAX_STEPS
    settings |= {"reasoning_effort": model.reasoning_effort, "agent": agent_kind, "tasks": tasks, "runs": runs} | limits
    if agent_kind == "builtin" and model.max_reply_tokens != DEFAULT_REPLY_TOKENS:
        settings["max_reply_tokens"] = model.max_reply_tokens
    if agent_kind == "builtin" and model.api == "responses":
        settings["api"] = model.api
    return hashlib.sha256(json.dumps(settings, sort_keys=True).encode()).hexdigest()[:12]


@dataclass(frozen=True)
class Experiment:
    """One config file: a model and the task batch that it does."""

    name: str
    path: Path
    description: str
    tasks: str
    runs: int
    budget: Budget
    agent_version: str
    definitions: Definitions

    @property
    def model(self) -> ModelDef:
        """Return the model of the experiment."""
        return self.definitions.model(self.name)

    @property
    def digest(self) -> str:
        """Return the digest that each record of a batch of this config stores."""
        kind = self.definitions.agent(self.model.agent).kind
        return batch_digest(self.model, kind, task_ids(self.tasks), self.runs, self.budget)


def _run_table(where: str, data: dict[str, object]) -> dict[str, object]:
    """Read and check the ``[run]`` table of a config."""
    table = data.get("run", {})
    if not isinstance(table, dict):
        raise DefinitionError(f"{where}: run must be a table")
    unknown = sorted(set(table) - RUN_KEYS)
    if unknown:
        raise DefinitionError(f"{where}: unknown key {', '.join(unknown)} in [run]. Known keys: {', '.join(sorted(RUN_KEYS))}")
    if "runs" in table and (type(table["runs"]) is not int or table["runs"] < 1):
        raise DefinitionError(f"{where}: runs must be a positive integer")
    for key in ("max_steps", "tokens_per_minute"):
        if key in table and (type(table[key]) is not int or table[key] < 0):
            raise DefinitionError(f"{where}: {key} must be 0 or a positive integer")
    for key in ("max_minutes", "time_factor"):
        if key in table and (type(table[key]) not in (int, float) or not 0 < table[key] <= float_info.max):
            raise DefinitionError(f"{where}: {key} must be a finite positive number")
    for key in ("description", "tasks", "agent_version"):
        if not isinstance(table.get(key, ""), str):
            raise DefinitionError(f"{where}: {key} must be a string")
    return table


def run_budget(run: dict[str, object]) -> Budget:
    """Build the budget of a checked ``[run]`` table."""
    minutes = run.get("max_minutes")
    return Budget(
        time_factor=float(run.get("time_factor", DEFAULT_TIME_FACTOR)),
        max_minutes=None if minutes is None else float(minutes),
        max_steps=run.get("max_steps"),
        tokens_per_minute=run.get("tokens_per_minute"),
    )


def _with_local_agents(definitions: Definitions, in_config: set[str]) -> Definitions:
    """Use the agent programs of ``models.toml`` for the agents that the config does not define."""
    if not paths.MODELS_FILE.exists():
        return definitions
    local = {name: agent for name, agent in load_definitions(use_local_hardware=False).agents.items() if name not in in_config}
    return Definitions(models=definitions.models, agents=definitions.agents | local)


def load_experiment(path: Path) -> Experiment:
    """Read a config file.

    Args:
        path: TOML file with one ``[models.<name>]`` table, where ``<name>`` is the file name without ``.toml``,
            and an optional ``[run]`` table.

    Returns:
        The experiment. The path of an agent program comes from ``models.toml`` when the config has no table for that agent.

    Raises:
        DefinitionError: The file does not exist, a key is unknown, or the model table does not agree with the file name.
    """
    if not path.is_file():
        raise DefinitionError(f"{path} does not exist")
    text = path.read_text()
    try:
        data = tomllib.loads(text)
    except tomllib.TOMLDecodeError as exc:
        raise DefinitionError(f"{path} is not valid TOML: {exc}") from exc
    definitions = parse_definitions(text)
    name = path.stem
    if list(definitions.models) != [name]:
        raise DefinitionError(f"{path}: a config has one model table with the name of the file, [models.{name}]")
    run = _run_table(str(path), data)
    agents = data.get("agents", {})
    return Experiment(
        name=name,
        path=path,
        description=str(run.get("description", "")),
        tasks=str(run.get("tasks", "all")),
        runs=int(run.get("runs", DEFAULT_RUNS)),
        budget=run_budget(run),
        agent_version=str(run.get("agent_version", "")),
        definitions=_with_local_agents(definitions, set(agents) if isinstance(agents, dict) else set()),
    )
