# Leaderboard

Configurations are ranked by score. Ties are ordered by config name. Compare scores directly when the configurations use the same tasks.

`llm-bench publish` wrote this page from the result pages in `docs/results/`. Do not edit it.

| Rank | Config | Model | Agent | Reasoning | Score | Passed runs | Runs not valid | Tasks skipped | Agent time | Prompt tokens | Completion tokens | Output (tok/s) | Decode (tok/s) | Prefill (tok/s) | Last run | Results |
|---:|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---|
| 1 | [`sol-6-2-codex-2026-12-05`](../config/sol-6-2-codex-2026-12-05.toml) | `gpt-6.2-sol` | codex v0.173.0 | default | 100% | 22 of 22 | 0 | 0 of 22 | 21.2 min | 4,122,485 | 32,679 | 25.7 | — | — | 2026-12-05 | [results](results/sol-6-2-codex-2026-12-05.md) |

## How to read this page

- **Score** is the mean pass rate of the tasks. A task with no valid run counts as 0, so a skipped task lowers the score.
- **Agent time** is the time of the agent in one run, without the preflight and without grading. With more than one run of a task, it is the mean of the valid runs.
- **Output (tok/s)** divides completion tokens by total agent wall time across valid runs with recorded output and duration. It includes tool calls and API latency.
- **Decode (tok/s)** and **Prefill (tok/s)** use server timings where available in valid runs, weighted by time in each phase. Prefill counts newly processed prompt tokens. — means unavailable.
- **Config** links to the file that does the same experiment again. **Results** links to the page with each task.

## Add or update a row

```sh
llm-bench run --config config/<name>.toml      # writes runs/<name>/
llm-bench publish --config config/<name>.toml  # writes docs/results/<name>.md and this page
```
