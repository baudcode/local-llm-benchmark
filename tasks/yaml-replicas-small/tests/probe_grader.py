"""Probe the grader of yaml-replicas-small with wrong answers and with other correct answers.

Each probe states the checks that must fail before the grader runs. Run from
``local-llm-benchmarks/``:

    uv run --project tasks/yaml-replicas-small/tests --frozen python -I tasks/yaml-replicas-small/tests/probe_grader.py
"""

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

TESTS = Path(__file__).resolve().parent
EXPECTED: dict[str, object] = json.loads((TESTS / "expected.json").read_text())

# Name -> (changed answers, why a model gives them). The changed ids are the checks that must fail.
WRONG: dict[str, tuple[dict[str, object], str]] = {
    "round_down": ({"q04": 8, "q12": 25}, "floor in place of ceil: 21 x 0.4 = 8.4, 64 x 0.4 = 25.6"),
    "no_multiplier": ({"q04": 21, "q12": 64}, "the declared values, multiplier skipped"),
    "multiplied_explicit_value": ({"q01": 1, "q07": 5}, "multiplier applied to a matrix integer and to an override value"),
    "matrix_beats_override": ({"q02": True, "q08": 3, "q09": 2}, "override num_replicas ignored, matrix value used"),
    "scoped_replaces_bare": ({"q05": 10}, "scoped entry used without the bare entry, max from the environment"),
    "multiplier_only_max": ({"q05": 16}, "ceil(32 x 0.5), both override entries ignored"),
    "trusts_comments": ({"q03": 1, "q10": None}, "'CPU deployments keep one replica'; a parked deployment taken as fixed"),
    "wrong_json_types": ({"q02": 0, "q06": "false", "q11": 10, "q13": 0}, "0 for false, a string for a boolean, an integer for a string, 0 for null"),
    "listed_in_other_env": ({"q06": True}, "subtitle_v0 is listed in sand and sand-perf, not in stag"),
    "env_var_from_matrix": ({"q11": "1"}, "runtime_env value of the matrix entry, application_env_vars ignored"),
}


def grade(text: str | None) -> dict[str, bool]:
    """Run the grader on a work folder that holds `text` as answers.json (no file when None)."""
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp) / "work"
        work.mkdir()
        if text is not None:
            (work / "answers.json").write_text(text)
        result = Path(tmp) / "result.json"
        subprocess.run([sys.executable, "-I", str(TESTS / "grade.py"), str(work)], env={**os.environ, "RESULT_FILE": str(result)}, capture_output=True, check=False)
        return json.loads(result.read_text())["checks"]


def main() -> int:
    """Run all probes and print one line for each."""
    ok = True
    probes: list[tuple[str, str | None, set[str], str]] = [("start_state_no_file", None, set(EXPECTED), "the agent wrote no answers.json")]
    for name, (changes, why) in WRONG.items():
        probes.append((name, json.dumps({**EXPECTED, **changes}), set(changes), why))
    reordered = dict(reversed(list(EXPECTED.items()))) | {"notes": "extra key", "q99": 1}
    probes.append(("correct_compact_reordered_extra_keys", json.dumps(reordered, separators=(",", ":")), set(), "other key order, no white space, two extra keys"))
    probes.append(("correct_indent_4", json.dumps(EXPECTED, indent=4, sort_keys=True) + "\n\n", set(), "other indentation"))
    for name, text, must_fail, why in probes:
        checks = grade(text)
        failed = {qid for qid, passed in checks.items() if not passed}
        good = failed == must_fail
        ok &= good
        print(f"{'OK      ' if good else 'MISMATCH'} {name}: expected to fail {sorted(must_fail) or 'nothing'}, failed {sorted(failed) or 'nothing'} ({why})")
    print("PROBE:", "PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
