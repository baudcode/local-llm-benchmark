"""Train one repaired script with hidden data and report whether it learns.

Usage: driver.py <script-name> <workdir> [--seeds 0,1,2] [--json]

The driver imports ``build_model``, ``build_optimizer`` and ``train_step`` from the
script in the work folder. The batches come from the driver's own copy of
``make_batch`` (``pristine/``), and the driver measures the loss itself.
"""

import argparse
import importlib.util
import json
import math
import sys
from dataclasses import asdict, dataclass
from pathlib import Path
from types import ModuleType

import torch
import torch.nn.functional as F

sys.dont_write_bytecode = True
TESTS = Path(__file__).resolve().parent
STEPS = 200
SMOOTH_STEPS = 20
DEFAULT_SEEDS = (0, 1, 2)


@dataclass(frozen=True)
class Spec:
    """How one script is measured."""

    loss: str
    threshold: float
    batch_size: int


SPECS = {
    "clf_cosine": Spec(loss="cross_entropy", threshold=0.5, batch_size=64),
    "reg_sensor": Spec(loss="mse", threshold=0.1, batch_size=128),
    "mlp_momentum": Spec(loss="mse", threshold=0.15, batch_size=64),
}


@dataclass
class Run:
    """Result of one seed."""

    seed: int
    finite: bool
    final_loss: float
    passed: bool
    note: str


def load_module(path: Path, name: str) -> ModuleType:
    """Import a Python file under a given module name."""
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def reference_loss(kind: str, output: torch.Tensor, targets: torch.Tensor) -> float:
    """Measure the loss of a model output with a stable implementation."""
    if kind == "cross_entropy":
        if output.ndim != 2 or output.shape[0] != targets.shape[0]:
            raise ValueError(f"model output has shape {tuple(output.shape)}, expected (batch, classes)")
        return float(F.cross_entropy(output.double(), targets))
    if output.ndim == 2 and output.shape[1] == 1:
        output = output.squeeze(1)
    if output.shape != targets.shape:
        raise ValueError(f"model output has shape {tuple(output.shape)}, expected {tuple(targets.shape)}")
    return float(torch.mean((output.double() - targets.double()) ** 2))


def is_finite_number(value: object) -> bool:
    """Return True for a finite real number; a scalar tensor or a numpy scalar is accepted too."""
    try:
        return math.isfinite(float(value))
    except (TypeError, ValueError, RuntimeError):
        return False


def parameters_finite(model: torch.nn.Module) -> bool:
    """Return True when no parameter holds NaN or inf."""
    return all(bool(torch.isfinite(param).all()) for param in model.parameters())


def run_seed(candidate: ModuleType, pristine: ModuleType, spec: Spec, seed: int) -> Run:
    """Train for STEPS steps and measure the loss on every batch before its update."""
    torch.manual_seed(seed)
    generator = torch.Generator().manual_seed(10_000 + seed)
    model = candidate.build_model()
    optimizer = candidate.build_optimizer(model)
    measured: list[float] = []
    for step in range(STEPS):
        inputs, targets = pristine.make_batch(generator, spec.batch_size)
        with torch.no_grad():
            measured.append(reference_loss(spec.loss, model(inputs), targets))
        returned = candidate.train_step(model, optimizer, inputs.clone(), targets.clone())
        if not is_finite_number(returned):
            return Run(seed, False, math.nan, False, f"train_step returned {returned!r} at step {step}")
        if not math.isfinite(measured[-1]):
            return Run(seed, False, math.nan, False, f"measured loss is not finite at step {step}")
    if not parameters_finite(model):
        return Run(seed, False, math.nan, False, "a parameter is not finite after training")
    final_loss = sum(measured[-SMOOTH_STEPS:]) / SMOOTH_STEPS
    passed = final_loss < spec.threshold
    return Run(seed, True, final_loss, passed, f"first loss {measured[0]:.4g}, threshold {spec.threshold}")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("name", choices=sorted(SPECS))
    parser.add_argument("workdir", type=Path)
    parser.add_argument("--seeds", default=",".join(str(seed) for seed in DEFAULT_SEEDS))
    args = parser.parse_args()

    torch.set_num_threads(1)
    workdir = args.workdir.resolve()
    sys.path.insert(0, str(workdir))
    pristine = load_module(TESTS / "pristine" / f"{args.name}.py", f"pristine_{args.name}")
    candidate = load_module(workdir / f"{args.name}.py", args.name)
    runs = [run_seed(candidate, pristine, SPECS[args.name], int(seed)) for seed in args.seeds.split(",")]
    for run in runs:
        print(json.dumps(asdict(run)))
    return 0 if all(run.passed for run in runs) else 1


if __name__ == "__main__":
    sys.exit(main())
