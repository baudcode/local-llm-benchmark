"""Model and agent definitions from ``models.toml``, and questions to the endpoint of a model."""

import ipaddress
import json
import os
import re
import tempfile
import tomllib
import urllib.parse
import urllib.request
from dataclasses import dataclass, replace
from pathlib import Path

from llm_bench import paths

AGENT_KINDS = ("builtin", "codex", "graff")
DEFAULT_REPLY_TOKENS = 8192
MODEL_KEYS = {"base_url", "max_reply_tokens", "model_id", "api_key_env", "context_tokens", "agent", "reasoning_effort", "codex_login", "llama", "api"}
AGENT_KEYS = {"kind", "command"}
LAUNCH_KEYS = {"remote", "model_path", "hf_repo", "args", "startup_timeout_s"}
CONTEXT_FLAGS = {"-c", "--ctx-size"}
MANAGED_FLAGS = {
    "--host",
    "--port",
    "-a",
    "--alias",
    "-m",
    "--model",
    "-mu",
    "--model-url",
    "-hf",
    "-hfr",
    "--hf-repo",
    "-hff",
    "--hf-file",
    "--models-dir",
    "--models-preset",
    "--api-key",
    "--api-key-file",
}


class DefinitionError(ValueError):
    """A definition is wrong or incomplete."""


@dataclass(frozen=True)
class RemoteDef:
    """SSH destination and optional direct inference address of a Linux host."""

    ssh: str
    port: int = 8080
    models_dir: str = "~/models"
    cmake_args: tuple[str, ...] = ()
    args: tuple[str, ...] = ()
    direct_host: str = ""


@dataclass(frozen=True)
class LlamaSetup:
    """Build recipe and executable path relative to the build directory."""

    name: str
    script: Path
    args: tuple[str, ...]
    server: str
    build_timeout_s: int


@dataclass(frozen=True)
class LlamaLaunch:
    """One model and its launch options on a specific remote host."""

    remote: RemoteDef
    setup: LlamaSetup
    model_path: str
    args: tuple[str, ...]
    startup_timeout_s: int
    hf_repo: str = ""
    context_tokens: int = 0
    remote_name: str = ""

    def server_args(self) -> tuple[str, ...]:
        """Apply a structured context size, replacing any legacy context flag."""
        if not self.context_tokens:
            return self.args
        args: list[str] = []
        remaining = iter(self.args)
        for arg in remaining:
            flag, equals, _ = arg.partition("=")
            if flag.replace("_", "-") in CONTEXT_FLAGS:
                if not equals:
                    next(remaining, None)
            else:
                args.append(arg)
        return (*args, "--ctx-size", str(self.context_tokens))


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
    llama: LlamaLaunch | None = None
    remote_session: str = ""
    api: str = "chat_completions"
    max_reply_tokens: int = DEFAULT_REPLY_TOKENS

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
            raise DefinitionError(f"unknown model {name}. Configured models: {', '.join(sorted(self.models)) or 'none'}")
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


def _tables(data: dict[str, object], section: str) -> dict[str, dict[str, object]]:
    group = data.get(section, {})
    if not isinstance(group, dict) or any(not isinstance(table, dict) for table in group.values()):
        raise DefinitionError(f"{section} must contain named tables")
    return group


def _agent(name: str, table: dict[str, object]) -> AgentDef:
    """Build one agent definition."""
    _check_keys(f"agent {name}", table, AGENT_KEYS)
    kind = str(table.get("kind", name))
    if kind not in AGENT_KINDS:
        raise DefinitionError(f"agent {name}: kind must be one of {', '.join(AGENT_KINDS)}")
    command = str(table.get("command", ""))
    return AgentDef(name=name, kind=kind, command=str(Path(command).expanduser()) if command else "")


def _check_login_model(name: str, table: dict[str, object], agent: AgentDef) -> None:
    """Validate the endpoint, context size and API for a model using a Codex login."""
    if agent.kind == "graff":
        raise DefinitionError(f"model {name}: Graff needs a Chat Completions endpoint")
    if table.get("base_url") or table.get("api_key_env"):
        raise DefinitionError(f"model {name}: codex_login does not go together with base_url or api_key_env")
    if not table.get("context_tokens"):
        raise DefinitionError(f"model {name}: context_tokens is necessary with codex_login")
    if agent.kind != "codex" and table.get("api") != "responses":
        raise DefinitionError(f'model {name}: codex_login with a built-in agent requires api = "responses"')


def _arguments(where: str, raw: object) -> tuple[str, ...]:
    """Read an argv array from TOML."""
    if not isinstance(raw, list) or any(not isinstance(arg, str) or "\0" in arg for arg in raw):
        raise DefinitionError(f"{where}: args must be an array of strings")
    return tuple(raw)


def _positive_int(where: str, value: object) -> int:
    """Read a positive integer from TOML."""
    if type(value) is not int or value < 1:
        raise DefinitionError(f"{where} must be a positive integer")
    return value


def _remote(name: str, table: dict[str, object]) -> RemoteDef:
    where = f"remote {name}"
    _check_keys(where, table, {"ssh", "port", "models_dir", "cmake_args", "args", "direct_host"})
    ssh = table.get("ssh")
    if not isinstance(ssh, str) or not re.fullmatch(r"[a-zA-Z0-9_][a-zA-Z0-9_.@:\[\]-]*", ssh):
        raise DefinitionError(f"{where}: ssh must be an SSH host or user@host")
    port = _positive_int(f"{where}: port", table.get("port", 8080))
    if port > 65535:
        raise DefinitionError(f"{where}: port must be at most 65535")
    models_dir = table.get("models_dir", "~/models")
    if not isinstance(models_dir, str) or not models_dir.startswith(("/", "~/")) or "\0" in models_dir:
        raise DefinitionError(f"{where}: models_dir must be an absolute or ~/ path on the remote")
    direct_host = table.get("direct_host", "")
    if direct_host != "":
        error = f"{where}: direct_host must be a specific IP address on the inference host, or empty to use SSH forwarding"
        if not isinstance(direct_host, str) or "%" in direct_host:
            raise DefinitionError(error)
        try:
            address = ipaddress.ip_address(direct_host)
        except ValueError as exc:
            raise DefinitionError(error) from exc
        if address.is_unspecified or address.is_multicast:
            raise DefinitionError(error)
        direct_host = str(address)
    cmake_args = _arguments(f"{where}.cmake_args", table.get("cmake_args", []))
    return RemoteDef(ssh, port, models_dir, cmake_args, _server_args(where, table.get("args", [])), direct_host)


def _setup(name: str, table: dict[str, object], directory: Path) -> LlamaSetup:
    where = f"llama setup {name}"
    _check_keys(where, table, {"script", "args", "server", "build_timeout_s", "revision", "repo"})
    script = table.get("script", "llama_setup.sh")
    server = table.get("server", "build/bin/llama-server")
    if not isinstance(script, str) or not script or "\0" in script:
        raise DefinitionError(f"{where}: script must be a local path")
    if not isinstance(server, str) or not server or "\0" in server or Path(server).is_absolute() or ".." in Path(server).parts:
        raise DefinitionError(f"{where}: server must be a path relative to the build directory")
    args = _arguments(where, table.get("args", []))
    if "revision" in table or "repo" in table:
        revision, repo = table.get("revision"), table.get("repo", "https://github.com/ggml-org/llama.cpp.git")
        if "script" in table or any(not isinstance(value, str) or not value or "\0" in value or value.startswith("-") for value in (revision, repo)):
            raise DefinitionError(f"{where}: revision needs a valid Git ref and repo, and uses the bundled setup script")
        args = (repo, revision, *args)
    timeout = _positive_int(f"{where}: build_timeout_s", table.get("build_timeout_s", 7200))
    return LlamaSetup(name, directory / Path(script).expanduser(), args, server, timeout)


def _server_args(where: str, raw: object) -> tuple[str, ...]:
    args = _arguments(where, raw)
    for arg in args:
        if arg.split("=", 1)[0].replace("_", "-") in MANAGED_FLAGS:
            raise DefinitionError(f"{where}: {arg} is managed by llm-bench")
    return args


def _models_path(remote: RemoteDef, value: str) -> str:
    if value.startswith("{models_dir}/"):
        return remote.models_dir.rstrip("/") + value.removeprefix("{models_dir}")
    return value


def _launch(name: str, table: object, remotes: dict[str, RemoteDef], setups: dict[str, LlamaSetup], defaults: dict[str, object], directory: Path, *, allow_unconfigured_remotes: bool) -> LlamaLaunch:
    where = f"model {name}.llama"
    if not isinstance(table, dict):
        raise DefinitionError(f"{where} must be a table")
    _check_keys(where, table, LAUNCH_KEYS | {"setup", "context_tokens"})
    remote, setup = table.get("remote", defaults.get("remote", "")), table.get("setup")
    if not isinstance(remote, str) or (remote not in remotes and not allow_unconfigured_remotes):
        raise DefinitionError(f"{where}: remote must name a table in remotes")
    if not isinstance(setup, str) or setup not in setups:
        raise DefinitionError(f"{where}: build must name a table in llama_builds")
    if ("model_path" in table) == ("hf_repo" in table):
        raise DefinitionError(f"{where}: set exactly one of model_path and hf_repo")
    path = table.get("model_path", "")
    host = remotes.get(remote, RemoteDef(ssh=""))
    if isinstance(path, str):
        path = _models_path(host, path)
    if "model_path" in table and (not isinstance(path, str) or not path.startswith(("/", "~/")) or "\0" in path):
        raise DefinitionError(f"{where}: model_path must be an absolute or ~/ path on the remote")
    hf_repo = table.get("hf_repo", "")
    if "hf_repo" in table and (not isinstance(hf_repo, str) or not re.fullmatch(r"[\w.-]+/[\w.-]+(?::[\w.-]+)?", hf_repo, re.ASCII)):
        raise DefinitionError(f"{where}: hf_repo must be owner/repository with an optional :quant")
    args = (*_server_args("llama_defaults", defaults.get("args", [])), *_server_args(where, table.get("args", [])), *host.args)
    timeout = _positive_int(f"{where}: startup_timeout_s", table.get("startup_timeout_s", 600))
    context = table.get("context_tokens", defaults.get("context_tokens"))
    if context is not None:
        context = _positive_int(f"{where}: context_tokens", context)
    build = setups[setup]
    if host.cmake_args and build.script == directory / "llama_setup.sh":
        build = replace(build, args=(*build.args, *host.cmake_args))
    return LlamaLaunch(host, build, path, tuple(_models_path(host, arg) for arg in args), timeout, hf_repo, context or 0, remote)


def responses_base_url(value: str) -> str:
    """Validate a Responses URL and normalize it to the API base URL."""
    try:
        url = urllib.parse.urlsplit(value.strip())
        if url.scheme not in ("http", "https") or not url.hostname or url.username is not None or url.query or url.fragment:
            raise ValueError
        if url.port is not None and url.port == 0:
            raise ValueError
        if any(c.isspace() for c in value.strip()):
            raise ValueError
    except ValueError as exc:
        raise DefinitionError("use an HTTP(S) API base URL or a full /responses URL without credentials, query parameters, or a fragment") from exc
    return url.geturl().rstrip("/").removesuffix("/responses").rstrip("/")


def _model(name: str, table: dict[str, object], agents: dict[str, AgentDef], launch: LlamaLaunch | None) -> ModelDef:
    """Build one model definition."""
    _check_keys(f"model {name}", table, MODEL_KEYS)
    login = str(table.get("codex_login", ""))
    if not (login or launch or table.get("base_url")):
        raise DefinitionError(f"model {name}: base_url is necessary")
    if launch and any(key in table for key in ("base_url", "codex_login", "api_key_env")):
        raise DefinitionError(f"model {name}: llama supplies its own endpoint and cannot use base_url, codex_login or api_key_env")
    if launch and (not re.fullmatch(r"[a-zA-Z0-9_][a-zA-Z0-9_.-]*", name) or not str(table.get("model_id", name)) or any(c in str(table.get("model_id", name)) for c in ",\0")):
        raise DefinitionError(f"model {name}: llama needs a filesystem-safe name and a single non-empty model_id")
    agent = str(table.get("agent", "builtin"))
    if agent not in agents:
        raise DefinitionError(f"model {name}: unknown agent {agent}. Agents: {', '.join(sorted(agents))}")
    if login:
        _check_login_model(name, table, agents[agent])
    api = table.get("api", "chat_completions")
    if api not in ("chat_completions", "responses"):
        raise DefinitionError(f"model {name}: api must be chat_completions or responses")
    base_url = str(table.get("base_url", "")).rstrip("/")
    if base_url and api == "responses":
        base_url = responses_base_url(base_url)
    return ModelDef(
        name=name,
        base_url=base_url,
        model_id=str(table.get("model_id", name)),
        api_key_env=str(table.get("api_key_env", "")),
        context_tokens=int(table.get("context_tokens", 0)),
        agent=agent,
        reasoning_effort=str(table.get("reasoning_effort", "")),
        codex_login=str(Path(login).expanduser()) if login else "",
        llama=launch,
        api=api,
        max_reply_tokens=_positive_int(f"model {name}: max_reply_tokens", table.get("max_reply_tokens", DEFAULT_REPLY_TOKENS)),
    )


def parse_definitions(text: str, directory: Path = paths.ROOT, hardware: dict[str, object] | None = None, *, allow_unconfigured_remotes: bool = False) -> Definitions:
    """Parse the text of a definition file.

    Args:
        text: TOML text with ``[models.<name>]`` and optional ``[agents.<name>]`` tables.
        directory: Directory containing the definition file and relative setup scripts.
        hardware: Optional machine-specific overrides for the catalog.
        allow_unconfigured_remotes: Allow listing catalog models before their hosts are configured.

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
    agents |= {name: _agent(name, table) for name, table in _tables(data, "agents").items()}
    hardware = hardware or {}
    _check_keys("hardware.local.toml", hardware, {"remotes", "llama_defaults"})
    remote_tables = _tables(data, "remotes")
    for name, override in _tables(hardware, "remotes").items():
        remote_tables[name] = remote_tables.get(name, {}) | override
    remotes = {name: _remote(name, table) for name, table in remote_tables.items()}
    setups = {name: _setup(name, table, directory) for name, table in (_tables(data, "llama_setups") | _tables(data, "llama_builds")).items()}
    defaults = _llama_defaults(data) | _llama_defaults(hardware)
    models = {}
    for name, table in _tables(data, "models").items():
        launch_table = table.get("llama")
        if "build" in table:
            if "llama" in table:
                raise DefinitionError(f"model {name}: use build or the legacy llama table")
            launch_table = {key: table[key] for key in LAUNCH_KEYS | {"context_tokens"} if key in table}
            launch_table["setup"] = table["build"]
            table = {key: value for key, value in table.items() if key not in LAUNCH_KEYS | {"build"}}
        launch = _launch(name, launch_table, remotes, setups, defaults, directory, allow_unconfigured_remotes=allow_unconfigured_remotes) if launch_table is not None else None
        models[name] = _model(name, table, agents, launch)
    return Definitions(models=models, agents=agents)


def _llama_defaults(data: dict[str, object]) -> dict[str, object]:
    table = data.get("llama_defaults", {})
    if not isinstance(table, dict):
        raise DefinitionError("llama_defaults must be a table")
    _check_keys("llama_defaults", table, {"remote", "context_tokens", "args"})
    return table


def load_definitions(*, use_local_hardware: bool = True, use_local_models: bool = True) -> Definitions:
    """Read the definition file of the benchmark."""
    if not paths.MODELS_FILE.exists():
        raise DefinitionError(f"{paths.MODELS_FILE} does not exist")
    directory = paths.MODELS_FILE.parent
    hardware_file = directory / "hardware.local.toml"
    try:
        hardware = tomllib.loads(hardware_file.read_text()) if use_local_hardware and hardware_file.exists() else {}
    except (OSError, tomllib.TOMLDecodeError) as exc:
        raise DefinitionError(f"{hardware_file}: {exc}") from exc
    definitions = parse_definitions(paths.MODELS_FILE.read_text(), directory, hardware, allow_unconfigured_remotes=True)
    if not use_local_models:
        return definitions
    models = definitions.models.copy()
    for profile in sorted((directory / "models.local").glob("*.toml")):
        try:
            tables = _tables(tomllib.loads(profile.read_text()), "models")
            if list(tables) != [profile.stem]:
                raise DefinitionError(f"expected exactly one model named {profile.stem}")
            if profile.stem in models:
                raise DefinitionError(f"model {profile.stem} is already defined in models.toml")
            table = tables[profile.stem]
            if "llama" in table or "codex_login" in table:
                raise DefinitionError("local profiles are for external API endpoints")
            models[profile.stem] = _model(profile.stem, table, definitions.agents, None)
        except (OSError, ValueError) as exc:
            raise DefinitionError(f"{profile}: {exc}") from exc
    return Definitions(models, definitions.agents)


def check_model_alias(name: str) -> None:
    """Check that the alias is safe for profile and result paths."""
    if not re.fullmatch(r"[a-zA-Z0-9_][a-zA-Z0-9_.-]*", name):
        raise DefinitionError("use letters, digits, underscores, dots, or hyphens in the model alias, starting with a letter, digit, or underscore")


def check_setup_name(name: str) -> None:
    """Check that a new profile's model alias is available."""
    check_model_alias(name)
    if name in load_definitions().models:
        raise DefinitionError(f"model {name} already exists")


def responses_model(name: str, endpoint: str, model_id: str, context_tokens: int, api_key_env: str, agent: str = "codex") -> ModelDef:
    """Validate CLI options and build a model for a running Responses endpoint."""
    check_model_alias(name)
    base_url = responses_base_url(endpoint)
    _positive_int(f"model {name}: context_tokens", context_tokens)
    if not model_id.strip():
        raise DefinitionError("model ID must not be empty")
    if api_key_env and not re.fullmatch(r"[a-zA-Z_][a-zA-Z0-9_]*", api_key_env):
        raise DefinitionError("--api-key-env needs an environment variable name")
    return ModelDef(name=name, base_url=base_url, model_id=model_id, api_key_env=api_key_env, context_tokens=context_tokens, agent=agent, api="responses")


def save_responses_model(name: str, endpoint: str, model_id: str, context_tokens: int, api_key_env: str, agent: str) -> Path:
    """Save a local model for a running Responses endpoint."""
    check_setup_name(name)
    model = responses_model(name, endpoint, model_id, context_tokens, api_key_env, agent)
    fields = {"api": model.api, "base_url": model.base_url, "model_id": model.model_id, "context_tokens": model.context_tokens, "agent": model.agent}
    if api_key_env:
        fields["api_key_env"] = api_key_env
    body = f"[models.{json.dumps(name)}]\n" + "".join(f"{key} = {json.dumps(value, ensure_ascii=False)}\n" for key, value in fields.items())
    directory = paths.MODELS_FILE.parent / "models.local"
    target = directory / f"{name}.toml"
    try:
        directory.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=directory) as tmp:
            draft = Path(tmp) / target.name
            draft.write_text(body, encoding="utf-8")
            os.link(draft, target)
    except FileExistsError as exc:
        raise DefinitionError(f"profile already exists: {target}") from exc
    except OSError as exc:
        raise DefinitionError(f"could not save {target}: {exc}") from exc
    return target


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
        raise DefinitionError(f"model {model.name}: the server gave no context size ({exc}). Set context_tokens in the model profile.") from exc


def count_tokens(text: str, model: ModelDef) -> tuple[int, bool]:
    """Count tokens with the tokenizer of a llama.cpp server; estimate when it has none.

    Returns:
        The token count, and True when the server tokenizer gave it.
    """
    if model.api == "responses" and not model.llama:
        return len(text) // 3, False
    url = model.base_url.removesuffix("/v1") + "/tokenize"
    request = urllib.request.Request(url, json.dumps({"content": text}).encode(), model.headers())
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            return len(json.load(response)["tokens"]), True
    except (OSError, ValueError, KeyError):
        return len(text) // 3, False
