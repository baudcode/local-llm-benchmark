# GPT-6 Luna on Codex

The benchmark used the remote `main` task revision `85d2bce6b3d9caf901a93a768bcd657402a4f50c` on December 23, 2026. All 42 grader checks passed. The controller ran Fedora Linux (x86-64), Bubblewrap, and the native Codex CLI 0.179.0 with a ChatGPT subscription login. The model was `gpt-6-luna`, with medium reasoning effort, a 272,000-token context window, and a 20-minute agent time limit per attempt.

The 42-task configuration selected three repetitions per task. The harness excludes the eight virtual shopping tasks when using Codex, leaving 102 graded attempts across 34 tasks. Of those, 74 passed and 28 failed, with no invalid runs. The separate smoke test is excluded from the recorded batch.

## Reproduction

Use a controller with sufficient disk space for grader environments and two private Flutter SDK cache copies. Follow the [controller setup](../../docs/cli.md#controller-setup) and sign in to Codex. Check out the recorded task revision and copy this experiment config and supporting files from the result commit.

The native Codex standalone distribution places its command runner and execution server beside the executable. On this controller the benchmark's Linux sandbox originally mounted only the executable. Apply [the runtime patch](sandbox-runtime.patch) to expose those two companion binaries read-only while maintaining the Bubblewrap sandbox. The smoke test passed after applying it.

```sh
git apply config/luna-suite-backend/sandbox-runtime.patch
python3 -m llm_bench check all
PYTHONPATH=. python3 -u config/luna-suite-backend/run-parallel.py
python3 -m llm_bench publish --config config/luna-suite.toml
```

The [parallel launcher](run-parallel.py) adapts the existing Muse Glimmer launcher to the Codex agent and uses two workers. It submits one attempt of each available task in turn for three rounds and retains the harness's grading, limits, and consecutive-invalid stop rule. It resumes a matching batch from the existing result records.

The original batch stopped during preparation of a Flutter attempt because the temporary filesystem's user quota was exhausted by grader environments. Seven earlier attempts had already been graded and were preserved. The checkout was moved to a disk-backed filesystem, all 42 grader checks were repeated successfully, and the remaining 95 attempts were completed under the original batch identifier `20261223-173318`. The failed cache preparation produced no graded record.

## Verify the published result

The [sanitized recorded results](recorded-results.jsonl) contain per-attempt grader checks, agent counters, batch identifiers and settings digests. They omit raw transcripts, grader logs, work directory paths and credentials. The [shopping experiment](../luna-builtin-shopping-backend/BACKEND.md) provides the corresponding eight-task records.

To regenerate both published pages from the recorded metrics, use a fresh checkout containing the result configs and the subscription-login compatibility change from PR #29. This does not require a model request or the historical agent executable.

```sh
mkdir -p runs/luna-suite runs/luna-builtin-shopping
cp config/luna-suite-backend/recorded-results.jsonl runs/luna-suite/results.jsonl
cp config/luna-builtin-shopping-backend/recorded-results.jsonl runs/luna-builtin-shopping/results.jsonl
python3 -m llm_bench publish --config config/luna-suite.toml --batch 20261223-173318
python3 -m llm_bench publish --config config/luna-builtin-shopping.toml --batch 20261223-193328
```
