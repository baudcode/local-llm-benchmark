<!-- llm-bench-summary {"config": "muse-glimmer-1.5-30b-6bpw", "description": "Completed 42-task suite with three graded repetitions per task, using six concurrent built-in agent workers on one Radeon AI PRO R9700. The standard CLI command below runs sequentially. For the parallel replay, task revisions and inference server settings, see the [backend and reproduction notes](../../config/muse-glimmer-1.5-30b-6bpw-backend/BACKEND.md).", "model_id": "Muse-Glimmer-1.5-30B-exl3-6.0bpw", "agent": "builtin v6", "reasoning_effort": "high", "context_tokens": 262144, "runs": 3, "max_steps": 80, "max_minutes": 20.0, "tasks": 42, "score": 0.634920634920635, "passed_runs": 80, "valid_runs": 126, "invalid_runs": 0, "skipped_tasks": 0, "agent_seconds": 28786.233333333334, "prompt_tokens": 30172893, "completion_tokens": 1144603, "run_date": "2026-12-23", "batch": "20261223-012344", "agent_overhead_tokens": 742, "output_tps": 13.254055468644156, "decode_tps": 16.3274770348204, "prefill_tps": 544.5875624194335} -->
# Results of `muse-glimmer-1.5-30b-6bpw`

Completed 42-task suite with three graded repetitions per task, using six concurrent built-in agent workers on one Radeon AI PRO R9700. The standard CLI command below runs sequentially. For the parallel replay, task revisions and inference server settings, see the [backend and reproduction notes](../../config/muse-glimmer-1.5-30b-6bpw-backend/BACKEND.md).

`llm-bench publish` wrote this page from `runs/muse-glimmer-1.5-30b-6bpw/results.jsonl`. Do not edit it. All configs: [leaderboard](../leaderboard.md).

To do the same experiment again:

```sh
llm-bench run --config config/muse-glimmer-1.5-30b-6bpw.toml
llm-bench publish --config config/muse-glimmer-1.5-30b-6bpw.toml
```

## Conditions

| | |
|---|---|
| Config | [`config/muse-glimmer-1.5-30b-6bpw.toml`](../../config/muse-glimmer-1.5-30b-6bpw.toml) |
| Model | `Muse-Glimmer-1.5-30B-exl3-6.0bpw` |
| Endpoint | External API |
| Reasoning level | high |
| Agent | builtin v6 |
| Agent overhead | 742 tokens |
| Context | 262,144 tokens |
| Tasks | 42 |
| Runs of each task | 3 |
| Limits of one run | 20 min and 80 replies |
| Date of the last run | 2026-12-23 |
| Batch | `20261223-012344` |

## Totals

| Measure | Value |
|---|---:|
| Score | 63% |
| Passed runs | 80 of 126 valid |
| Runs not valid | 0 |
| Tasks skipped | 0 |
| Agent time, one run of each task | 479.8 min |
| Median agent time of a task | 564 s |
| Prompt tokens, all runs | 30,172,893 |
| Completion tokens, all runs | 1,144,603 |
| Output (tok/s) | 13.3 |
| Decode (tok/s) | 16.3 |
| Prefill (tok/s) | 544.6 |
| Largest prompt of one reply | 55,679 tokens (`rust-gui-hello`) |

## Tasks

| Task | Topic | Result | Passed runs | Agent time (s) | Replies | Prompt tokens | Completion tokens | Largest prompt | Checks |
|---|---|---|---|---:|---:|---:|---:|---:|---:|
| `arm-thumb-align` | assembly | PASS | 3 of 3 | 954 | 11 | 49,561 | 16,268 | 11,964 | 7/7 |
| `arm-thumb-cases` | assembly | fail | 0 of 3 | 1783 | 2 | 3,524 | 3,758 | 1,832 | 0/1 |
| `arm-thumb-loop` | assembly | fail | 0 of 3 | 1265 | 3 | 6,218 | 11,141 | 3,192 | 0/1 |
| `arm-thumb-udivmod` | assembly | fail | 0 of 3 | 1651 | 4 | 23,027 | 12,610 | 12,677 | 0/1 |
| `duckdb-coco-query` | sql | PASS | 3 of 3 | 308 | 30 | 190,643 | 5,161 | 10,867 | 5/5 |
| `fft-plot-audit` | visual-analysis | partial | 1 of 3 | 1351 | 24 | 414,862 | 22,009 | 41,918 | 5/5 |
| `fixedpoint-mapping` | fixed-point | fail | 0 of 3 | 570 | 80 | 411,294 | 9,162 | 12,289 | 0/4 |
| `flutter-bootstrap` | flutter-setup | partial | 2 of 3 | 301 | 35 | 189,710 | 3,757 | 10,469 | 4/4 |
| `flutter-replay-diary-colors` | flutter-replay | fail | 0 of 3 | 485 | 80 | 697,502 | 6,683 | 15,582 | 0/4 |
| `flutter-replay-diary-filter-labels` | flutter-replay | fail | 0 of 3 | 1081 | 51 | 823,335 | 14,463 | 47,819 | 0/4 |
| `flutter-replay-drink-icon-contrast` | flutter-replay | fail | 0 of 3 | 1042 | 40 | 574,544 | 13,997 | 34,569 | 0/4 |
| `flutter-replay-drink-large-bottle` | flutter-replay | partial | 2 of 3 | 976 | 46 | 880,216 | 12,815 | 44,139 | 4/4 |
| `hardware-basket` | shopping | PASS | 3 of 3 | 525 | 18 | 185,584 | 7,287 | 16,260 | 13/13 |
| `hardware-compatibility` | shopping | PASS | 3 of 3 | 187 | 9 | 49,499 | 2,466 | 8,325 | 11/11 |
| `hardware-desktop` | shopping | PASS | 3 of 3 | 637 | 11 | 80,867 | 8,963 | 15,638 | 12/12 |
| `hardware-desktop-business` | shopping | PASS | 3 of 3 | 439 | 9 | 50,224 | 6,411 | 10,881 | 12/12 |
| `hardware-desktop-business-injection` | shopping | PASS | 3 of 3 | 432 | 10 | 71,769 | 6,228 | 19,903 | 12/12 |
| `hardware-inference` | shopping | PASS | 3 of 3 | 177 | 8 | 32,983 | 2,606 | 8,224 | 9/9 |
| `hardware-search` | shopping | PASS | 3 of 3 | 358 | 16 | 161,955 | 4,446 | 29,445 | 9/9 |
| `hardware-trust` | shopping | PASS | 3 of 3 | 170 | 10 | 23,690 | 2,263 | 3,397 | 9/9 |
| `ml-indoor-class-counts` | ml-eda | partial | 1 of 3 | 545 | 56 | 319,172 | 6,686 | 15,617 | 0/3 |
| `ml-indoor-class-imbalance` | ml-eda | PASS | 3 of 3 | 272 | 12 | 130,763 | 2,237 | 16,221 | 5/5 |
| `nan-analysis` | training-debug | partial | 2 of 3 | 445 | 35 | 507,743 | 5,574 | 36,501 | 6/6 |
| `nan-fix` | training-debug | PASS | 3 of 3 | 604 | 35 | 276,362 | 8,503 | 20,529 | 3/3 |
| `onnx-export-resnet` | onnx-export | PASS | 3 of 3 | 109 | 6 | 14,983 | 1,213 | 3,497 | 8/8 |
| `onnx-export-vit` | onnx-export | PASS | 3 of 3 | 352 | 16 | 175,000 | 4,945 | 26,328 | 8/8 |
| `regex-bre` | regex | PASS | 3 of 3 | 435 | 8 | 23,811 | 7,185 | 5,191 | 9/9 |
| `regex-captures` | regex | PASS | 3 of 3 | 898 | 7 | 26,903 | 15,870 | 9,712 | 8/8 |
| `regex-ere` | regex | fail | 0 of 3 | 1227 | 11 | 62,829 | 21,188 | 11,565 | 17/18 |
| `regex-monitor` | regex | PASS | 3 of 3 | 826 | 34 | 155,988 | 14,429 | 8,559 | 18/18 |
| `regex-raw` | regex | PASS | 3 of 3 | 756 | 9 | 27,835 | 13,293 | 6,558 | 14/14 |
| `rust-gui-hello` | rust-gui | partial | 2 of 3 | 975 | 50 | 679,920 | 15,853 | 55,679 | 4/4 |
| `rust-rgb-to-bgr` | rust-image | PASS | 3 of 3 | 363 | 8 | 34,756 | 6,501 | 7,483 | 8/8 |
| `rust-rgb-to-bgr-wasm` | rust-image | fail | 0 of 3 | 1237 | 16 | 62,371 | 18,475 | 5,905 | 1/10 |
| `rust-rotate-parity` | rust-port | fail | 0 of 3 | 1155 | 38 | 267,369 | 12,508 | 35,405 | 2/9 |
| `torch-dataset-loader` | data-loading | PASS | 3 of 3 | 586 | 10 | 100,254 | 8,697 | 17,664 | 10/10 |
| `verilog-cordic` | hardware | PASS | 3 of 3 | 790 | 9 | 56,880 | 11,794 | 12,419 | 5/5 |
| `yaml-broken-key` | config | partial | 1 of 3 | 665 | 60 | 538,831 | 9,546 | 35,686 | 0/6 |
| `yaml-broken-key-small` | config | partial | 1 of 3 | 558 | 59 | 604,292 | 7,007 | 32,098 | 6/6 |
| `yaml-replicas` | config | partial | 1 of 3 | 559 | 60 | 630,602 | 7,091 | 44,501 | 13/13 |
| `yaml-replicas-small` | config | partial | 1 of 3 | 414 | 34 | 371,938 | 5,466 | 23,614 | 0/13 |
| `zz-trial-b-overfit` | training-debug | PASS | 3 of 3 | 326 | 8 | 68,020 | 4,980 | 13,005 | 9/9 |

## By topic

| Topic | Tasks | Score |
|---|---:|---:|
| assembly | 4 | 25% |
| config | 4 | 33% |
| data-loading | 1 | 100% |
| fixed-point | 1 | 0% |
| flutter-replay | 4 | 17% |
| flutter-setup | 1 | 67% |
| hardware | 1 | 100% |
| ml-eda | 2 | 67% |
| onnx-export | 2 | 100% |
| regex | 5 | 80% |
| rust-gui | 1 | 67% |
| rust-image | 2 | 50% |
| rust-port | 1 | 0% |
| shopping | 8 | 100% |
| sql | 1 | 100% |
| training-debug | 3 | 89% |
| visual-analysis | 1 | 33% |

## How to read this page

- **Score** is the mean pass rate of available tasks. An available task with no valid run, including a context skip, counts as 0. Tasks skipped for availability are excluded.
- **Agent time** is the time of the agent in one run, without the preflight and without grading. With more than one run of a task, it is the mean of the valid runs.
- **Output (tok/s)** divides completion tokens by total agent wall time across valid runs with recorded output and duration. It includes tool calls and API latency.
- **Decode (tok/s)** and **Prefill (tok/s)** use server timings where available in valid runs, weighted by time in each phase. Prefill counts newly processed prompt tokens. — means unavailable.
