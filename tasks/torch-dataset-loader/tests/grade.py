"""Grade the torch-dataset-loader task: run the check groups in their own processes."""

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

TESTS = Path(__file__).resolve().parent
GROUPS = {
    "main": (240, ("construct", "corrupt_skipped", "item_format", "eval_images_and_boxes", "zero_box_item", "boxes_inside_image", "flip_matches_boxes", "flip_reproducible", "collate")),
    "workers": (180, ("workers_match",)),
}


def run_group(group: str, timeout: int, names: tuple[str, ...], workdir: Path) -> dict[str, bool]:
    """Run one group of checks; a crash or a timeout fails the whole group."""
    checks = dict.fromkeys(names, False)
    with tempfile.TemporaryDirectory(prefix="bench-result-") as tmp:
        result = Path(tmp) / "result.json"
        command = [sys.executable, str(TESTS / "checks.py"), str(workdir), group, str(result)]
        env = {**os.environ, "PYTHONPATH": str(workdir), "PYTHONDONTWRITEBYTECODE": "1"}
        try:
            run = subprocess.run(command, cwd=workdir, env=env, capture_output=True, text=True, timeout=timeout)
            print((run.stdout + run.stderr)[-2500:])
        except subprocess.TimeoutExpired:
            print(f"{group}: timeout after {timeout} s")
        if result.is_file():
            checks.update({name: bool(value) for name, value in json.loads(result.read_text()).items() if name in checks})
    return checks


def main() -> int:
    workdir = Path(sys.argv[1]).resolve()
    checks: dict[str, bool] = {}
    for group, (timeout, names) in GROUPS.items():
        checks.update(run_group(group, timeout, names, workdir))
    for name, passed in checks.items():
        print(f"{name}: {'pass' if passed else 'fail'}")
    result_file = os.environ.get("RESULT_FILE")
    if result_file:
        Path(result_file).write_text(json.dumps({"checks": checks}))
    return 0 if all(checks.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
