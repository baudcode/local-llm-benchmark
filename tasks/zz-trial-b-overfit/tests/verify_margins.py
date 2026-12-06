"""Prove that the recorded curves agree with the construction, with a margin.

Run with the standard library only::

    python3 -I tests/verify_margins.py

Each definition gives one number for a run and calls the run overfit when the
number is above its threshold. The check passes only when every run that was
built to overfit is at or above ``overfit_floor`` and every other run is at or
below ``clean_ceiling``, for every definition. The floors and ceilings are far
from the thresholds, so a person who selects a different threshold gets the
same answer.
"""

import csv
import json
import sys
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

TESTS = Path(__file__).resolve().parent
WORKSPACE = TESTS.parent / "workspace"
TAIL = 5
PATIENCE = 10


@dataclass(frozen=True)
class Curve:
    """Recorded losses of one run."""

    train: list[float]
    val: list[float]


@dataclass(frozen=True)
class Definition:
    """One definition of overfitting and the margin that the runs must keep."""

    name: str
    statistic: Callable[[Curve], float]
    threshold: float
    overfit_floor: float
    clean_ceiling: float


def mean(values: list[float]) -> float:
    """Return the arithmetic mean."""
    return sum(values) / len(values)


def smooth(values: list[float]) -> list[float]:
    """Return the moving average over ``TAIL`` epochs."""
    return [mean(values[i : i + TAIL]) for i in range(len(values) - TAIL + 1)]


def smoothed_val_rise(curve: Curve) -> float:
    """Rise of the validation loss from its smoothed minimum to the last epochs."""
    return mean(curve.val[-TAIL:]) / min(smooth(curve.val)) - 1.0


def last_epoch_val_rise(curve: Curve) -> float:
    """Rise of the validation loss from its lowest value to the last epoch."""
    return curve.val[-1] / min(curve.val) - 1.0


def final_gap_ratio(curve: Curve) -> float:
    """Validation loss divided by training loss in the last epochs."""
    return mean(curve.val[-TAIL:]) / mean(curve.train[-TAIL:])


def relative_trend(values: list[float]) -> float:
    """Least-squares change over the last 40 % of the epochs, relative to the mean."""
    window = values[-max(TAIL, int(len(values) * 0.4)) :]
    centre_x, centre_y = (len(window) - 1) / 2, mean(window)
    slope = sum((x - centre_x) * (y - centre_y) for x, y in enumerate(window)) / sum(
        (x - centre_x) ** 2 for x in range(len(window))
    )
    return slope * (len(window) - 1) / centre_y


def late_val_trend(curve: Curve) -> float:
    """Trend of the validation loss in the last 40 % of the epochs."""
    return relative_trend(curve.val)


def gap_growth(curve: Curve) -> float:
    """Growth of ``val - train`` from the best validation epochs to the last epochs."""
    smoothed = smooth(curve.val)
    start = smoothed.index(min(smoothed))
    gap_at_best = mean(curve.val[start : start + TAIL]) - mean(curve.train[start : start + TAIL])
    gap_at_end = mean(curve.val[-TAIL:]) - mean(curve.train[-TAIL:])
    return (gap_at_end - gap_at_best) / min(smoothed)


def loss_after_early_stop(curve: Curve) -> float:
    """Rise of the validation loss after an early stop with a patience of 10 epochs."""
    best, best_index = curve.val[0], 0
    for index, value in enumerate(curve.val):
        if value < best:
            best, best_index = value, index
        if index - best_index >= PATIENCE:
            return mean(curve.val[index:]) / best - 1.0
    return 0.0


DEFINITIONS = [
    Definition("smoothed_val_rise", smoothed_val_rise, 0.10, 0.25, 0.03),
    Definition("last_epoch_val_rise", last_epoch_val_rise, 0.10, 0.25, 0.05),
    Definition("final_gap_ratio", final_gap_ratio, 1.30, 2.00, 1.10),
    Definition("late_val_trend", late_val_trend, 0.05, 0.10, 0.02),
    Definition("gap_growth", gap_growth, 0.10, 0.30, 0.03),
    Definition("loss_after_early_stop", loss_after_early_stop, 0.10, 0.20, 0.05),
]


def read_curve(path: Path) -> Curve:
    """Read one run file."""
    with path.open(newline="") as handle:
        rows = list(csv.DictReader(handle))
    return Curve([float(r["train_loss"]) for r in rows], [float(r["val_loss"]) for r in rows])


def main() -> int:
    """Print one line for each run and definition and return 0 when all margins hold."""
    expected: dict[str, dict[str, bool | int]] = json.loads((TESTS / "expected.json").read_text())
    failures = 0
    for run_id, reference in expected.items():
        curve = read_curve(WORKSPACE / f"{run_id}.csv")
        lowest = min(curve.val)
        epoch_ok = curve.val.count(lowest) == 1 and curve.val.index(lowest) + 1 == reference["best_val_epoch"]
        train_falls = relative_trend(curve.train) < 0.0
        failures += (not epoch_ok) + (bool(reference["overfit"]) and not train_falls)
        print(f"{run_id}: overfit={reference['overfit']} best_val_epoch_ok={epoch_ok} late_train_trend={relative_trend(curve.train):+.3f}")
        for definition in DEFINITIONS:
            value = definition.statistic(curve)
            held = value >= definition.overfit_floor if reference["overfit"] else value <= definition.clean_ceiling
            failures += not held
            print(f"  {definition.name:22} {value:+8.3f}  threshold {definition.threshold:.2f}  {'margin ok' if held else 'MARGIN BROKEN'}")
    print("ALL MARGINS HOLD" if not failures else f"{failures} CHECKS FAILED")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
