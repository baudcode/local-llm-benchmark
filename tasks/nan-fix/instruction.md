# Repair three training scripts

The work folder holds three small PyTorch training scripts. Each script has one bug. Because of the bug, the loss becomes NaN or infinite, or the training diverges. Repair the three scripts so that each training is numerically stable and the model learns.

| File | What it trains |
|---|---|
| `clf_cosine.py` | A cosine classifier on clustered feature vectors. |
| `reg_sensor.py` | A regressor on raw sensor readings. The model standardises the readings itself. |
| `mlp_momentum.py` | A perceptron with a hand-written momentum optimiser. |

Each script runs by itself with `python <file>` and prints its loss. Use this to see the failure.

## Interface that you must keep

Do not rename the files. Each file must keep these functions with these signatures:

- `build_model() -> torch.nn.Module`. The caller sets the random seed before the call.
- `build_optimizer(model)`. It returns the object that `train_step` uses to update the model.
- `train_step(model, optimizer, inputs, targets) -> float`. It does one update of the model with one batch, and it returns the loss of that batch as a Python `float`.

The output of the model must keep its meaning:

- `clf_cosine.py`: `model(inputs)` returns the logits, with shape (batch, classes). The softmax of the logits gives the class probabilities.
- `reg_sensor.py` and `mlp_momentum.py`: `model(inputs)` returns the predictions, with shape (batch,).

You can change all other code.

## How your work is graded

The grader does not use `main()`, and it does not use `make_batch()` from your files. It uses its own copy of the original `make_batch()` of each script, with other random seeds. Thus the data and the function that the model must learn are fixed. The batch size is the `BATCH_SIZE` of the original script.

For each script, the grader does this for each of three seeds:

1. It calls `torch.manual_seed(seed)`, then `build_model()`, then `build_optimizer(model)`.
2. It does 200 steps. In each step it draws one batch, measures the loss of `model(inputs)` on this batch itself, and then calls `train_step(model, optimizer, inputs, targets)`.

The grader measures the loss with its own, numerically stable code: the mean cross-entropy for `clf_cosine.py`, and the mean squared error for the two other scripts.

A script passes when all of these conditions are true for each of the three seeds:

- Each value that `train_step` returns is a finite `float`.
- Each loss that the grader measures is finite.
- All parameters of the model are finite after the 200 steps.
- The mean of the last 20 losses that the grader measures is below the limit of the script.

| File | Limit for the mean of the last 20 measured losses |
|---|---|
| `clf_cosine.py` | 0.5 |
| `reg_sensor.py` | 0.1 |
| `mlp_momentum.py` | 0.15 |

The three runs of one script must finish in 150 seconds together. The task passes when all three scripts pass.

## Environment of the grader

The grader runs your code on the CPU with one thread, in this environment. Other packages are not available.

| Package | Version |
|---|---|
| Python | 3.12 |
| torch | 2.7.0 |
| torchvision | 0.22.0 |
| numpy | 1.26.4 |
| pandas | 2.2.3 |
| pyarrow | 15.0.0 |
| pillow | 11.2.1 |
| onnx | 1.17.0 |
| onnxruntime | 1.19.2 |
| onnxscript | 0.2.5 |
| protobuf | 5.29.4 |
