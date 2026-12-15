#!/usr/bin/env python3
"""Grading logic for the regex benchmark tasks."""

import json
import os
import sys
from pathlib import Path

# ---------------------------------------------------------------------------
# Bootstrap: insert repo root so that ``llm_bench`` is importable when this
# file is executed directly via ``python -I``.
# ---------------------------------------------------------------------------
_REPO_ROOT = str(Path(__file__).resolve().parents[1])
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)

from llm_bench.regex_engine import evaluate  # noqa: E402
from llm_bench.regex_cases import WEIGHTS, cases  # noqa: E402


def _first_diff(a, b):
    """Return the index of the first differing character, or *None*."""
    if not isinstance(a, str) or not isinstance(b, str):
        return None
    for i, (ca, cb) in enumerate(zip(a, b)):
        if ca != cb:
            return i
    if len(a) != len(b):
        return min(len(a), len(b))
    return None


def earned_points(kind, rows, results):
    has_positive = any(
        r["expected"] and r["group"] != "stress" and res[0]
        for r, res in zip(rows, results)
    )

    fractions = {}
    for row, res in zip(rows, results):
        group = row["group"]
        if group not in fractions:
            fractions[group] = []

        if kind == "captures" and isinstance(res[1], dict):
            actual = res[1]
            expected = row["expected"]
            if expected:
                matches = sum(
                    1 for k, v in expected.items()
                    if k in actual and actual[k] == v
                )
                fraction = matches / len(expected)
            else:
                fraction = float(res[0])
        else:
            fraction = float(res[0])

        if not has_positive and (not row["expected"] or group == "stress"):
            fraction = 0.0

        fractions[group].append(fraction)

    return {
        group: WEIGHTS[kind][group] * (sum(fracs) / len(fracs))
        for group, fracs in fractions.items()
    }


def diagnostic(row, actual, error):
    def _dump(value):
        try:
            text = json.dumps(value, ensure_ascii=False, default=repr)
        except Exception:
            text = repr(value)
        return text[:500]

    expected = row.get("expected")
    parts = [
        "id=%s" % row.get("id"),
        "group=%s" % row.get("group"),
        "input=%s" % _dump(row.get("input")),
        "expected=%s" % _dump(expected),
        "actual=%s" % _dump(actual),
    ]
    if error:
        parts.append("error=%s" % str(error)[:500])

    diff = ""
    if isinstance(expected, dict) and isinstance(actual, dict):
        keys = list(expected) + [k for k in actual if k not in expected]
        for key in keys:
            if key not in expected or key not in actual or expected[key] != actual[key]:
                diff = "key=%r" % (key,)
                break
    elif isinstance(expected, str) and isinstance(actual, str):
        index = _first_diff(expected, actual)
        if index is not None:
            diff = "char=%d" % index
    if diff:
        parts.append("diff=%s" % diff)
    return " | ".join(parts)


def assess(kind, source, public=False, first=False):
    rows = cases(kind, public)
    results = evaluate(kind, source, rows)
    earned = earned_points(kind, rows, results)
    pairs = list(zip(rows, results))
    checks = {row["id"]: bool(res[0]) for row, res in pairs}
    payload = {
        "checks": checks,
        "points": round(sum(earned.values())),
        "metrics": {"groups": earned},
    }
    if not public:
        return payload, ""

    failed = [(row, res) for row, res in pairs if not res[0]]
    if not failed:
        return payload, "PASS"

    if first:
        row, res = next(((r, s) for r, s in failed if r.get("expected")), failed[0])
        return payload, diagnostic(row, res[1], res[2])

    groups = {}
    for row, res in failed:
        groups.setdefault(row.get("group"), []).append((row, res))
    lines = []
    for group, items in groups.items():
        total = sum(1 for r in rows if r.get("group") == group)
        lines.append("%s: %d/%d failed" % (group, len(items), total))
        row, res = items[0]
        lines.append(diagnostic(row, res[1], res[2]))
    return payload, "\n".join(lines)


def read_answer(kind, workdir):
    """Safely read the answer file for *kind* from *workdir*.

    Returns the file content as a string, or ``""`` on any error.
    The file must be a regular file (not a symlink) and at most 16 KiB.
    """
    if kind == "monitor":
        filename = "monitor.py"
    else:
        filename = "pattern.txt"

    fpath = Path(workdir) / filename

    try:
        # Reject symlinks
        if fpath.is_symlink():
            return ""
        # Must be a regular file
        if not fpath.is_file():
            return ""
        # Size check (16 KiB)
        size = fpath.stat().st_size
        if size > 16 * 1024:
            return ""
        return fpath.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


# ---------------------------------------------------------------------------
# Entry point  (python -I <this file>)
# ---------------------------------------------------------------------------

def _main():
    kind = Path(os.environ["TASK_DIR"]).name.removeprefix("regex-")
    workdir = sys.argv[1]
    source = read_answer(kind, workdir)
    result, _feedback = assess(kind, source, public=False, first=False)

    result_file = os.environ.get("RESULT_FILE")
    output = json.dumps(result)

    if result_file:
        Path(result_file).write_text(output, encoding="utf-8")

    sys.stdout.write(output + "\n")
    sys.exit(0 if all(result["checks"].values()) else 1)


if __name__ == "__main__":
    _main()
