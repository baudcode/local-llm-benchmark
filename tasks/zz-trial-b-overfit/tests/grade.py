"""Grade ``answer.json`` of the overfit task: two checks for each run."""

import json
import os
import sys
from pathlib import Path


def epoch_matches(value: object, expected: int) -> bool:
    """Return True for the expected epoch as an integer or an integer-valued float."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return False
    return value == expected


def main() -> int:
    """Grade one work folder and write the checks to RESULT_FILE."""
    workdir = Path(sys.argv[1])
    expected: dict[str, dict[str, bool | int]] = json.loads((Path(__file__).resolve().parent / "expected.json").read_text())
    answer: object = None
    try:
        answer = json.loads((workdir / "answer.json").read_text())
    except (OSError, ValueError) as error:
        print(f"cannot read answer.json: {error}")
    checks = {"valid_json": isinstance(answer, dict)}
    runs: dict[str, object] = answer if isinstance(answer, dict) else {}
    for run_id, reference in expected.items():
        entry = runs.get(run_id)
        fields: dict[str, object] = entry if isinstance(entry, dict) else {}
        checks[f"{run_id}.overfit"] = fields.get("overfit") is reference["overfit"]
        checks[f"{run_id}.best_val_epoch"] = epoch_matches(fields.get("best_val_epoch"), int(reference["best_val_epoch"]))
    for name, passed in checks.items():
        print(f"{name}: {'pass' if passed else 'fail'}")
    Path(os.environ.get("RESULT_FILE") or os.devnull).write_text(json.dumps({"checks": checks}))
    return 0 if all(checks.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
