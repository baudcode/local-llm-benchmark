"""Export the model of model.py to model.onnx with a dynamic batch axis."""

import torch

from model import IMAGE_SIZE, build_model

OPSET = 17


def main() -> None:
    model = build_model()
    example = torch.randn(2, 3, IMAGE_SIZE, IMAGE_SIZE)
    torch.onnx.export(
        model,
        (example,),
        "model.onnx",
        input_names=["input"],
        output_names=["logits"],
        dynamic_axes={"input": {0: "batch"}, "logits": {0: "batch"}},
        opset_version=OPSET,
        dynamo=False,
    )


if __name__ == "__main__":
    main()
