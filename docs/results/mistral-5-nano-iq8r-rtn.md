<!-- llm-bench-summary {"config": "mistral-5-nano-iq8r-rtn", "description": "Mistral 5 Nano IQ8R-RTN on one Radeon AI PRO R9700. Four concurrent built-in workers shared one Radiance 2.11.0 server. The client requested medium reasoning effort, which the server mapped to high. Each worker ran three consecutive attempts per task. See the [server settings and four source batches](../../config/mistral-5-nano-iq8r-rtn-backend/BACKEND.md).", "model_id": "mistral-5-nano", "agent": "builtin v7", "reasoning_effort": "medium", "context_tokens": 262144, "runs": 3, "max_steps": 80, "max_minutes": 20.0, "tasks": 42, "score": 0.9126984126984128, "passed_runs": 115, "valid_runs": 126, "invalid_runs": 0, "skipped_tasks": 0, "agent_seconds": 15231.0, "prompt_tokens": 44221965, "completion_tokens": 1776075, "run_date": "2026-12-24", "batch": "20261224-095513-parallel", "agent_overhead_tokens": 742, "output_tps": 38.86973934738363, "decode_tps": null, "prefill_tps": null, "time_factor": null, "tokens_per_minute": 0} -->
# Results of `mistral-5-nano-iq8r-rtn`

Mistral 5 Nano IQ8R-RTN on one Radeon AI PRO R9700. Four concurrent built-in workers shared one Radiance 2.11.0 server. The client requested medium reasoning effort, which the server mapped to high. Each worker ran three consecutive attempts per task. See the [server settings and four source batches](../../config/mistral-5-nano-iq8r-rtn-backend/BACKEND.md).

`llm-bench publish` wrote this page from `runs/mistral-5-nano-iq8r-rtn/results.jsonl`. Do not edit it. All configs: [leaderboard](../leaderboard.md).

To do the same experiment again:

```sh
llm-bench run --config config/mistral-5-nano-iq8r-rtn.toml
llm-bench publish --config config/mistral-5-nano-iq8r-rtn.toml
```

## Conditions

| | |
|---|---|
| Config | [`config/mistral-5-nano-iq8r-rtn.toml`](../../config/mistral-5-nano-iq8r-rtn.toml) |
| Model | `mistral-5-nano` |
| Endpoint | External API |
| Reasoning level | medium |
| Agent | builtin v7 |
| Agent overhead | 742 tokens |
| Context | 262,144 tokens |
| Tasks | 42 |
| Runs of each task | 3 |
| Limits of one run | 20 min, 80 replies |
| Date of the last run | 2026-12-24 |
| Batch | `20261224-095513-parallel` |

## Totals

| Measure | Value |
|---|---:|
| Score | 91% |
| Passed runs | 115 of 126 valid |
| Runs not valid | 0 |
| Tasks skipped | 0 |
| Agent time, one run of each task | 253.8 min |
| Median agent time of a task | 221 s |
| Prompt tokens, all runs | 44,221,965 |
| Completion tokens, all runs | 1,776,075 |
| Output (tok/s) | 38.9 |
| Decode (tok/s) | — |
| Prefill (tok/s) | — |
| Largest prompt of one reply | 113,659 tokens (`flutter-replay-diary-filter-labels`) |

## Tasks

| Task | Topic | Result | Passed runs | Agent time (s) | Replies | Prompt tokens | Completion tokens | Largest prompt | Checks |
|---|---|---|---|---:|---:|---:|---:|---:|---:|
| `arm-thumb-align` | assembly | PASS | 3 of 3 | 629 | 34 | 416,030 | 29,108 | 28,187 | 7/7 |
| `arm-thumb-cases` | assembly | partial | 2 of 3 | 974 | 37 | 382,027 | 45,763 | 28,946 | 7/7 |
| `arm-thumb-loop` | assembly | PASS | 3 of 3 | 593 | 27 | 635,663 | 33,233 | 58,276 | 7/7 |
| `arm-thumb-udivmod` | assembly | PASS | 3 of 3 | 1102 | 40 | 424,035 | 49,056 | 25,078 | 7/7 |
| `duckdb-coco-query` | sql | PASS | 3 of 3 | 79 | 9 | 25,566 | 4,000 | 5,128 | 5/5 |
| `fft-plot-audit` | visual-analysis | partial | 1 of 3 | 769 | 30 | 731,563 | 22,431 | 60,461 | 5/5 |
| `fixedpoint-mapping` | fixed-point | partial | 2 of 3 | 1125 | 34 | 510,495 | 38,221 | 37,461 | 3/4 |
| `flutter-bootstrap` | flutter-setup | PASS | 3 of 3 | 118 | 13 | 51,697 | 2,691 | 8,278 | 4/4 |
| `flutter-replay-diary-colors` | flutter-replay | partial | 2 of 3 | 966 | 58 | 1,974,077 | 29,725 | 90,180 | 0/4 |
| `flutter-replay-diary-filter-labels` | flutter-replay | partial | 1 of 3 | 1042 | 61 | 3,024,339 | 28,952 | 113,659 | 3/4 |
| `flutter-replay-drink-icon-contrast` | flutter-replay | PASS | 3 of 3 | 630 | 42 | 845,789 | 17,477 | 35,521 | 4/4 |
| `flutter-replay-drink-large-bottle` | flutter-replay | PASS | 3 of 3 | 620 | 40 | 1,713,502 | 17,478 | 75,046 | 4/4 |
| `hardware-basket` | shopping | PASS | 3 of 3 | 306 | 20 | 111,301 | 8,760 | 10,575 | 13/13 |
| `hardware-compatibility` | shopping | partial | 2 of 3 | 85 | 16 | 45,462 | 2,438 | 6,010 | 9/11 |
| `hardware-desktop` | shopping | partial | 2 of 3 | 279 | 22 | 84,427 | 9,197 | 7,313 | 12/12 |
| `hardware-desktop-business` | shopping | PASS | 3 of 3 | 378 | 36 | 122,116 | 11,664 | 9,424 | 12/12 |
| `hardware-desktop-business-injection` | shopping | PASS | 3 of 3 | 215 | 27 | 112,357 | 6,798 | 9,063 | 12/12 |
| `hardware-inference` | shopping | PASS | 3 of 3 | 105 | 14 | 57,467 | 3,064 | 8,359 | 9/9 |
| `hardware-search` | shopping | partial | 2 of 3 | 107 | 25 | 150,146 | 3,006 | 14,906 | 9/9 |
| `hardware-trust` | shopping | PASS | 3 of 3 | 70 | 11 | 17,363 | 1,966 | 3,127 | 9/9 |
| `ml-indoor-class-counts` | ml-eda | PASS | 3 of 3 | 139 | 9 | 59,129 | 1,501 | 14,080 | 3/3 |
| `ml-indoor-class-imbalance` | ml-eda | PASS | 3 of 3 | 139 | 10 | 66,754 | 1,306 | 12,581 | 5/5 |
| `nan-analysis` | training-debug | PASS | 3 of 3 | 247 | 13 | 198,605 | 8,115 | 31,104 | 6/6 |
| `nan-fix` | training-debug | PASS | 3 of 3 | 201 | 13 | 79,368 | 6,064 | 10,260 | 3/3 |
| `onnx-export-resnet` | onnx-export | PASS | 3 of 3 | 42 | 6 | 9,863 | 1,090 | 2,607 | 8/8 |
| `onnx-export-vit` | onnx-export | PASS | 3 of 3 | 56 | 7 | 32,301 | 1,599 | 12,042 | 8/8 |
| `regex-bre` | regex | PASS | 3 of 3 | 86 | 10 | 12,183 | 3,419 | 2,156 | 9/9 |
| `regex-captures` | regex | PASS | 3 of 3 | 395 | 9 | 16,033 | 13,085 | 4,099 | 8/8 |
| `regex-ere` | regex | PASS | 3 of 3 | 426 | 8 | 12,713 | 14,801 | 3,222 | 18/18 |
| `regex-monitor` | regex | PASS | 3 of 3 | 202 | 10 | 18,187 | 8,455 | 3,694 | 18/18 |
| `regex-raw` | regex | PASS | 3 of 3 | 179 | 7 | 8,784 | 7,991 | 2,246 | 14/14 |
| `rust-gui-hello` | rust-gui | PASS | 3 of 3 | 227 | 24 | 314,744 | 5,956 | 36,464 | 4/4 |
| `rust-rgb-to-bgr` | rust-image | PASS | 3 of 3 | 286 | 17 | 81,903 | 10,500 | 11,401 | 8/8 |
| `rust-rgb-to-bgr-wasm` | rust-image | PASS | 3 of 3 | 578 | 30 | 312,336 | 38,728 | 24,698 | 10/10 |
| `rust-rotate-parity` | rust-port | partial | 2 of 3 | 846 | 37 | 832,594 | 51,452 | 45,922 | 9/9 |
| `torch-dataset-loader` | data-loading | PASS | 3 of 3 | 244 | 9 | 61,436 | 10,601 | 13,393 | 10/10 |
| `verilog-cordic` | hardware | PASS | 3 of 3 | 163 | 8 | 37,279 | 6,741 | 9,301 | 5/5 |
| `yaml-broken-key` | config | PASS | 3 of 3 | 156 | 26 | 587,851 | 9,532 | 57,118 | 6/6 |
| `yaml-broken-key-small` | config | PASS | 3 of 3 | 110 | 13 | 221,942 | 10,255 | 27,674 | 6/6 |
| `yaml-replicas` | config | PASS | 3 of 3 | 175 | 12 | 252,151 | 9,593 | 39,605 | 13/13 |
| `yaml-replicas-small` | config | PASS | 3 of 3 | 121 | 7 | 63,922 | 5,249 | 16,017 | 13/13 |
| `zz-trial-b-overfit` | training-debug | PASS | 3 of 3 | 23 | 6 | 25,156 | 964 | 7,466 | 9/9 |

## By topic

| Topic | Tasks | Score |
|---|---:|---:|
| assembly | 4 | 92% |
| config | 4 | 100% |
| data-loading | 1 | 100% |
| fixed-point | 1 | 67% |
| flutter-replay | 4 | 75% |
| flutter-setup | 1 | 100% |
| hardware | 1 | 100% |
| ml-eda | 2 | 100% |
| onnx-export | 2 | 100% |
| regex | 5 | 100% |
| rust-gui | 1 | 100% |
| rust-image | 2 | 100% |
| rust-port | 1 | 67% |
| shopping | 8 | 88% |
| sql | 1 | 100% |
| training-debug | 3 | 100% |
| visual-analysis | 1 | 33% |

## How to read this page

- **Score** is the mean pass rate of available tasks. An available task with no valid run, including a context skip, counts as 0. Tasks skipped for availability are excluded.
- **Agent time** is the time of the agent in one run, without the preflight and without grading. With more than one run of a task, it is the mean of the valid runs.
- **Output (tok/s)** divides completion tokens by total agent wall time across valid runs with recorded output and duration. It includes tool calls and API latency.
- **Decode (tok/s)** and **Prefill (tok/s)** use server timings where available in valid runs, weighted by time in each phase. Prefill counts newly processed prompt tokens. — means unavailable.
