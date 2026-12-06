# Say which training runs overfit

Four training runs of small classification models were recorded. Decide for each run if the model overfit during the run.

## What you have

The work folder holds four files, `run_1.csv` to `run_4.csv`. Each file is one run, with one row for each epoch.

| Column | Meaning |
|---|---|
| `epoch` | Epoch number, from 1. |
| `train_loss` | Mean cross-entropy loss of the training samples of this epoch. It is measured during the epoch, while the weights change and with the training-time regularisation active. |
| `val_loss` | Mean cross-entropy loss of a held-out validation set. It is measured after the epoch, without training-time regularisation. |

The runs are independent. They have different data, different models, different settings and different numbers of epochs.

Each run is a clear case. No run is on the border between the two answers.

## What you must write

Write the file `answer.json` in the top level of the work folder. It must be one JSON object with one entry for each run:

```json
{
  "run_1": {"overfit": false, "best_val_epoch": 17},
  "run_2": {"overfit": true, "best_val_epoch": 4}
}
```

The values in this example are not real answers. Your file must have all four runs.

- `overfit`: the JSON boolean `true` if the model overfit during this run, and `false` if it did not.
- `best_val_epoch`: the value of the `epoch` column in the row that has the lowest `val_loss` of this run.

## How your answer is graded

The grader reads only `answer.json`. The task passes when `overfit` and `best_val_epoch` are correct for all four runs.
