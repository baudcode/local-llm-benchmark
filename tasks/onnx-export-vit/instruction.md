# Export a Vision Transformer to ONNX

`model.py` in the work folder has the function `build_model()`. It returns a small `torchvision.models.VisionTransformer` (image size 224, patch size 16, 4 layers, 4 heads, hidden size 256, 100 classes), with fixed random weights, in eval mode. Export this model to ONNX.

## What you must write

Write the file `export.py` in the top level of the work folder. When `python export.py` runs in the work folder, it must create the file `model.onnx` in the work folder. If the exporter puts the weights into separate data files, these files must be next to `model.onnx`.

`export.py` must export the model that `build_model()` returns, with the same weights. The script gets no arguments and no network access. Do not download weights.

## Contract for `model.onnx`

- The model has exactly one input. Its name is `input`. Its type is float32. Its shape is (N, 3, 224, 224), in the order batch, channels, height, width.
- The model has exactly one output. Its name is `logits`. Its type is float32. Its shape is (N, 100).
- The batch size N is dynamic. The first dimension of the input and of the output must not be a fixed number, and the model must give correct results for different batch sizes.
- The opset version of the default ONNX domain is 17 or higher.
- For the same input, the output of `model.onnx` in ONNX Runtime on the CPU is equal to the output of the PyTorch model. The largest permitted absolute difference in one output value is 1e-4.

## How your work is graded

The grader deletes an old `model.onnx` and runs `python export.py` in the work folder. The limit for this run is 300 seconds. Then the grader does these checks:

| Check | Condition |
|---|---|
| `export_runs` | `export.py` ends with exit code 0, and `model.onnx` exists. |
| `onnx_checker` | `onnx.checker.check_model` accepts `model.onnx`. |
| `io_names_and_types` | The names, the element types and the number of dimensions of the input and the output agree with the contract. |
| `dynamic_batch_axis` | The first dimension of the input and of the output is not a fixed number. |
| `opset` | The opset version of the default domain is 17 or higher. |
| `match_batch_1` | The outputs are equal within 1e-4 for a random input with batch size 1. |
| `match_batch_4` | The same for batch size 4. |
| `match_batch_other` | The same for one more batch size, which is not given here. |

The grader computes the PyTorch output with its own copy of the original `model.py`. A change of `model.py` in the work folder does not change this reference. The task passes when all checks pass.

## Environment of the grader

The grader runs `export.py` on the CPU in this environment. Other packages are not available.

| Package | Version |
|---|---|
| Python | 3.12 |
| torch | 2.7.0 |
| torchvision | 0.22.0 |
| onnx | 1.17.0 |
| onnxruntime | 1.19.2 |
| onnxscript | 0.2.5 |
| protobuf | 5.29.4 |
| numpy | 1.26.4 |
| pandas | 2.2.3 |
| pyarrow | 15.0.0 |
| pillow | 11.2.1 |
