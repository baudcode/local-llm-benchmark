"""Work folder of a run and the macOS sandbox for the commands of an agent.

The sandbox permits writes only to the work folder and tool caches, and it
hides the benchmark answers and the secrets of the user.
"""

import os
import signal
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path

from llm_bench import paths

HOME = Path.home()
TOOL_PATH = ":".join(
    [
        str(HOME / ".cargo/bin"),
        str(HOME / "code/flutter/flutter/bin"),
        str(HOME / ".local/bin"),
        "/opt/homebrew/bin",
        "/usr/local/bin",
        "/usr/bin",
        "/bin",
        "/usr/sbin",
        "/sbin",
    ]
)
WRITABLE = [
    HOME / ".cargo",
    HOME / ".rustup",
    HOME / ".pub-cache",
    HOME / ".cache",
    HOME / ".local/share/uv",
    HOME / ".dart-tool",
    HOME / ".dartServer",
    HOME / ".flutter",
    HOME / ".config/flutter",
    HOME / "Library/Caches",
    HOME / "code/flutter/flutter/bin/cache",
    Path("/private/tmp"),
    Path("/private/var/folders"),
    Path("/dev"),
]
SECRET = [".ssh", ".aws", ".codex", ".codex-personal", ".claude", ".config/gh", ".netrc", ".docker", ".kube", "Library/Keychains"]
MAX_OUTPUT_CHARS = 16000
STOP_GRACE_S = 5
RUN_TMP_PARENT = Path("/private/tmp")
CUT_MARK = "\n<<< TOOL NOTE: the output was too long, "


@dataclass
class Workspace:
    """Work folder of a run, the optional read-only Python environment of its task, and its temporary folder."""

    workdir: Path
    env_dir: Path | None = None
    outputs: tuple[str, ...] = ()
    tmp_dir: Path | None = None

    def missing_outputs(self) -> list[str]:
        """Return the declared answer files that do not exist."""
        return [name for name in self.outputs if not (self.workdir / name).exists()]


def sandbox_profile(space: Workspace) -> str:
    """Build the sandbox-exec profile for one work folder.

    The run folder (the parent of the work folder, which also holds the Codex
    home) is the only part of the work root that the process can read or write,
    so that a run cannot see the answers of other runs.
    """
    workdir = space.workdir
    run_dir = workdir.parent
    work_root = paths.WORK_ROOT.resolve()
    allow_write = " ".join(f'(subpath "{p}")' for p in [workdir, *WRITABLE])
    env_read = f' (subpath "{space.env_dir}")' if space.env_dir else ""
    deny_read = " ".join(f'(subpath "{HOME / s}")' for s in SECRET)
    return "\n".join(
        [
            "(version 1)",
            "(allow default)",
            "(deny file-write*)",
            f"(allow file-write* {allow_write})",
            f'(deny file-write* (subpath "{work_root}"))',
            f'(allow file-write* (subpath "{workdir}") (subpath "{run_dir}"))',
            f'(deny file-read* {deny_read} (subpath "{HOME / "code"}") (subpath "{work_root}"))',
            f'(allow file-read-metadata (subpath "{HOME / "code"}") (subpath "{work_root}"))',
            f'(allow file-read* (subpath "{workdir}") (subpath "{run_dir}") (subpath "{HOME / "code/flutter"}"){env_read})',
        ]
    )


def base_env() -> dict[str, str]:
    """Build the minimal environment of an agent or a grader: tools, home and locale, and no secrets of the user."""
    return {"PATH": TOOL_PATH, "HOME": str(HOME), "LANG": "en_US.UTF-8", "TERM": "dumb", "PUB_CACHE": str(HOME / ".pub-cache")}


def make_run_tmp() -> Path:
    """Create a temporary folder for one run.

    The path is short on purpose: macOS limits a Unix socket path to 104
    characters, and tools such as torch_shm_manager put their socket in TMPDIR.
    The caller deletes the folder after the run, so no later run sees it.
    """
    return Path(tempfile.mkdtemp(prefix="lb-", dir=RUN_TMP_PARENT))


def sandbox_env(space: Workspace) -> dict[str, str]:
    """Build the environment of a sandboxed process, with the task Python first on the path."""
    env = base_env()
    if space.tmp_dir:
        env["TMPDIR"] = str(space.tmp_dir)
    if space.env_dir:
        env |= {"PATH": f"{space.env_dir / 'bin'}:{TOOL_PATH}", "VIRTUAL_ENV": str(space.env_dir), "PYTHONDONTWRITEBYTECODE": "1"}
    return env


def sandbox_command(space: Workspace, argv: list[str]) -> list[str]:
    """Put a command line into the sandbox of a work folder."""
    return ["/usr/bin/sandbox-exec", "-p", sandbox_profile(space), *argv]


def stop_group(proc: subprocess.Popen[bytes]) -> None:
    """Stop a process and the processes that it started. The process must be the leader of its own session."""
    for sig in (signal.SIGTERM, signal.SIGKILL):
        try:
            os.killpg(proc.pid, sig)
            proc.wait(timeout=STOP_GRACE_S)
            return
        except ProcessLookupError:
            return
        except subprocess.TimeoutExpired:
            continue


def run_bash(command: str, space: Workspace, timeout_s: int) -> str:
    """Run one shell command in the sandbox and return its trimmed output."""
    cmd = sandbox_command(space, ["/bin/bash", "-c", command])
    try:
        proc = subprocess.run(cmd, cwd=space.workdir, env=sandbox_env(space), capture_output=True, text=True, errors="replace", timeout=timeout_s, stdin=subprocess.DEVNULL)
        text = proc.stdout + proc.stderr + f"\n[exit code {proc.returncode}]"
    except subprocess.TimeoutExpired as exc:
        partial = (exc.stdout or b"").decode(errors="replace") if isinstance(exc.stdout, bytes) else (exc.stdout or "")
        text = partial + f"\n[time limit of {timeout_s} s reached, command stopped]"
    return trim(text)


def trim(text: str) -> str:
    """Keep the first and the last lines of a long output, with a clear note between them."""
    if len(text) <= MAX_OUTPUT_CHARS:
        return text
    lines = text.splitlines(keepends=True)
    half = MAX_OUTPUT_CHARS // 2
    head: list[str] = []
    tail: list[str] = []
    while lines and sum(map(len, head)) + len(lines[0]) <= half:
        head.append(lines.pop(0))
    while lines and sum(map(len, tail)) + len(lines[-1]) <= half:
        tail.insert(0, lines.pop())
    if not head and not tail:
        return text[:half] + CUT_MARK + "one very long line was cut here. >>>\n" + text[-half:]
    first, last = len(head) + 1, len(head) + len(lines)
    note = f"{CUT_MARK}output lines {first} to {last} are hidden. This note is not part of the output. To read a file in parts, use: sed -n '{first},{last}p' FILE >>>\n"
    return "".join(head) + note + "".join(tail)
