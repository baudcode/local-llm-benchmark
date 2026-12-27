"""CodeGraff CLI in the benchmark sandbox."""

import json
import os
import shutil
import signal
import subprocess
import tempfile
import threading
import time
from pathlib import Path
from typing import IO, Iterator

from llm_bench.agents.base import Limits, Progress, RunStats, Silent
from llm_bench.agents.codex import first_prompt
from llm_bench.models import AgentDef, DefinitionError, ModelDef, server_context
from llm_bench.sandbox import Workspace, sandbox_command, sandbox_env, stop_group

PROVIDER = "llm-bench"
KEY_ENV = "LLM_BENCH_GRAFF_KEY"


def events(path: Path) -> Iterator[dict]:
    with path.open("rb") as stream:
        for line in stream:
            try:
                event = json.loads(line)
            except ValueError:
                continue
            if isinstance(event, dict):
                yield event


def read_stats(workdir: Path) -> tuple[RunStats, int]:
    """Read each completed request, including requests before a timeout."""
    stats = RunStats()
    first_input = 0
    for path in (workdir / ".graff" / "traces").glob("*.jsonl"):
        for event in events(path):
            kind = event.get("ev")
            if kind == "usage":
                if event.get("provider") != PROVIDER:
                    stats.stop_reason = "agent_error"
                prompt = event["input_tokens"]
                first_input = first_input or prompt
                stats.prompt_tokens += prompt
                stats.completion_tokens += event["output_tokens"]
                stats.max_prompt_tokens = max(stats.max_prompt_tokens, prompt)
            elif kind == "api":
                if event.get("is_error"):
                    stats.api_errors += 1
                else:
                    stats.steps += 1
            elif kind == "tool":
                stats.tool_calls += 1
            elif kind == "first_token":
                stats.partial_reply = True
    stats.partial_reply = stats.partial_reply and not stats.steps
    return stats, first_input


def copy_stream(source: IO[bytes], target: IO[bytes], progress: Progress) -> None:
    for line in source:
        target.write(line)
        target.flush()
        try:
            event = json.loads(line)
        except ValueError:
            continue
        if not isinstance(event, dict):
            continue
        if event.get("type") == "tool_call_started":
            progress.action(str(event.get("name", "tool")))
        if event.get("type") == "tool_call_finished":
            ok = not event.get("is_error")
            progress.outcome("done" if ok else "tool error", ok=ok)


class GraffAgent:
    """Run the default Graff one-shot agent over Chat Completions."""

    def __init__(self, definition: AgentDef) -> None:
        self.name = definition.name
        command = shutil.which(definition.command or "graff")
        self.command = str(Path(command).resolve()) if command else None
        self._overhead: dict[ModelDef, int] = {}

    def version(self) -> str:
        if not self.command:
            return "unknown"
        result = subprocess.run([self.command, "--version"], capture_output=True, text=True, timeout=30)
        return (result.stdout.split() or ["unknown"])[-1]

    def overhead_tokens(self, model: ModelDef) -> tuple[int, bool]:
        if model not in self._overhead:
            with tempfile.TemporaryDirectory(prefix="llm-bench-graff-") as directory:
                problems = self.preflight(model, Workspace(Path(directory).resolve()))
            if problems:
                raise DefinitionError("; ".join(problems))
        overhead = self._overhead[model]
        return overhead, overhead > 0

    def preflight(self, model: ModelDef, probe: Workspace) -> list[str]:
        if not self.command:
            return [f"agent {self.name}: Graff was not found. Set command in models.toml or add graff to PATH."]
        if not model.base_url:
            return [f"agent {self.name}: a Chat Completions endpoint is required"]
        if model.api_key_env and not os.environ.get(model.api_key_env):
            return [f"model {model.name}: the environment variable {model.api_key_env} is not set"]
        with tempfile.TemporaryDirectory(prefix="graff-preflight-", dir=probe.workdir) as directory:
            root = Path(directory)
            workdir = root / "work"
            workdir.mkdir()
            space = Workspace(workdir, sandbox=probe.sandbox)
            stream = root / "events.jsonl"
            stats, first_input = self._run(
                space, model, server_context(model),
                "Use the shell tool to run: echo ok > graff-probe.txt",
                stream, 120, Silent(),
            )
            marker = workdir / "graff-probe.txt"
            if stats.stop_reason != "finish" or not marker.exists() or marker.read_text().strip() != "ok":
                stderr = stream.with_suffix(".stderr.log").read_text(errors="replace").strip().splitlines()
                detail = stderr[-1] if stderr else stats.stop_reason
                return [f"agent {self.name}: Graff did not complete the endpoint tool check ({detail})"]
        self._overhead[model] = first_input
        return []

    def run(self, space: Workspace, model: ModelDef, limits: Limits, transcript: Path, progress: Progress) -> RunStats:
        stats, _ = self._run(
            space, model, limits.context_tokens, first_prompt(space),
            transcript, limits.max_minutes * 60, progress,
        )
        return stats

    def _run(
        self, space: Workspace, model: ModelDef, context: int, prompt: str,
        transcript: Path, timeout: float, progress: Progress,
    ) -> tuple[RunStats, int]:
        start = time.monotonic()
        assert self.command is not None
        config = space.workdir / ".graff"
        config.mkdir(exist_ok=True)
        (config / ".config.router").write_text(json.dumps({
            "id": PROVIDER, "base_url": model.base_url, "env_key": KEY_ENV,
            "default_model": model.model_id,
        }))
        with tempfile.TemporaryDirectory(prefix="graff-home-", dir=space.workdir.parent) as directory:
            home = Path(directory)
            env = sandbox_env(space)
            # Keep the controller's Rust toolchain visible after changing HOME.
            env.setdefault("CARGO_HOME", str(Path.home() / ".cargo"))
            env |= {
                "HOME": str(home), "XDG_CONFIG_HOME": str(home / "config"),
                "XDG_CACHE_HOME": str(home / "cache"), "GRAFF_CONTEXT": str(context),
                "RUSTUP_HOME": str(Path.home() / ".rustup"),
                "GRAFF_FLEET": "off", KEY_ENV: os.environ[model.api_key_env] if model.api_key_env else "local",
            }
            argv = [
                self.command, "--model", PROVIDER, "--output-format", "stream-json",
                "--no-telemetry", "--learning-privacy", "local", "-p", prompt,
            ]
            with transcript.open("wb") as out, transcript.with_suffix(".stderr.log").open("wb") as err:
                with subprocess.Popen(
                    sandbox_command(space, argv, agent_home=home), cwd=space.workdir,
                    env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                    stderr=err, start_new_session=True,
                ) as proc:
                    reader = threading.Thread(target=copy_stream, args=(proc.stdout, out, progress), daemon=True)
                    reader.start()
                    try:
                        code = proc.wait(timeout=timeout)
                    except subprocess.TimeoutExpired:
                        # Graff handles SIGINT by cancelling its turn and jobs.
                        proc.send_signal(signal.SIGINT)
                        try:
                            proc.wait(timeout=5)
                        except subprocess.TimeoutExpired:
                            stop_group(proc)
                        code = None
                    reader.join(timeout=5)

        stats, first_input = read_stats(space.workdir)
        if stats.stop_reason:
            progress.note("Graff used a provider outside the benchmark router", warn=True)
        elif code is None:
            stats.stop_reason = "time_limit"
        else:
            result = next((event for event in events(transcript) if event.get("type") == "result"), {})
            if code == 0 and result.get("status") == "completed":
                stats.stop_reason = "finish"
            elif result.get("reason") in {"transient_failure", "authentication_required", "quota_exhausted", "invalid_request"}:
                stats.stop_reason = "api_error"
            else:
                stats.stop_reason = "agent_error"
        stats.seconds = round(time.monotonic() - start, 1)
        return stats, first_input
