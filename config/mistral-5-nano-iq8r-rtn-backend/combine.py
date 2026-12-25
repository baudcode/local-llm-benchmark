"""Verify the four original task lists and assemble one suite for the publisher."""

import json
from pathlib import Path

from llm_bench import paths
from llm_bench.experiments import batch_digest, load_experiment
from llm_bench.tasks import task_ids


def main():
    directory = Path(__file__).resolve().parent
    experiment = load_experiment(paths.CONFIGS / "mistral-5-nano-iq8r-rtn.toml")
    tasks = task_ids(experiment.tasks)
    records = [json.loads(line) for line in (directory / "recorded-results.jsonl").read_text().splitlines()]
    if len({record["stamp"] for record in records}) != len(records):
        raise ValueError("Duplicate attempt timestamp")

    settings = {
        "agent_name": "builtin",
        "agent_version": experiment.agent_version,
        "context_tokens": experiment.model.context_tokens,
        "reasoning_effort": experiment.model.reasoning_effort,
        "max_minutes": experiment.budget.max_minutes,
        "max_steps": experiment.budget.max_steps,
    }
    for record in records:
        if any(record[key] != value for key, value in settings.items()):
            raise ValueError(f"Unexpected run settings at {record['stamp']}")

    for worker in range(4):
        assigned = tasks[worker::4]
        digest = batch_digest(experiment.model, "builtin", assigned, experiment.runs, experiment.budget)
        shard = [record for record in records if record["config_digest"] == digest]
        expected = [task for task in assigned for _ in range(experiment.runs)]
        if [record["task"] for record in shard] != expected or len({record["batch"] for record in shard}) != 1:
            raise ValueError(f"Worker {worker + 1} has inconsistent settings or missing attempts")
    if len(records) != len(tasks) * experiment.runs:
        raise ValueError("Unexpected records outside the four workers")

    # The publisher groups by a single batch and a digest over the complete task list.
    batch = min(record["batch"] for record in records) + "-parallel"
    output = paths.RUNS / experiment.name / "results.jsonl"
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("x") as stream:
        for record in records:
            combined = record | {
                "source_batch": record["batch"],
                "source_config_digest": record["config_digest"],
                "batch": batch,
                "config_digest": experiment.digest,
            }
            print(json.dumps(combined), file=stream)
    print(f"Verified {len(records)} runs across {len(tasks)} tasks. Wrote {output}.")


if __name__ == "__main__":
    main()
