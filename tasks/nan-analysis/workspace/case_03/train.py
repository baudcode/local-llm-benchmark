"""Train a regressor for event counts; the forward pass uses the precision of the deployed model."""

import csv
import math

import torch
import torch.nn as nn

SEED = 8
STEPS = 300
BATCH_SIZE = 64
FEATURES = 12
LR = 0.003
MAX_GRAD_NORM = 10.0
BASE_LOG_RATE = 9.0
LOG_RATE_SPREAD = 0.7
FORWARD_DTYPE = torch.float16


class Recorder:
    """Collect one row of numbers for each step and write them as CSV."""

    def __init__(self, path: str) -> None:
        self.path = path
        self.rows: list[dict[str, float]] = []

    def log(self, row: dict[str, float]) -> None:
        self.rows.append(row)

    def close(self) -> None:
        with open(self.path, "w", newline="") as handle:
            writer = csv.writer(handle)
            names = list(self.rows[0])
            writer.writerow(names)
            for row in self.rows:
                writer.writerow([f"{row[name]:.6g}" for name in names])


def watch_activations(model: nn.Module, names: list[str]) -> dict[str, float]:
    """Record the largest absolute output value of the named submodules."""
    seen: dict[str, float] = {}

    def make_hook(name: str):
        def hook(_module: nn.Module, _inputs: tuple, output: torch.Tensor | tuple) -> None:
            tensor = output[0] if isinstance(output, tuple) else output
            seen[name] = float(tensor.detach().float().abs().max())

        return hook

    for name in names:
        model.get_submodule(name).register_forward_hook(make_hook(name))
    return seen


def layer_norms(model: nn.Module) -> dict[str, float]:
    """Return weight and gradient L2 norms of every weight matrix."""
    row: dict[str, float] = {}
    for name, param in model.named_parameters():
        if param.ndim < 2:
            continue
        row[f"w_norm.{name}"] = float(param.detach().norm())
        row[f"g_norm.{name}"] = float(param.grad.detach().norm()) if param.grad is not None else 0.0
    return row


def global_grad_norm(model: nn.Module) -> float:
    """Return the L2 norm of all gradients together."""
    total = 0.0
    for param in model.parameters():
        if param.grad is not None:
            total += float(param.grad.detach().pow(2).sum())
    return math.sqrt(total)


class RateModel(nn.Module):
    """Two-layer perceptron that predicts the logarithm of the event rate, and the rate."""

    def __init__(self, start_log_rate: float) -> None:
        super().__init__()
        self.hidden = nn.Linear(FEATURES, 32)
        self.log_rate = nn.Linear(32, 1)
        nn.init.constant_(self.log_rate.bias, start_log_rate)

    def forward(self, inputs: torch.Tensor) -> tuple[torch.Tensor, torch.Tensor]:
        log_rate = self.log_rate(torch.relu(self.hidden(inputs))).squeeze(1)
        return log_rate, torch.exp(log_rate)


def make_dataset(generator: torch.Generator, count: int) -> tuple[torch.Tensor, torch.Tensor]:
    """Create feature vectors and Poisson event counts with a log-linear rate."""
    inputs = torch.randn(count, FEATURES, generator=generator)
    weight = torch.randn(FEATURES, generator=generator)
    weight = LOG_RATE_SPREAD * weight / weight.norm()
    counts = torch.poisson(torch.exp(BASE_LOG_RATE + inputs @ weight), generator=generator)
    return inputs, counts


def poisson_loss(log_rate: torch.Tensor, rate: torch.Tensor, counts: torch.Tensor) -> torch.Tensor:
    """Poisson negative log-likelihood above its best value, relative to the mean count."""
    likelihood = rate - counts * log_rate
    best = counts - counts * torch.log(counts)
    return (likelihood - best).mean() / counts.mean()


def main() -> None:
    torch.manual_seed(SEED)
    torch.set_num_threads(1)
    generator = torch.Generator().manual_seed(SEED)
    inputs, counts = make_dataset(generator, 4096)

    model = RateModel(math.log(float(counts.mean())))
    seen = watch_activations(model, ["hidden", "log_rate"])
    optimizer = torch.optim.Adam(model.parameters(), lr=LR)
    recorder = Recorder("metrics.csv")

    for step in range(STEPS):
        index = torch.randint(0, inputs.shape[0], (BATCH_SIZE,), generator=generator)
        batch, batch_counts = inputs[index], counts[index]

        with torch.autocast("cpu", dtype=FORWARD_DTYPE):
            log_rate, rate = model(batch)
        loss = poisson_loss(log_rate.float(), rate.float(), batch_counts)
        optimizer.zero_grad()
        loss.backward()
        grad_norm = float(torch.nn.utils.clip_grad_norm_(model.parameters(), MAX_GRAD_NORM))

        row = {"step": step, "loss": float(loss), "lr": LR, "grad_norm": grad_norm}
        row["input_absmax"] = float(batch.abs().max())
        row["count_min"] = float(batch_counts.min())
        row["count_max"] = float(batch_counts.max())
        row["rate_max"] = float(rate.detach().float().max())
        row.update({f"act_absmax.{name}": value for name, value in seen.items()})
        row.update(layer_norms(model))
        recorder.log(row)
        if step % 10 == 0 or not math.isfinite(row["loss"]):
            print(f"step {step:4d}  loss {row['loss']:.5g}  lr {LR:.4g}  grad_norm {grad_norm:.4g}")
        optimizer.step()

    recorder.close()
    print("done")


if __name__ == "__main__":
    main()
