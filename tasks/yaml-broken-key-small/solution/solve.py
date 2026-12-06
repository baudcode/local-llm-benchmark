"""Reference solution of the yaml-broken-key-small task.

Finds the failing key of every case with ``rules_engine``, an implementation
of ``RULES.md``. It does not read the expected answers.
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from rules_engine import find_fault  # noqa: E402


def main() -> None:
    """Write answers.json into the work folder given on the command line."""
    workdir = Path(sys.argv[1])
    answers = {}
    for case_dir in sorted(path for path in (workdir / "cases").iterdir() if path.is_dir()):
        (env_file,) = sorted(case_dir.glob("*.yaml"))
        answers[case_dir.name] = find_fault(workdir, env_file)
    (workdir / "answers.json").write_text(json.dumps(answers, indent=2) + "\n")


if __name__ == "__main__":
    main()
