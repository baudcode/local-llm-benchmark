"""Model and agent definitions from ``models.toml``, and questions to the endpoint of a model."""

import json
import os
import tomllib
import urllib.request
from dataclasses import dataclass
from pathlib import Path

from llm_bench import paths

AGENT_KINDS = ("builtin", "codex")
MODEL_KEYS = {"base_url", "model_id", "api_key_env", "context_tokens", "agent", "reasoning_effort", "codex_login"}
AGENT_KEYS = {"kind", "command"}


class DefinitionError(ValueError):
    """A definition is wrong or incomplete."""


@dataclass(frozen=True)
class ModelDef:
    """One model behind an OpenAI-compatible endpoint."""

    name: str
    base_url: str
    model_id: str
    api_key_env: str = ""
    context_tokens: int = 0
    agent: str = "builtin"
    reasoning_effort: str = ""
    codex_login: str = ""

    def headers(self) -> dict[str, str]:
        """Return the request headers, with the API key when the definition names one."""
        headers = {"Content-Type": "application/json"}
        if not self.api_key_env:
            return headers
        key = os.environ.get(self.api_key_env)
        if not key:
            raise DefinitionError(f"model {self.name}: the environment variable {self.api_key_env} is not set")
        return headers | {"Authorization": f"Bearer {key}"}


@dataclass(frozen=True)
class AgentDef:
    """One agent program that can do a task."""

    name: str
    kind: str
    command: str = ""


@dataclass(frozen=True)
class Definitions:
    """All models and agents of the definition file."""

    models: dict[str, ModelDef]
    agents: dict[str, AgentDef]

    def model(self, name: str) -> ModelDef:
        """Return a model by name."""
        if name not in self.models:
            raise DefinitionError(f"unknown model {name}. Models in models.toml: {', '.join(sorted(self.models)) or 'none'}")
        return self.models[name]

    def agent(self, name: str) -> AgentDef:
        """Return an agent by name."""
        if name not in self.agents:
            raise DefinitionError(f"unknown agent {name}. Agents: {', '.join(sorted(self.agents))}")
        return self.agents[name]


def _check_keys(where: str, table: dict[str, object], known: set[str]) -> None:
    """Refuse keys that the definition format does not have."""
    unknown = sorted(set(table) - known)
    if unknown:
        raise DefinitionError(f"{where}: unknown key {', '.join(unknown)}. Known keys: {', '.join(sorted(known))}")


def _agent(name: str, table: dict[str, object]) -> AgentDef:
    """Build one agent definition."""
    _check_keys(f"agent {name}", table, AGENT_KEYS)
    kind = str(table.get("kind", name))
    if kind not in AGENT_KINDS:
        raise DefinitionError(f"agent {name}: kind must be one of {', '.join(AGENT_KINDS)}")
    command = str(table.get("command", ""))
    return AgentDef(name=name, kind=kind, command=str(Path(command).expanduser()) if command else "")


def _check_login_model(name: str, table: dict[str, object], agent: AgentDef) -> None:
    """Refuse a model with a Codex login that has an endpoint of its own, no context size or an agent that is not Codex."""
    if table.get("base_url") or table.get("api_key_env"):
        raise DefinitionError(f"model {name}: codex_login does not go together with base_url or api_key_env")
    if not table.get("context_tokens"):
        raise DefinitionError(f"model {name}: context_tokens is necessary with codex_login")
    if agent.kind != "codex":
        raise DefinitionError(f'model {name}: codex_login needs an agent of the kind codex; set agent = "codex"')


def _model(name: str, table: dict[str, object], agents: dict[str, AgentDef]) -> ModelDef:
    """Build one model definition."""
    _check_keys(f"model {name}", table, MODEL_KEYS)
    login = str(table.get("codex_login", ""))
    if not login and not table.get("base_url"):
        raise DefinitionError(f"model {name}: base_url is necessary")
    agent = str(table.get("agent", "builtin"))
    if agent not in agents:
        raise DefinitionError(f"model {name}: unknown agent {agent}. Agents: {', '.join(sorted(agents))}")
    if login:
        _check_login_model(name, table, agents[agent])
    return ModelDef(
        name=name,
        base_url=str(table.get("base_url", "")).rstrip("/"),
        model_id=str(table.get("model_id", name)),
        api_key_env=str(table.get("api_key_env", "")),
        context_tokens=int(table.get("context_tokens", 0)),
        agent=agent,
        reasoning_effort=str(table.get("reasoning_effort", "")),
        codex_login=str(Path(login).expanduser()) if login else "",
    )


def parse_definitions(text: str) -> Definitions:
    """Parse the text of a definition file.

    Args:
        text: TOML text with ``[models.<name>]`` and optional ``[agents.<name>]`` tables.

    Returns:
        The definitions. The agents ``builtin`` and ``codex`` exist without a table.

    Raises:
        DefinitionError: A table has an unknown key, or a necessary value is absent.
    """
    try:
        data = tomllib.loads(text)
    except tomllib.TOMLDecodeError as exc:
        raise DefinitionError(f"models.toml is not valid TOML: {exc}") from exc
    agents = {kind: AgentDef(name=kind, kind=kind) for kind in AGENT_KINDS}
    agents |= {name: _agent(name, table) for name, table in data.get("agents", {}).items()}
    models = {name: _model(name, table, agents) for name, table in data.get("models", {}).items()}
    return Definitions(models=models, agents=agents)


def load_definitions() -> Definitions:
    """Read the definition file of the benchmark."""
    if not paths.MODELS_FILE.exists():
        raise DefinitionError(f"{paths.MODELS_FILE} does not exist")
    return parse_definitions(paths.MODELS_FILE.read_text())


def server_context(model: ModelDef) -> int:
    """Return the context size of a model, from its definition or from a llama.cpp server.

    Raises:
        DefinitionError: The definition has no size and the server does not give one.
    """
    if model.context_tokens:
        return model.context_tokens
    request = urllib.request.Request(model.base_url + "/models", headers=model.headers())
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            return int(json.load(response)["data"][0]["meta"]["n_ctx"])
    except (OSError, ValueError, KeyError, IndexError, TypeError) as exc:
        raise DefinitionError(f"model {model.name}: the server gave no context size ({exc}). Set context_tokens in models.toml.") from exc


def count_tokens(text: str, model: ModelDef) -> tuple[int, bool]:
    """Count tokens with the tokenizer of a llama.cpp server; estimate when it has none.

    Returns:
        The token count, and True when the server tokenizer gave it.
    """
    url = model.base_url.removesuffix("/v1") + "/tokenize"
    request = urllib.request.Request(url, json.dumps({"content": text}).encode(), model.headers())
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            return len(json.load(response)["tokens"]), True
    except (OSError, ValueError, KeyError):
        return len(text) // 3, False
