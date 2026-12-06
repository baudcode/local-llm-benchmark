# Provenance of the cases and of `expected.json`

## Source

The work folder is a reduction of the work folder of the task `yaml-broken-key` (`tasks/yaml-broken-key/workspace`,
state of 2026-12-05). That task is the large tier and is not changed. Its `tests/PROVENANCE.md` describes how each
case was made and the run of the real generator. `tests/PROVENANCE.md` of `yaml-replicas` describes the scrub.

Reason for this task: `yaml-broken-key` needs 34,563 tokens for the model `tsundere-12b`, which has a context of
32,768 tokens. This task needs 26,691 tokens (`bench.py context`, tokenizer of the endpoint, 2026-12-05).

| Source file | sha256, first 16 characters |
|---|---|
| `yaml-broken-key/workspace/config/services.yaml` | `88f87f15428aea6a` |
| `yaml-broken-key/workspace/catalog.yaml` | `17482c08774c9201` |
| `yaml-broken-key/workspace/RULES.md` | `da30e24095610194` |
| `yaml-broken-key/workspace/cases/case-1/stag.yaml` | `5d65d7e68e43d7dd` |
| `yaml-broken-key/workspace/cases/case-2/sand.yaml` | `f7c06ca57b94d9f7` |
| `yaml-broken-key/workspace/cases/case-3/stag.yaml` | `1b0a6e977bd9f3de` |
| `yaml-broken-key/workspace/cases/case-4/sand.yaml` | `2d9644af85509fe9` |
| `yaml-broken-key/workspace/cases/case-5/stag.yaml` | `0d255eb36dfd2c63` |
| `yaml-broken-key/workspace/cases/case-6/sand.yaml` | `1621f5006dcbabe7` |
| `yaml-broken-key/solution/rules_engine.py` | `3d7eae850fa72bc2` |
| `yaml-broken-key/tests/expected.json` | `696962a7b6b8ad68` |

## Method

`tests/reduce_from_large.py` makes the work folder from the large work folder. It keeps whole services and
removes whole services (`tests/reduce_lib.py`). Each kept line is a copy of the line in the large file. Each case
file is reduced from the large case file. Thus the fault and the two near-misses of each case are the lines of
the large case.

An `overrides` entry stays when its key names a deployment of a kept application, and an
`application_env_vars` block stays when its key is a kept application. The environment is not used for this
decision. Thus a key that reaches nothing in its environment stays in the file as the fault.

## Selection

19 of the 61 matrix entries are kept. 14 are listed in `stag` and 16 in `sand`. The catalog has 17 of 40 services.

| Kept application | Reason |
|---|---|
| `scorecard-bridge`, `chapterize_v0` | case-1: fault (listed in `sand` only) and near-miss (parked in `stag`). |
| `fingerprint_v0`, `tripwire_v0` | case-2: fault (not listed in `sand`) and near-miss. `fingerprint_v0` is also the fault of case-6. |
| `receipt_indexer_v0`, `event_monitor_v0`, `diarize_v0` | case-3: fault and the two near-misses. |
| `resample_v0`, `loudness_v2` | case-4: fault and near-miss. `resample_v0` is also the fault of case-5. |
| `portal_v0` | case-5: near-miss (`num_replicas: 0` in an override). |
| `speech_music_v0`, `silence_detect_v0` | case-6: near-miss (one class, two applications). |
| `echo_consumer_v0` | The variable block of a parked application in `sand.yaml`, a valid item that looks unusual. |
| `transcribe_v0`, `transcribe_v1` | `RULES.md` uses `transcribe_v1/TranscriptAssembler` as its example; a valid bare key with a valid scoped key. |
| `mixdown_v0`, `scorecard_v0` | Valid scoped keys and application names that are similar to the fault key of case-1. The comments of `stag.yaml` name the mixdown worker. |
| `resample_v1`, `resample_v2` | Two entries that are listed nowhere (`envs: {}`). |

All 6 cases of the large task are kept, with no change to a fault or a near-miss.

About 30 services was the target. It was not possible in 27,000 tokens: this selection needs 26,691.

## What was changed

1. **Removed services.** 42 matrix entries, with their catalog entries, their `overrides` entries (25 in each
   `stag.yaml`, 1 in each `sand.yaml`) and their `application_env_vars` blocks (3 in each `stag.yaml`, 2 in each
   `sand.yaml`).
2. **Removed top-level variables.** They belong to removed services. `stag.yaml`: `CORPUS_RESOLVER`,
   `CORPUS_ROOT`, `PLAYGROUND_LIBRARY_ENVS`, `PLAYGROUND_LIBRARY_ENV_DEFAULT`, `PLAYGROUND_MEDIA_HOSTS`,
   `SHOW_NOTES_MODEL`, `DENOISE_PRELOAD_MODELS`. `sand.yaml`: the same without `DENOISE_PRELOAD_MODELS`, and
   `MIXDOWN_ALT_WORKER_URL`. No fault and no near-miss is one of them.
3. **Changed comments.** Each one named a removed service. No other comment was changed or removed, except the
   comments of removed entries.
   - Matrix head: "Staging excludes the deliberately broken tripwire and the retired subtitle API." is now
     "Staging excludes the deliberately broken tripwire."
   - Matrix head: "13 services satisfy neither yet ..." is now "Two services satisfy neither yet ...".
   - `portal_v0`: "linking playgrounds, dashboards and API docs" is now "linking dashboards and API docs".
   - `loudness_v2`: the sentences about the alias application are removed (the first sentence stays).
   - `fingerprint_v0`: the words "the same pair-in/offset-out contract voice_match/v0 serves" are removed.
   - `diarize_v0`: "Standalone (segment_outline unchanged)." is now "Standalone."
   - `stag.yaml`, comment of `env_vars` (three lines about the denoiser preload): removed.
   - `stag.yaml`, comment of `cpu_max_replicas_per_node`: "CPU assembly, resampling and splice work" is now
     "CPU assembly and resampling work".
   - `stag.yaml`, comment "Mixdown warm floor": it was in front of the removed entry `Denoiser`. It is now in
     front of `SpeakerEmbedderOnnx` and names kept deployments only.
4. **`RULES.md`** is the same file as in the large task. No rule was removed: the cases can trigger each rule
   of section 8, and sections 1 to 7 decide what is listed and what a key addresses.
5. **No value was changed.** `tests/verify_small.py` proves it (check 2).

## Ground truth

`expected.json` is the result of `find_fault` of `solution/rules_engine.py` on the case files of this work folder
(`tests/verify_small.py --write-expected`). The engine is the same file as in the large task.

**The real generator was not run on these files.** The name mapping that it needs does not exist any more.
The engine was verified against the real generator on the large files only (see the large `tests/PROVENANCE.md`:
104 deployments, and the six case files with and without their fault).

`tests/verify_small.py` (2026-12-05: `VERIFY: PASS`) gives this evidence that the engine result is also the
generator result here:

1. On the large case files the engine gives all 6 paths of the large `expected.json`, which come from the real
   generator. With the fault key deleted, the engine finds no fault in each large case.
2. Each kept service has the same matrix entry, catalog entry, override entries and variable blocks as in the
   large case files, and the environment-wide keys are the same.
3. With the fault key deleted, the engine resolves each kept deployment (25 in each file) to the same result as
   in the large case file.
4. On the small case files the engine gives the same 6 paths. With the fault key deleted, it finds no fault in
   each small case (14 applications in `stag`, 16 in `sand`). Thus the near-misses are valid and the fault is the
   only fault. The two near-misses of each case are in the small files.
5. No file of the work folder names a removed service, application or deployment class (191 patterns), except
   as the fault of a case.

`find_fault` returns the first fault that it finds. Point 4 is what shows that there is one fault only.
The oracle (`solution/apply.sh`) uses the same engine. Thus `check` does not prove the answers; points 1 to 4 do.

## The cases

| Case | File | Fault (expected answer) | Fault class | Near-misses in the same file |
|---|---|---|---|---|
| case-1 | `stag.yaml` | `overrides.scorecard-bridge/QueueWorker` | Scoped override key for an application that is listed in `sand` only. | Unknown top-level key `rollout_window`. Scoped override key for a parked application. |
| case-2 | `sand.yaml` | `application_env_vars.fingerprint_v0` | Scoped environment variables for an application that is not listed in `sand`. | Variables for `tripwire_v0` (listed in `sand`). An override with `num_replicas: auto` and an autoscaling block for a deployment that declares no autoscaling. |
| case-3 | `stag.yaml` | `application_env_vars.receipt_indexer_v0.QUEUE_MAX_RETRIES` | Wrong type: an integer without quotes as an environment variable value. | An integer in quotes in an autoscaling block (converted). An environment variable with the value `""`. |
| case-4 | `sand.yaml` | `overrides.resample_v0/Resampler.autoscaling_config.look_back_period` | Misspelled key in an autoscaling block (`look_back_period_s`). | Unknown key in an override entry. Unknown key in `cpu_ray_actor_options`. |
| case-5 | `stag.yaml` | `overrides.Resampler.max_ongoing_requests` | Value outside its range (`0`, minimum is 1). | `num_replicas: 0` in an override (parks the deployment). `upscale_delay_s: 0`. |
| case-6 | `sand.yaml` | `overrides.DenseMatcher` | Bare override key for a class whose only application is not listed in `sand`. | `cpu_max_replicas_per_node: 100` (the upper limit). A bare override key for a class that two listed applications share. |

## Proof of the grader

`tests/probe_grader.py` (2026-12-05: `PROBE: PASS`). Each probe names the checks that must fail before the grader
runs, and exactly these checks failed.

| Probe | Checks that fail |
|---|---|
| No `answers.json` | all 6 |
| The first near-miss of each case in place of the fault | all 6 |
| The second near-miss of each case in place of the fault | all 6 |
| Four correct answers and two near-misses | case-4, case-5 |
| The block that holds the fault, not the key | case-3, case-4, case-5 |
| The permitted key name `look_back_period_s`, not the key in the file | case-4 |
| Brackets or a slash in place of the dot | case-1, case-6 |
| Lower case | case-6 |
| The answers of case-2 and case-6 exchanged | case-2, case-6 |
| A list of keys, not a string | case-5 |
| Correct answers: backticks and spaces around each path, other key order, an extra key; quotes in the string | none |

The answers of the large task cannot be a wrong-answer probe: they are the same as the answers of this task.

Blind solve (2026-12-05): a Claude Haiku subagent that had only the prepared work folder passed 6 of 6 with
13 tool calls. It was not run on a local model.

## Limitations

- The cases of one environment differ from each other in three places each (the same as in the large task). An
  agent that compares the case files finds these places without reading the whole file. It must still decide,
  with `RULES.md`, the matrix and the catalog, which of the three is the fault.
- A guess between the three places of each case is correct for all six cases 1 time in 729.
- In `case-1/stag.yaml` the fault is the first entry of `overrides`. In the large file two valid entries of a
  removed bridge instance are in front of it.
