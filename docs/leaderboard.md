# Leaderboard

Configurations are ranked by score. Ties are ordered by config name. Compare scores directly when the configurations use the same tasks.

`llm-bench publish` wrote this page from the result pages in `docs/results/`. Do not edit it.

| Rank | Config | Model | Agent | Reasoning | Score | Passed runs | Runs not valid | Tasks skipped | Agent time | Prompt tokens | Completion tokens | Output (tok/s) | Decode (tok/s) | Prefill (tok/s) | Last run | Results |
|---:|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---|
| 1 | [`sol-6-2-codex-2026-12-05`](../config/sol-6-2-codex-2026-12-05.toml) | `gpt-6.2-sol` | codex v0.173.0 | default | 100% | 22 of 22 | 0 | 0 of 22 | 21.2 min | 4,122,485 | 32,679 | 25.7 | — | — | 2026-12-05 \* | [results](results/sol-6-2-codex-2026-12-05.md) |
| 2 | [`fastest-first`](../config/fastest-first.toml) | `sc_4.12bpw` | builtin v6 | high | 93% | 117 of 126 | 0 | 0 of 42 | 283.8 min | 44,498,467 | 2,105,062 | 41.2 | 60.6 | 1,140.5 | 2026-12-22 | [results](results/fastest-first.md) |
| 3 | [`mistral-5-nano-iq8r-rtn`](../config/mistral-5-nano-iq8r-rtn.toml) | `mistral-5-nano` | builtin v7 | medium | 91% | 115 of 126 | 0 | 0 of 42 | 253.8 min | 44,221,965 | 1,776,075 | 38.9 | — | — | 2026-12-24 | [results](results/mistral-5-nano-iq8r-rtn.md) |
| 4 | [`muse-glimmer-1.5-30b-6bpw-100min-retries`](../config/muse-glimmer-1.5-30b-6bpw-100min-retries.toml) | `Muse-Glimmer-1.5-30B-exl3-6.0bpw` | builtin v6 | high | 90% | 113 of 126 | 2 | 0 of 42 | 702.1 min | 42,516,961 | 1,760,790 | 13.8 | 16.8 | 595.8 | 2026-12-23 | [results](results/muse-glimmer-1.5-30b-6bpw-100min-retries.md) |
| 5 | [`muse-glimmer-1.5-30b-iqr5-6`](../config/muse-glimmer-1.5-30b-iqr5-6.toml) | `Muse-Glimmer-1.5-30B` | builtin v7 | default | 89% | 112 of 126 | 0 | 0 of 42 | 451.7 min | 68,333,038 | 3,194,947 | 39.3 | 44.7 | 1,647.0 | 2026-12-31 | [results](results/muse-glimmer-1.5-30b-iqr5-6.md) |
| 6 | [`luna-suite`](../config/luna-suite.toml) | `gpt-6-luna` | codex v0.179.0 | medium | 73% | 74 of 102 | 0 | 8 of 42 | 24.5 min | 10,602,082 | 152,487 | 34.6 | — | — | 2026-12-23 | [results](results/luna-suite.md) |
| 7 | [`muse-glimmer-1.5-30b-6bpw`](../config/muse-glimmer-1.5-30b-6bpw.toml) | `Muse-Glimmer-1.5-30B-exl3-6.0bpw` | builtin v6 | high | 63% | 80 of 126 | 0 | 0 of 42 | 479.8 min | 30,172,893 | 1,144,603 | 13.3 | 16.3 | 544.6 | 2026-12-23 | [results](results/muse-glimmer-1.5-30b-6bpw.md) |
| 8 | [`luna-builtin-shopping`](../config/luna-builtin-shopping.toml) | `gpt-6-luna` | builtin v6 | medium | 21% | 5 of 24 | 0 | 0 of 8 | 4.4 min | 1,424,058 | 16,518 | 20.8 | — | — | 2026-12-23 | [results](results/luna-builtin-shopping.md) |
| 9 | [`tsundere-12b-portable`](../config/tsundere-12b-portable.toml) | `tsundere-12b` | builtin v6 | default | 0% | 0 of 1 | 0 | 0 of 1 | 24.3 min | 136,713 | 34,895 | 23.9 | — | — | 2026-12-06 | [results](results/tsundere-12b-portable.md) |

\* These runs are from before a record stored its batch, so their limits are not verified.

## How to read this page

- **Score** is the mean pass rate of available tasks. An available task with no valid run, including a context skip, counts as 0. Tasks skipped for availability are excluded.
- **Agent time** is the time of the agent in one run, without the preflight and without grading. With more than one run of a task, it is the mean of the valid runs.
- **Output (tok/s)** divides completion tokens by total agent wall time across valid runs with recorded output and duration. It includes tool calls and API latency.
- **Decode (tok/s)** and **Prefill (tok/s)** use server timings where available in valid runs, weighted by time in each phase. Prefill counts newly processed prompt tokens. — means unavailable.
- **Config** links to the file that does the same experiment again. **Results** links to the page with each task.

## Add or update a row

```sh
llm-bench run --config config/<name>.toml      # writes runs/<name>/
llm-bench publish --config config/<name>.toml  # writes docs/results/<name>.md and this page
```
