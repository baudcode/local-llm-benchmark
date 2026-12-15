"""Experiment configs in ``config/``: one model and the options of its task batch, to run the same experiment again."""

import hashlib
import json
import tomllib
from dataclasses import dataclass
from pathlib import Path

from llm_bench import paths
from llm_bench.models import DEFAULT_REPLY_TOKENS, DefinitionError, Definitions, ModelDef, load_definitions, parse_definitions
from llm_bench.tasks import task_ids

DEFAULT_RUNS = 1
DEFAULT_MAX_STEPS = 80
DEFAULT_MAX_MINUTES = 20.0
RUN_KEYS = {"description", "tasks", "runs", "max_steps", "max_minutes", "agent_version"}


def batch_digest(model: ModelDef, agent_kind: str, tasks: list[str], runs: int, max_steps: int, max_minutes: float) -> str:
    """Return a short hash of the settings that change the results of a batch.

    Args:
        model: Model definition as the file has it, before the harness resolves its endpoint.
        agent_kind: Kind of the agent program.
        tasks: Task ids of the batch.
        runs: Number of runs of each task.
        max_steps: Reply limit of one run.
        max_minutes: Time limit of one run.

    Returns:
        Twelve hexadecimal characters. Two batches with the same digest had the same settings.
    """
    llama = model.llama
    launch = {"setup": [llama.setup.name, *llama.setup.args], "model": llama.hf_repo or llama.model_path, "args": llama.args, "context_tokens": llama.context_tokens} if llama else None
    settings = {"model_id": model.model_id, "base_url": model.base_url, "codex_login": bool(model.codex_login), "context_tokens": model.context_tokens, "llama": launch}
    settings |= {"reasoning_effort": model.reasoning_effort, "agent": agent_kind, "tasks": tasks, "runs": runs, "max_steps": max_steps, "max_minutes": float(max_minutes)}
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
    max_steps: int
    max_minutes: float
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
        return batch_digest(self.model, kind, task_ids(self.tasks), self.runs, self.max_steps, self.max_minutes)


def _run_table(where: str, data: dict[str, object]) -> dict[str, object]:
    """Read and check the ``[run]`` table of a config."""
    table = data.get("run", {})
    if not isinstance(table, dict):
        raise DefinitionError(f"{where}: run must be a table")
    unknown = sorted(set(table) - RUN_KEYS)
    if unknown:
        raise DefinitionError(f"{where}: unknown key {', '.join(unknown)} in [run]. Known keys: {', '.join(sorted(RUN_KEYS))}")
    for key in ("runs", "max_steps"):
        if key in table and (type(table[key]) is not int or table[key] < 1):
            raise DefinitionError(f"{where}: {key} must be a positive integer")
    minutes = table.get("max_minutes", DEFAULT_MAX_MINUTES)
    if type(minutes) not in (int, float) or minutes <= 0:
        raise DefinitionError(f"{where}: max_minutes must be a positive number")
    for key in ("description", "tasks", "agent_version"):
        if not isinstance(table.get(key, ""), str):
            raise DefinitionError(f"{where}: {key} must be a string")
    return table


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
        max_steps=int(run.get("max_steps", DEFAULT_MAX_STEPS)),
        max_minutes=float(run.get("max_minutes", DEFAULT_MAX_MINUTES)),
        agent_version=str(run.get("agent_version", "")),
        definitions=_with_local_agents(definitions, set(agents) if isinstance(agents, dict) else set()),
    )
