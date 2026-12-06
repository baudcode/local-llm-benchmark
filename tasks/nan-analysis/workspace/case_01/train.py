"""Train a regressor on tabular sensor records with per-batch standardisation."""

import csv
import math

import torch
import torch.nn as nn

SEED = 0
STEPS = 300
BATCH_SIZE = 32
LR = 0.003
OUTLIER_LIMIT = 6.0
ALARM_RATE = 0.16
EPS = 1e-8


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


class Standardize(nn.Module):
    """Give every feature zero mean and unit spread inside the batch."""

    def forward(self, inputs: torch.Tensor) -> torch.Tensor:
        mean = inputs.mean(dim=0, keepdim=True)
        spread = inputs.std(dim=0, keepdim=True)
        return (inputs - mean) / spread


class Regressor(nn.Module):
    """Standardisation followed by a two-layer perceptron."""

    def __init__(self, features: int) -> None:
        super().__init__()
        self.standardize = Standardize()
        self.fc1 = nn.Linear(features, 48)
        self.fc2 = nn.Linear(48, 1)

    def forward(self, inputs: torch.Tensor) -> torch.Tensor:
        hidden = torch.relu(self.fc1(self.standardize(inputs)))
        return self.fc2(hidden).squeeze(1)


def make_dataset(generator: torch.Generator, count: int) -> tuple[torch.Tensor, torch.Tensor]:
    """Create sensor records: seven readings, one alarm flag, and a positive target."""
    readings = torch.randn(count, 7, generator=generator) * torch.tensor([1.0, 4.0, 0.3, 12.0, 2.0, 0.05, 7.0])
    readings = readings.clamp(-OUTLIER_LIMIT * 12.0, OUTLIER_LIMIT * 12.0)
    alarm = (torch.rand(count, 1, generator=generator) < ALARM_RATE).float()
    inputs = torch.cat([readings, alarm], dim=1)
    energy = (readings[:, 0] ** 2 + 0.1 * readings[:, 1].abs() + 3.0 * alarm[:, 0]) + 0.1 * torch.rand(count, generator=generator)
    target = torch.log1p(energy)
    return inputs, target


def main() -> None:
    torch.manual_seed(SEED)
    torch.set_num_threads(1)
    generator = torch.Generator().manual_seed(SEED)
    inputs, target = make_dataset(generator, 8192)
    target_scale = math.sqrt(float(target.var()) + EPS)

    model = Regressor(inputs.shape[1])
    seen = watch_activations(model, ["standardize", "fc1", "fc2"])
    optimizer = torch.optim.Adam(model.parameters(), lr=LR)
    recorder = Recorder("metrics.csv")

    for step in range(STEPS):
        index = torch.randint(0, inputs.shape[0], (BATCH_SIZE,), generator=generator)
        batch, batch_target = inputs[index], target[index]

        prediction = model(batch)
        loss = torch.mean((prediction - batch_target) ** 2) / (target_scale**2)
        optimizer.zero_grad()
        loss.backward()

        row = {"step": step, "loss": float(loss), "lr": LR, "grad_norm": global_grad_norm(model)}
        row["input_absmax"] = float(batch.abs().max())
        row.update({f"act_absmax.{name}": value for name, value in seen.items()})
        row.update(layer_norms(model))
        recorder.log(row)
        if step % 10 == 0 or not math.isfinite(row["loss"]):
            print(f"step {step:4d}  loss {row['loss']:.5g}  lr {LR:.4g}  grad_norm {row['grad_norm']:.4g}")
        optimizer.step()

    recorder.close()
    print("done")


if __name__ == "__main__":
    main()
