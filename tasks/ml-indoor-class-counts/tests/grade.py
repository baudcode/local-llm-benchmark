"""Compare result.json with the frozen class counts."""

import json
import os
import sys
from pathlib import Path


def main() -> int:
    """Grade one work folder and write the checks to RESULT_FILE."""
    workdir = Path(sys.argv[1])
    expected: dict[str, int] = json.loads((Path(__file__).parent / "expected.json").read_text())
    checks = {"valid_json": False, "class_names": False, "counts": False}
    try:
        answer = json.loads((workdir / "result.json").read_text())
        checks["valid_json"] = isinstance(answer, dict)
    except (OSError, ValueError) as exc:
        print(f"result.json: {exc}")
        answer = {}
    if checks["valid_json"]:
        checks["class_names"] = set(answer) == set(expected)
        wrong = {k: (answer.get(k), v) for k, v in expected.items() if type(answer.get(k)) is not int or answer.get(k) != v}
        checks["counts"] = checks["class_names"] and not wrong
        print(f"missing={sorted(set(expected) - set(answer))} extra={sorted(set(answer) - set(expected))} wrong(answer, expected)={wrong}")
    Path(os.environ.get("RESULT_FILE", os.devnull)).write_text(json.dumps({"checks": checks}))
    return 0 if all(checks.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
