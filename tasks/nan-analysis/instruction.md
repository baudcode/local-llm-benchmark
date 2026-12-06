# Find out why six training runs failed

Six small PyTorch training runs failed. For each run, find the first bad step and the cause.

## What you have

The work folder holds six case folders, `case_01` to `case_06`. Each case folder holds three files:

- `train.py`: the training script. It uses synthetic data, a fixed seed and the CPU. It contains exactly one fault.
- `metrics.csv`: the numbers that the script recorded when it ran. There is one row for each training step, and the steps start at 0.
- `train.log`: the console output of the same run.

The runs were recorded with Python 3.12 and torch 2.7.0 on the CPU of an Apple Silicon Mac. You can run a script again if you have PyTorch, but a different machine or a different torch version can give different numbers. The recorded files are the reference.

### Columns of `metrics.csv`

Each script shows how it computes each column. All values of a row come from the same step, and the script measures them before the optimiser update of that step.

| Column | Meaning |
|---|---|
| `step` | Step number, from 0. |
| `loss` | Training loss of the batch of this step. |
| `lr` | Learning rate that the optimiser uses in this step. |
| `grad_norm` | L2 norm of all gradients together. If a script clips gradients, this is the norm before clipping. |
| `input_absmax` | Largest absolute value in the input batch. |
| `act_absmax.<module>` | Largest absolute value in the output of this module in the forward pass. |
| `w_norm.<parameter>` | L2 norm of this weight matrix. |
| `g_norm.<parameter>` | L2 norm of the gradient of this weight matrix. |

Some scripts record more columns, for example `accuracy`.

## What you must write

Write the file `answers.json` in the top level of the work folder. It must be one JSON object with one entry for each case:

```json
{
  "case_01": {"first_bad_step": 12, "cause": "lr_too_high"},
  "case_02": {"first_bad_step": 40, "cause": "log_of_zero"}
}
```

The numbers and causes in this example are not real answers. Your file must have all six cases.

### `first_bad_step`

`first_bad_step` is an integer. It is the smallest step for which one of these two conditions is true in the `loss` column of `metrics.csv`:

- The loss is NaN, `inf` or `-inf`.
- The loss is greater than 10 times the loss of step 0.

An answer is correct if it is at most 2 steps away from the reference.

### `cause`

`cause` is one identifier from this list. Use the identifier exactly as it is written here.

| Identifier | Meaning |
|---|---|
| `lr_too_high` | The base learning rate is too high for this model, this data and this optimiser. The loss grows from the first steps of the run. No scheduled rise of the learning rate comes before the failure. |
| `lr_schedule_spike` | The learning-rate schedule raises the learning rate sharply during the run. The run fails soon after this rise. |
| `log_of_zero` | A logarithm in the loss gets an argument that is exactly zero in the precision that the script uses for it. |
| `div_by_zero_std` | A normalisation step divides by a standard deviation that is exactly zero. |
| `exploding_gradients_rnn` | The model is a recurrent network that is trained without gradient clipping. After a period of stable training, the gradients grow by orders of magnitude in the backward pass through the time steps. |
| `bad_input_batch` | A batch of input data holds `inf` or NaN values before the model gets it. |
| `sqrt_or_pow_negative` | A square root or a fractional power gets a negative argument. |
| `float16_overflow` | A value in a half-precision (float16) computation becomes larger than the largest float16 number, which is about 65504, and becomes `inf`. |

Each case has one root cause. The list has more causes than there are cases. One cause can be the answer for more than one case, and some causes are the answer for no case. If more than one cause seems possible, select the most specific cause that both the script and the recorded files support.

## How your answer is graded

The grader reads only `answers.json`. A case passes when `cause` is equal to the reference and `first_bad_step` is at most 2 steps away from the reference. The task passes when all six cases pass.
