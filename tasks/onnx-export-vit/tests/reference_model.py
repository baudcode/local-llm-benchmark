"""Build the model that must be exported to ONNX."""

import torch
from torch import nn
from torchvision.models import VisionTransformer

SEED = 0
IMAGE_SIZE = 224
NUM_CLASSES = 100


def build_model() -> nn.Module:
    """Create the vision transformer with fixed random weights, in eval mode."""
    torch.manual_seed(SEED)
    model = VisionTransformer(
        image_size=IMAGE_SIZE,
        patch_size=16,
        num_layers=4,
        num_heads=4,
        hidden_dim=256,
        mlp_dim=512,
        num_classes=NUM_CLASSES,
    )
    nn.init.normal_(model.class_token, std=0.02)
    nn.init.normal_(model.heads.head.weight, std=0.05)
    nn.init.normal_(model.heads.head.bias, std=0.05)
    model.eval()
    return model
