"""Build the model that must be exported to ONNX."""

import torch
from torch import nn
from torchvision.models import resnet18

SEED = 0
IMAGE_SIZE = 224
NUM_CLASSES = 1000


def build_model() -> nn.Module:
    """Create ResNet-18 with fixed random weights, in eval mode."""
    torch.manual_seed(SEED)
    model = resnet18(weights=None, num_classes=NUM_CLASSES)
    model.eval()
    return model
