<!-- llm-bench-summary {"config": "tsundere-12b-portable", "description": "One-task live Linux controller smoke test on workstation (GeForce RTX 5070 Ti, Bubblewrap, Rust 1.91.1). Uses the portable profile's UltimateIntent TSUNDERE-12B Q4_K_M weights, upstream llama.cpp b12977 CUDA 12.8 release, and launch flags. A second model server was resident on the same GPU. The final in-flight reply continued past the configured 20-minute limit because the agent checks its deadline between replies.", "model_id": "tsundere-12b", "agent": "builtin v6", "reasoning_effort": "default", "context_tokens": 32768, "runs": 1, "max_steps": 80, "max_minutes": 20.0, "tasks": 1, "score": 0.0, "passed_runs": 0, "valid_runs": 1, "invalid_runs": 0, "skipped_tasks": 0, "agent_seconds": 1460.9, "prompt_tokens": 136713, "completion_tokens": 34895, "run_date": "2026-12-06", "batch": "20261206-103327", "agent_overhead_tokens": 598, "output_tps": 23.88596070915189, "decode_tps": null, "prefill_tps": null} -->
# Results of `tsundere-12b-portable`

One-task live Linux controller smoke test on workstation (GeForce RTX 5070 Ti, Bubblewrap, Rust 1.91.1). Uses the portable profile's UltimateIntent TSUNDERE-12B Q4_K_M weights, upstream llama.cpp b12977 CUDA 12.8 release, and launch flags. A second model server was resident on the same GPU. The final in-flight reply continued past the configured 20-minute limit because the agent checks its deadline between replies.

`llm-bench publish` wrote this page from `runs/tsundere-12b-portable/results.jsonl`. Do not edit it. All configs: [leaderboard](../leaderboard.md).

To do the same experiment again:

```sh
llm-bench run --config config/tsundere-12b-portable.toml
llm-bench publish --config config/tsundere-12b-portable.toml
```

## Conditions

| | |
|---|---|
| Config | [`config/tsundere-12b-portable.toml`](../../config/tsundere-12b-portable.toml) |
| Model | `tsundere-12b` |
| Endpoint | `http://127.0.0.1:8083/v1` |
| Reasoning level | default |
| Agent | builtin v6 |
| Agent overhead | 598 tokens |
| Context | 32,768 tokens |
| Tasks | 1 |
| Runs of each task | 1 |
| Limits of one run | 20 min and 80 replies |
| Date of the last run | 2026-12-06 |
| Batch | `20261206-103327` |

## Totals

| Measure | Value |
|---|---:|
| Score | 0% |
| Passed runs | 0 of 1 valid |
| Runs not valid | 0 |
| Tasks skipped | 0 |
| Agent time, one run of each task | 24.3 min |
| Median agent time of a task | 1461 s |
| Prompt tokens, all runs | 136,713 |
| Completion tokens, all runs | 34,895 |
| Output (tok/s) | 23.9 |
| Decode (tok/s) | — |
| Prefill (tok/s) | — |
| Largest prompt of one reply | 19,118 tokens (`rust-rgb-to-bgr`) |

## Tasks

| Task | Topic | Result | Passed runs | Agent time (s) | Replies | Prompt tokens | Completion tokens | Largest prompt | Checks |
|---|---|---|---|---:|---:|---:|---:|---:|---:|
| `rust-rgb-to-bgr` | rust-image | fail | 0 of 1 | 1461 | 12 | 136,713 | 34,895 | 19,118 | 0/8 |

## By topic

| Topic | Tasks | Score |
|---|---:|---:|
| rust-image | 1 | 0% |

## How to read this page

- **Score** is the mean pass rate of the tasks. A task with no valid run counts as 0, so a skipped task lowers the score.
- **Agent time** is the time of the agent in one run, without the preflight and without grading. With more than one run of a task, it is the mean of the valid runs.
- **Output (tok/s)** divides completion tokens by total agent wall time across valid runs with recorded output and duration. It includes tool calls and API latency.
- **Decode (tok/s)** and **Prefill (tok/s)** use server timings where available in valid runs, weighted by time in each phase. Prefill counts newly processed prompt tokens. — means unavailable.
