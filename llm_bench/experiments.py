"""Experiment configs in ``config/``: one model and the options of its task batch, to run the same experiment again."""

import tomllib
from dataclasses import dataclass
from pathlib import Path

from llm_bench import paths
from llm_bench.models import DefinitionError, Definitions, ModelDef, load_definitions, parse_definitions

DEFAULT_RUNS = 1
DEFAULT_MAX_STEPS = 80
DEFAULT_MAX_MINUTES = 20.0
RUN_KEYS = {"description", "tasks", "runs", "max_steps", "max_minutes"}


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
    definitions: Definitions

    @property
    def model(self) -> ModelDef:
        """Return the model of the experiment."""
        return self.definitions.model(self.name)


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
    for key in ("description", "tasks"):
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
        definitions=_with_local_agents(definitions, set(agents) if isinstance(agents, dict) else set()),
    )
