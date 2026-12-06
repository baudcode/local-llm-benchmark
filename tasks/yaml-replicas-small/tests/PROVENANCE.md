# Provenance of the workspace and of `expected.json`

## Source

The work folder is a reduction of the work folder of the task `yaml-replicas` (`tasks/yaml-replicas/workspace`,
state of 2026-12-05). That task is the large tier and is not changed. Its `tests/PROVENANCE.md` describes the
private source, the scrub (invented names) and the run of the real generator.

Reason for this task: `yaml-replicas` needs 35,602 tokens for the model `tsundere-12b`, which has a context of
32,768 tokens. This task needs 26,713 tokens (`bench.py context`, tokenizer of the endpoint, 2026-12-05).

| Source file | sha256, first 16 characters |
|---|---|
| `yaml-replicas/workspace/config/services.yaml` | `88f87f15428aea6a` |
| `yaml-replicas/workspace/catalog.yaml` | `17482c08774c9201` |
| `yaml-replicas/workspace/config/envs/stag.yaml` | `36fbf017b61455f1` |
| `yaml-replicas/workspace/config/envs/sand.yaml` | `eb44469a7bd8cc8f` |
| `yaml-replicas/workspace/RULES.md` | `da30e24095610194` |
| `yaml-replicas/workspace/questions.json` | `065f7a90418f241c` |
| `yaml-replicas/solution/rules_engine.py` | `3d7eae850fa72bc2` |
| `yaml-replicas/tests/expected.json` | `9259db8f4459d590` |

## Method

`tests/reduce_from_large.py` makes the work folder from the large work folder. It keeps whole services and
removes whole services (`tests/reduce_lib.py`). Each kept line is a copy of the line in the large file.

## Selection

17 of the 61 matrix entries are kept. 13 are listed in `stag` and 15 in `sand`. The catalog has 15 of 40 services.

| Kept application | Reason |
|---|---|
| `waveform_v0`, `chapterize_v0`, `mastering_desk_v0`, `transcribe_v1`, `subtitle_v0`, `loudness_v2`, `ingest_v0`, `portal_v0`, `echo_consumer_v0`, `mixdown-bridge`, `scorecard-bridge` | A question names it. |
| `transcribe_v0` | Shares the class `TranscriptAssembler` with `transcribe_v1`: the bare override of q05 reaches both. |
| `mixdown_v0`, `scorecard_v0` | The bridge applications name their routes. They are also the applications with almost the same name as an instance. |
| `loudness_legacy_v0` | The comment of `loudness_v2` names it ("the alias below"). |
| `resample_v0` | The comment of `ingest_v0` names it. |
| `loudness_v1` | One entry that is listed nowhere (`envs: {}`). |

The 13 questions are the questions of the large task, with no change. No question was removed.

About 30 services was the target. It was not possible: the services that the questions need are the long ones
(two bridge instances with 11 and 12 `runtime_env` variables, an `application_env_vars` block of 33 lines).
The 12 necessary entries alone, with the complete `RULES.md`, need about 26,900 tokens (an estimate from
character counts, not a measurement). With the complete `RULES.md` the 17 entries need 27,662 tokens.

## What was changed

1. **Removed services.** 44 matrix entries, with their catalog entries, their `overrides` entries (24 in
   `stag.yaml`, 1 in `sand.yaml`) and their `application_env_vars` blocks (4 in each file).
2. **Removed top-level variables.** They belong to removed services. `stag.yaml`: `CORPUS_RESOLVER`,
   `CORPUS_ROOT`, `PLAYGROUND_LIBRARY_ENVS`, `PLAYGROUND_LIBRARY_ENV_DEFAULT`, `PLAYGROUND_MEDIA_HOSTS`,
   `SHOW_NOTES_MODEL`, `DENOISE_PRELOAD_MODELS`. `sand.yaml`: the same without `DENOISE_PRELOAD_MODELS`, and
   `MIXDOWN_ALT_WORKER_URL`. No question reads one of them.
3. **Changed comments.** Each one named a removed service. No other comment was changed or removed, except the
   comments of removed entries.
   - Matrix head: "Staging excludes the deliberately broken tripwire and the retired subtitle API." is now
     "Staging excludes the retired subtitle API."
   - Matrix head: "13 services satisfy neither yet ..." is now "One service satisfies neither yet ...".
   - `portal_v0`: "linking playgrounds, dashboards and API docs" is now "linking dashboards and API docs".
   - `stag.yaml`, comment of `env_vars` (three lines about the denoiser preload): removed.
   - `stag.yaml`, comment of `cpu_max_replicas_per_node`: "CPU assembly, resampling and splice work" is now
     "CPU assembly and resampling work".
   - `stag.yaml`, comment "Mixdown warm floor": it was in front of the removed entry `Denoiser` and named four
     models and three CPU halves. It is now in front of `LoudnessModel` and names `LoudnessModel`, `Ingest` and
     `Resampler` only.
4. **`RULES.md`.** Section 8 ("When generation fails") and section 9 ("Key paths") are removed. Section 10
   ("Worked example") is now section 8. Nothing in this work folder can trigger a rule of section 8: both
   environment files are valid, the instruction says so, and no question asks for a failure or a key path.
   Sections 1 to 7 and the worked example have no change. `RULES.md` is 3,286 tokens in place of 4,235; without
   this change the task has room for the 12 necessary entries only.
5. **No value was changed.** `tests/verify_small.py` proves it (check 2).

## Ground truth

`expected.json` is the result of `solution/rules_engine.py` on the files of this work folder
(`tests/verify_small.py --write-expected`). The engine is the same file as in the large task.

**The real generator was not run on these files.** The name mapping that it needs does not exist any more.
The engine was verified against the real generator on the large files only (104 deployments and 69
applications, see the large `tests/PROVENANCE.md`).

`tests/verify_small.py` (2026-12-05: `VERIFY: PASS`) gives this evidence that the engine result is also the
generator result here:

1. The engine gives all 13 answers of the large `expected.json`, which come from the real generator.
2. Each kept service has the same matrix entry, catalog entry, override entries and variable blocks as in the
   large files, and the environment-wide keys are the same.
3. The engine resolves each kept deployment (20 in `stag`, 23 in `sand`) to the same result as in the large
   files. The rules have no term that makes one application depend on a different application.
4. `expected.json` is equal to the large `expected.json`: the same 13 questions have the same 13 answers.
5. No file of the work folder names a removed service, application or deployment class (202 patterns).

The oracle (`solution/apply.sh`) uses the same engine. Thus `check` does not prove the answers; points 1 to 4 do.

## What each question tests

| Id | Answer | Rule |
|---|---|---|
| q01 | `2` | A matrix integer is a fixed count; the environment-wide autoscaling does not apply. |
| q02 | `false` | An override `num_replicas: 1` has priority over the matrix value `auto`. |
| q03 | `0` | Parked: the floor of 1 from the environment and from the bare override is replaced by 0. |
| q04 | `9` | `ceil(21 x 0.4)`; the environment gives `min_replicas` only. |
| q05 | `6` | The scoped entry gives `min_replicas` only; `max_replicas` comes from the bare entry, not from the environment (10) and not from the multiplier (16). |
| q06 | `false` | Not listed in `stag` (listed in `sand` and `sand-perf`). |
| q07 | `12` | An explicit override value is not multiplied. |
| q08 | `"auto"` | An override `num_replicas: auto` has priority over the matrix integer 3. |
| q09 | `1` | `auto` on a deployment that declares no autoscaling keeps its own fixed count; the matrix integer 2 and the override autoscaling block are not used. |
| q10 | `1` | Parked, no declared autoscaling: `{target 1, min 0, max 1}`; the environment gives `min_replicas` only. |
| q11 | `"10"` | `application_env_vars` has priority over `runtime_env.env_vars` of the matrix entry (`"1"`). |
| q12 | `26` | `ceil(64 x 0.4)`. |
| q13 | `null` | Fixed count from the matrix; autoscaling is off, thus there is no `max_replicas`. |

## Proof of the grader

`tests/probe_grader.py` (2026-12-05: `PROBE: PASS`). Each probe names the checks that must fail before the grader
runs, and exactly these checks failed.

| Probe | Checks that fail |
|---|---|
| No `answers.json` | all 13 |
| Round down in place of `ceil` (`q04: 8`, `q12: 25`) | q04, q12 |
| Multiplier skipped (`q04: 21`, `q12: 64`) | q04, q12 |
| Multiplier applied to a matrix integer and to an override value (`q01: 1`, `q07: 5`) | q01, q07 |
| Matrix value used, override `num_replicas` ignored (`q02: true`, `q08: 3`, `q09: 2`) | q02, q08, q09 |
| Scoped entry without the bare entry (`q05: 10`); multiplier only (`q05: 16`) | q05 |
| Comment believed ("CPU deployments keep one replica": `q03: 1`); parked taken as fixed (`q10: null`) | q03, q10 |
| Wrong JSON types (`0`, `"false"`, `10`, `0`) | q02, q06, q11, q13 |
| Listed in a different environment (`q06: true`) | q06 |
| Variable from the matrix entry (`q11: "1"`) | q11 |
| Correct answers: other key order, no white space, extra keys; other indentation | none |

The answers of the large task cannot be a wrong-answer probe: they are the same as the answers of this task.

Blind solve (2026-12-05): a Claude Haiku subagent that had only the prepared work folder passed 13 of 13 with
7 tool calls. Fewer than 10 tool calls: the task is easy for that model. It was not run on a local model.
