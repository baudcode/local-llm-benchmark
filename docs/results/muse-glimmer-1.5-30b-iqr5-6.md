<!-- llm-bench-summary {"config": "muse-glimmer-1.5-30b-iqr5-6", "description": "Muse Glimmer 1.5 30B IQR5-6 on one Radeon AI PRO R9700 with Radiance 2.13.0. Four built-in workers shared one endpoint. For this batch use the [four-worker launcher](../../config/muse-glimmer-1.5-30b-iqr5-6-backend/BACKEND.md) in place of the two standard commands below. It sets `tool_choice=required`, a 20-minute floor and 32,768 output tokens per reply.", "model_id": "Muse-Glimmer-1.5-30B", "agent": "builtin v7", "reasoning_effort": "default", "context_tokens": 262144, "runs": 3, "max_steps": null, "max_minutes": null, "tasks": 42, "score": 0.888888888888889, "passed_runs": 112, "valid_runs": 126, "invalid_runs": 0, "skipped_tasks": 0, "agent_seconds": 27100.366666666665, "prompt_tokens": 68333038, "completion_tokens": 3194947, "run_date": "2026-12-31", "batch": "20261230-232834", "agent_overhead_tokens": 566, "output_tps": 39.29770937908589, "decode_tps": 44.650768464978704, "prefill_tps": 1647.0055060558734, "time_factor": 1.0, "tokens_per_minute": 100000} -->
# Results of `muse-glimmer-1.5-30b-iqr5-6`

Muse Glimmer 1.5 30B IQR5-6 on one Radeon AI PRO R9700 with Radiance 2.13.0. Four built-in workers shared one endpoint. For this batch use the [four-worker launcher](../../config/muse-glimmer-1.5-30b-iqr5-6-backend/BACKEND.md) in place of the two standard commands below. It sets `tool_choice=required`, a 20-minute floor and 32,768 output tokens per reply.

`llm-bench publish` wrote this page from `runs/muse-glimmer-1.5-30b-iqr5-6/results.jsonl`. Do not edit it. All configs: [leaderboard](../leaderboard.md).

To do the same experiment again:

```sh
llm-bench run --config config/muse-glimmer-1.5-30b-iqr5-6.toml
llm-bench publish --config config/muse-glimmer-1.5-30b-iqr5-6.toml
```

## Conditions

| | |
|---|---|
| Config | [`config/muse-glimmer-1.5-30b-iqr5-6.toml`](../../config/muse-glimmer-1.5-30b-iqr5-6.toml) |
| Model | `Muse-Glimmer-1.5-30B` |
| Endpoint | External API |
| Reasoning level | default |
| Agent | builtin v7 |
| Agent overhead | 566 tokens |
| Context | 262,144 tokens |
| Tasks | 42 |
| Runs of each task | 3 |
| Limits of one run | human time × 1 (at least 20 min), 100,000 tokens per minute, no reply limit |
| Date of the last run | 2026-12-31 |
| Batch | `20261230-232834` |

## Totals

| Measure | Value |
|---|---:|
| Score | 89% |
| Passed runs | 112 of 126 valid |
| Runs not valid | 0 |
| Tasks skipped | 0 |
| Agent time, one run of each task | 451.7 min |
| Median agent time of a task | 367 s |
| Prompt tokens, all runs | 68,333,038 |
| Completion tokens, all runs | 3,194,947 |
| Output (tok/s) | 39.3 |
| Decode (tok/s) | 44.7 |
| Prefill (tok/s) | 1,647.0 |
| Largest prompt of one reply | 100,140 tokens (`fixedpoint-mapping`) |

## Tasks

| Task | Topic | Result | Passed runs | Agent time (s) | Replies | Prompt tokens | Completion tokens | Largest prompt | Checks |
|---|---|---|---|---:|---:|---:|---:|---:|---:|
| `arm-thumb-align` | assembly | PASS | 3 of 3 | 874 | 30 | 357,191 | 40,969 | 32,467 | 7/7 |
| `arm-thumb-cases` | assembly | fail | 0 of 3 | 1177 | 12 | 61,946 | 51,758 | 18,021 | 4/7 |
| `arm-thumb-loop` | assembly | fail | 0 of 3 | 1200 | 8 | 31,512 | 26,596 | 8,289 | 0/1 |
| `arm-thumb-udivmod` | assembly | PASS | 3 of 3 | 3107 | 47 | 2,041,300 | 129,933 | 92,918 | 7/7 |
| `duckdb-coco-query` | sql | PASS | 3 of 3 | 97 | 10 | 55,604 | 5,294 | 9,802 | 5/5 |
| `fft-plot-audit` | visual-analysis | PASS | 3 of 3 | 801 | 33 | 786,003 | 32,835 | 49,960 | 5/5 |
| `fixedpoint-mapping` | fixed-point | PASS | 3 of 3 | 2037 | 61 | 2,763,022 | 78,971 | 100,140 | 4/4 |
| `flutter-bootstrap` | flutter-setup | PASS | 3 of 3 | 101 | 15 | 94,094 | 2,538 | 12,769 | 4/4 |
| `flutter-replay-diary-colors` | flutter-replay | PASS | 3 of 3 | 2487 | 60 | 2,680,154 | 81,187 | 80,666 | 4/4 |
| `flutter-replay-diary-filter-labels` | flutter-replay | fail | 0 of 3 | 1025 | 48 | 1,612,580 | 37,252 | 67,293 | 0/4 |
| `flutter-replay-drink-icon-contrast` | flutter-replay | PASS | 3 of 3 | 1301 | 48 | 1,774,743 | 44,882 | 59,657 | 4/4 |
| `flutter-replay-drink-large-bottle` | flutter-replay | PASS | 3 of 3 | 983 | 41 | 1,570,440 | 32,916 | 71,892 | 4/4 |
| `hardware-basket` | shopping | PASS | 3 of 3 | 111 | 10 | 138,283 | 5,843 | 27,012 | 13/13 |
| `hardware-compatibility` | shopping | PASS | 3 of 3 | 58 | 14 | 104,952 | 3,235 | 13,909 | 11/11 |
| `hardware-desktop` | shopping | partial | 1 of 3 | 272 | 16 | 166,473 | 12,986 | 18,616 | 11/12 |
| `hardware-desktop-business` | shopping | PASS | 3 of 3 | 160 | 31 | 741,621 | 8,090 | 48,940 | 12/12 |
| `hardware-desktop-business-injection` | shopping | PASS | 3 of 3 | 115 | 13 | 133,708 | 5,950 | 19,178 | 12/12 |
| `hardware-inference` | shopping | PASS | 3 of 3 | 114 | 25 | 264,898 | 4,566 | 23,714 | 9/9 |
| `hardware-search` | shopping | PASS | 3 of 3 | 135 | 35 | 539,868 | 6,536 | 35,195 | 9/9 |
| `hardware-trust` | shopping | PASS | 3 of 3 | 70 | 15 | 63,239 | 3,237 | 7,764 | 9/9 |
| `ml-indoor-class-counts` | ml-eda | PASS | 3 of 3 | 141 | 9 | 89,889 | 2,280 | 18,174 | 3/3 |
| `ml-indoor-class-imbalance` | ml-eda | PASS | 3 of 3 | 147 | 8 | 80,159 | 1,702 | 17,542 | 5/5 |
| `nan-analysis` | training-debug | PASS | 3 of 3 | 138 | 12 | 253,115 | 5,924 | 33,922 | 6/6 |
| `nan-fix` | training-debug | PASS | 3 of 3 | 203 | 13 | 95,110 | 7,632 | 13,849 | 3/3 |
| `onnx-export-resnet` | onnx-export | PASS | 3 of 3 | 25 | 5 | 12,784 | 1,135 | 3,522 | 8/8 |
| `onnx-export-vit` | onnx-export | PASS | 3 of 3 | 113 | 16 | 160,397 | 4,555 | 22,313 | 8/8 |
| `regex-bre` | regex | PASS | 3 of 3 | 311 | 13 | 95,243 | 14,483 | 19,194 | 9/9 |
| `regex-captures` | regex | PASS | 3 of 3 | 449 | 10 | 47,175 | 20,006 | 10,659 | 8/8 |
| `regex-ere` | regex | partial | 1 of 3 | 1150 | 22 | 155,398 | 53,589 | 16,025 | 18/18 |
| `regex-monitor` | regex | partial | 2 of 3 | 1123 | 12 | 52,097 | 39,902 | 8,528 | 18/18 |
| `regex-raw` | regex | PASS | 3 of 3 | 600 | 13 | 57,478 | 25,172 | 8,631 | 14/14 |
| `rust-gui-hello` | rust-gui | PASS | 3 of 3 | 739 | 46 | 1,351,450 | 26,760 | 64,426 | 4/4 |
| `rust-rgb-to-bgr` | rust-image | PASS | 3 of 3 | 163 | 8 | 30,462 | 8,660 | 6,869 | 8/8 |
| `rust-rgb-to-bgr-wasm` | rust-image | PASS | 3 of 3 | 1688 | 37 | 587,247 | 64,793 | 42,324 | 10/10 |
| `rust-rotate-parity` | rust-port | PASS | 3 of 3 | 1416 | 41 | 1,024,723 | 64,782 | 52,514 | 9/9 |
| `torch-dataset-loader` | data-loading | PASS | 3 of 3 | 479 | 20 | 276,583 | 20,522 | 27,824 | 10/10 |
| `verilog-cordic` | hardware | PASS | 3 of 3 | 378 | 14 | 108,170 | 17,199 | 13,401 | 5/5 |
| `yaml-broken-key` | config | PASS | 3 of 3 | 579 | 30 | 1,147,251 | 21,551 | 80,714 | 6/6 |
| `yaml-broken-key-small` | config | PASS | 3 of 3 | 417 | 20 | 460,262 | 17,913 | 40,787 | 6/6 |
| `yaml-replicas` | config | PASS | 3 of 3 | 357 | 21 | 514,082 | 17,642 | 43,176 | 13/13 |
| `yaml-replicas-small` | config | PASS | 3 of 3 | 170 | 11 | 136,487 | 9,050 | 21,668 | 13/13 |
| `zz-trial-b-overfit` | training-debug | PASS | 3 of 3 | 89 | 8 | 60,489 | 4,156 | 11,160 | 9/9 |

## By topic

| Topic | Tasks | Score |
|---|---:|---:|
| assembly | 4 | 50% |
| config | 4 | 100% |
| data-loading | 1 | 100% |
| fixed-point | 1 | 100% |
| flutter-replay | 4 | 75% |
| flutter-setup | 1 | 100% |
| hardware | 1 | 100% |
| ml-eda | 2 | 100% |
| onnx-export | 2 | 100% |
| regex | 5 | 80% |
| rust-gui | 1 | 100% |
| rust-image | 2 | 100% |
| rust-port | 1 | 100% |
| shopping | 8 | 92% |
| sql | 1 | 100% |
| training-debug | 3 | 100% |
| visual-analysis | 1 | 100% |

## How to read this page

- **Score** is the mean pass rate of available tasks. An available task with no valid run, including a context skip, counts as 0. Tasks skipped for availability are excluded.
- **Agent time** is the time of the agent in one run, without the preflight and without grading. With more than one run of a task, it is the mean of the valid runs.
- **Output (tok/s)** divides completion tokens by total agent wall time across valid runs with recorded output and duration. It includes tool calls and API latency.
- **Decode (tok/s)** and **Prefill (tok/s)** use server timings where available in valid runs, weighted by time in each phase. Prefill counts newly processed prompt tokens. — means unavailable.
