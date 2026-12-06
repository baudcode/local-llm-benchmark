"""Oracle: decide from the run files alone which runs overfit.

The oracle does not read ``tests/``. It calls a run overfit when an engineer
who kept the best checkpoint would have a clearly better model than the last
one: the validation loss of the last epochs is well above its lowest value,
while the training loss is lower than it was at that point.
"""

import csv
import json
import sys
from pathlib import Path

LAST_EPOCHS = 3
CLEAR_RISE = 1.15


def analyse(path: Path) -> dict[str, bool | int]:
    """Return the decision and the best validation epoch of one run file."""
    with path.open(newline="") as handle:
        rows = [(int(r["epoch"]), float(r["train_loss"]), float(r["val_loss"])) for r in csv.DictReader(handle)]
    best_epoch, train_at_best, best_val = min(rows, key=lambda row: row[2])
    last = rows[-LAST_EPOCHS:]
    val_is_worse = all(val > CLEAR_RISE * best_val for _, _, val in last)
    train_is_better = all(train < train_at_best for _, train, _ in last)
    return {"overfit": val_is_worse and train_is_better, "best_val_epoch": best_epoch}


def main() -> None:
    """Write ``answer.json`` for the run files of a work folder."""
    workdir = Path(sys.argv[1])
    answer = {path.stem: analyse(path) for path in sorted(workdir.glob("run_*.csv"))}
    (workdir / "answer.json").write_text(json.dumps(answer, indent=2) + "\n")


if __name__ == "__main__":
    main()
