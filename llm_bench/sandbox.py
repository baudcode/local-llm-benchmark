"""Work folder and platform sandbox for the commands of an agent.

The sandbox permits writes only to the work folder and tool caches, and it
hides the benchmark answers and the secrets of the user.
"""

import os
import shutil
import signal
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from llm_bench.feedback import Feedback
    from llm_bench.shopping import ShoppingSession

from llm_bench import paths

HOME = Path.home()
FLUTTER_ROOT = HOME / "code/flutter/flutter"
TOOL_PATH = ":".join(
    [
        str(HOME / ".cargo/bin"),
        str(FLUTTER_ROOT / "bin"),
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
SECRET = [".ssh", ".aws", ".codex", ".codex-personal", ".claude", ".graff", ".config/gh", ".netrc", ".docker", ".kube", "Library/Keychains"]
MAX_OUTPUT_CHARS = 16000
STOP_GRACE_S = 5
RUN_TMP_PARENT = Path("/private/tmp" if sys.platform == "darwin" else "/tmp")
CUT_MARK = "\n<<< TOOL NOTE: the output was too long, "
LINUX_SYSTEM_DIRS = ("/usr", "/bin", "/sbin", "/lib", "/lib32", "/lib64", "/libx32")
LINUX_CONFIG = (
    "alternatives",
    "ld.so.cache",
    "hosts",
    "resolv.conf",
    "nsswitch.conf",
    "passwd",
    "group",
    "localtime",
    "os-release",
    "ssl/certs",
    "pki/tls/certs",
    "pki/ca-trust/extracted",
)
LINUX_TOOLS = (
    HOME / ".cargo/bin",
    HOME / ".rustup/toolchains",
    HOME / ".rustup/settings.toml",
    HOME / ".local/bin",
    HOME / ".local/share/uv/python",
    HOME / ".pub-cache/hosted",
    HOME / ".pub-cache/hosted-hashes",
    FLUTTER_ROOT,
)


class SandboxError(RuntimeError):
    """The controller could not start a supported sandbox."""


@dataclass
class Workspace:
    """Work folder of a run, the optional read-only Python environment of its task, and its temporary folder."""

    workdir: Path
    env_dir: Path | None = None
    outputs: tuple[str, ...] = ()
    tmp_dir: Path | None = None
    flutter_cache: Path | None = None
    sandbox: bool = True
    images: tuple[str, ...] = ()
    feedback: "Feedback | None" = None
    shopping: "ShoppingSession | None" = None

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
        if sys.platform.startswith("linux"):
            env["XDG_CACHE_HOME"] = str(space.tmp_dir / "cache")
            env["CARGO_HOME"] = str(space.tmp_dir / "cargo")
    if sys.platform.startswith("linux"):
        env["SHELL"] = "/bin/bash"
    if space.env_dir:
        env |= {"PATH": f"{space.env_dir / 'bin'}:{TOOL_PATH}", "VIRTUAL_ENV": str(space.env_dir), "PYTHONDONTWRITEBYTECODE": "1"}
    return env


def sandbox_backend(enabled: bool = True) -> str:
    """Return the program that isolates agent commands on this controller."""
    if sys.platform == "darwin":
        return "sandbox-exec"
    if sys.platform.startswith("linux"):
        return "bubblewrap" if enabled else "none"
    raise SandboxError(f"agent runs require macOS or Linux (found {sys.platform})")


def _linux_command(space: Workspace, argv: list[str], agent_home: Path | None) -> list[str]:
    """Construct an allowlisted mount namespace with the host's network."""
    bwrap = shutil.which("bwrap")
    if not bwrap:
        raise SandboxError("Linux agent runs require Bubblewrap (bwrap) on PATH")
    command = [
        bwrap,
        "--unshare-user",
        "--unshare-pid",
        "--unshare-ipc",
        "--cap-drop",
        "ALL",
        "--new-session",
        "--die-with-parent",
        "--proc",
        "/proc",
        "--dev",
        "/dev",
        "--tmpfs",
        "/dev/shm",
        "--tmpfs",
        "/tmp",
        "--tmpfs",
        "/var/tmp",
        "--dir",
        str(HOME),
    ]
    for name in LINUX_SYSTEM_DIRS:
        path = Path(name)
        if path.is_symlink():
            command += ["--symlink", os.readlink(path), name]
        else:
            command += ["--ro-bind-try", name, name]
    for path in (*(Path("/etc") / name for name in LINUX_CONFIG), *LINUX_TOOLS):
        command += ["--ro-bind-try", str(path), str(path)]
    for private in (paths.ROOT.resolve(), paths.WORK_ROOT.resolve()):
        if any(private.is_relative_to(Path(root)) for root in (*LINUX_SYSTEM_DIRS, *LINUX_TOOLS)):
            command += ["--tmpfs", str(private)]
    program = Path(argv[0])
    if program.is_absolute() and program.is_file() and not any(program.is_relative_to(Path(root)) for root in LINUX_SYSTEM_DIRS):
        program = program.resolve()
        command += ["--ro-bind", str(program), str(program)]
        argv = [str(program), *argv[1:]]
    if space.env_dir:
        command += ["--ro-bind", str(space.env_dir), str(space.env_dir)]
    if space.flutter_cache:
        command += ["--bind", str(space.flutter_cache), str(FLUTTER_ROOT / "bin/cache")]
    for writable in (space.tmp_dir, space.workdir, agent_home):
        if writable:
            command += ["--bind", str(writable), str(writable)]
    return [*command, "--chdir", str(space.workdir), "--", *argv]


def sandbox_command(space: Workspace, argv: list[str], *, agent_home: Path | None = None) -> list[str]:
    """Put a command line into the sandbox of a work folder."""
    backend = sandbox_backend(space.sandbox)
    if backend == "none":
        return argv
    if backend == "sandbox-exec":
        return ["/usr/bin/sandbox-exec", "-p", sandbox_profile(space), *argv]
    return _linux_command(space, argv, agent_home)


def stage_flutter_cache(tmp: Path) -> Path | None:
    """Give Flutter tasks a private writable copy of the prewarmed SDK cache on Linux."""
    if not sys.platform.startswith("linux"):
        return None
    source = FLUTTER_ROOT / "bin/cache"
    if not source.is_dir():
        raise SandboxError(f"Flutter tasks need a prewarmed Flutter SDK at {FLUTTER_ROOT}")
    cache = tmp / "flutter-cache"
    copy = subprocess.run(["cp", "--archive", "--reflink=auto", str(source), str(cache)], capture_output=True, text=True, check=False)
    if copy.returncode:
        raise SandboxError(f"could not copy the Flutter SDK cache: {copy.stderr.strip()}")
    return cache


def sandbox_problem(enabled: bool = True) -> str:
    """Check that the configured sandbox can start and write to a work folder."""
    with tempfile.TemporaryDirectory(prefix="lb-probe-", dir=RUN_TMP_PARENT) as tmp:
        space = Workspace(Path(tmp).resolve(), sandbox=enabled)
        try:
            result = run_bash("touch probe.txt", space, 10)
        except (OSError, SandboxError) as exc:
            return str(exc)
        if not (space.workdir / "probe.txt").exists() or not result.endswith("[exit code 0]"):
            return f"could not start a writable work folder ({sandbox_backend(enabled)}): {result.strip()}"
    return ""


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
        with subprocess.Popen(cmd, cwd=space.workdir, env=sandbox_env(space), stdout=subprocess.PIPE, stderr=subprocess.PIPE, stdin=subprocess.DEVNULL, start_new_session=True) as proc:
            try:
                stdout, stderr = proc.communicate(timeout=timeout_s)
            except subprocess.TimeoutExpired:
                stop_group(proc)
                raise
        text = (stdout + stderr).decode(errors="replace") + f"\n[exit code {proc.returncode}]"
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
