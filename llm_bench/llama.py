"""Build and run llama.cpp on a remote Linux host through SSH."""

import hashlib
import json
import shlex
import socket
import subprocess
import tempfile
import time
import urllib.request
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import replace
from pathlib import Path

from llm_bench import paths
from llm_bench.models import DefinitionError, LlamaLaunch, ModelDef, RemoteDef, server_context

BUILD = r"""
set -euo pipefail
root=$HOME/.cache/llm-bench/llama
build=$root/$1
server=$2
shift 2
mkdir -p "$root"
exec 9>"$build.lock"
flock 9
if [[ -f "$build/.ready" && -x "$build/$server" && -f "$build/$server" ]]; then
    echo "Using cached build $build"
    exit 0
fi
rm -rf -- "$build"
mkdir "$build"
cd "$build"
cat > .llama_setup.sh
echo "Building in $build"
bash .llama_setup.sh "$@"
if [[ ! -x "$server" || ! -f "$server" ]]; then
    echo "Setup did not produce executable $server" >&2
    exit 1
fi
touch .ready
"""

LAUNCH = r"""
set -euo pipefail
root=$HOME/.cache/llm-bench/llama
build=$root/$1
server=$2 host=$3 port=$4 model=$5 hf_repo=$6 alias=$7
shift 7
launch_args=(--host "$host" --port "$port" --alias "$alias")
if [[ -n "$hf_repo" ]]; then
    launch_args+=(--hf-repo "$hf_repo")
else
    if [[ "$model" == "~/"* ]]; then
        model=$HOME/${model:2}
    fi
    if [[ ! -f "$model" || ! -r "$model" ]]; then
        echo "Cannot read model $model" >&2
        exit 1
    fi
    launch_args+=(--model "$model")
fi
for arg in "$@"; do
    if [[ "$arg" == "~/"* ]]; then
        arg=$HOME/${arg:2}
    fi
    launch_args+=("$arg")
done
exec 9>"$root/port-$port.lock"
flock -w 15 9
if ( : >/dev/tcp/"$host"/"$port" ) 2>/dev/null; then
    echo "Remote port $port is already in use on $host" >&2
    exit 1
fi
cd "$build"
printf '\nllm-bench: starting server\n'
exec 3<&0
"./$server" "${launch_args[@]}" &
server_pid=$!
( IFS= read -r <&3 || true ) &
watch_pid=$!
cleanup() {
    kill "$watch_pid" "$server_pid" 2>/dev/null || true
    for ((attempt=0; attempt<10; attempt++)); do
        kill -0 "$server_pid" 2>/dev/null || break
        sleep .2
    done
    kill -KILL "$server_pid" 2>/dev/null || true
    wait "$server_pid" "$watch_pid" 2>/dev/null || true
}
trap cleanup EXIT
trap 'exit 1' HUP INT TERM
wait -n "$server_pid" "$watch_pid"
"""


def _ssh(remote: RemoteDef, script: str, *args: str, forward: int | None = None, timeout: int | None = None) -> list[str]:
    """Run one Bash script using the caller's SSH host configuration."""
    command = [
        "ssh",
        "-T",
        "-S",
        "none",
        "-o",
        "BatchMode=yes",
        "-o",
        "ConnectTimeout=10",
        "-o",
        "ServerAliveInterval=15",
        "-o",
        "ServerAliveCountMax=3",
        "-o",
        "ForkAfterAuthentication=no",
    ]
    if forward is not None:
        command += ["-o", "ExitOnForwardFailure=yes", "-L", f"127.0.0.1:{forward}:127.0.0.1:{remote.port}"]
    elif remote.direct_host:
        command += ["-o", "ClearAllForwardings=yes"]
    remote_command = ["bash", "-c", script, "llm-bench", *args]
    if timeout is not None:
        remote_command = ["timeout", "--kill-after=5", str(timeout), *remote_command]
    return command + [remote.ssh, shlex.join(remote_command)]


def _build(launch: LlamaLaunch, log: Path) -> str:
    """Populate or reuse a host-local build keyed by the exact script and build arguments."""
    setup = launch.setup
    recipe = setup.script.read_bytes()
    options = json.dumps([setup.server, setup.args]).encode()
    key = hashlib.sha256(options + b"\0" + recipe).hexdigest()
    with log.open("wb") as output:
        output.write(f"Setup {setup.name} ({key}) on {launch.remote.ssh}\nBuild arguments {shlex.join(setup.args)}\n".encode())
        output.flush()
        command = _ssh(launch.remote, BUILD, key, setup.server, *setup.args, timeout=setup.build_timeout_s)
        result = subprocess.run(command, check=False, input=recipe, stdout=output, stderr=subprocess.STDOUT, timeout=setup.build_timeout_s + 20)
    if result.returncode in (124, 137):
        raise DefinitionError(f"setup {setup.name} timed out after {setup.build_timeout_s}s. See {log}")
    if result.returncode:
        raise DefinitionError(f"setup {setup.name} failed on {launch.remote.ssh} (SSH exit {result.returncode}). See {log}")
    return key


def _available_port() -> int:
    """Ask the OS for a loopback port to use for SSH forwarding."""
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def _wait_ready(process: subprocess.Popen, model: ModelDef, timeout: int, log: Path) -> None:
    """Wait for the launched server to report the configured API model ID."""
    deadline = time.monotonic() + timeout
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    starting = False
    with log.open(errors="replace") as output:
        while time.monotonic() < deadline:
            if process.poll() is not None:
                raise DefinitionError(f"server exited during startup (SSH exit {process.returncode}). See {log}")
            if not starting:
                starting = any(line.strip() == "llm-bench: starting server" for line in output)
            if starting and _ready(opener, model, min(2, max(0.01, deadline - time.monotonic()))) and process.poll() is None:
                return
            time.sleep(0.25)
    raise DefinitionError(f"server at {model.base_url} did not report model {model.model_id} within {timeout}s. See {log}")


def _ready(opener: urllib.request.OpenerDirector, model: ModelDef, timeout: float) -> bool:
    """Check that the server is ready and advertises the expected alias."""
    try:
        with opener.open(model.base_url.removesuffix("/v1") + "/health", timeout=timeout) as response:
            if json.load(response)["status"] != "ok":
                return False
        with opener.open(model.base_url + "/models", timeout=timeout) as response:
            return any(entry["id"] == model.model_id for entry in json.load(response)["data"])
    except (OSError, ValueError, TypeError, KeyError):
        return False


def _stop(process: subprocess.Popen) -> None:
    """Close the SSH input to tell the remote supervisor to stop the server."""
    if process.stdin:
        process.stdin.close()
    try:
        process.wait(timeout=8)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait()


@contextmanager
def llama_endpoint(model: ModelDef, launch: LlamaLaunch) -> Iterator[ModelDef]:
    """Keep the model server available for one benchmark batch."""
    if not launch.remote.ssh:
        hint = f"define [remotes.{launch.remote_name}]" if launch.remote_name else "choose a default remote in [llama_defaults] and define it in [remotes]"
        raise DefinitionError(f"model {model.name}: {hint} in hardware.local.toml. See hardware.example.toml.")
    folder = paths.RUNS / model.name
    folder.mkdir(parents=True, exist_ok=True)
    log_dir = Path(tempfile.mkdtemp(prefix="remote-", dir=folder))
    print(f"{model.name}: setup {launch.setup.name} on {launch.remote.ssh}. Logs in {log_dir}", flush=True)
    try:
        key = _build(launch, log_dir / "setup.log")
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise DefinitionError(f"setup {launch.setup.name}: {exc}. See {log_dir / 'setup.log'}") from exc

    remote = launch.remote
    host = remote.direct_host or "127.0.0.1"
    url_host = f"[{host}]" if ":" in host else host
    forward = None if remote.direct_host else _available_port()
    endpoint = replace(model, base_url=f"http://{url_host}:{forward or remote.port}/v1", remote_session=log_dir.name)
    log = log_dir / "server.log"
    args = launch.server_args()
    command = _ssh(remote, LAUNCH, key, launch.setup.server, host, str(remote.port), launch.model_path, launch.hf_repo, model.model_id, *args, forward=forward)
    with log.open("wb") as output:
        output.write(f"Build {key}\nModel {launch.hf_repo or launch.model_path}\nListening on {host} port {remote.port}\nEndpoint {endpoint.base_url}\nArguments {shlex.join(args)}\n".encode())
        output.flush()
        try:
            process = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=output, stderr=subprocess.STDOUT)
        except OSError as exc:
            raise DefinitionError(f"cannot start SSH: {exc}") from exc
        try:
            _wait_ready(process, endpoint, launch.startup_timeout_s, log)
            if launch.context_tokens:
                try:
                    actual = server_context(replace(endpoint, context_tokens=0))
                except DefinitionError as exc:
                    raise DefinitionError(f"server did not report its context size. See {log}") from exc
                if actual != launch.context_tokens:
                    raise DefinitionError(f"requested {launch.context_tokens:,} context tokens but the server reports {actual:,} per slot. See {log}")
                endpoint = replace(endpoint, context_tokens=actual)
            yield endpoint
            if process.poll() is not None:
                raise DefinitionError(f"server exited during the benchmark (SSH exit {process.returncode}). See {log}")
        finally:
            _stop(process)
