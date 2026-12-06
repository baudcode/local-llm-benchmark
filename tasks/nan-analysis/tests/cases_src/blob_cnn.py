"""Train a small CNN that predicts the brightness of the centre of an image."""

import csv
import math

import torch
import torch.nn as nn

SEED = 11
STEPS = 150
BATCH_SIZE = 32
BASE_LR = 1.0
FINAL_LR_FRACTION = 0.1
MOMENTUM = 0.9
EPS = 1e-6


#@COMMON@


class BlobNet(nn.Module):
    """Two convolutions, global pooling and a linear head."""

    def __init__(self) -> None:
        super().__init__()
        self.conv1 = nn.Conv2d(1, 8, kernel_size=3, padding=1)
        self.conv2 = nn.Conv2d(8, 16, kernel_size=3, padding=1)
        self.head = nn.Linear(16, 1)

    def forward(self, images: torch.Tensor) -> torch.Tensor:
        hidden = torch.tanh(self.conv1(images))
        hidden = torch.tanh(self.conv2(hidden))
        pooled = hidden.mean(dim=(2, 3))
        return self.head(pooled).squeeze(1)


def make_dataset(generator: torch.Generator, count: int) -> tuple[torch.Tensor, torch.Tensor]:
    """Create noise images with a bright square and the target value of each image."""
    images = 0.2 * torch.rand(count, 1, 16, 16, generator=generator)
    gain = 0.5 + 2.5 * torch.rand(count, generator=generator)
    images[:, :, 5:11, 5:11] += gain.view(-1, 1, 1, 1)
    target = images[:, 0, 4:12, 4:12].mean(dim=(1, 2))
    target = (target - target.mean()) / (target.std() + EPS)
    return images, target


def learning_rate(step: int) -> float:
    """Cosine decay from the base rate to a fraction of it."""
    progress = step / max(1, STEPS - 1)
    floor = BASE_LR * FINAL_LR_FRACTION
    return floor + 0.5 * (BASE_LR - floor) * (1.0 + math.cos(math.pi * progress))


def main() -> None:
    torch.manual_seed(SEED)
    torch.set_num_threads(1)
    generator = torch.Generator().manual_seed(SEED)
    images, target = make_dataset(generator, 2048)

    model = BlobNet()
    seen = watch_activations(model, ["conv1", "conv2", "head"])
    optimizer = torch.optim.SGD(model.parameters(), lr=BASE_LR, momentum=MOMENTUM)
    recorder = Recorder("metrics.csv")

    for step in range(STEPS):
        lr = learning_rate(step)
        for group in optimizer.param_groups:
            group["lr"] = lr
        index = torch.randint(0, images.shape[0], (BATCH_SIZE,), generator=generator)
        batch, batch_target = images[index], target[index]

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
            print(f"step {step:4d}  loss {row['loss']:.5g}  rmse {math.sqrt(max(row['loss'], 0.0)):.5g}  lr {lr:.4g}  grad_norm {row['grad_norm']:.4g}")
        optimizer.step()

    recorder.close()
    print("done")


if __name__ == "__main__":
    main()
