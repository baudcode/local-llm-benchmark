# Muse Glimmer 1.5 30B with required tool calls

The built-in agent passed **112 of 126 attempts (88.89%)**. It passed all three attempts on 36 tasks and at least one attempt on 39 of 42 tasks. All 42 graders passed validation. The [result page](../../docs/results/muse-glimmer-1.5-30b-iqr5-6.md) covers only the completed four-worker batch. The Rust smoke test and two interrupted batches with automatic tool selection are excluded.

## Run conditions

Batch `20261230-232834` used settings digest `6444c16b873d`.

Four workers shared one Radiance endpoint. Each worker took the next available task from a queue containing three copies of the [task list](../muse-glimmer-1.5-30b-iqr5-6.toml) in order. The batch ran from December 30 to 31, 2026 in about 5 hours 43 minutes. The leaderboard sums the mean agent time for each task. Concurrent attempts overlap in wall time.

| Setting | Recorded value |
|---|---|
| Controller | Linux, Bubblewrap, Ryzen 9 7950X3D, 61 GiB host RAM visible to Linux |
| GPU | One Radeon AI PRO R9700 with 32 GiB VRAM |
| Engine | Radiance 2.13.0, `docker.io/stilldeadcode/radiance:2.13.0` |
| Container digest | `sha256:0e00ca2f8243da7e35f79df0eb0a57f76e0d1370034456f96bfada9d5ca0c328` |
| Model | `eniga/Muse-Glimmer-1.5-30B-IQR5-6-DynR9D-DFlash2-IQR3-4` |
| File | `Muse-Glimmer-1.5-30B-IQR5-6-DynR9D-DFlash2-IQR3-4.rad` |
| Verified file SHA-256 | `ae95aa9513053322f6be3705da32e3a9d8a8d31b2410624da5de28544da00c57` |
| Agent | Built-in v7, Chat Completions, server default reasoning effort |
| Context and output | 262,144 tokens per sequence, up to 32,768 generated tokens per reply |
| Time per attempt | Task time with a 20-minute minimum. 78 attempts had 20 minutes and 48 had 25–90 minutes. |
| Cumulative token budget | 100,000 × allotted minutes, counting prompt and completion tokens across all turns. Reply count was unlimited. |

The [server example](radiance-server.yaml) preserves the inference settings with a portable model mount. It allows eight sequences. The benchmark used four workers. Some short diagnostic requests shared the endpoint near the start of the batch and may have affected those attempts' timing.

The [launcher](replay.py) adds `tool_choice="required"` to Chat Completions requests that offer tools. In preliminary runs with automatic selection, the server returned undeclared names such as `bash.exec`. The completed batch recorded 3,483 tool calls and zero unknown-tool errors. The time floor also changed between batches. The interrupted attempts provide no controlled comparison.

Of the 14 failed attempts, eight reached the time limit, one exhausted its cumulative token budget and five called `finish` with failing checks. Five assembly timeouts and one regex timeout left the graded source identical to the starter file. Two desktop builds met every check except minimum cost. Both exceeded the optimum by €9.52.

## Reproduce the report offline

Run these commands from the repository root. The [public records](recorded-results.jsonl) include the batch, original settings digest, task IDs, timestamps, check outcomes and agent counters. The launcher checks the task counts, timestamps, digest and limits. It then runs the publisher on a temporary copy. It can rebuild the page without an inference server.

```sh
PYTHONPATH=. python3 config/muse-glimmer-1.5-30b-iqr5-6-backend/replay.py verify
git diff --exit-code -- docs/results/muse-glimmer-1.5-30b-iqr5-6.md docs/leaderboard.md
```

## Run the experiment again

Run the commands below in place of the example on the generated result page. The regular CLI runs sequentially and defaults to a 10-minute floor and automatic tool selection. The harness includes per-task times in the digest and omits the request-level tool choice. The launcher applies the 20-minute floor before computing the digest, running the tasks or publishing.

Use harness revision `933f522fe080bca995160fe66a0a9604901f2ea3` with the experiment files from this PR. Follow the [controller setup](../../docs/cli.md#controller-setup). Serve the model on the loopback endpoint in the config using the example YAML and a read-only model directory mounted at `/models`. Start with a fresh results directory.

```sh
python3 -m llm_bench check all
PYTHONPATH=. python3 config/muse-glimmer-1.5-30b-iqr5-6-backend/replay.py run
PYTHONPATH=. python3 config/muse-glimmer-1.5-30b-iqr5-6-backend/replay.py publish
```
