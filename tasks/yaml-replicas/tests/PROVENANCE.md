# Provenance of the workspace and of `expected.json`

## Source

The workspace is derived from a private deployment configuration (an activation matrix and two
environment files) and from the private generator that turns it into a serving configuration.
Neither is in this folder, and the generator cannot be run from here.

## What was changed

1. **Names.** Every service module path, application name, instance name and deployment class name
   was replaced with an invented name by a one-to-one mapping. The mapping is not in the benchmark.
   Environment variable names and values, hosts, buckets, queue and topic identifiers, model names,
   resource labels and id numbers were invented. All comments were written again.
2. **Subset.** Five services of the source could not be imported in the local Python environment
   (their dependencies are older there than the generator's own requirements). They were removed
   from the matrix, with their overrides and their environment variable blocks.
3. **Edits that exercise the rules.** These values are not in the source. Each one went through the
   real generator (see below):
   - `traffic_multiplier` is `0.5` in `stag.yaml` and `0.4` in `sand.yaml` (the source has `1.0`).
   - Matrix: `chapterize` is parked in `stag` (`0`), `echo_consumer` is parked in `sand` (`0`),
     `waveform` has `2` and `mastering_desk` has `3` in `stag`, and the instance `mixdown-bridge` is
     listed in `stag` with `2`.
   - `stag.yaml` overrides: the scoped entries for `show_notes_v0/ShowNotes`, `mixdown-bridge/*`,
     `transcribe_v1/TranscriptAssembler` and `mastering_desk_v0/DeskMaster`, and the
     `autoscaling_config` of the bare entry `TranscriptAssembler`.
4. **`catalog.yaml`** is new. It holds the deployments and the declared sizing of each service, as
   the real generator read them from the service code (captured at the point where the generator
   applies the environment to a deployment).

## Ground truth

On 2026-12-04 the real generator was run in strict mode (no tolerated failures) on files that are
byte-for-byte the workspace files, except that the invented module paths, application names and
class names were mapped back to the real ones.

| Environment | Result | Applications | Deployments |
|---|---|---|---|
| `stag` | success | 31 | 50 |
| `sand` | success | 38 | 54 |

`expected.json` is read from that output: the final `num_replicas` and `autoscaling_config` of each
deployment, the list of generated applications, and the generated `runtime_env.env_vars`.

## Check of `RULES.md`

`solution/rules_engine.py` implements `RULES.md` and reads only workspace files. Its result is equal
to the generator output for all 104 deployments (replica count and the three autoscaling values)
and for the environment variables of all 69 applications of the two environments. The oracle
(`solution/apply.sh`) uses that engine and does not read `expected.json`.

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
