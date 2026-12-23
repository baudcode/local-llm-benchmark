"""Rebuild the historical selective-retry result from the two private batches."""

import json
from collections import Counter, defaultdict
from dataclasses import replace

from llm_bench import leaderboard, paths
from llm_bench.experiments import load_experiment
from llm_bench.privacy import findings
from llm_bench.tasks import load_task, task_ids

BASE = "muse-glimmer-1.5-30b-6bpw"
RETRY = BASE + "-100min-retries"
RECORDED_RETRY_ALIAS = BASE + "-100min"
BASE_BATCH = "20261223-012344"
RETRY_BATCH = "20261223-102910"


def records(experiment, batch, recorded_alias=None):
    p = paths.RUNS / (recorded_alias or experiment.name) / "results.jsonl"
    rows = [json.loads(line) for line in p.read_text().splitlines() if line.strip()]
    selected, _ = leaderboard._one_batch(experiment, rows, batch)
    if any(row.get("config_digest") != experiment.digest or str(row.get("agent_version")) != experiment.agent_version for row in selected):
        raise ValueError(f"Batch settings or agent version differ from {experiment.name}")
    if any("skipped" in row for row in selected):
        raise ValueError(f"Unexpected skipped attempts in {experiment.name}")
    return selected


def counts(rows):
    return Counter(row["task"] for row in rows)


def select_attempts(baseline, retries, expected):
    """Keep original passes and replace each failed attempt with its valid retry."""
    failed = defaultdict(list)
    by_task = defaultdict(list)
    selected = []
    invalid = []
    for row in baseline:
        if row.get("invalid"):
            raise ValueError("The historical baseline is expected to contain only valid attempts")
        if row["passed"]:
            selected.append(row)
        else:
            failed[row["task"]].append(row)
    for row in sorted(retries, key=lambda row: row["stamp"]):
        by_task[row["task"]].append(row)
    if counts(retries) != expected or expected != Counter({task: len(rows) for task, rows in failed.items()}):
        raise ValueError("Retry workload does not match the baseline failures")
    # The original launcher scheduled each task's failures in baseline result-file
    # order. Match those slots to the retries in their start order within each task.
    for task, rows in failed.items():
        for original, retry in zip(rows, by_task[task], strict=True):
            if retry.get("invalid"):
                invalid.append(retry)
                selected.append(original)
            else:
                selected.append(retry)
    return selected, invalid


def main():
    base = load_experiment(paths.CONFIGS / f"{BASE}.toml")
    retry = load_experiment(paths.CONFIGS / f"{RETRY}.toml")
    baseline = records(base, BASE_BATCH)
    retries = records(retry, RETRY_BATCH, RECORDED_RETRY_ALIAS)
    tasks = task_ids(base.tasks)
    expected = Counter({task: base.runs for task in tasks})
    if counts(baseline) != expected:
        raise ValueError("Baseline must contain exactly three attempts of every task")
    selected, invalid = select_attempts(baseline, retries, Counter(task_ids(retry.tasks)))
    if counts(selected) != expected:
        raise ValueError("Combined result must contain exactly three valid attempts of every task")

    combined = replace(retry, tasks=base.tasks, runs=base.runs)
    by_task = defaultdict(list)
    for row in sorted(selected + invalid, key=lambda row: row["stamp"]):
        by_task[row["task"]].append(leaderboard._run_record(row))
    rows = [leaderboard._task_row(load_task(task), by_task[task], False) for task in tasks]
    runs = [run for task in tasks for run in by_task[task]]
    summary = leaderboard._summary(combined, rows, runs, f"{BASE_BATCH} + {RETRY_BATCH}")
    if (summary.passed_runs, summary.valid_runs, summary.invalid_runs) != (113, 126, 2):
        raise ValueError("Unexpected totals for the historical result")

    # Use the standard table formatting and leaderboard summary, with an explicit
    # provenance section because the regular publisher selects only one batch.
    page = leaderboard._page(combined, summary, rows)
    first_line = page.splitlines()[0]
    tables = page[page.index("## Conditions"):]
    tables = tables.replace("| Limits of one run | 100 min and 80 replies |",
                            "| Limits of one run | Baseline 20 min; retry 100 min; 80 replies and 32,768 reply tokens in both |")
    source_records = baseline + retries
    total_prompt = sum(row["agent"]["prompt_tokens"] for row in source_records)
    total_completion = sum(row["agent"]["completion_tokens"] for row in source_records)
    total_minutes = sum(row["agent"]["seconds"] for row in source_records) / 60
    preamble = f"""{first_line}
# Results of `{RETRY}`

{retry.description}

**Combined score: {summary.score:.2%} ({summary.passed_runs}/{summary.valid_runs}).** The [original score]({BASE}.md) was 80 of 126 (63.49%). The extended run recovered 33 additional passes. This entry represents selective retries of failed baseline attempts.

## Source batches and selection

| Source batch | Config digest | Time limit | Passed / valid | Invalid | Total attempts |
|---|---|---:|---:|---:|---:|
| `{BASE_BATCH}` | `{base.digest}` | 20 min | 80/126 | 0 | 126 |
| `{RETRY_BATCH}` | `{retry.digest}` | 100 min | 33/44 | 2 | 46 |

Every failed baseline attempt was scheduled for one retry. The combined result retains the 80 original passes, 33 successful retries, 11 valid failed retries and the original failures for two API-invalid retries. It contains exactly three valid attempts for each of the 42 tasks. The two invalid retries (`arm-thumb-cases` and `arm-thumb-udivmod`) are reported separately in the invalid count. Each encountered five 900-second HTTP request timeouts.

Nine of the 11 valid retry failures reached the 80-reply limit, one reached the 100-minute wall-time limit, and one finished with an incorrect result. All 46 scheduled retries ran.

The standard tables below describe the selected 126 valid attempts, including the two invalid retry records in the aggregate token counts. For the full two-stage strategy, including the discarded original failures, there were 172 actual submissions, {total_prompt:,} prompt tokens, {total_completion:,} completion tokens and {total_minutes:,.1f} cumulative agent minutes. The retry batch took approximately 4 hours and 30 minutes elapsed with six workers.

The extended run used the same served model ID, context, agent version and high reasoning request setting as the baseline. The [baseline backend notes](../../config/{BASE}-backend/BACKEND.md) record the saved inference settings and model revision. During the extended run, the server advertised the same shared 1,048,576-token cache. A 15-second read-only sampler started after the first attempts and collected 1,015 samples without failed polls. Mean active cache utilization was 12.88%, the 95th percentile was 19.51%, and the observed peak was 24.19%.

## Reproduction

Use the [baseline configuration](../../config/{BASE}.toml) and the [exact retry configuration](../../config/{RETRY}.toml). The retry configuration lists the actual 46 scheduled attempts in order, repeating task IDs as needed, and matches the recorded retry digest. The workload includes failures selected from the historical baseline. A fresh baseline may produce a different set of failures.

With the original v6 harness and task revisions available, run the grader check and start the same six-worker backend. The adapted launchers read their respective saved configurations.

```sh
python3 -m llm_bench check all
PYTHONPATH=. python3 -u config/{BASE}-backend/run-parallel.py
PYTHONPATH=. python3 -u config/{RETRY}-replay/run-parallel.py
```

The historical aggregate can be regenerated from the original private records in `runs/{BASE}/results.jsonl` and `runs/{RECORDED_RETRY_ALIAS}/results.jsonl` with the [combined report script](../../config/{RETRY}-replay/publish-combined.py). It verifies the recorded batch digests, exact task counts and matching retry selections. The standard publisher selects a single batch; the combined script writes this explicitly selected historical result. Run `llm-bench publish` to rebuild the leaderboard from existing result pages.

```sh
PYTHONPATH=. python3 config/{RETRY}-replay/publish-combined.py
python3 -m llm_bench publish
```

"""
    content = preamble + tables
    for source, text in (("config", retry.path.read_text()), ("result page", content)):
        issues = list(findings(text))
        if issues:
            raise ValueError(f"Privacy check failed in {source}: {issues}")
    output = paths.RESULT_PAGES / f"{RETRY}.md"
    output.write_text(content)
    leaderboard.write_leaderboard()
    print(output)


if __name__ == "__main__":
    main()
