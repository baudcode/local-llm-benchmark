"""Train a recurrent network that integrates a noisy signal."""

import csv
import math

import torch
import torch.nn as nn

SEED = 2
STEPS = 300
BATCH_SIZE = 32
SEQUENCE_LENGTH = 40
HIDDEN = 32
LR = 0.02
MOMENTUM = 0.9
EPS = 1e-6


#@COMMON@


class Integrator(nn.Module):
    """One recurrent layer and a linear read-out of the last state."""

    def __init__(self) -> None:
        super().__init__()
        self.rnn = nn.RNN(1, HIDDEN, nonlinearity="relu", batch_first=True)
        self.readout = nn.Linear(HIDDEN, 1)

    def forward(self, sequence: torch.Tensor) -> torch.Tensor:
        states, _last = self.rnn(sequence)
        return self.readout(states[:, -1]).squeeze(1)


def make_batch(generator: torch.Generator) -> tuple[torch.Tensor, torch.Tensor]:
    """Create noise sequences; the target is the sum of a sequence, scaled to unit variance."""
    sequence = torch.randn(BATCH_SIZE, SEQUENCE_LENGTH, 1, generator=generator)
    target = sequence.sum(dim=1).squeeze(1) / math.sqrt(SEQUENCE_LENGTH)
    return sequence, target


def main() -> None:
    torch.manual_seed(SEED)
    torch.set_num_threads(1)
    generator = torch.Generator().manual_seed(SEED)

    model = Integrator()
    seen = watch_activations(model, ["rnn", "readout"])
    optimizer = torch.optim.SGD(model.parameters(), lr=LR, momentum=MOMENTUM)
    recorder = Recorder("metrics.csv")

    for step in range(STEPS):
        batch, batch_target = make_batch(generator)

        prediction = model(batch)
        loss = torch.mean((prediction - batch_target) ** 2)
        optimizer.zero_grad()
        loss.backward()

        row = {"step": step, "loss": float(loss), "lr": LR, "grad_norm": global_grad_norm(model)}
        row["input_absmax"] = float(batch.abs().max())
        row.update({f"act_absmax.{name}": value for name, value in seen.items()})
        row.update(layer_norms(model))
        recorder.log(row)
        if step % 10 == 0 or not math.isfinite(row["loss"]):
            print(f"step {step:4d}  loss {row['loss']:.5g}  rmse {math.sqrt(max(row['loss'], 0.0) + EPS):.5g}  lr {LR:.4g}  grad_norm {row['grad_norm']:.4g}")
        optimizer.step()

    recorder.close()
    print("done")


if __name__ == "__main__":
    main()
