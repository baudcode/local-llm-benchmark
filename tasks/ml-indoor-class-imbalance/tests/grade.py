"""Compare answer.json with the frozen class distribution facts."""

import json
import os
import sys
from pathlib import Path

RATIO_TOLERANCE = 0.011


def main() -> int:
    """Grade one work folder and write the checks to RESULT_FILE."""
    workdir = Path(sys.argv[1])
    expected: dict[str, object] = json.loads((Path(__file__).parent / "expected.json").read_text())
    checks = {"valid_json": False, "decision": False, "largest_class": False, "smallest_class": False, "imbalance_ratio": False}
    try:
        answer = json.loads((workdir / "answer.json").read_text())
        checks["valid_json"] = isinstance(answer, dict)
    except (OSError, ValueError) as exc:
        print(f"answer.json: {exc}")
        answer = {}
    if checks["valid_json"]:
        checks["decision"] = answer.get("has_distribution_issues") is expected["has_distribution_issues"]
        checks["largest_class"] = answer.get("largest_class") == expected["largest_class"]
        checks["smallest_class"] = answer.get("smallest_class") == expected["smallest_class"]
        ratio = answer.get("imbalance_ratio")
        is_number = isinstance(ratio, (int, float)) and not isinstance(ratio, bool)
        checks["imbalance_ratio"] = is_number and abs(ratio - expected["imbalance_ratio"]) <= RATIO_TOLERANCE
        print(f"answer={answer}")
    Path(os.environ.get("RESULT_FILE", os.devnull)).write_text(json.dumps({"checks": checks}))
    return 0 if all(checks.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
