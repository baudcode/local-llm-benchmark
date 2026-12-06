"""Train a cosine classifier on clustered feature vectors."""

import torch
import torch.nn as nn
import torch.nn.functional as F

FEATURES = 24
CLASSES = 8
EMBEDDING = 32
TEMPERATURE = 0.005
NOISE = 0.6
LR = 0.003
BATCH_SIZE = 64
STEPS = 200
CENTRE_SEED = 2024


def make_batch(generator: torch.Generator, batch_size: int) -> tuple[torch.Tensor, torch.Tensor]:
    """Draw feature vectors around one fixed centre for each class.

    Returns:
        ``inputs`` with shape (batch_size, FEATURES), float32, and ``labels``
        with shape (batch_size,), int64.
    """
    centres = torch.randn(CLASSES, FEATURES, generator=torch.Generator().manual_seed(CENTRE_SEED))
    labels = torch.randint(0, CLASSES, (batch_size,), generator=generator)
    inputs = centres[labels] + NOISE * torch.randn(batch_size, FEATURES, generator=generator)
    return inputs, labels


class CosineClassifier(nn.Module):
    """Encoder with unit-length embeddings and one unit-length prototype for each class."""

    def __init__(self) -> None:
        super().__init__()
        self.encoder = nn.Sequential(nn.Linear(FEATURES, 64), nn.ReLU(), nn.Linear(64, EMBEDDING))
        self.prototypes = nn.Parameter(torch.randn(CLASSES, EMBEDDING))

    def forward(self, inputs: torch.Tensor) -> torch.Tensor:
        embedding = F.normalize(self.encoder(inputs), dim=1)
        prototypes = F.normalize(self.prototypes, dim=1)
        return embedding @ prototypes.T / TEMPERATURE


def log_softmax(logits: torch.Tensor) -> torch.Tensor:
    """Logarithm of the softmax over the classes."""
    scores = torch.exp(logits)
    return torch.log(scores / scores.sum(dim=1, keepdim=True))


def loss_fn(logits: torch.Tensor, labels: torch.Tensor) -> torch.Tensor:
    """Mean negative log-probability of the labels."""
    picked = log_softmax(logits)[torch.arange(labels.shape[0]), labels]
    return -picked.mean()


def build_model() -> nn.Module:
    """Create the model. The caller sets the random seed."""
    return CosineClassifier()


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
