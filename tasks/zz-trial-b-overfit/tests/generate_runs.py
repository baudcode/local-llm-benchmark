"""Train four small classifiers and record the loss of each epoch.

Run with the standard library only (no packages)::

    python3 -I tests/generate_runs.py

Each run trains a one-hidden-layer network with plain SGD on a synthetic
classification problem. The setup of a run decides, by construction, if the
model overfits:

- Overfit: few training samples, noisy labels, far more weights than samples,
  no regularisation, and training that continues long after the best epoch.
- No overfit: many more training samples than weights, with dropout or weight
  decay.

The script writes ``workspace/run_<n>.csv`` and ``tests/expected.json``. It does
not read or write ``solution/``. ``tests/verify_margins.py`` then proves that
the recorded curves agree with the construction.
"""

import csv
import json
import math
import random
from dataclasses import dataclass
from pathlib import Path

TESTS = Path(__file__).resolve().parent
WORKSPACE = TESTS.parent / "workspace"
NUM_CLASSES = 4
NUM_FEATURES = 16
VAL_SIZE = 400
DECIMALS = 4

Matrix = list[list[float]]
Sample = tuple[list[float], int]


@dataclass(frozen=True)
class RunSpec:
    """Setup of one training run and the label that the setup gives it."""

    run_id: str
    overfit: bool
    seed: int
    train_size: int
    label_noise: float
    class_sep: float
    hidden: int
    dropout: float
    weight_decay: float
    lr: float
    epochs: int


RUNS = [
    RunSpec("run_1", False, 16, 3000, 0.40, 1.6, 6, 0.0, 1e-3, 0.02, 100),
    RunSpec("run_2", True, 23, 500, 0.12, 2.4, 64, 0.0, 0.0, 0.0015, 180),
    RunSpec("run_3", False, 33, 2000, 0.10, 3.0, 16, 0.5, 1e-4, 0.0005, 60),
    RunSpec("run_4", True, 44, 60, 0.25, 2.4, 64, 0.0, 0.0, 0.004, 80),
]


@dataclass
class Model:
    """Weights of a network with one hidden ReLU layer."""

    w1: Matrix
    b1: list[float]
    w2: Matrix
    b2: list[float]


def make_data(rng: random.Random, size: int, means: Matrix, label_noise: float) -> list[Sample]:
    """Draw samples around the class means and flip a share of the labels."""
    data: list[Sample] = []
    for _ in range(size):
        label = rng.randrange(NUM_CLASSES)
        features = [m + rng.gauss(0.0, 1.0) for m in means[label]]
        if rng.random() < label_noise:
            label = (label + rng.randrange(1, NUM_CLASSES)) % NUM_CLASSES
        data.append((features, label))
    return data


def init_model(rng: random.Random, hidden: int) -> Model:
    """Create weights with the uniform fan-in initialisation."""

    def layer(rows: int, cols: int) -> Matrix:
        bound = 1.0 / math.sqrt(cols)
        return [[rng.uniform(-bound, bound) for _ in range(cols)] for _ in range(rows)]

    return Model(layer(hidden, NUM_FEATURES), [0.0] * hidden, layer(NUM_CLASSES, hidden), [0.0] * NUM_CLASSES)


def forward(model: Model, features: list[float], mask: list[float]) -> tuple[list[float], list[float]]:
    """Return the hidden activations and the class probabilities."""
    hidden = [
        max(0.0, sum(w * x for w, x in zip(row, features)) + b) * keep
        for row, b, keep in zip(model.w1, model.b1, mask)
    ]
    logits = [sum(w * h for w, h in zip(row, hidden)) + b for row, b in zip(model.w2, model.b2)]
    top = max(logits)
    exps = [math.exp(v - top) for v in logits]
    total = sum(exps)
    return hidden, [e / total for e in exps]


def sgd_step(model: Model, sample: Sample, mask: list[float], lr: float, weight_decay: float) -> float:
    """Update the weights with one sample and return its loss before the update."""
    features, label = sample
    hidden, probs = forward(model, features, mask)
    d_logits = [p - (1.0 if k == label else 0.0) for k, p in enumerate(probs)]
    d_hidden = [
        sum(d * row[j] for d, row in zip(d_logits, model.w2)) * mask[j] if hidden[j] > 0.0 else 0.0
        for j in range(len(hidden))
    ]
    decay = 1.0 - lr * weight_decay
    for k, d in enumerate(d_logits):
        model.w2[k] = [w * decay - lr * d * h for w, h in zip(model.w2[k], hidden)]
        model.b2[k] -= lr * d
    for j, d in enumerate(d_hidden):
        model.w1[j] = [w * decay - lr * d * x for w, x in zip(model.w1[j], features)]
        model.b1[j] -= lr * d
    return -math.log(max(probs[label], 1e-12))


def train_run(spec: RunSpec) -> list[tuple[int, float, float]]:
    """Train one run and return ``(epoch, train_loss, val_loss)`` for each epoch."""
    rng = random.Random(spec.seed)
    scale = spec.class_sep / math.sqrt(NUM_FEATURES)
    means = [[rng.gauss(0.0, 1.0) * scale for _ in range(NUM_FEATURES)] for _ in range(NUM_CLASSES)]
    train = make_data(rng, spec.train_size, means, spec.label_noise)
    val = make_data(rng, VAL_SIZE, means, spec.label_noise)
    model = init_model(rng, spec.hidden)
    no_mask = [1.0] * spec.hidden
    keep = 1.0 - spec.dropout
    history: list[tuple[int, float, float]] = []
    for epoch in range(1, spec.epochs + 1):
        rng.shuffle(train)
        train_total = 0.0
        for sample in train:
            mask = [1.0 / keep if rng.random() < keep else 0.0 for _ in no_mask] if spec.dropout else no_mask
            train_total += sgd_step(model, sample, mask, spec.lr, spec.weight_decay)
        val_total = sum(-math.log(max(forward(model, x, no_mask)[1][y], 1e-12)) for x, y in val)
        history.append((epoch, train_total / len(train), val_total / len(val)))
    return history


def write_run(spec: RunSpec, history: list[tuple[int, float, float]]) -> int:
    """Write the csv of one run and return the epoch with the lowest validation loss."""
    rows = [(epoch, round(train, DECIMALS), round(val, DECIMALS)) for epoch, train, val in history]
    lowest = min(val for _, _, val in rows)
    best = [epoch for epoch, _, val in rows if val == lowest]
    if len(best) != 1:
        raise SystemExit(f"{spec.run_id}: the lowest validation loss is not unique: epochs {best}")
    with (WORKSPACE / f"{spec.run_id}.csv").open("w", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(["epoch", "train_loss", "val_loss"])
        writer.writerows((epoch, f"{train:.{DECIMALS}f}", f"{val:.{DECIMALS}f}") for epoch, train, val in rows)
    return best[0]


def main() -> None:
    """Train all runs and write the workspace files and the expected answer."""
    WORKSPACE.mkdir(exist_ok=True)
    expected: dict[str, dict[str, bool | int]] = {}
    for spec in RUNS:
        history = train_run(spec)
        best_epoch = write_run(spec, history)
        expected[spec.run_id] = {"overfit": spec.overfit, "best_val_epoch": best_epoch}
        print(f"{spec.run_id}: overfit={spec.overfit} best_val_epoch={best_epoch} last={history[-1]}")
    (TESTS / "expected.json").write_text(json.dumps(expected, indent=2) + "\n")


if __name__ == "__main__":
    main()
