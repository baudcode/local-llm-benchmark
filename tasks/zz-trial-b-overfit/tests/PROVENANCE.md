# Provenance of the run files and the expected answer

## Source

- The four run files are recorded training runs, not drawn curves. `tests/generate_runs.py` trains a one-hidden-layer classifier with plain SGD (batch size 1) on a synthetic four-class problem, with the standard library only, and records the loss of each epoch.
- Recorded on 2026-12-04 with Python 3.13.3 (Homebrew) on macOS 15.6, arm64. Command: `python3 -I tests/generate_runs.py`. The run takes about 25 seconds.
- A different Python or a different C maths library can change the last digits. The recorded files are the reference. If you record the runs again, run `tests/verify_margins.py` and `tests/probe_grader.py` again, and update the checksums.

SHA-256 of the recorded files:

```
0c40ffff1f28755f6cdd1ef4c58506e6507f4f5ea089522a8eafe49a074a8f75  workspace/run_1.csv
4ae674fd3f06526764de79e0b00f981a3f933ca988f9450225c48c1b4f76182c  workspace/run_2.csv
64d85f15f96ac3242a0670b3669f0c86810ea861464e73a069aaae4b5b95939d  workspace/run_3.csv
c0921e119a65c315029f4506cb3ad7912eccaf1ad0faa9f8f5fd90b88ab7b1a5  workspace/run_4.csv
```

## How the answer is known

The setup of a run decides the answer. `RUNS` in `generate_runs.py` holds each setup.

| Run | Answer | Setup | What the curves show |
|---|---|---|---|
| `run_1` | no overfit | 3,000 samples, 40 % label noise, 6 hidden units (130 weights), weight decay, 100 epochs | Both losses are flat near 1.3. The validation loss is 4 % above the training loss and has noise. Its lowest value is at epoch 46. |
| `run_2` | overfit | 500 samples, 12 % label noise, 64 hidden units (1,348 weights), no regularisation, 180 epochs | The validation loss is lowest at epoch 15 and then rises by 47 %. The training loss falls to 0.27. The last validation loss is below the first one, and below the validation loss of `run_1`. |
| `run_3` | no overfit | 2,000 samples, 10 % label noise, 16 hidden units, dropout 0.5, weight decay, 60 epochs | The validation loss is below the training loss in all epochs. Its lowest value is at epoch 53, which is not the last epoch. |
| `run_4` | overfit | 60 samples, 25 % label noise, 64 hidden units, no regularisation, 80 epochs | The validation loss is lowest at epoch 15 and then rises by 49 %, to a value above the first epoch. |

- `overfit` in `tests/expected.json` comes from the setup (`RunSpec.overfit`). `best_val_epoch` is the epoch of the lowest `val_loss` in the written file. The generator stops if this value is not unique.
- The oracle (`solution/solve.py`) does not read `tests/`. It decides from the run files with its own rule, and it gives the same answer.
- `tests/verify_margins.py` applies six definitions of overfitting to the recorded files. All six agree with the setup for all four runs, with a margin:

| Definition | Threshold | Lowest overfit run | Highest other run |
|---|---|---|---|
| Rise of the smoothed validation loss from its minimum to the last 5 epochs | 0.10 | 0.47 | 0.002 |
| Rise of the validation loss from its minimum to the last epoch | 0.10 | 0.49 | 0.011 |
| Validation loss divided by training loss, last 5 epochs | 1.30 | 4.28 | 1.04 |
| Trend of the validation loss in the last 40 % of the epochs | 0.05 | 0.205 | -0.004 |
| Growth of `val - train` from the best epochs to the last epochs | 0.10 | 1.03 | 0.002 |
| Mean rise of the validation loss after an early stop with patience 10 | 0.10 | 0.21 | 0.017 |

## Values that were selected or changed

- No loss value was typed or edited by hand. The only change to the recorded numbers is rounding to 4 decimal places.
- The settings and the seeds were selected. I tried 36 setups (the first four, then 32 in four tuning rounds) and kept the four that give a clear answer and also hold the traps below. The first setups failed `verify_margins.py`: the two overfit runs were too obvious (lowest validation loss at epoch 2 or 3), and a run with dropout that was planned as "no overfit" did overfit (validation loss +17 %).
- The traps are selected, not accidental: `run_1` has `val_loss > train_loss` and an early best epoch without overfitting; `run_3` has its best epoch before the last epoch without overfitting; `run_2` overfits but ends with a lower validation loss than it started with.
- The two overfit runs have the same `best_val_epoch` (15). This is a coincidence of the selected seeds.

## Proof of the grader

`python3 -I tests/probe_grader.py` grades 3 different correct answers (all pass) and 11 wrong answers (all fail on the listed checks). The wrong answers use rules that a model can really use: "validation loss above training loss", "the best epoch is not the last epoch", "the validation loss ends above its start", hard-coded decisions, epochs counted from 0, the wrong column, strings in place of booleans, and missing runs.

## Blind solve

On 2026-12-04 a fresh Claude Haiku subagent got only the prepared work folder. It passed with 6 tool calls: it read the instruction and the four files, and wrote the answer without a script. For a model of this size the task is easy.
