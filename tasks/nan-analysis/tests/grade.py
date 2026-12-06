"""Grade ``answers.json`` of the nan-analysis task: one check for each case."""

import json
import os
import sys
from pathlib import Path

STEP_TOLERANCE = 2


def case_passes(answer: object, expected: dict) -> bool:
    """Return True when the cause is equal and the step is inside the tolerance."""
    if not isinstance(answer, dict):
        return False
    step = answer.get("first_bad_step")
    if isinstance(step, bool) or not isinstance(step, (int, float)) or step != step or step != int(step):
        return False
    cause = answer.get("cause")
    if not isinstance(cause, str):
        return False
    return cause.strip() == expected["cause"] and abs(int(step) - expected["first_bad_step"]) <= STEP_TOLERANCE


def main() -> int:
    workdir = Path(sys.argv[1])
    expected = json.loads((Path(__file__).resolve().parent / "expected.json").read_text())
    answers: object = {}
    try:
        answers = json.loads((workdir / "answers.json").read_text())
    except (OSError, ValueError) as error:
        print(f"cannot read answers.json: {error}")
    if not isinstance(answers, dict):
        print("answers.json is not a JSON object")
        answers = {}
    checks = {case_id: case_passes(answers.get(case_id), reference) for case_id, reference in expected.items()}
    for case_id, passed in checks.items():
        print(f"{case_id}: {'pass' if passed else 'fail'}")
    result_file = os.environ.get("RESULT_FILE")
    if result_file:
        Path(result_file).write_text(json.dumps({"checks": checks}))
    return 0 if all(checks.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
