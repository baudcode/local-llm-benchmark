"""Load, prepare, grade and prove benchmark tasks.

A task is a folder in ``tasks/`` with ``task.toml``, ``instruction.md``,
``workspace/``, ``tests/grade.sh`` and ``solution/apply.sh``.
"""

import json
import shutil
import subprocess
import tempfile
import tomllib
from dataclasses import asdict, dataclass
from pathlib import Path
from sys import float_info

from llm_bench import paths
from llm_bench.clean import remove
from llm_bench.sandbox import base_env, stop_group


@dataclass
class Task:
    """Static description of one task."""

    id: str
    path: Path
    topic: str
    title: str
    human_minutes: int
    grade_timeout_s: int
    outputs: tuple[str, ...]
    context_files: tuple[str, ...]
    skip_reason: str = ""
    images: tuple[str, ...] = ()
    agent_minutes: float = 0


@dataclass
class Grade:
    """Result of one grading run."""

    task: str
    passed: bool
    exit_code: int
    checks: dict[str, bool]
    log_tail: str
    score: int | None = None
    points: int | None = None
    metrics: dict | None = None


def load_task(task_id: str) -> Task:
    """Read ``task.toml`` of a task.

    Args:
        task_id: Folder name in ``tasks/``.

    Returns:
        The task description.
    """
    path = paths.TASKS / task_id
    meta = tomllib.loads((path / "task.toml").read_text())
    human_time = meta["human_minutes"]
    if isinstance(human_time, (int, float)) and not -float_info.max <= human_time <= float_info.max:
        raise ValueError(f"tasks/{task_id}/task.toml: human_minutes must be a finite number")
    try:
        human_minutes = int(human_time)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError(f"tasks/{task_id}/task.toml: human_minutes must be a finite number") from exc
    return Task(
        id=task_id,
        path=path,
        topic=meta["topic"],
        title=meta["title"],
        human_minutes=human_minutes,
        grade_timeout_s=int(meta.get("grade_timeout_s", 900)),
        outputs=tuple(meta.get("outputs", [])),
        context_files=tuple(meta.get("context_files", [])),
        skip_reason=meta.get("skip_reason", ""),
        images=tuple(meta.get("images", [])),
        agent_minutes=_agent_minutes(task_id, meta),
    )


def _agent_minutes(task_id: str, meta: dict[str, object]) -> float:
    """Return the optional ``agent_minutes`` of a task, or 0 when the task has none."""
    value = meta.get("agent_minutes", 0)
    if "agent_minutes" in meta and (type(value) not in (int, float) or not 0 < value <= float_info.max):
        raise ValueError(f"tasks/{task_id}/task.toml: agent_minutes must be a finite positive number")
    return float(value)


def task_ids(selector: str) -> list[str]:
    """Resolve ``all``, one task id or a comma-separated list to task ids."""
    if selector != "all":
        return selector.split(",")
    return sorted(p.parent.name for p in paths.TASKS.glob("*/task.toml"))


def prepare(task: Task, workdir: Path) -> None:
    """Copy the start files and the instruction into an empty work folder."""
    if workdir.exists() and any(workdir.iterdir()):
        raise SystemExit(f"{workdir} is not empty")
    shutil.copytree(task.path / "workspace", workdir, dirs_exist_ok=True, symlinks=True)
    shutil.copy(task.path / "instruction.md", workdir / "INSTRUCTION.md")


def grade(task: Task, workdir: Path) -> Grade:
    """Run the hidden grader of a task on a work folder.

    The grader gets a minimal environment without the secrets of the user, and
    a temporary folder of its own that is deleted after the grade. At the time
    limit, the grader and all processes that it started are stopped.
    """
    tmp = Path(tempfile.mkdtemp(prefix="grade-")).resolve()
    result_file = tmp / "result.json"
    result_file.touch()
    env = base_env() | {"TMPDIR": str(tmp), "RESULT_FILE": str(result_file), "TASK_DIR": str(task.path)}
    cmd = ["bash", str(task.path / "tests" / "grade.sh"), str(workdir.resolve())]
    try:
        code, log = _run_grader(cmd, env, task.grade_timeout_s)
        details = _read_result(result_file)
    finally:
        remove(tmp)
    checks = {name: bool(value) for name, value in details.get("checks", {}).items()}
    passed = code == 0 and all(checks.values())
    score = details.get("score")
    raw_points = details.get("points")
    points = raw_points if type(raw_points) is int and 0 <= raw_points <= 100 else None
    raw_metrics = details.get("metrics")
    metrics = raw_metrics if type(raw_metrics) is dict else None
    return Grade(task=task.id, passed=passed, exit_code=code, checks=checks, log_tail=log[-3000:],
                 score=score if passed and type(score) is int and score >= 0 else None,
                 points=points, metrics=metrics)


def _run_grader(cmd: list[str], env: dict[str, str], timeout_s: int) -> tuple[int, str]:
    """Run a grader in its own process group. Return its exit code (124 at the time limit) and its output."""
    proc = subprocess.Popen(cmd, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, start_new_session=True)
    try:
        out, _ = proc.communicate(timeout=timeout_s)
        return proc.returncode, out.decode(errors="replace")
    except subprocess.TimeoutExpired:
        stop_group(proc)
        out, _ = proc.communicate()
        return 124, out.decode(errors="replace") + f"\ngrader timeout after {timeout_s} s"


def _read_result(result_file: Path) -> dict:
    """Read the optional checks and score that a grader wrote."""
    text = result_file.read_text().strip()
    if not text:
        return {}
    return json.loads(text)


def check(task: Task) -> bool:
    """Prove a task: the start state must fail and the oracle must pass."""
    if task.skip_reason:
        print(f"{task.id}: SKIPPED ({task.skip_reason})")
        return True
    with tempfile.TemporaryDirectory(prefix=f"bench-{task.id}-") as tmp:
        workdir = Path(tmp) / "work"
        workdir.mkdir()
        prepare(task, workdir)
        null = grade(task, workdir)
        apply = subprocess.run(
            ["bash", str(task.path / "solution" / "apply.sh"), str(workdir)],
            capture_output=True,
            text=True,
            timeout=task.grade_timeout_s,
        )
        oracle = grade(task, workdir)
    ok = (not null.passed) and apply.returncode == 0 and oracle.passed
    print(f"{task.id}: null={'pass' if null.passed else 'fail'} oracle={'pass' if oracle.passed else 'fail'} -> {'OK' if ok else 'BROKEN'}")
    if not ok:
        print(json.dumps({"null": asdict(null), "apply": apply.stderr[-1500:], "oracle": asdict(oracle)}, indent=1))
    return ok
