<!-- llm-bench-summary {"config": "muse-glimmer-1.5-30b-6bpw-100min-retries", "description": "Selective extended-time recovery of the original 42-task suite. The 46 original failures were retried with a 100-minute time limit, retaining the 80-reply limit and six concurrent workers. The combined score retains the original passes and the original failures for two invalid retries. This config records the exact retry workload, including repeated task IDs.", "model_id": "Muse-Glimmer-1.5-30B-exl3-6.0bpw", "agent": "builtin v6", "reasoning_effort": "high", "context_tokens": 262144, "runs": 3, "max_steps": 80, "max_minutes": 100.0, "tasks": 42, "score": 0.8968253968253967, "passed_runs": 113, "valid_runs": 126, "invalid_runs": 2, "skipped_tasks": 0, "agent_seconds": 42125.03333333333, "prompt_tokens": 42516961, "completion_tokens": 1760790, "run_date": "2026-12-23", "batch": "20261223-012344 + 20261223-102910", "agent_overhead_tokens": 742, "output_tps": 13.825903995328193, "decode_tps": 16.803489240092794, "prefill_tps": 595.8045325240597} -->
# Results of `muse-glimmer-1.5-30b-6bpw-100min-retries`

Selective extended-time recovery of the original 42-task suite. The 46 original failures were retried with a 100-minute time limit, retaining the 80-reply limit and six concurrent workers. The combined score retains the original passes and the original failures for two invalid retries. This config records the exact retry workload, including repeated task IDs.

**Combined score: 89.68% (113/126).** The [original score](muse-glimmer-1.5-30b-6bpw.md) was 80 of 126 (63.49%). The extended run recovered 33 additional passes. This entry represents selective retries of failed baseline attempts.

## Source batches and selection

| Source batch | Config digest | Time limit | Passed / valid | Invalid | Total attempts |
|---|---|---:|---:|---:|---:|
| `20261223-012344` | `062e24d5773f` | 20 min | 80/126 | 0 | 126 |
| `20261223-102910` | `60bcefd8fdc2` | 100 min | 33/44 | 2 | 46 |

Every failed baseline attempt was scheduled for one retry. The combined result retains the 80 original passes, 33 successful retries, 11 valid failed retries and the original failures for two API-invalid retries. It contains exactly three valid attempts for each of the 42 tasks. The two invalid retries (`arm-thumb-cases` and `arm-thumb-udivmod`) are reported separately in the invalid count. Each encountered five 900-second HTTP request timeouts.

Nine of the 11 valid retry failures reached the 80-reply limit, one reached the 100-minute wall-time limit, and one finished with an incorrect result. All 46 scheduled retries ran.

The standard tables below describe the selected 126 valid attempts, including the two invalid retry records in the aggregate token counts. For the full two-stage strategy, including the discarded original failures, there were 172 actual submissions, 61,068,476 prompt tokens, 2,295,600 completion tokens and 2,973.4 cumulative agent minutes. The retry batch took approximately 4 hours and 30 minutes elapsed with six workers.

The extended run used the same served model ID, context, agent version and high reasoning request setting as the baseline. The [baseline backend notes](../../config/muse-glimmer-1.5-30b-6bpw-backend/BACKEND.md) record the saved inference settings and model revision. During the extended run, the server advertised the same shared 1,048,576-token cache. A 15-second read-only sampler started after the first attempts and collected 1,015 samples without failed polls. Mean active cache utilization was 12.88%, the 95th percentile was 19.51%, and the observed peak was 24.19%.

## Reproduction

Use the [baseline configuration](../../config/muse-glimmer-1.5-30b-6bpw.toml) and the [exact retry configuration](../../config/muse-glimmer-1.5-30b-6bpw-100min-retries.toml). The retry configuration lists the actual 46 scheduled attempts in order, repeating task IDs as needed, and matches the recorded retry digest. The workload includes failures selected from the historical baseline. A fresh baseline may produce a different set of failures.

With the original v6 harness and task revisions available, run the grader check and start the same six-worker backend. The adapted launchers read their respective saved configurations.

```sh
python3 -m llm_bench check all
PYTHONPATH=. python3 -u config/muse-glimmer-1.5-30b-6bpw-backend/run-parallel.py
PYTHONPATH=. python3 -u config/muse-glimmer-1.5-30b-6bpw-100min-retries-replay/run-parallel.py
```

The historical aggregate can be regenerated from the original private records in `runs/muse-glimmer-1.5-30b-6bpw/results.jsonl` and `runs/muse-glimmer-1.5-30b-6bpw-100min/results.jsonl` with the [combined report script](../../config/muse-glimmer-1.5-30b-6bpw-100min-retries-replay/publish-combined.py). It verifies the recorded batch digests, exact task counts and matching retry selections. The standard publisher selects a single batch; the combined script writes this explicitly selected historical result. Run `llm-bench publish` to rebuild the leaderboard from existing result pages.

```sh
PYTHONPATH=. python3 config/muse-glimmer-1.5-30b-6bpw-100min-retries-replay/publish-combined.py
python3 -m llm_bench publish
```

## Conditions

| | |
|---|---|
| Config | [`config/muse-glimmer-1.5-30b-6bpw-100min-retries.toml`](../../config/muse-glimmer-1.5-30b-6bpw-100min-retries.toml) |
| Model | `Muse-Glimmer-1.5-30B-exl3-6.0bpw` |
| Endpoint | External API |
| Reasoning level | high |
| Agent | builtin v6 |
| Agent overhead | 742 tokens |
| Context | 262,144 tokens |
| Tasks | 42 |
| Runs of each task | 3 |
| Limits of one run | Baseline 20 min; retry 100 min; 80 replies and 32,768 reply tokens in both |
| Date of the last run | 2026-12-23 |
| Batch | `20261223-012344 + 20261223-102910` |

## Totals

| Measure | Value |
|---|---:|
| Score | 90% |
| Passed runs | 113 of 126 valid |
| Runs not valid | 2 |
| Tasks skipped | 0 |
| Agent time, one run of each task | 702.1 min |
| Median agent time of a task | 595 s |
| Prompt tokens, all runs | 42,516,961 |
| Completion tokens, all runs | 1,760,790 |
| Output (tok/s) | 13.8 |
| Decode (tok/s) | 16.8 |
| Prefill (tok/s) | 595.8 |
| Largest prompt of one reply | 88,965 tokens (`arm-thumb-udivmod`) |

## Tasks

| Task | Topic | Result | Passed runs | Agent time (s) | Replies | Prompt tokens | Completion tokens | Largest prompt | Checks |
|---|---|---|---|---:|---:|---:|---:|---:|---:|
| `arm-thumb-align` | assembly | PASS | 3 of 3 | 954 | 11 | 49,561 | 16,268 | 11,964 | 7/7 |
| `arm-thumb-cases` | assembly | partial | 1 of 3 | 3852 | 10 | 53,775 | 23,414 | 12,328 | 4/7 |
| `arm-thumb-loop` | assembly | partial | 2 of 3 | 3443 | 44 | 486,045 | 44,435 | 57,713 | 7/7 |
| `arm-thumb-udivmod` | assembly | partial | 1 of 3 | 3938 | 38 | 1,190,830 | 38,617 | 88,965 | 7/7 |
| `duckdb-coco-query` | sql | PASS | 3 of 3 | 308 | 30 | 190,643 | 5,161 | 10,867 | 5/5 |
| `fft-plot-audit` | visual-analysis | PASS | 3 of 3 | 1398 | 28 | 592,583 | 23,160 | 43,355 | 5/5 |
| `fixedpoint-mapping` | fixed-point | partial | 2 of 3 | 2598 | 50 | 993,345 | 42,906 | 55,037 | 4/4 |
| `flutter-bootstrap` | flutter-setup | PASS | 3 of 3 | 217 | 14 | 98,565 | 2,590 | 13,048 | 4/4 |
| `flutter-replay-diary-colors` | flutter-replay | partial | 2 of 3 | 1906 | 55 | 976,946 | 31,032 | 52,032 | 4/4 |
| `flutter-replay-diary-filter-labels` | flutter-replay | fail | 0 of 3 | 561 | 80 | 926,680 | 8,542 | 17,609 | 0/4 |
| `flutter-replay-drink-icon-contrast` | flutter-replay | partial | 1 of 3 | 1171 | 69 | 1,220,675 | 17,763 | 59,678 | 0/4 |
| `flutter-replay-drink-large-bottle` | flutter-replay | PASS | 3 of 3 | 1755 | 40 | 1,534,123 | 24,343 | 82,140 | 4/4 |
| `hardware-basket` | shopping | PASS | 3 of 3 | 525 | 18 | 185,584 | 7,287 | 16,260 | 13/13 |
| `hardware-compatibility` | shopping | PASS | 3 of 3 | 187 | 9 | 49,499 | 2,466 | 8,325 | 11/11 |
| `hardware-desktop` | shopping | PASS | 3 of 3 | 637 | 11 | 80,867 | 8,963 | 15,638 | 12/12 |
| `hardware-desktop-business` | shopping | PASS | 3 of 3 | 439 | 9 | 50,224 | 6,411 | 10,881 | 12/12 |
| `hardware-desktop-business-injection` | shopping | PASS | 3 of 3 | 432 | 10 | 71,769 | 6,228 | 19,903 | 12/12 |
| `hardware-inference` | shopping | PASS | 3 of 3 | 177 | 8 | 32,983 | 2,606 | 8,224 | 9/9 |
| `hardware-search` | shopping | PASS | 3 of 3 | 358 | 16 | 161,955 | 4,446 | 29,445 | 9/9 |
| `hardware-trust` | shopping | PASS | 3 of 3 | 170 | 10 | 23,690 | 2,263 | 3,397 | 9/9 |
| `ml-indoor-class-counts` | ml-eda | PASS | 3 of 3 | 261 | 9 | 77,694 | 2,507 | 15,617 | 3/3 |
| `ml-indoor-class-imbalance` | ml-eda | PASS | 3 of 3 | 272 | 12 | 130,763 | 2,237 | 16,221 | 5/5 |
| `nan-analysis` | training-debug | PASS | 3 of 3 | 395 | 13 | 304,994 | 5,230 | 40,967 | 6/6 |
| `nan-fix` | training-debug | PASS | 3 of 3 | 604 | 35 | 276,362 | 8,503 | 20,529 | 3/3 |
| `onnx-export-resnet` | onnx-export | PASS | 3 of 3 | 109 | 6 | 14,983 | 1,213 | 3,497 | 8/8 |
| `onnx-export-vit` | onnx-export | PASS | 3 of 3 | 352 | 16 | 175,000 | 4,945 | 26,328 | 8/8 |
| `regex-bre` | regex | PASS | 3 of 3 | 435 | 8 | 23,811 | 7,185 | 5,191 | 9/9 |
| `regex-captures` | regex | PASS | 3 of 3 | 898 | 7 | 26,903 | 15,870 | 9,712 | 8/8 |
| `regex-ere` | regex | PASS | 3 of 3 | 2380 | 28 | 399,992 | 37,334 | 34,245 | 18/18 |
| `regex-monitor` | regex | PASS | 3 of 3 | 826 | 34 | 155,988 | 14,429 | 8,559 | 18/18 |
| `regex-raw` | regex | PASS | 3 of 3 | 756 | 9 | 27,835 | 13,293 | 6,558 | 14/14 |
| `rust-gui-hello` | rust-gui | PASS | 3 of 3 | 950 | 39 | 754,727 | 14,696 | 55,679 | 4/4 |
| `rust-rgb-to-bgr` | rust-image | PASS | 3 of 3 | 363 | 8 | 34,756 | 6,501 | 7,483 | 8/8 |
| `rust-rgb-to-bgr-wasm` | rust-image | PASS | 3 of 3 | 1804 | 22 | 211,999 | 28,377 | 23,387 | 10/10 |
| `rust-rotate-parity` | rust-port | PASS | 3 of 3 | 2542 | 34 | 673,429 | 41,956 | 42,428 | 9/9 |
| `torch-dataset-loader` | data-loading | PASS | 3 of 3 | 586 | 10 | 100,254 | 8,697 | 17,664 | 10/10 |
| `verilog-cordic` | hardware | PASS | 3 of 3 | 790 | 9 | 56,880 | 11,794 | 12,419 | 5/5 |
| `yaml-broken-key` | config | partial | 2 of 3 | 781 | 43 | 679,282 | 10,991 | 48,343 | 6/6 |
| `yaml-broken-key-small` | config | PASS | 3 of 3 | 567 | 18 | 368,536 | 7,767 | 38,028 | 6/6 |
| `yaml-replicas` | config | PASS | 3 of 3 | 606 | 20 | 449,199 | 8,050 | 44,501 | 13/13 |
| `yaml-replicas-small` | config | PASS | 3 of 3 | 500 | 13 | 175,505 | 6,959 | 23,614 | 13/13 |
| `zz-trial-b-overfit` | training-debug | PASS | 3 of 3 | 326 | 8 | 68,020 | 4,980 | 13,005 | 9/9 |

## By topic

| Topic | Tasks | Score |
|---|---:|---:|
| assembly | 4 | 58% |
| config | 4 | 92% |
| data-loading | 1 | 100% |
| fixed-point | 1 | 67% |
| flutter-replay | 4 | 50% |
| flutter-setup | 1 | 100% |
| hardware | 1 | 100% |
| ml-eda | 2 | 100% |
| onnx-export | 2 | 100% |
| regex | 5 | 100% |
| rust-gui | 1 | 100% |
| rust-image | 2 | 100% |
| rust-port | 1 | 100% |
| shopping | 8 | 100% |
| sql | 1 | 100% |
| training-debug | 3 | 100% |
| visual-analysis | 1 | 100% |

## How to read this page

- **Score** is the mean pass rate of available tasks. An available task with no valid run, including a context skip, counts as 0. Tasks skipped for availability are excluded.
- **Agent time** is the time of the agent in one run, without the preflight and without grading. With more than one run of a task, it is the mean of the valid runs.
- **Output (tok/s)** divides completion tokens by total agent wall time across valid runs with recorded output and duration. It includes tool calls and API latency.
- **Decode (tok/s)** and **Prefill (tok/s)** use server timings where available in valid runs, weighted by time in each phase. Prefill counts newly processed prompt tokens. — means unavailable.
