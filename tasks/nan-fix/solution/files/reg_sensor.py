"""Train a regressor on raw sensor readings that the model standardises itself."""

import torch
import torch.nn as nn

OFFSETS = (0.0, 21.5, 1013.25, 50_000.0, 101_325.0, 2_400_000.0)
SPREADS = (1.0, 4.0, 9.0, 15.0, 40.0, 120.0)
IMPORTANCE = (0.2, 0.2, 0.2, 0.5, 0.5, 0.5)
FEATURES = len(OFFSETS)
LR = 0.01
BATCH_SIZE = 128
STEPS = 200
TEACHER_SEED = 77
TARGET_NOISE = 0.05
VARIANCE_FLOOR = 1e-8


def make_batch(generator: torch.Generator, batch_size: int) -> tuple[torch.Tensor, torch.Tensor]:
    """Draw raw sensor readings and the value to predict.

    Returns:
        ``inputs`` with shape (batch_size, FEATURES), float32, in the raw units of
        the sensors, and ``targets`` with shape (batch_size,), float32.
    """
    teacher = torch.Generator().manual_seed(TEACHER_SEED)
    weight = torch.tensor(IMPORTANCE) * torch.randn(FEATURES, generator=teacher).sign()
    pair = torch.randn(FEATURES, generator=teacher) / FEATURES**0.5
    unit = torch.randn(batch_size, FEATURES, generator=generator, dtype=torch.float64)
    signal = unit.float() @ weight + 0.3 * torch.tanh(unit.float() @ pair)
    targets = signal + TARGET_NOISE * torch.randn(batch_size, generator=generator)
    offsets = torch.tensor(OFFSETS, dtype=torch.float64)
    spreads = torch.tensor(SPREADS, dtype=torch.float64)
    inputs = (offsets + spreads * unit).float()
    return inputs, targets


class FeatureNorm(nn.Module):
    """Give every feature zero mean and unit variance inside the batch."""

    def forward(self, inputs: torch.Tensor) -> torch.Tensor:
        mean = inputs.mean(dim=0, keepdim=True)
        centred = inputs - mean
        variance = (centred * centred).mean(dim=0, keepdim=True)
        return centred / torch.sqrt(variance + VARIANCE_FLOOR)


class SensorRegressor(nn.Module):
    """Feature standardisation and a two-layer perceptron."""

    def __init__(self) -> None:
        super().__init__()
        self.norm = FeatureNorm()
        self.hidden = nn.Linear(FEATURES, 48)
        self.out = nn.Linear(48, 1)

    def forward(self, inputs: torch.Tensor) -> torch.Tensor:
        hidden = torch.relu(self.hidden(self.norm(inputs)))
        return self.out(hidden).squeeze(1)


def loss_fn(prediction: torch.Tensor, targets: torch.Tensor) -> torch.Tensor:
    """Mean squared error."""
    return torch.mean((prediction - targets) ** 2)


def build_model() -> nn.Module:
    """Create the model. The caller sets the random seed."""
    return SensorRegressor()


def build_optimizer(model: nn.Module) -> torch.optim.Optimizer:
    """Create the optimiser of the model."""
    return torch.optim.Adam(model.parameters(), lr=LR)


def train_step(model: nn.Module, optimizer: torch.optim.Optimizer, inputs: torch.Tensor, targets: torch.Tensor) -> float:
    """Do one update and return the loss of the batch before the update."""
    loss = loss_fn(model(inputs), targets)
    optimizer.zero_grad()
    loss.backward()
    optimizer.step()
    return float(loss)


def main() -> None:
    torch.manual_seed(0)
    generator = torch.Generator().manual_seed(0)
    model = build_model()
    optimizer = build_optimizer(model)
    for step in range(STEPS):
        inputs, targets = make_batch(generator, BATCH_SIZE)
        loss = train_step(model, optimizer, inputs, targets)
        if step % 10 == 0 or step == STEPS - 1:
            print(f"step {step:4d}  loss {loss:.5f}")


if __name__ == "__main__":
    main()
