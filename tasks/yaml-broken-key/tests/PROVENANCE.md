# Provenance of the cases and of `expected.json`

## Source

The cases are derived from a private deployment configuration and its private generator. Neither
is in this folder, and the generator cannot be run from here. The valid base files (`stag.yaml`,
`sand.yaml`, the matrix and `catalog.yaml`) are the same as in the task `yaml-replicas`; see its
`tests/PROVENANCE.md` for the scrub (invented names, removed services, edits).

## How each case was made

Each case is one valid base environment file plus two edits that are valid for the generator
(near-misses) plus one edit that makes generation fail (the fault).

| Case | File | Fault (expected answer) | Fault class | Near-misses in the same file |
|---|---|---|---|---|
| case-1 | `stag.yaml` | `overrides.scorecard-bridge/QueueWorker` | Scoped override key for an application that is listed in `sand` only. | Unknown top-level key `rollout_window`. Scoped override key for a parked application. |
| case-2 | `sand.yaml` | `application_env_vars.fingerprint_v0` | Scoped environment variables for an application that is not listed in `sand`. | Variables for `tripwire_v0` (listed in `sand`). An override with `num_replicas: auto` and an autoscaling block for a deployment that declares no autoscaling (dropped without an error). |
| case-3 | `stag.yaml` | `application_env_vars.receipt_indexer_v0.QUEUE_MAX_RETRIES` | Wrong type: an integer without quotes as an environment variable value. | An integer in quotes in an autoscaling block (converted). An environment variable with the value `""`. |
| case-4 | `sand.yaml` | `overrides.resample_v0/Resampler.autoscaling_config.look_back_period` | Misspelled key in an autoscaling block (`look_back_period_s`). | Unknown key in an override entry. Unknown key in `cpu_ray_actor_options`. |
| case-5 | `stag.yaml` | `overrides.Resampler.max_ongoing_requests` | Value outside its range (`0`, minimum is 1). | `num_replicas: 0` in an override (parks the deployment). `upscale_delay_s: 0`. |
| case-6 | `sand.yaml` | `overrides.DenseMatcher` | Bare override key for a class whose only application is not listed in `sand`. | `cpu_max_replicas_per_node: 100` (the upper limit). A bare override key for a class that two listed applications share. |

The base files also hold content that looks unusual and is valid, for example
`cpu_max_replicas_per_node: null`, empty-string variables and, in `sand.yaml`, a variable block for a
parked application.

## Ground truth

On 2026-12-04 the real generator was run in strict mode on each case file, with the invented
names mapped back to the real ones (no other change):

| Case | With the fault | Error of the real generator | Without the fault (near-misses only) |
|---|---|---|---|
| case-1 | fails | `overrides [...] match no deployment in this environment` | succeeds, 31 applications |
| case-2 | fails | `application_env_vars [...] match no enabled application in this environment` | succeeds, 38 applications |
| case-3 | fails | validation error at `application_env_vars.<app>.QUEUE_MAX_RETRIES`: "Input should be a valid string" | succeeds, 31 applications |
| case-4 | fails | validation error at `overrides.<key>.autoscaling_config.look_back_period`: "Extra inputs are not permitted" | succeeds, 38 applications |
| case-5 | fails | validation error at `overrides.<key>.max_ongoing_requests`: "Input should be greater than or equal to 1" | succeeds, 31 applications |
| case-6 | fails | `overrides [...] match no deployment in this environment` | succeeds, 38 applications |

The two unmutated base files succeed (31 and 38 applications).

## Check of the validation rules in `RULES.md`

Each statement of section 8 of `RULES.md` was probed against the configuration loader of the real
generator with one-line edits of the valid `stag.yaml`:

- Accepted: `accelerator: gpu`; `cpu_max_replicas_per_node: 100`; `traffic_multiplier: "0.5"` and `1`;
  `health_check_timeout_s: "60"`; an environment variable `""`; `min_replicas: "1"` and `2.0`;
  `min_replicas` larger than `max_replicas`; `downscale_delay_s: 0`; override `num_replicas: 0` and
  `"2"`; override `max_ongoing_requests: "5"`; an unknown key in an override entry, at the top
  level and in `cpu_ray_actor_options`.
- Rejected: `accelerator: a10g`; `cpu_max_replicas_per_node: 0` and `101`; `traffic_multiplier: half`;
  `health_check_timeout_s: 60.5`; an environment variable `7`, `true`, `1.5` or empty (null);
  `min_replicas: one` and `1.5`; `downscale_delay_s: -1`; an unknown key in the environment-wide
  autoscaling block; override `num_replicas: automatic`; override `max_ongoing_requests: 0`;
  `memory: lots` in `cpu_ray_actor_options`.

`solution/rules_engine.py` implements `RULES.md`, reads only workspace files, and returns the expected
path for each case and no fault for each near-miss-only file. The oracle uses it and does not read
`expected.json`.

## Limitation

The cases of one environment differ from each other in three places each. An agent that compares
the case files finds these places without reading the whole file. It must still decide, with
`RULES.md`, the matrix and the catalog, which of the three is the fault.
