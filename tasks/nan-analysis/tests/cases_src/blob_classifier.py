"""Train a binary classifier on two point clouds with a hand-written loss."""

import csv
import math

import torch
import torch.nn as nn

SEED = 5
STEPS = 300
BATCH_SIZE = 64
LR = 0.005
WARMUP_STEPS = 10
MAX_GRAD_NORM = 1.0
USE_HALF_PRECISION = False
MAX_SPREAD = 5.0


#@COMMON@


class Classifier(nn.Module):
    """Two-layer perceptron with one logit."""

    def __init__(self, features: int) -> None:
        super().__init__()
        self.hidden = nn.Linear(features, 32)
        self.logit = nn.Linear(32, 1)

    def forward(self, inputs: torch.Tensor) -> torch.Tensor:
        return self.logit(torch.relu(self.hidden(inputs))).squeeze(1)


def make_dataset(generator: torch.Generator, count: int, features: int) -> tuple[torch.Tensor, torch.Tensor]:
    """Create two overlapping clouds; the label is the cloud of a point."""
    labels = (torch.rand(count, generator=generator) < 0.5).float()
    direction = torch.randn(features, generator=generator)
    direction = direction / direction.norm()
    spread = 0.5 + MAX_SPREAD * torch.rand(count, 1, generator=generator)
    centre = (2.0 * labels - 1.0).view(-1, 1) * direction * spread
    inputs = centre + torch.randn(count, features, generator=generator)
    return inputs, labels


def binary_cross_entropy(probability: torch.Tensor, labels: torch.Tensor) -> torch.Tensor:
    """Mean negative log-likelihood of the labels."""
    positive = labels * torch.log(probability)
    negative = (1.0 - labels) * torch.log(1.0 - probability)
    return -(positive + negative).mean()


def main() -> None:
    torch.manual_seed(SEED)
    torch.set_num_threads(1)
    generator = torch.Generator().manual_seed(SEED)
    inputs, labels = make_dataset(generator, 4096, 8)
    dtype = torch.float16 if USE_HALF_PRECISION else torch.float32
    inputs = inputs.to(dtype)

    model = Classifier(8).to(dtype)
    seen = watch_activations(model, ["hidden", "logit"])
    optimizer = torch.optim.Adam(model.parameters(), lr=LR)
    recorder = Recorder("metrics.csv")

    for step in range(STEPS):
        lr = LR * min(1.0, (step + 1) / WARMUP_STEPS)
        for group in optimizer.param_groups:
            group["lr"] = lr
        index = torch.randint(0, inputs.shape[0], (BATCH_SIZE,), generator=generator)
        batch, batch_labels = inputs[index], labels[index]

        probability = torch.sigmoid(model(batch)).float()
        loss = binary_cross_entropy(probability, batch_labels)
        optimizer.zero_grad()
        loss.backward()
        grad_norm = float(torch.nn.utils.clip_grad_norm_(model.parameters(), MAX_GRAD_NORM))

        row = {"step": step, "loss": float(loss), "lr": lr, "grad_norm": grad_norm}
        row["input_absmax"] = float(batch.abs().max())
        row["accuracy"] = float(((probability > 0.5).float() == batch_labels).float().mean())
        row.update({f"act_absmax.{name}": value for name, value in seen.items()})
        row.update(layer_norms(model))
        recorder.log(row)
        if step % 10 == 0 or not math.isfinite(row["loss"]):
            print(f"step {step:4d}  loss {row['loss']:.5g}  acc {row['accuracy']:.3f}  lr {lr:.4g}  grad_norm {grad_norm:.4g}")
        optimizer.step()

    recorder.close()
    print("done")


if __name__ == "__main__":
    main()
