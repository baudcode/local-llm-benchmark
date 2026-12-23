"""Create the case folders of the task from the faulty training scripts.

Run with the pinned environment::

    uv run --frozen --project tests/cases_src python tests/generate_cases.py

Each script in ``cases_src/`` is copied to ``workspace/<case>/train.py`` and run
there. The run writes ``metrics.csv``; the console output becomes ``train.log``.
``expected.json`` and ``solution/answers.json`` get the reference answer of every
case. The numbers depend on the torch build, so all of them are written together.
"""

import csv
import json
import math
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

TESTS = Path(__file__).resolve().parent
SOURCES = TESTS / "cases_src"
WORKSPACE = TESTS.parent / "workspace"
DIVERGENCE_FACTOR = 10.0


@dataclass(frozen=True)
class Case:
    """One case: the source script and the fault that it holds."""

    case_id: str
    source: str
    cause: str


CASES = [
    Case("case_01", "tabular_regressor", "div_by_zero_std"),
    Case("case_02", "restart_mlp", "lr_schedule_spike"),
    Case("case_03", "count_regressor", "float16_overflow"),
    Case("case_04", "blob_cnn", "lr_too_high"),
    Case("case_05", "blob_classifier", "log_of_zero"),
    Case("case_06", "sequence_sum", "exploding_gradients_rnn"),
]


def first_bad_step(losses: list[float]) -> int | None:
    """Apply the rule of the instruction to a loss series."""
    limit = DIVERGENCE_FACTOR * losses[0]
    for step, loss in enumerate(losses):
        if not math.isfinite(loss) or loss > limit:
            return step
    return None


def number(row: dict[str, str], column: str) -> float:
    """Read one value of a metrics row."""
    return float(row[column])


def evidence_is_present(cause: str, rows: list[dict[str, str]], step: int) -> bool:
    """Check that the recorded run shows what makes the cause of a case decidable."""
    bad, before = rows[step], rows[step - 1]
    if cause == "div_by_zero_std":
        return math.isfinite(number(bad, "input_absmax")) and math.isnan(number(bad, "act_absmax.standardize"))
    if cause == "lr_schedule_spike":
        return any(number(rows[i], "lr") > 10.0 * number(rows[i - 1], "lr") for i in range(max(1, step - 5), step + 1))
    if cause == "float16_overflow":
        return math.isinf(number(bad, "rate_max")) and number(bad, "act_absmax.log_rate") > 11.0 and min(number(row, "count_min") for row in rows) > 0
    if cause == "lr_too_high":
        return step <= 10 and all(number(row, "lr") <= number(rows[0], "lr") for row in rows)
    if cause == "log_of_zero":
        return math.isnan(number(bad, "loss")) and number(bad, "act_absmax.logit") > 16.6 and number(before, "grad_norm") < 1.0
    if cause == "exploding_gradients_rnn":
        return step >= 50 and number(bad, "g_norm.rnn.weight_hh_l0") > 100.0 * number(before, "g_norm.rnn.weight_hh_l0")
    return False


def build_case(case: Case, common: str) -> int:
    """Write and run one case, and return its first bad step."""
    folder = WORKSPACE / case.case_id
    shutil.rmtree(folder, ignore_errors=True)
    folder.mkdir(parents=True)
    source = (SOURCES / f"{case.source}.py").read_text()
    (folder / "train.py").write_text(source.replace("#@COMMON@", common))
    run = subprocess.run([sys.executable, "train.py"], cwd=folder, capture_output=True, text=True, check=True)
    (folder / "train.log").write_text(run.stdout + run.stderr)
    with open(folder / "metrics.csv", newline="") as handle:
        rows = list(csv.DictReader(handle))
    if [int(row["step"]) for row in rows] != list(range(len(rows))):
        raise SystemExit(f"{case.case_id}: steps are not 0..n-1")
    step = first_bad_step([float(row["loss"]) for row in rows])
    if step is None or step < 1:
        raise SystemExit(f"{case.case_id}: the run does not go wrong after step 0")
    if not evidence_is_present(case.cause, rows, step):
        raise SystemExit(f"{case.case_id}: the recorded run does not show the evidence for {case.cause}")
    return step


def main() -> None:
    common = (SOURCES / "_common_block.txt").read_text().rstrip("\n")
    expected = {}
    for case in CASES:
        step = build_case(case, common)
        expected[case.case_id] = {"first_bad_step": step, "cause": case.cause}
        print(f"{case.case_id}  {case.source:20}  {case.cause:26}  first_bad_step={step}")
    text = json.dumps(expected, indent=2) + "\n"
    (TESTS / "expected.json").write_text(text)
    (TESTS.parent / "solution" / "answers.json").write_text(text)


if __name__ == "__main__":
    main()
