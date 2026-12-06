"""Fit a perceptron to a fixed teacher function with a hand-written momentum optimiser."""

import torch
import torch.nn as nn

FEATURES = 10
LR = 0.1
MOMENTUM = 0.9
BATCH_SIZE = 64
STEPS = 200
TEACHER_SEED = 31


def make_batch(generator: torch.Generator, batch_size: int) -> tuple[torch.Tensor, torch.Tensor]:
    """Draw inputs and the output of the fixed teacher function.

    Returns:
        ``inputs`` with shape (batch_size, FEATURES), float32, and ``targets``
        with shape (batch_size,), float32.
    """
    teacher = torch.Generator().manual_seed(TEACHER_SEED)
    first = torch.randn(FEATURES, 6, generator=teacher) / FEATURES**0.5
    second = torch.randn(6, generator=teacher)
    inputs = torch.randn(batch_size, FEATURES, generator=generator)
    targets = torch.tanh(inputs @ first) @ second
    return inputs, targets


class Perceptron(nn.Module):
    """Two hidden layers and one output."""

    def __init__(self) -> None:
        super().__init__()
        self.body = nn.Sequential(nn.Linear(FEATURES, 48), nn.Tanh(), nn.Linear(48, 48), nn.Tanh(), nn.Linear(48, 1))

    def forward(self, inputs: torch.Tensor) -> torch.Tensor:
        return self.body(inputs).squeeze(1)


class MomentumSGD:
    """Stochastic gradient descent with a velocity buffer for each parameter."""

    def __init__(self, params: list[nn.Parameter], lr: float, momentum: float) -> None:
        self.params = list(params)
        self.lr = lr
        self.momentum = momentum
        self.velocity = [torch.zeros_like(param) for param in self.params]

    def zero_grad(self) -> None:
        """Clear what the last step left behind."""
        for buffer in self.velocity:
            buffer.zero_()

    @torch.no_grad()
    def step(self) -> None:
        """Update the velocity buffers and move the parameters."""
        for param, buffer in zip(self.params, self.velocity):
            if param.grad is None:
                continue
            buffer.mul_(self.momentum).add_(param.grad)
            param.sub_(self.lr * buffer)


def loss_fn(prediction: torch.Tensor, targets: torch.Tensor) -> torch.Tensor:
    """Mean squared error."""
    return torch.mean((prediction - targets) ** 2)


def build_model() -> nn.Module:
    """Create the model. The caller sets the random seed."""
    return Perceptron()


def build_optimizer(model: nn.Module) -> MomentumSGD:
    """Create the optimiser of the model."""
    return MomentumSGD(list(model.parameters()), lr=LR, momentum=MOMENTUM)


def train_step(model: nn.Module, optimizer: MomentumSGD, inputs: torch.Tensor, targets: torch.Tensor) -> float:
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
