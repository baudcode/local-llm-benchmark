# GPT-6 Luna with the built-in agent

This experiment covers the eight virtual shopping tasks excluded by the [Codex Luna experiment](../../docs/results/luna-suite.md). It used the same task revision, `85d2bce6b3d9caf901a93a768bcd657402a4f50c`, on December 23, 2026. The controller used Fedora Linux (x86-64) and Bubblewrap. GPT-6 Luna used medium reasoning effort, a 272,000-token context window, an 80-reply limit, and a 20-minute agent time limit per attempt. All eight grader checks passed.

The built-in agent v6 required a compatibility change to use the Codex subscription login and stream Responses replies. The exact local changes used for the recorded batch are preserved in [subscription-v6.patch](subscription-v6.patch). The later v7 streaming and subscription support are implemented independently in PRs #26 and #29. Use the recorded task revision and patch to reproduce the v6 batch, including after those PRs merge.

## Reproduction

Check out the recorded revision in a separate worktree, copy this experiment config and supporting files from the result commit, and sign in to Codex. Apply the saved patch and validate the shopping graders.

```sh
git apply config/luna-builtin-shopping-backend/subscription-v6.patch
python3 -m llm_bench check hardware-basket,hardware-compatibility,hardware-desktop,hardware-desktop-business,hardware-desktop-business-injection,hardware-inference,hardware-search,hardware-trust
PYTHONPATH=. python3 -u config/luna-builtin-shopping-backend/run-parallel.py
python3 -m llm_bench publish --config config/luna-builtin-shopping.toml
```

The [parallel launcher](run-parallel.py) adapts the Luna Codex launcher to use the built-in agent, including shopping sessions. It schedules three rounds with two workers and preserves the harness grading and invalid-run stop rule. The standard CLI runs sequentially. The separate Rust smoke test passed 8/8 checks and is excluded from the recorded batch.

## Results

The complete shopping batch `20261223-193328` had 24 valid attempts, of which five passed. `hardware-trust` passed all three attempts and `hardware-inference` passed two. Six tasks passed none of their attempts. There were no invalid runs.

Across the two experiments, GPT-6 Luna passed 74 of 102 Codex attempts and 5 of 24 built-in shopping attempts, totaling 79 of 126 (62.70%) across 42 distinct tasks. The leaderboard rows retain their respective agent versions and task selections.

The [sanitized per-attempt records](recorded-results.jsonl) support regenerating the result page without running the model. Follow the [verification commands](../luna-suite-backend/BACKEND.md#verify-the-published-result) to regenerate both Luna result pages together.
