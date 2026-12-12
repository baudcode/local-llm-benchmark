"""Adapter that lets Codex CLI do a task in the harness sandbox.

Codex gets a new home folder for each run. The harness sandbox supplies the
isolation for Codex and its tools.
"""

import json
import os
import shlex
import shutil
import subprocess
import tempfile
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import IO

from llm_bench.agents.base import DEFAULT_RESERVE, Limits, Progress, RunStats, Silent, outputs_note
from llm_bench.models import AgentDef, DefinitionError, ModelDef, server_context
from llm_bench.sandbox import Workspace, sandbox_command, sandbox_env, stop_group

PROVIDER = "bench"
MAX_RESUMES = 3
STOP_GRACE_S = 5
PREFLIGHT_PROMPT = "Run the command: echo ok"
PREFLIGHT_TIMEOUT_S = 300
EXEC_FLAGS = ["--json", "--skip-git-repo-check", "--dangerously-bypass-approvals-and-sandbox"]
QUIET_ITEMS = {"reasoning"}
TOOL_CALL_TYPES = {"function_call", "custom_tool_call", "local_shell_call"}
TASK_PROMPT = "The task is in the file INSTRUCTION.md in the current folder. Read it first, then do the task. Work only in the current folder. Do not ask questions; no person will answer."
ENV_NOTE = "\nPython: the commands `python` and `python3` are the pinned environment that the instruction describes. You cannot install packages."


@dataclass
class Usage:
    """Counters that the session files of a Codex home give."""

    steps: int = 0
    tool_calls: int = 0
    prompt_tokens: int = 0
    completion_tokens: int = 0
    max_prompt_tokens: int = 0
    first_prompt_tokens: int = 0


def config_text(model: ModelDef, context_tokens: int) -> str:
    """Build the Codex ``config.toml`` that points Codex to the endpoint of a model."""
    lines = [
        f"model = {json.dumps(model.model_id)}",
        f"model_provider = {json.dumps(PROVIDER)}",
        f"model_context_window = {context_tokens}",
        "allow_login_shell = false",
        "",
        f"[model_providers.{PROVIDER}]",
        'name = "llm-bench"',
        f"base_url = {json.dumps(model.base_url)}",
        'wire_api = "responses"',
    ]
    if model.api_key_env:
        lines.append(f"env_key = {json.dumps(model.api_key_env)}")
    if model.reasoning_effort:
        lines.insert(3, f"model_reasoning_effort = {json.dumps(model.reasoning_effort)}")
    return "\n".join(lines) + "\n"


def shell_profile(space: Workspace) -> str:
    """Build the zsh start file that restores the tool path of the sandbox."""
    return f'export PATH="{sandbox_env(space)["PATH"]}"\n'


def first_prompt(space: Workspace) -> str:
    """Build the prompt that starts a task."""
    return TASK_PROMPT + (ENV_NOTE if space.env_dir else "") + outputs_note(space)


def exec_argv(command: list[str], workdir: Path, prompt: str, images: tuple[str, ...] = ()) -> list[str]:
    """Build the command line that starts a Codex session in a work folder."""
    image_args = [arg for name in images for arg in ("--image", str(workdir / name))]
    return [*command, "exec", *EXEC_FLAGS, *image_args, "-C", str(workdir), prompt]


def resume_argv(command: list[str], prompt: str) -> list[str]:
    """Build the command line that continues the last Codex session."""
    return [*command, "exec", "resume", *EXEC_FLAGS, "--last", prompt]


def _count(record: dict[str, object], usage: Usage, seen: set[str]) -> None:
    """Add one session line to the counters. Each ``token_usage_record`` line is one response of the model."""
    payload = record.get("payload") or {}
    kind = (record.get("type"), payload.get("type"))
    if kind[0] == "response_item" and kind[1] in TOOL_CALL_TYPES:
        usage.tool_calls += 1
    response = str(payload.get("response_id", ""))
    if kind[0] != "token_usage_record" or response in seen:
        return
    seen.add(response)
    tokens = payload.get("usage") or {}
    prompt = int(tokens.get("input_tokens", 0))
    usage.steps += 1
    usage.prompt_tokens += prompt
    usage.completion_tokens += int(tokens.get("output_tokens", 0))
    usage.max_prompt_tokens = max(usage.max_prompt_tokens, prompt)
    usage.first_prompt_tokens = usage.first_prompt_tokens or prompt


def session_files(home: Path) -> list[Path]:
    """Return the session files of a Codex home, oldest first."""
    return sorted((home / "sessions").rglob("rollout-*.jsonl"))


def read_usage(home: Path) -> Usage:
    """Count the replies, tool calls and tokens of all sessions in a Codex home.

    Args:
        home: Codex home folder of one run.

    Returns:
        The counters. The ``token_count`` events are not used: Codex repeats them at a context compaction.
    """
    usage = Usage()
    seen: set[str] = set()
    for path in session_files(home):
        for line in path.read_text(errors="replace").splitlines():
            if line.strip():
                _count(json.loads(line), usage, seen)
    return usage


def prepare_home(parent: Path, model: ModelDef, context_tokens: int, space: Workspace) -> Path:
    """Make a new Codex home with the model config and the zsh start files."""
    home = Path(tempfile.mkdtemp(prefix="codex-home-", dir=parent))
    (home / "config.toml").write_text(config_text(model, context_tokens))
    (home / "zdot").mkdir()
    for name in (".zshenv", ".zprofile"):
        (home / "zdot" / name).write_text(shell_profile(space))
    return home


@dataclass(frozen=True)
class StreamEvent:
    """One line of progress from a JSON event of ``codex exec``."""

    kind: str
    text: str
    ok: bool = True


def shell_text(command: str) -> str:
    """Return a command without the ``/bin/zsh -c`` wrapper that Codex puts around it."""
    try:
        parts = shlex.split(command)
    except ValueError:
        return command
    return parts[2] if len(parts) == 3 and parts[1] in ("-c", "-lc") else command


def _item_event(started: bool, item: dict[str, object]) -> StreamEvent | None:
    """Build the progress of one item event."""
    kind = item.get("type")
    if kind in QUIET_ITEMS:
        return None
    if kind == "command_execution":
        code = item.get("exit_code")
        return StreamEvent("action", f"$ {shell_text(str(item.get('command', '')))}") if started else StreamEvent("outcome", f"exit {code}", ok=code == 0)
    if started:
        return StreamEvent("action", str(kind).replace("_", " "))
    if kind == "agent_message":
        return StreamEvent("note", f"message: {' '.join(str(item.get('text', '')).split())}")
    if kind == "error":
        return StreamEvent("note", f"Codex: {(str(item.get('message', '')).splitlines() or [''])[0]}", ok=False)
    return StreamEvent("outcome", str(item.get("status") or "done"))


def describe_event(event: dict[str, object]) -> StreamEvent | None:
    """Turn one JSON event of ``codex exec --json`` into a line of progress.

    Args:
        event: One parsed line of the event stream.

    Returns:
        The progress, or None for an event that shows nothing (session start, reasoning).
    """
    kind = event.get("type")
    if kind in ("item.started", "item.completed"):
        return _item_event(kind == "item.started", event.get("item") or {})
    if kind == "turn.completed":
        usage = event.get("usage") or {}
        return StreamEvent("note", f"turn complete · {int(usage.get('input_tokens', 0)):,} input tokens · {int(usage.get('output_tokens', 0)):,} output tokens")
    if kind in ("turn.failed", "error"):
        message = (event.get("error") or {}).get("message") or event.get("message") or "no message"
        return StreamEvent("note", f"Codex turn failed: {message}", ok=False)
    return None


def report_event(event: StreamEvent, progress: Progress) -> None:
    """Send one line of progress to its receiver."""
    if event.kind == "action":
        progress.action(event.text)
    elif event.kind == "outcome":
        progress.outcome(event.text, event.ok)
    else:
        progress.note(event.text, warn=not event.ok)


def pump(source: IO[bytes], out: IO[bytes], progress: Progress) -> None:
    """Copy the event stream of Codex to a file, and report each event while Codex runs."""
    for raw in source:
        out.write(raw)
        out.flush()
        try:
            event = describe_event(json.loads(raw))
        except (ValueError, AttributeError):
            continue
        if event:
            report_event(event, progress)


def call(argv: list[str], space: Workspace, model: ModelDef, home: Path, stream: Path, timeout_s: float, progress: Progress) -> int | None:
    """Run one Codex command in the sandbox.

    Args:
        argv: Codex command line.
        space: Work folder of the run.
        model: Model of the run; its API key variable goes to Codex.
        home: Codex home folder of the run.
        stream: File that gets the JSON events of Codex.
        timeout_s: Time limit in seconds.
        progress: Receiver of each command that Codex runs, while it runs.

    Returns:
        The exit code, or None when the time limit stopped the command.
    """
    env = sandbox_env(space) | {"CODEX_HOME": str(home), "ZDOTDIR": str(home / "zdot")}
    if model.api_key_env:
        env[model.api_key_env] = os.environ.get(model.api_key_env, "")
    with stream.open("ab") as out, (home / "stderr.log").open("ab") as err:
        proc = subprocess.Popen(sandbox_command(space, argv, agent_home=home), cwd=space.workdir, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=err, start_new_session=True)
        reader = threading.Thread(target=pump, args=(proc.stdout, out, progress), daemon=True)
        reader.start()
        try:
            code = proc.wait(timeout=max(timeout_s, 1))
        except subprocess.TimeoutExpired:
            stop_group(proc)
            code = None
        reader.join(timeout=STOP_GRACE_S)
        proc.stdout.close()
        return code


def stop_reason(code: int | None, usage: Usage) -> str:
    """Name why a Codex run stopped."""
    if code is None:
        return "time_limit"
    if usage.steps == 0:
        return "api_error"
    return "finish" if code == 0 else "agent_error"


def keep_sessions(home: Path, transcript: Path) -> None:
    """Replace the event stream in the transcript with the session files, which have the token counts."""
    files = session_files(home)
    if files:
        transcript.write_text("".join(path.read_text(errors="replace") for path in files))


class CodexAgent:
    """Codex CLI as the agent."""

    supports_images = True
    reserve = DEFAULT_RESERVE
    preflight_need = "the model must answer with a tool call"

    def __init__(self, definition: AgentDef) -> None:
        self.name = definition.name
        path = definition.command or shutil.which("codex") or ""
        self.command = [path] if path else []
        self._overhead: int | None = None
        self._version = ""

    def version(self) -> str:
        """Return the version of the Codex program."""
        if not self._version and self.command:
            proc = subprocess.run([*self.command, "--version"], capture_output=True, text=True, timeout=60)
            self._version = (proc.stdout.split() or ["unknown"])[-1]
        return self._version or "unknown"

    def overhead_tokens(self, model: ModelDef) -> tuple[int, bool]:
        """Return the input tokens of the first Codex request, measured with the endpoint."""
        if self._overhead is None:
            probe_dir = Path(tempfile.mkdtemp(prefix="codex-probe-", dir=Path(tempfile.gettempdir()).resolve()))
            (probe_dir / "work").mkdir()
            problems = self.preflight(model, Workspace(probe_dir / "work"))
            shutil.rmtree(probe_dir, ignore_errors=True)
            if problems:
                raise DefinitionError("; ".join(problems))
        return self._overhead or 0, True

    def preflight(self, model: ModelDef, probe: Workspace) -> list[str]:
        """Let Codex run one command with the endpoint, and measure its first request."""
        if not self.command or not Path(self.command[0]).exists():
            return [f"agent {self.name}: the Codex program was not found. Set command in models.toml."]
        home = prepare_home(probe.workdir.parent, model, server_context(model), probe)
        stream = home / "events.jsonl"
        code = call(exec_argv(self.command, probe.workdir, PREFLIGHT_PROMPT), probe, model, home, stream, PREFLIGHT_TIMEOUT_S, Silent())
        usage = read_usage(home)
        if code != 0 or usage.steps == 0:
            return [f"agent {self.name}: Codex got no reply from the endpoint (exit code {code}). See {home / 'stderr.log'} and {stream}."]
        shutil.rmtree(home, ignore_errors=True)
        self._overhead = usage.first_prompt_tokens
        if usage.tool_calls == 0:
            return [f"agent {self.name}: the model did not answer a command request with a tool call"]
        return []

    def run(self, space: Workspace, model: ModelDef, limits: Limits, transcript: Path, progress: Progress) -> RunStats:
        """Let Codex do the task. Codex has no reply limit, thus only the time limit applies."""
        start = time.time()
        deadline = start + limits.max_minutes * 60
        home = prepare_home(space.workdir.parent, model, limits.context_tokens, space)
        stats = RunStats()
        progress.note(f"Codex home: {home}")
        argv = exec_argv(self.command, space.workdir, first_prompt(space), space.images)
        code = call(argv, space, model, home, transcript, deadline - time.time(), progress)
        while code == 0 and space.missing_outputs() and stats.finish_rejections < MAX_RESUMES and time.time() < deadline:
            stats.finish_rejections += 1
            note = f"The task is not complete. These answer files do not exist: {', '.join(space.missing_outputs())}. Write them."
            progress.note(f"Codex stopped, but these answer files do not exist: {', '.join(space.missing_outputs())}. Follow-up message {stats.finish_rejections} of {MAX_RESUMES}", warn=True)
            code = call(resume_argv(self.command, note), space, model, home, transcript, deadline - time.time(), progress)
        usage = read_usage(home)
        stats.steps, stats.tool_calls = usage.steps, usage.tool_calls
        stats.prompt_tokens, stats.completion_tokens = usage.prompt_tokens, usage.completion_tokens
        stats.max_prompt_tokens = usage.max_prompt_tokens
        stats.stop_reason = stop_reason(code, usage)
        if stats.stop_reason != "finish":
            progress.note(f"Codex stopped with {'the time limit' if code is None else f'exit code {code}'}. Log: {home / 'stderr.log'}", warn=True)
        keep_sessions(home, transcript)
        stats.seconds = round(time.time() - start, 1)
        return stats
