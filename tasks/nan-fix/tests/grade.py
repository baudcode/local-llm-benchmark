"""Grade the nan-fix task: one check for each repaired script."""

import json
import os
import subprocess
import sys
from pathlib import Path

TESTS = Path(__file__).resolve().parent
SCRIPTS = ("clf_cosine", "reg_sensor", "mlp_momentum")
TIMEOUT_S = 150


def script_passes(name: str, workdir: Path) -> bool:
    """Run the hidden driver for one script in its own process."""
    command = [sys.executable, str(TESTS / "driver.py"), name, str(workdir)]
    try:
        run = subprocess.run(command, cwd=workdir, capture_output=True, text=True, timeout=TIMEOUT_S)
    except subprocess.TimeoutExpired:
        print(f"{name}: timeout after {TIMEOUT_S} s")
        return False
    print(f"{name}: exit {run.returncode}")
    print(run.stdout[-1500:])
    if run.returncode != 0:
        print(run.stderr[-1500:])
    return run.returncode == 0


def main() -> int:
    workdir = Path(sys.argv[1]).resolve()
    checks = {name: script_passes(name, workdir) for name in SCRIPTS}
    result_file = os.environ.get("RESULT_FILE")
    if result_file:
        Path(result_file).write_text(json.dumps({"checks": checks}))
    return 0 if all(checks.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
