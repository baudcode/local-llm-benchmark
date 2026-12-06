"""Fit an MLP to a fixed teacher function with SGD and cosine warm restarts."""

import csv
import math

import torch
import torch.nn as nn

SEED = 3
STEPS = 320
BATCH_SIZE = 64
BASE_LR = 0.01
MIN_LR = 0.001
WARMUP_STEPS = 20
CYCLE_STEPS = 60
CYCLE_MULT = 3.0
MOMENTUM = 0.9
CLAMP_STD = 1e-3


#@COMMON@


class Student(nn.Module):
    """Three-layer perceptron."""

    def __init__(self, features: int) -> None:
        super().__init__()
        self.fc1 = nn.Linear(features, 64)
        self.fc2 = nn.Linear(64, 64)
        self.out = nn.Linear(64, 1)

    def forward(self, inputs: torch.Tensor) -> torch.Tensor:
        hidden = torch.relu(self.fc1(inputs))
        hidden = torch.relu(self.fc2(hidden))
        return self.out(hidden).squeeze(1)


def make_dataset(generator: torch.Generator, count: int, features: int) -> tuple[torch.Tensor, torch.Tensor]:
    """Create inputs and the output of a random teacher network."""
    inputs = torch.randn(count, features, generator=generator)
    inputs = (inputs - inputs.mean(dim=0)) / inputs.std(dim=0).clamp_min(CLAMP_STD)
    weight = torch.randn(features, 8, generator=generator) / math.sqrt(features)
    mix = torch.randn(8, generator=generator)
    target = torch.tanh(inputs @ weight) @ mix
    return inputs, target


def learning_rate(step: int) -> float:
    """Linear warm-up, then cosine cycles that restart."""
    if step < WARMUP_STEPS:
        return BASE_LR * (step + 1) / WARMUP_STEPS
    since_warmup = step - WARMUP_STEPS
    cycle = since_warmup // CYCLE_STEPS
    position = (since_warmup % CYCLE_STEPS) / CYCLE_STEPS
    peak = BASE_LR * CYCLE_MULT**cycle
    return MIN_LR + 0.5 * (peak - MIN_LR) * (1.0 + math.cos(math.pi * position))


def main() -> None:
    torch.manual_seed(SEED)
    torch.set_num_threads(1)
    generator = torch.Generator().manual_seed(SEED)
    inputs, target = make_dataset(generator, 4096, 16)

    model = Student(16)
    seen = watch_activations(model, ["fc1", "fc2", "out"])
    optimizer = torch.optim.SGD(model.parameters(), lr=BASE_LR, momentum=MOMENTUM)
    recorder = Recorder("metrics.csv")

    for step in range(STEPS):
        lr = learning_rate(step)
        for group in optimizer.param_groups:
            group["lr"] = lr
        index = torch.randint(0, inputs.shape[0], (BATCH_SIZE,), generator=generator)
        batch, batch_target = inputs[index], target[index]

        prediction = model(batch)
        loss = torch.mean((prediction - batch_target) ** 2)
        optimizer.zero_grad()
        loss.backward()

        row = {"step": step, "loss": float(loss), "lr": lr, "grad_norm": global_grad_norm(model)}
        row["input_absmax"] = float(batch.abs().max())
        row.update({f"act_absmax.{name}": value for name, value in seen.items()})
        row.update(layer_norms(model))
        recorder.log(row)
        if step % 10 == 0 or not math.isfinite(row["loss"]):
            print(f"step {step:4d}  loss {row['loss']:.5g}  log10(lr) {math.log10(lr):.3f}  grad_norm {row['grad_norm']:.4g}")
        optimizer.step()

    recorder.close()
    print("done")


if __name__ == "__main__":
    main()
