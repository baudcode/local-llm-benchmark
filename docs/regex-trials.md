# Regex endpoint trials

Qwen4 35B ran the [five tasks](regex-benchmarks.md) three times each using the built-in agent and the [experiment settings](../config/regex-feedback.toml) with reasoning off. The configuration digest was `7c7ab3f3d027`. After the run we expanded the hidden cases and rescored all saved submissions and final files. Public diagnostics stayed the same. These are development results on one model.

**10 of 15 final files passed.** Three passed on initial submission, two after the first repair and four after later submissions. One passed only in the final workspace. All three ERE attempts reached the reply limit. The longest agent run took 160 seconds.

The initial and first repair columns exclude trials that never reached that stage. For example, the capture trial that passed immediately appears only in the initial and final averages. See the individual trials for paired comparisons.

## Task averages

| Task | Initial | First repair | Final | Passed |
|------|--------------|-------------------|------------|--------|
| regex-bre | 90 | 95.33 | 97.67 | 2/3 |
| regex-captures | 72.67 | 42.5 | 95 | 2/3 |
| regex-ere | 88 | 94 | 64.67 | 1/3 |
| regex-monitor | 98 | 94 | 98 | 2/3 |
| regex-raw | 77 | 78.33 | 100 | 3/3 |

## Regex feedback

| Task | Run (stamp) | Initial | First repair | Best | Final | Change | Lost | Regressions | Submissions | First pass (s) | Solve tier |
|------|-------------|---------|--------------|------|-------|--------|------|-------------|-------------|----------------|------------|
| regex-bre | 20261215-235944-845229 | 90 | 93 | 100 | 100 | 10 | 0 | 0 | 3 | 19.4 | Later |
| regex-bre | 20261216-000004-305822 | 90 | 100 | 100 | 100 | 10 | 0 | 0 | 2 | 27.1 | First repair |
| regex-bre | 20261216-000031-437964 | 90 | 93 | 93 | 93 | 3 | 0 | 0 | 2 | — | Unresolved |
| regex-ere | 20261216-000037-825822 | 88 | 94 | 100 | 100 | 12 | 0 | 0 | 3 | — | Final only |
| regex-ere | 20261216-000147-966682 | 88 | 94 | 94 | 94 | 6 | 0 | 0 | 2 | — | Unresolved |
| regex-ere | 20261216-000222-399028 | — | — | 0 | 0 | — | 0 | 0 | 0 | — | Unsubmitted |
| regex-captures | 20261216-000259-748971 | 100 | — | 100 | 100 | 0 | 0 | 0 | 1 | 51.0 | Initial |
| regex-captures | 20261216-000351-086997 | 60 | 85 | 85 | 85 | 25 | 0 | 0 | 3 | — | Unresolved |
| regex-captures | 20261216-000506-746039 | 58 | 0 | 100 | 100 | 42 | 0 | 0 | 4 | 102.3 | Later |
| regex-raw | 20261216-000649-964840 | 77 | 77 | 100 | 100 | 23 | 0 | 0 | 3 | 8.2 | Later |
| regex-raw | 20261216-000659-479952 | 77 | 100 | 100 | 100 | 23 | 0 | 0 | 2 | 6.4 | First repair |
| regex-raw | 20261216-000706-910165 | 77 | 58 | 100 | 100 | 23 | 0 | 0 | 4 | 159.5 | Later |
| regex-monitor | 20261216-000948-056089 | 100 | — | 100 | 100 | 0 | 0 | 0 | 1 | 22.0 | Initial |
| regex-monitor | 20261216-001010-616865 | 100 | — | 100 | 100 | 0 | 0 | 0 | 1 | 49.1 | Initial |
| regex-monitor | 20261216-001105-786535 | 94 | 94 | 94 | 94 | 0 | 0 | 0 | 2 | — | Unresolved |

| Batch | Agent | Runs | Mean Final | Initial | First repair | Later | Unresolved | Unsubmitted | Final only | First repair reached | Later reached |
|-------|-------|------|------------|---------|--------------|-------|------------|-------------|------------|---------------------|---------------|
| 20261215-235944 | builtin | 15 | 91.07 | 3 | 2 | 4 | 4 | 1 | 1 | 11/15 | 6/15 |
