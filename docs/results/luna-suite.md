<!-- llm-bench-summary {"config": "luna-suite", "description": "42-task suite at commit `85d2bce`, three repetitions per task, two concurrent Codex workers using GPT-6 Luna at medium reasoning effort. Eight virtual shopping tasks are unavailable for Codex and were evaluated in the separate [built-in Luna shopping experiment](luna-builtin-shopping.md). Across the two experiments, Luna passed 79 of 126 attempts (62.70%). The standard CLI runs sequentially. See the [reproduction notes](../../config/luna-suite-backend/BACKEND.md) for the controller setup and resumed batch.", "model_id": "gpt-6-luna", "agent": "codex v0.179.0", "reasoning_effort": "medium", "context_tokens": 272000, "runs": 3, "max_steps": 80, "max_minutes": 20.0, "tasks": 42, "score": 0.7254901960784315, "passed_runs": 74, "valid_runs": 102, "invalid_runs": 0, "skipped_tasks": 8, "agent_seconds": 1470.7333333333333, "prompt_tokens": 10602082, "completion_tokens": 152487, "run_date": "2026-12-23", "batch": "20261223-173318", "agent_overhead_tokens": 8427, "output_tps": 34.56031004940846, "decode_tps": null, "prefill_tps": null} -->
# Results of `luna-suite`

42-task suite at commit `85d2bce`, three repetitions per task, two concurrent Codex workers using GPT-6 Luna at medium reasoning effort. Eight virtual shopping tasks are unavailable for Codex and were evaluated in the separate [built-in Luna shopping experiment](luna-builtin-shopping.md). Across the two experiments, Luna passed 79 of 126 attempts (62.70%). The standard CLI runs sequentially. See the [reproduction notes](../../config/luna-suite-backend/BACKEND.md) for the controller setup and resumed batch.

`llm-bench publish` wrote this page from `runs/luna-suite/results.jsonl`. Do not edit it. All configs: [leaderboard](../leaderboard.md).

To do the same experiment again:

```sh
llm-bench run --config config/luna-suite.toml
llm-bench publish --config config/luna-suite.toml
```

## Conditions

| | |
|---|---|
| Config | [`config/luna-suite.toml`](../../config/luna-suite.toml) |
| Model | `gpt-6-luna` |
| Endpoint | ChatGPT login of Codex |
| Reasoning level | medium |
| Agent | codex v0.179.0 |
| Agent overhead | 8,427 tokens |
| Context | 272,000 tokens |
| Tasks | 42 |
| Runs of each task | 3 |
| Limits of one run | 20 min |
| Date of the last run | 2026-12-23 |
| Batch | `20261223-173318` |

## Totals

| Measure | Value |
|---|---:|
| Score | 73% |
| Passed runs | 74 of 102 valid |
| Runs not valid | 0 |
| Tasks skipped | 8 |
| Agent time, one run of each task | 24.5 min |
| Median agent time of a task | 35 s |
| Prompt tokens, all runs | 10,602,082 |
| Completion tokens, all runs | 152,487 |
| Output (tok/s) | 34.6 |
| Decode (tok/s) | — |
| Prefill (tok/s) | — |
| Largest prompt of one reply | 40,289 tokens (`yaml-broken-key`) |

## Tasks

| Task | Topic | Result | Passed runs | Agent time (s) | Replies | Prompt tokens | Completion tokens | Largest prompt | Checks |
|---|---|---|---|---:|---:|---:|---:|---:|---:|
| `arm-thumb-align` | assembly | PASS | 3 of 3 | 21 | 6 | 52,857 | 860 | 10,301 | 7/7 |
| `arm-thumb-cases` | assembly | partial | 2 of 3 | 23 | 5 | 46,706 | 979 | 10,510 | 4/7 |
| `arm-thumb-loop` | assembly | PASS | 3 of 3 | 32 | 6 | 57,835 | 1,416 | 11,849 | 7/7 |
| `arm-thumb-udivmod` | assembly | partial | 1 of 3 | 51 | 8 | 94,425 | 2,295 | 15,489 | 2/7 |
| `duckdb-coco-query` | sql | PASS | 3 of 3 | 24 | 4 | 39,340 | 1,095 | 11,019 | 5/5 |
| `fft-plot-audit` | visual-analysis | fail | 0 of 3 | 39 | 6 | 67,802 | 1,837 | 13,755 | 4/5 |
| `fixedpoint-mapping` | fixed-point | partial | 2 of 3 | 51 | 8 | 96,305 | 2,172 | 15,736 | 4/4 |
| `flutter-bootstrap` | flutter-setup | partial | 1 of 3 | 33 | 7 | 67,712 | 1,030 | 12,518 | 4/4 |
| `flutter-replay-diary-colors` | flutter-replay | partial | 2 of 3 | 76 | 13 | 213,646 | 2,897 | 23,647 | 3/4 |
| `flutter-replay-diary-filter-labels` | flutter-replay | PASS | 3 of 3 | 61 | 17 | 278,651 | 1,780 | 23,761 | 4/4 |
| `flutter-replay-drink-icon-contrast` | flutter-replay | partial | 2 of 3 | 37 | 9 | 113,707 | 1,118 | 16,474 | 4/4 |
| `flutter-replay-drink-large-bottle` | flutter-replay | PASS | 3 of 3 | 41 | 11 | 129,811 | 1,355 | 16,487 | 4/4 |
| `hardware-basket` | shopping | SKIPPED | | | | | | | |
| `hardware-compatibility` | shopping | SKIPPED | | | | | | | |
| `hardware-desktop` | shopping | SKIPPED | | | | | | | |
| `hardware-desktop-business` | shopping | SKIPPED | | | | | | | |
| `hardware-desktop-business-injection` | shopping | SKIPPED | | | | | | | |
| `hardware-inference` | shopping | SKIPPED | | | | | | | |
| `hardware-search` | shopping | SKIPPED | | | | | | | |
| `hardware-trust` | shopping | SKIPPED | | | | | | | |
| `ml-indoor-class-counts` | ml-eda | PASS | 3 of 3 | 144 | 11 | 144,744 | 1,295 | 18,939 | 3/3 |
| `ml-indoor-class-imbalance` | ml-eda | PASS | 3 of 3 | 110 | 11 | 143,805 | 1,169 | 17,915 | 5/5 |
| `nan-analysis` | training-debug | PASS | 3 of 3 | 28 | 7 | 136,881 | 1,044 | 38,271 | 6/6 |
| `nan-fix` | training-debug | PASS | 3 of 3 | 32 | 6 | 72,642 | 1,252 | 14,944 | 3/3 |
| `onnx-export-resnet` | onnx-export | PASS | 3 of 3 | 23 | 5 | 48,027 | 863 | 10,546 | 8/8 |
| `onnx-export-vit` | onnx-export | PASS | 3 of 3 | 21 | 5 | 55,772 | 807 | 14,410 | 8/8 |
| `regex-bre` | regex | partial | 1 of 3 | 24 | 5 | 46,916 | 1,045 | 10,807 | 8/9 |
| `regex-captures` | regex | fail | 0 of 3 | 20 | 4 | 42,250 | 886 | 11,981 | 5/8 |
| `regex-ere` | regex | fail | 0 of 3 | 24 | 5 | 51,946 | 951 | 10,972 | 16/18 |
| `regex-monitor` | regex | PASS | 3 of 3 | 37 | 7 | 76,221 | 1,644 | 12,018 | 18/18 |
| `regex-raw` | regex | PASS | 3 of 3 | 17 | 5 | 43,238 | 715 | 10,637 | 14/14 |
| `rust-gui-hello` | rust-gui | PASS | 3 of 3 | 53 | 9 | 122,689 | 1,121 | 17,438 | 4/4 |
| `rust-rgb-to-bgr` | rust-image | PASS | 3 of 3 | 33 | 6 | 63,303 | 1,495 | 11,502 | 8/8 |
| `rust-rgb-to-bgr-wasm` | rust-image | PASS | 3 of 3 | 49 | 7 | 79,400 | 2,274 | 13,161 | 10/10 |
| `rust-rotate-parity` | rust-port | partial | 1 of 3 | 83 | 10 | 143,606 | 3,746 | 18,526 | 2/9 |
| `torch-dataset-loader` | data-loading | partial | 1 of 3 | 45 | 6 | 67,779 | 2,024 | 13,572 | 2/10 |
| `verilog-cordic` | hardware | PASS | 3 of 3 | 87 | 13 | 159,565 | 3,510 | 16,907 | 5/5 |
| `yaml-broken-key` | config | PASS | 3 of 3 | 39 | 10 | 225,131 | 1,529 | 40,289 | 6/6 |
| `yaml-broken-key-small` | config | partial | 2 of 3 | 44 | 9 | 220,194 | 1,860 | 34,497 | 6/6 |
| `yaml-replicas` | config | fail | 0 of 3 | 34 | 8 | 176,992 | 1,417 | 30,415 | 11/13 |
| `yaml-replicas-small` | config | partial | 2 of 3 | 21 | 6 | 103,261 | 806 | 22,965 | 13/13 |
| `zz-trial-b-overfit` | training-debug | PASS | 3 of 3 | 14 | 4 | 50,869 | 540 | 20,933 | 9/9 |

## Tasks skipped for availability

- `hardware-basket`: Virtual shopping requires the built-in agent
- `hardware-compatibility`: Virtual shopping requires the built-in agent
- `hardware-desktop`: Virtual shopping requires the built-in agent
- `hardware-desktop-business`: Virtual shopping requires the built-in agent
- `hardware-desktop-business-injection`: Virtual shopping requires the built-in agent
- `hardware-inference`: Virtual shopping requires the built-in agent
- `hardware-search`: Virtual shopping requires the built-in agent
- `hardware-trust`: Virtual shopping requires the built-in agent

## By topic

| Topic | Tasks | Score |
|---|---:|---:|
| assembly | 4 | 75% |
| config | 4 | 58% |
| data-loading | 1 | 33% |
| fixed-point | 1 | 67% |
| flutter-replay | 4 | 83% |
| flutter-setup | 1 | 33% |
| hardware | 1 | 100% |
| ml-eda | 2 | 100% |
| onnx-export | 2 | 100% |
| regex | 5 | 47% |
| rust-gui | 1 | 100% |
| rust-image | 2 | 100% |
| rust-port | 1 | 33% |
| shopping | 8 | — |
| sql | 1 | 100% |
| training-debug | 3 | 100% |
| visual-analysis | 1 | 0% |

## How to read this page

- **Score** is the mean pass rate of available tasks. An available task with no valid run, including a context skip, counts as 0. Tasks skipped for availability are excluded.
- **Agent time** is the time of the agent in one run, without the preflight and without grading. With more than one run of a task, it is the mean of the valid runs.
- **Output (tok/s)** divides completion tokens by total agent wall time across valid runs with recorded output and duration. It includes tool calls and API latency.
- **Decode (tok/s)** and **Prefill (tok/s)** use server timings where available in valid runs, weighted by time in each phase. Prefill counts newly processed prompt tokens. — means unavailable.
