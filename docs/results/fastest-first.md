<!-- llm-bench-summary {"config": "fastest-first", "description": "Completed 42-task suite with three graded repetitions per task, using two batches and different reply limits. First five tasks used 8,192 reply tokens; remaining 37 used 32,768. See the result page for the original batch provenance and exact replay configurations.", "model_id": "sc_4.12bpw", "agent": "builtin v6", "reasoning_effort": "high", "context_tokens": 262144, "runs": 3, "max_steps": 80, "max_minutes": 20.0, "tasks": 42, "score": 0.9285714285714286, "passed_runs": 117, "valid_runs": 126, "invalid_runs": 0, "skipped_tasks": 0, "agent_seconds": 17027.0, "prompt_tokens": 44498467, "completion_tokens": 2105062, "run_date": "2026-12-22", "batch": "20261221-215959 + 20261221-225412", "agent_overhead_tokens": 742, "output_tps": 41.2102738787416, "decode_tps": 60.61877128073757, "prefill_tps": 1140.496056846015} -->
# Results of `fastest-first`

Completed 42-task suite with three graded repetitions per task, using two batches and different reply limits. First five tasks used 8,192 reply tokens; remaining 37 used 32,768. See the result page for the original batch provenance and exact replay configurations.

This page combines two verified source batches from `runs/fastest-first/results.jsonl`. The [leaderboard](../leaderboard.md) is generated from this page.

## Reproduction

The original experiment was interrupted after five completed tasks. The resumed batch reran ARM Thumb cases and used a higher reply limit. The superseded failed ARM attempt is excluded from the aggregate, yielding exactly three repetitions for each of the 42 tasks. Including that attempt gives 117/127 passes.

| Source batch | Config digest | Selected tasks | Passes | Reply limit |
|---|---|---:|---:|---:|
| 20261221-215959 | `99ddc9141d19` | 5 | 15/15 | 8,192 |
| 20261221-225412 | `d52e4211e151` | 37 | 102/111 | 32,768 |

The [original full batch configuration](../../config/fastest-first.toml) and [resumed configuration](../../config/fastest-first-resumed.toml) match the recorded batch digests. To repeat the selected workload, use the five-task replay configuration followed by the resumed configuration.

```sh
llm-bench run --config config/fastest-first-initial-replay.toml
llm-bench run --config config/fastest-first-resumed.toml
```

The standard publisher selects a single batch. This combined historical result page records both batches explicitly; rebuilding the leaderboard with `llm-bench publish` preserves it.

The [backend capture](../../config/fastest-first-backend/BACKEND.md) includes TabbyAPI and ExLlamaV3 revisions, the model weight checksums, server YAML, adapted launcher, package versions and hardware information. The server settings were reconstructed from saved files and transcripts.

The benchmark checkout had local task modifications. The [task snapshot patch](../../config/fastest-first-backend/tasks-working-tree.patch) captures the task files present after the run relative to commit `a99d0ce`. Apply it to that revision to reconstruct the current task set. The exact per-attempt task source revisions were not recorded.

## Conditions

| | |
|---|---|
| Config | [`config/fastest-first.toml`](../../config/fastest-first.toml) |
| Model | `sc_4.12bpw` |
| Endpoint | External API |
| Reasoning level | high |
| Agent | builtin v6 |
| Agent overhead | 742 tokens |
| Context | 262,144 tokens |
| Tasks | 42 |
| Runs of each task | 3 |
| Limits of one run | 20 min and 80 replies; 8,192 or 32,768 reply tokens as above |
| Date of the last run | 2026-12-22 |
| Batch | `20261221-215959 + 20261221-225412` |

## Totals

| Measure | Value |
|---|---:|
| Score | 93% |
| Passed runs | 117 of 126 valid |
| Runs not valid | 0 |
| Tasks skipped | 0 |
| Agent time, one run of each task | 283.8 min |
| Median agent time of a task | 257 s |
| Prompt tokens, all runs | 44,498,467 |
| Completion tokens, all runs | 2,105,062 |
| Output (tok/s) | 41.2 |
| Decode (tok/s) | 60.6 |
| Prefill (tok/s) | 1,140.5 |
| Largest prompt of one reply | 126,017 tokens (`flutter-replay-diary-filter-labels`) |

## Tasks

| Task | Topic | Result | Passed runs | Agent time (s) | Replies | Prompt tokens | Completion tokens | Largest prompt | Checks |
|---|---|---|---|---:|---:|---:|---:|---:|---:|
| `hardware-basket` | shopping | PASS | 3 of 3 | 272 | 19 | 141,271 | 13,703 | 29,028 | 13/13 |
| `hardware-search` | shopping | PASS | 3 of 3 | 69 | 21 | 157,188 | 2,624 | 18,996 | 9/9 |
| `regex-bre` | regex | PASS | 3 of 3 | 45 | 6 | 6,642 | 2,152 | 1,604 | 9/9 |
| `hardware-trust` | shopping | PASS | 3 of 3 | 39 | 10 | 14,701 | 1,674 | 1,921 | 9/9 |
| `regex-ere` | regex | PASS | 3 of 3 | 236 | 7 | 9,121 | 12,508 | 2,480 | 18/18 |
| `arm-thumb-cases` | assembly | partial | 2 of 3 | 926 | 18 | 62,585 | 55,003 | 8,131 | 0/1 |
| `fft-plot-audit` | visual-analysis | partial | 2 of 3 | 770 | 31 | 985,909 | 35,808 | 69,097 | 5/5 |
| `flutter-bootstrap` | flutter-setup | PASS | 3 of 3 | 132 | 16 | 81,283 | 3,898 | 10,768 | 4/4 |
| `hardware-compatibility` | shopping | partial | 1 of 3 | 138 | 19 | 93,320 | 5,551 | 14,728 | 9/11 |
| `ml-indoor-class-counts` | ml-eda | partial | 2 of 3 | 841 | 8 | 59,531 | 1,270 | 15,808 | 3/3 |
| `ml-indoor-class-imbalance` | ml-eda | PASS | 3 of 3 | 192 | 9 | 67,731 | 1,365 | 14,677 | 5/5 |
| `zz-trial-b-overfit` | training-debug | PASS | 3 of 3 | 49 | 7 | 26,732 | 1,797 | 7,291 | 9/9 |
| `onnx-export-resnet` | onnx-export | PASS | 3 of 3 | 41 | 6 | 9,815 | 1,285 | 2,592 | 8/8 |
| `regex-captures` | regex | PASS | 3 of 3 | 175 | 6 | 7,718 | 8,499 | 2,331 | 8/8 |
| `arm-thumb-align` | assembly | partial | 2 of 3 | 779 | 34 | 563,685 | 40,472 | 50,680 | 7/7 |
| `flutter-replay-diary-filter-labels` | flutter-replay | PASS | 3 of 3 | 1159 | 69 | 4,233,790 | 42,141 | 126,017 | 4/4 |
| `regex-raw` | regex | PASS | 3 of 3 | 168 | 11 | 20,436 | 6,662 | 4,347 | 14/14 |
| `rust-gui-hello` | rust-gui | PASS | 3 of 3 | 256 | 23 | 248,538 | 6,245 | 27,374 | 4/4 |
| `rust-rgb-to-bgr` | rust-image | PASS | 3 of 3 | 175 | 11 | 37,849 | 7,366 | 6,994 | 8/8 |
| `arm-thumb-loop` | assembly | PASS | 3 of 3 | 1071 | 34 | 411,598 | 54,932 | 33,102 | 7/7 |
| `duckdb-coco-query` | sql | PASS | 3 of 3 | 116 | 11 | 38,383 | 4,090 | 6,364 | 5/5 |
| `hardware-desktop` | shopping | partial | 2 of 3 | 349 | 29 | 89,695 | 12,580 | 9,608 | 11/12 |
| `hardware-desktop-business` | shopping | PASS | 3 of 3 | 392 | 35 | 139,320 | 12,151 | 9,788 | 12/12 |
| `hardware-desktop-business-injection` | shopping | PASS | 3 of 3 | 252 | 27 | 110,729 | 6,870 | 7,626 | 12/12 |
| `onnx-export-vit` | onnx-export | PASS | 3 of 3 | 96 | 12 | 87,126 | 2,475 | 15,413 | 8/8 |
| `regex-monitor` | regex | PASS | 3 of 3 | 378 | 16 | 48,882 | 17,207 | 8,524 | 18/18 |
| `flutter-replay-drink-icon-contrast` | flutter-replay | PASS | 3 of 3 | 651 | 55 | 1,026,531 | 21,553 | 41,159 | 4/4 |
| `flutter-replay-drink-large-bottle` | flutter-replay | PASS | 3 of 3 | 495 | 33 | 1,217,602 | 16,250 | 71,973 | 4/4 |
| `verilog-cordic` | hardware | PASS | 3 of 3 | 314 | 10 | 56,262 | 16,932 | 10,158 | 5/5 |
| `yaml-broken-key-small` | config | PASS | 3 of 3 | 258 | 13 | 211,514 | 12,807 | 25,391 | 6/6 |
| `yaml-replicas-small` | config | PASS | 3 of 3 | 129 | 7 | 60,198 | 6,625 | 16,381 | 13/13 |
| `hardware-inference` | shopping | PASS | 3 of 3 | 91 | 11 | 48,168 | 2,305 | 10,294 | 9/9 |
| `rust-rgb-to-bgr-wasm` | rust-image | partial | 2 of 3 | 805 | 22 | 156,998 | 37,221 | 13,553 | 8/10 |
| `yaml-broken-key` | config | PASS | 3 of 3 | 280 | 24 | 544,353 | 10,255 | 49,615 | 6/6 |
| `yaml-replicas` | config | PASS | 3 of 3 | 224 | 12 | 211,530 | 11,141 | 33,814 | 13/13 |
| `nan-fix` | training-debug | PASS | 3 of 3 | 175 | 11 | 63,449 | 6,810 | 9,564 | 3/3 |
| `fixedpoint-mapping` | fixed-point | partial | 2 of 3 | 1221 | 35 | 588,195 | 56,705 | 41,411 | 4/4 |
| `nan-analysis` | training-debug | PASS | 3 of 3 | 186 | 17 | 261,305 | 6,459 | 25,198 | 6/6 |
| `torch-dataset-loader` | data-loading | PASS | 3 of 3 | 534 | 25 | 327,646 | 25,075 | 26,145 | 10/10 |
| `arm-thumb-udivmod` | assembly | PASS | 3 of 3 | 1122 | 26 | 237,467 | 55,292 | 28,354 | 7/7 |
| `flutter-replay-diary-colors` | flutter-replay | PASS | 3 of 3 | 711 | 55 | 1,415,454 | 22,434 | 46,114 | 4/4 |
| `rust-rotate-parity` | rust-port | PASS | 3 of 3 | 714 | 39 | 652,567 | 33,495 | 31,956 | 9/9 |

## By topic

| Topic | Tasks | Score |
|---|---:|---:|
| assembly | 4 | 83% |
| config | 4 | 100% |
| data-loading | 1 | 100% |
| fixed-point | 1 | 67% |
| flutter-replay | 4 | 100% |
| flutter-setup | 1 | 100% |
| hardware | 1 | 100% |
| ml-eda | 2 | 83% |
| onnx-export | 2 | 100% |
| regex | 5 | 100% |
| rust-gui | 1 | 100% |
| rust-image | 2 | 83% |
| rust-port | 1 | 100% |
| shopping | 8 | 88% |
| sql | 1 | 100% |
| training-debug | 3 | 100% |
| visual-analysis | 1 | 67% |

## How to read this page

- **Score** is the mean pass rate of available tasks. An available task with no valid run, including a context skip, counts as 0. Tasks skipped for availability are excluded.
- **Agent time** is the time of the agent in one run, without the preflight and without grading. With more than one run of a task, it is the mean of the valid runs.
- **Output (tok/s)** divides completion tokens by total agent wall time across valid runs with recorded output and duration. It includes tool calls and API latency.
- **Decode (tok/s)** and **Prefill (tok/s)** use server timings where available in valid runs, weighted by time in each phase. Prefill counts newly processed prompt tokens. — means unavailable.
