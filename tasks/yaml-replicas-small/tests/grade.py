"""Grade ``answers.json`` of the yaml-replicas-small task.

One check for each question. An answer passes when its JSON type and its
value are the same as in ``expected.json``.
"""

import json
import os
import sys
from pathlib import Path

TESTS = Path(__file__).resolve().parent

Answer = int | bool | str | None


def same(got: object, want: Answer) -> bool:
    """Exact match of type and value (``true`` is not ``1``, ``"10"`` is not ``10``)."""
    return type(got) is type(want) and got == want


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
    expected: dict[str, Answer] = json.loads((TESTS / "expected.json").read_text())
    answers = load_answers(Path(sys.argv[1]))
    checks = {qid: qid in answers and same(answers[qid], want) for qid, want in expected.items()}
    for qid, passed in checks.items():
        if not passed:
            print(f"{qid}: got {json.dumps(answers.get(qid, '<no answer>'))}, expected {json.dumps(expected[qid])}")
    result_file = os.environ.get("RESULT_FILE")
    if result_file:
        Path(result_file).write_text(json.dumps({"checks": checks}))
    print(json.dumps(checks))
    return 0 if all(checks.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
