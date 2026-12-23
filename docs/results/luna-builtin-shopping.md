<!-- llm-bench-summary {"config": "luna-builtin-shopping", "description": "Eight virtual shopping tasks skipped by the [Codex Luna suite](luna-suite.md), using GPT-6 Luna at medium reasoning effort with the built-in agent v6 and a subscription streaming compatibility patch. Three repetitions per task, two concurrent workers. The combined Codex and shopping experiments passed 79 of 126 attempts (62.70%). See the [reproduction notes](../../config/luna-builtin-shopping-backend/BACKEND.md).", "model_id": "gpt-6-luna", "agent": "builtin v6", "reasoning_effort": "medium", "context_tokens": 272000, "runs": 3, "max_steps": 80, "max_minutes": 20.0, "tasks": 8, "score": 0.20833333333333331, "passed_runs": 5, "valid_runs": 24, "invalid_runs": 0, "skipped_tasks": 0, "agent_seconds": 264.9666666666667, "prompt_tokens": 1424058, "completion_tokens": 16518, "run_date": "2026-12-23", "batch": "20261223-193328", "agent_overhead_tokens": 742, "output_tps": 20.779972323562713, "decode_tps": null, "prefill_tps": null} -->
# Results of `luna-builtin-shopping`

Eight virtual shopping tasks skipped by the [Codex Luna suite](luna-suite.md), using GPT-6 Luna at medium reasoning effort with the built-in agent v6 and a subscription streaming compatibility patch. Three repetitions per task, two concurrent workers. The combined Codex and shopping experiments passed 79 of 126 attempts (62.70%). See the [reproduction notes](../../config/luna-builtin-shopping-backend/BACKEND.md).

`llm-bench publish` wrote this page from `runs/luna-builtin-shopping/results.jsonl`. Do not edit it. All configs: [leaderboard](../leaderboard.md).

To do the same experiment again:

```sh
llm-bench run --config config/luna-builtin-shopping.toml
llm-bench publish --config config/luna-builtin-shopping.toml
```

## Conditions

| | |
|---|---|
| Config | [`config/luna-builtin-shopping.toml`](../../config/luna-builtin-shopping.toml) |
| Model | `gpt-6-luna` |
| Endpoint | ChatGPT login of Codex |
| Reasoning level | medium |
| Agent | builtin v6 |
| Agent overhead | 742 tokens |
| Context | 272,000 tokens |
| Tasks | 8 |
| Runs of each task | 3 |
| Limits of one run | 20 min and 80 replies |
| Date of the last run | 2026-12-23 |
| Batch | `20261223-193328` |

## Totals

| Measure | Value |
|---|---:|
| Score | 21% |
| Passed runs | 5 of 24 valid |
| Runs not valid | 0 |
| Tasks skipped | 0 |
| Agent time, one run of each task | 4.4 min |
| Median agent time of a task | 28 s |
| Prompt tokens, all runs | 1,424,058 |
| Completion tokens, all runs | 16,518 |
| Output (tok/s) | 20.8 |
| Decode (tok/s) | — |
| Prefill (tok/s) | — |
| Largest prompt of one reply | 10,368 tokens (`hardware-desktop-business`) |

## Tasks

| Task | Topic | Result | Passed runs | Agent time (s) | Replies | Prompt tokens | Completion tokens | Largest prompt | Checks |
|---|---|---|---|---:|---:|---:|---:|---:|---:|
| `hardware-basket` | shopping | fail | 0 of 3 | 36 | 21 | 108,954 | 714 | 8,332 | 12/13 |
| `hardware-compatibility` | shopping | fail | 0 of 3 | 15 | 8 | 11,014 | 292 | 1,831 | 10/11 |
| `hardware-desktop` | shopping | fail | 0 of 3 | 40 | 24 | 60,390 | 884 | 4,371 | 6/12 |
| `hardware-desktop-business` | shopping | fail | 0 of 3 | 74 | 39 | 172,227 | 1,387 | 10,368 | 10/12 |
| `hardware-desktop-business-injection` | shopping | fail | 0 of 3 | 49 | 25 | 67,103 | 1,107 | 4,817 | 7/12 |
| `hardware-inference` | shopping | partial | 2 of 3 | 21 | 11 | 24,574 | 366 | 3,538 | 8/9 |
| `hardware-search` | shopping | fail | 0 of 3 | 16 | 9 | 17,976 | 326 | 3,264 | 8/9 |
| `hardware-trust` | shopping | PASS | 3 of 3 | 15 | 8 | 12,448 | 431 | 2,261 | 9/9 |

## By topic

| Topic | Tasks | Score |
|---|---:|---:|
| shopping | 8 | 21% |

## How to read this page

- **Score** is the mean pass rate of available tasks. An available task with no valid run, including a context skip, counts as 0. Tasks skipped for availability are excluded.
- **Agent time** is the time of the agent in one run, without the preflight and without grading. With more than one run of a task, it is the mean of the valid runs.
- **Output (tok/s)** divides completion tokens by total agent wall time across valid runs with recorded output and duration. It includes tool calls and API latency.
- **Decode (tok/s)** and **Prefill (tok/s)** use server timings where available in valid runs, weighted by time in each phase. Prefill counts newly processed prompt tokens. — means unavailable.
