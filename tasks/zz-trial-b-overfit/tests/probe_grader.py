"""Grade wrong answers and different correct answers, and compare with the checks that must fail.

Run with the standard library only::

    python3 -I tests/probe_grader.py

Each probe builds an ``answer.json`` from the run files with a rule that a model
can really use, and grades it with ``python3 -m llm_bench grade``. ``must_fail``
lists the checks that the probe is expected to fail; an empty list means that
the probe is a correct answer and must pass.
"""

import csv
import json
import subprocess
import sys
import tempfile
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

TASK = Path(__file__).resolve().parent.parent
ROOT = TASK.parent.parent
RUN_IDS = ["run_1", "run_2", "run_3", "run_4"]

Rows = list[tuple[int, float, float]]
Answer = dict[str, dict[str, object]]


@dataclass(frozen=True)
class Probe:
    """One answer to grade and the checks that it must fail."""

    name: str
    build: Callable[[dict[str, Rows]], object]
    must_fail: list[str]


def read_runs() -> dict[str, Rows]:
    """Read the run files of the workspace."""
    runs: dict[str, Rows] = {}
    for run_id in RUN_IDS:
        with (TASK / "workspace" / f"{run_id}.csv").open(newline="") as handle:
            runs[run_id] = [(int(r["epoch"]), float(r["train_loss"]), float(r["val_loss"])) for r in csv.DictReader(handle)]
    return runs


def best_epoch(rows: Rows) -> int:
    """Return the epoch with the lowest validation loss."""
    return min(rows, key=lambda row: row[2])[0]


def mean(values: list[float]) -> float:
    """Return the arithmetic mean."""
    return sum(values) / len(values)


def with_rule(rule: Callable[[Rows], bool]) -> Callable[[dict[str, Rows]], Answer]:
    """Build an answer with a decision rule and the true best epoch."""
    return lambda runs: {run_id: {"overfit": rule(rows), "best_val_epoch": best_epoch(rows)} for run_id, rows in runs.items()}


def val_trend_rises(rows: Rows) -> bool:
    """Correct rule A: the validation loss of the last third rises while the training loss falls."""
    third = len(rows) // 3
    val_change = mean([r[2] for r in rows[-5:]]) / mean([r[2] for r in rows[-third : -third + 5]]) - 1.0
    train_change = mean([r[1] for r in rows[-5:]]) - mean([r[1] for r in rows[-third : -third + 5]])
    return val_change > 0.05 and train_change < 0.0


def final_gap_is_large(rows: Rows) -> bool:
    """Correct rule B: the validation loss of the last epochs is far above the training loss."""
    return mean([r[2] for r in rows[-5:]]) > 1.3 * mean([r[1] for r in rows[-5:]])


def correct_other_format(runs: dict[str, Rows]) -> Answer:
    """Correct answer with float epochs, reversed key order and extra keys."""
    answer = with_rule(final_gap_is_large)(runs)
    return {
        run_id: {"reason": "see notes", "best_val_epoch": float(str(entry["best_val_epoch"])), "overfit": entry["overfit"]}
        for run_id, entry in reversed(answer.items())
    } | {"notes": {"overfit": "extra top-level key"}}


def zero_based_epochs(runs: dict[str, Rows]) -> Answer:
    """Correct decisions, but the row index in place of the epoch number."""
    answer = with_rule(final_gap_is_large)(runs)
    return {run_id: {**entry, "best_val_epoch": int(str(entry["best_val_epoch"])) - 1} for run_id, entry in answer.items()}


def best_train_epochs(runs: dict[str, Rows]) -> Answer:
    """Correct decisions, but the epoch with the lowest training loss."""
    answer = with_rule(final_gap_is_large)(runs)
    return {run_id: {**entry, "best_val_epoch": min(runs[run_id], key=lambda row: row[1])[0]} for run_id, entry in answer.items()}


def string_booleans(runs: dict[str, Rows]) -> Answer:
    """Correct decisions, but written as the strings "true" and "false"."""
    answer = with_rule(final_gap_is_large)(runs)
    return {run_id: {**entry, "overfit": str(entry["overfit"]).lower()} for run_id, entry in answer.items()}


def only_overfit_runs(runs: dict[str, Rows]) -> Answer:
    """Correct entries for the overfit runs, and no entry for the other runs."""
    return {run_id: entry for run_id, entry in with_rule(final_gap_is_large)(runs).items() if entry["overfit"]}


ALL = [f"{run_id}.{field}" for run_id in RUN_IDS for field in ("overfit", "best_val_epoch")]
EPOCHS = [name for name in ALL if name.endswith("best_val_epoch")]

PROBES = [
    Probe("correct: late validation trend", with_rule(val_trend_rises), []),
    Probe("correct: final gap", with_rule(final_gap_is_large), []),
    Probe("correct: float epochs, key order, extra keys", correct_other_format, []),
    Probe("wrong: val above train in the last epoch", with_rule(lambda rows: rows[-1][2] > rows[-1][1]), ["run_1.overfit"]),
    Probe("wrong: best val epoch is not the last epoch", with_rule(lambda rows: best_epoch(rows) != rows[-1][0]), ["run_1.overfit", "run_3.overfit"]),
    Probe("wrong: val ends above its first epoch", with_rule(lambda rows: rows[-1][2] > rows[0][2]), ["run_1.overfit", "run_2.overfit"]),
    Probe("wrong: hard-coded, all runs overfit", with_rule(lambda rows: True), ["run_1.overfit", "run_3.overfit"]),
    Probe("wrong: hard-coded, no run overfits", with_rule(lambda rows: False), ["run_2.overfit", "run_4.overfit"]),
    Probe("wrong: epochs counted from 0", zero_based_epochs, EPOCHS),
    Probe("wrong: epoch of the lowest train loss", best_train_epochs, EPOCHS),
    Probe("wrong: booleans as strings", string_booleans, [name for name in ALL if name.endswith("overfit")]),
    Probe("wrong: only the overfit runs are listed", only_overfit_runs, ["run_1.overfit", "run_1.best_val_epoch", "run_3.overfit", "run_3.best_val_epoch"]),
    Probe("wrong: empty object", lambda runs: {}, ALL),
    Probe("wrong: a list, not an object", lambda runs: [], ["valid_json", *ALL]),
]


def failed_checks(answer: object) -> list[str]:
    """Grade one answer with the harness and return the names of the failed checks."""
    with tempfile.TemporaryDirectory(prefix="probe-") as workdir:
        (Path(workdir) / "answer.json").write_text(json.dumps(answer))
        proc = subprocess.run([sys.executable, "-m", "llm_bench", "grade", TASK.name, workdir], cwd=ROOT, capture_output=True, text=True)
    result = json.loads(proc.stdout)
    if result["passed"] != (proc.returncode == 0):
        raise SystemExit("the harness exit code and its result do not agree")
    return sorted(name for name, passed in result["checks"].items() if not passed)


def main() -> int:
    """Grade every probe and return 0 when each fails exactly on its expected checks."""
    runs = read_runs()
    surprises = 0
    for probe in PROBES:
        failed = failed_checks(probe.build(runs))
        as_expected = failed == sorted(probe.must_fail)
        surprises += not as_expected
        print(f"{'ok ' if as_expected else 'BAD'} {probe.name}: {'pass' if not failed else 'fail on ' + ', '.join(failed)}")
    print("ALL PROBES AS EXPECTED" if not surprises else f"{surprises} PROBES NOT AS EXPECTED")
    return 1 if surprises else 0


if __name__ == "__main__":
    sys.exit(main())
