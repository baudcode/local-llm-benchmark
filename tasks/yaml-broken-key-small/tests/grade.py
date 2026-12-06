"""Grade ``answers.json`` of the yaml-broken-key-small task.

One check for each case. An answer passes when it is the expected key path
after normalisation (surrounding white space, quotes and backticks removed).
"""

import json
import os
import sys
from pathlib import Path

TESTS = Path(__file__).resolve().parent


def normalise(value: object) -> str | None:
    """Key path without surrounding white space, quotes or backticks."""
    if not isinstance(value, str):
        return None
    return value.strip().strip("`'\"").strip()


def load_answers(workdir: Path) -> dict[str, object]:
    """Read the answers of the agent, or an empty mapping when they are not usable."""
    path = workdir / "answers.json"
    try:
        answers = json.loads(path.read_text())
    except (OSError, ValueError) as exc:
        print(f"answers.json is missing or is not JSON: {exc}")
        return {}
    if not isinstance(answers, dict):
        print("answers.json is not a JSON object")
        return {}
    return answers


def main() -> int:
    """Grade the work folder given on the command line."""
    expected: dict[str, str] = json.loads((TESTS / "expected.json").read_text())
    answers = load_answers(Path(sys.argv[1]))
    checks = {case: normalise(answers.get(case)) == want for case, want in expected.items()}
    for case, passed in checks.items():
        if not passed:
            print(f"{case}: got {json.dumps(answers.get(case, '<no answer>'))}, expected {json.dumps(expected[case])}")
    result_file = os.environ.get("RESULT_FILE")
    if result_file:
        Path(result_file).write_text(json.dumps({"checks": checks}))
    print(json.dumps(checks))
    return 0 if all(checks.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
