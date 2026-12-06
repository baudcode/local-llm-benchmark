# How the deployment configuration is resolved

A generator reads the files in this folder and writes one serving configuration for one
environment. This document states the rules that the generator applies. You cannot run the
generator here; the rules are complete for everything in this folder.

## 1. The files

| File | Content |
|---|---|
| `config/services.yaml` | The activation matrix: which service runs in which environment, and with how many replicas. |
| `<env>.yaml` | One environment file. The file name without `.yaml` is the environment name (`stag`, `sand`). The task instruction says where the environment files are. |
| `catalog.yaml` | What each service declares for itself: its deployments and their own sizing. The generator reads this from the service code; here it is written out. |

The generator is run for one environment file. The environment name selects one column of the matrix.
The matrix also has columns for other environments (for example `sand-perf` and `prod`). Their
environment files are not in this folder, and those columns have no effect on `stag` or `sand`.

Comments in the YAML files are notes of the people who edit the files. The generator does not read
them. A comment can be out of date or wrong. Only the rules of this document decide.

## 2. Applications and deployments

Each entry of `services:` in the matrix makes one **application** in each environment where it is listed.

- The entry `name` is a module path with the form `<package>.services.<service>.<version>.deployment`.
- The application name is `<service>_<version>`, for example `transcribe_v1`.
- If the entry has an `instance_name`, the application name is the `instance_name` and nothing else.
  The same module can be in the matrix more than one time with different instance names. Each
  entry is a separate application.

An application has one or more **deployments**. They are the deployments that `catalog.yaml` gives
for the module of the entry. A deployment name is a class name. Two applications can have a
deployment with the same name (for example two versions of one service that share a class).

For each deployment, `catalog.yaml` gives one of these two forms:

- `num_replicas: auto` and an `autoscaling_config` with `min_replicas`, `max_replicas` and
  `target_ongoing_requests`. The deployment declares autoscaling.
- `num_replicas: <integer>` and `autoscaling_config: null`. The deployment declares a fixed
  replica count and no autoscaling.

`catalog.yaml` also gives `gpu` and `max_ongoing_requests` for each deployment. These two values
do not change a replica count, an autoscaling value, or the validity of an environment file.

## 3. The matrix values

`envs` of a matrix entry maps an environment name to a value.

| Value | Meaning |
|---|---|
| a positive integer `N` | Listed. Each deployment of the application gets the fixed replica count `N`. Autoscaling is off. |
| `auto` | Listed. Each deployment uses its own declared sizing (section 6). |
| `0` | Listed and **parked**: built, but idle (section 6). |
| the environment name is absent | **Not listed**. The application does not exist in that environment. |

Absent and `0` are different. A parked application is listed: it is built, `overrides` keys can
address its deployments, and `application_env_vars` can name it. An application that is not listed
cannot be addressed at all.

## 4. Keys of an environment file

| Key | Type | Meaning |
|---|---|---|
| `traffic_multiplier` | number, default `1.0` | Scales the sizing that a service declares for itself (section 6). |
| `health_check_timeout_s` | integer | Health check timeout of all deployments. |
| `accelerator` | one of `V100`, `A10G`, `L4`, `L40S`, `A100`, `H100`, `RTX_5070_TI`, `RTX_4090`, `RTX_3090`, `A100-40G`, `A100-80G`, `C5_XLARGE`, `cpu`, `gpu` (the letter case matters) | Changes CPU, GPU and memory sizing only. It never changes a replica count or an autoscaling value. |
| `ray_image_tag` | string | Used by a different tool. No effect on generation. |
| `cpu_max_replicas_per_node` | `null`, or an integer from 1 to 100 | Per-node limit for CPU deployments. No effect on replica counts. |
| `cpu_ray_actor_options`, `ray_actor_options` | mapping with `num_cpus` (number), `num_gpus` (number), `memory` (integer), `resources` (mapping), `runtime_env` (mapping), `accelerator_type` (string) | Resource defaults. No effect on replica counts. |
| `autoscaling_config` | autoscaling block (section 4.1) | Environment-wide autoscaling values (section 6). |
| `env_vars` | mapping of name to string | Environment variables of all applications (section 7). |
| `application_env_vars` | mapping of application name to a mapping of name to string | Environment variables of one application (section 7). |
| `overrides` | mapping of override key to override entry (section 5) | Exceptions for single deployments. |

### 4.1 Autoscaling block

An autoscaling block is the value of an `autoscaling_config` key, in the environment file itself or
in an override entry. Its permitted keys are:

`target_ongoing_requests` (integer), `min_replicas` (integer), `max_replicas` (integer),
`replicas` (integer or string), `metrics_interval_s` (integer), `look_back_period_s` (integer),
`upscale_delay_s` (number, 0 or more), `downscale_delay_s` (number, 0 or more), `policy` (mapping).

Only `target_ongoing_requests`, `min_replicas` and `max_replicas` are used for the replica rules of
section 6. A block does not have to give all keys. A key that the block does not give is not set
by that block.

## 5. Overrides

Each key of `overrides` addresses deployments in one of two ways:

- A **bare** key is a deployment name, for example `TranscriptAssembler`. It applies to the
  deployment with that name in **every** listed application that has one.
- A **scoped** key is `<application name>/<deployment name>`, for example
  `transcribe_v1/TranscriptAssembler`. It applies to that deployment of that one application.

An override entry can have these keys: `num_replicas` (an integer, or `auto`), `autoscaling_config`
(an autoscaling block), `ray_actor_options` (a mapping), `max_ongoing_requests` (an integer, 1 or
more).

The **effective entry** for one deployment `D` of one application `A` is made in this way:

1. Start with the bare entry for `D`, if there is one.
2. Put the scoped entry for `A/D` on top, if there is one. A key of the scoped entry replaces the
   same key of the bare entry. For `autoscaling_config` and `ray_actor_options` the two mappings are
   merged key by key: the scoped value is used for a key that both give, and a key that only the
   bare entry gives is kept.

Example:

```yaml
overrides:
  Worker:
    autoscaling_config: {min_replicas: 1, max_replicas: 8}
  app_v1/Worker:
    autoscaling_config: {min_replicas: 4}
```

For `Worker` in `app_v1` the effective `autoscaling_config` is `{min_replicas: 4, max_replicas: 8}`.
For `Worker` in each other application it is `{min_replicas: 1, max_replicas: 8}`.

## 6. Replica count and autoscaling of one deployment

Do these steps for one deployment `D` of one listed application `A` in one environment.

**Step 1.** Make the effective override entry (section 5).

**Step 2.** Find the requested replica value `R`:

- If the effective entry has `num_replicas`, `R` is that value.
- If not, `R` is the matrix value of the application for this environment.

Thus an override `num_replicas` has priority over the matrix value, in both directions.

**Step 3.** Use the first case that applies:

- **`R` is a positive integer.** The result is the fixed count `num_replicas: R`. Autoscaling is off.
  All autoscaling values (declared, environment-wide and from overrides) are discarded for `D`.
- **`R` is `auto` and `D` declares autoscaling.** Autoscaling is on. Go to step 4.
- **`R` is `auto` and `D` declares no autoscaling.** The result is the fixed `num_replicas` that `D`
  declares in `catalog.yaml`. Autoscaling is off. The environment-wide `autoscaling_config` and an
  `autoscaling_config` of the override entry are dropped without an error. The matrix value is not
  used in this case. This is also true when the matrix value is an integer and an override sets
  `num_replicas: auto`: the result is the count that `D` declares, not the matrix integer.
- **`R` is `0` (parked).** Autoscaling is on. Go to step 4. If `D` declares no autoscaling, use
  `{target_ongoing_requests: 1, min_replicas: 0, max_replicas: 1}` as its declared block.

**Step 4.** Compute the three autoscaling values. Let `m` be the `traffic_multiplier`, and let
`ceil` round up to the next integer. Use exact arithmetic (for example `13 x 0.4 = 5.2`, `ceil` gives 6).

1. Start from the block that `D` declares:
   - `target_ongoing_requests = max(1, ceil(declared target_ongoing_requests x m))`
   - `min_replicas = 0` if the declared `min_replicas` is 0, else `max(1, ceil(declared min_replicas x m))`
   - `max_replicas = max(1, ceil(declared max_replicas x m))`
2. Then replace each key that the environment-wide `autoscaling_config` gives.
3. Then replace each key that the `autoscaling_config` of the effective override entry gives.
4. Then, if `D` is parked, set `min_replicas` to `0`.

A value from step 4.2 or 4.3 is used as it is written. The multiplier applies only to the declared
values of step 4.1.

The generated deployment has `num_replicas: auto` and the three values.

The generator does not compare `min_replicas` with `max_replicas`.

## 7. Environment variables of an application

The environment of an application is built from three sources. A later source replaces the value
of an earlier source for the same name:

1. `env_vars` of the environment file.
2. `runtime_env.env_vars` of the matrix entry.
3. `application_env_vars.<application name>` of the environment file.

All values are strings. `runtime_env.env_vars` inside `cpu_ray_actor_options` is a different thing
(a resource default) and is not part of this list.

## 8. When generation fails

Generation stops with an error in the cases of 8.1 to 8.3. In all other cases it succeeds.

### 8.1 A key that reaches nothing

- An `overrides` key must address at least one deployment of an application that is listed in
  this environment. A bare key must be the name of a deployment of at least one listed application.
  A scoped key must name a listed application and a deployment of that application. If not,
  generation fails.
- An `application_env_vars` key must be the name of an application that is listed in this
  environment. If not, generation fails.

Parked applications and applications with a fixed count are listed. For an application with an
`instance_name`, only the instance name is its name.

### 8.2 A key that is not permitted

Inside an autoscaling block (section 4.1) a key that is not in the permitted list makes generation
fail. This is the only place where an unknown key is an error.

Unknown keys are ignored without an error in these places: at the top level of the environment
file, in an override entry, and in `cpu_ray_actor_options`, `ray_actor_options` and the
`ray_actor_options` of an override entry.

### 8.3 A value with the wrong type or outside its range

The rows `string`, `integer` and `number` apply to every key that has that type in sections 4, 4.1
and 5. A key that expects a mapping does not accept a value that is not a mapping.

| Expected | Accepted | Not accepted |
|---|---|---|
| string (each environment variable value, `ray_image_tag`) | A YAML string, with or without quotes: `staging`, `"600"`, `"true"`, `""`. | A YAML integer, number or boolean without quotes (`600`, `1.5`, `true`), and an empty value (`null`). |
| integer | A YAML integer. A string of digits in quotes (`"2"`) is converted. A number with no fractional part (`2.0`) is converted. | A number with a fractional part (`1.5`), other strings (`two`). |
| number | A YAML integer or number. A numeric string in quotes (`"0.5"`) is converted. | Other strings. |
| `num_replicas` of an override | An integer (`0` is permitted and parks the deployment) or `auto`. | Other strings. |
| `max_ongoing_requests` of an override | An integer, 1 or more. | `0` and negative values. |
| `upscale_delay_s`, `downscale_delay_s` | A number, `0` or more. | Negative values. |
| `cpu_max_replicas_per_node` | `null`, or an integer from 1 to 100. | `0`, and values above 100. |
| `accelerator` | One of the values of section 4, with the same letter case. | Any other value. |

## 9. Key paths

A key path names one key of an environment file. It is the list of the mapping keys from the top
level down to the key, joined with a dot. Override keys and application names are used as they are
written, with their `/` and `-` characters.

| Key | Path |
|---|---|
| The top-level key `accelerator` | `accelerator` |
| The key `min_replicas` of the environment-wide autoscaling block | `autoscaling_config.min_replicas` |
| The override key `app_v1/Worker` | `overrides.app_v1/Worker` |
| The key `max_replicas` in the autoscaling block of that override | `overrides.app_v1/Worker.autoscaling_config.max_replicas` |
| The block of the application `my-instance` in `application_env_vars` | `application_env_vars.my-instance` |
| The variable `QUEUE_URL` of that application | `application_env_vars.my-instance.QUEUE_URL` |

## 10. Worked example

Environment file `trial.yaml`:

```yaml
traffic_multiplier: 0.25
autoscaling_config:
  min_replicas: 2
overrides:
  Worker:
    autoscaling_config: {max_replicas: 9}
```

Matrix entries, with the declared sizing from the catalog in the comments:

```yaml
- name: pkg.services.alpha.v0.deployment   # Worker: autoscaling {min 4, max 30, target 8}
  envs: {trial: auto}
- name: pkg.services.beta.v2.deployment    # Worker: autoscaling {min 4, max 30, target 8}; Page: fixed 1
  envs: {trial: 3}
- name: pkg.services.gamma.v0.deployment   # Page: fixed 1
  envs: {trial: 0}
```

- `alpha_v0/Worker`: `R` is `auto`, and autoscaling is declared. Declared values give target
  `ceil(8 x 0.25) = 2`, min `ceil(4 x 0.25) = 1`, max `ceil(30 x 0.25) = 8`. The environment sets
  min to 2. The override sets max to 9. Result: `num_replicas: auto`, min 2, max 9, target 2.
- `beta_v2/Worker` and `beta_v2/Page`: `R` is 3. Result: fixed count 3, autoscaling off. The
  override entry `Worker` is still valid, because the key reaches deployments.
- `gamma_v0/Page`: `R` is 0, parked, no autoscaling declared. Start from target 1, min 0, max 1.
  The environment sets min to 2, then parking sets min to 0. Result: `num_replicas: auto`, min 0,
  max 1, target 1.
- An entry with `envs: {other: auto}` is not listed in `trial`. An `overrides` key or an
  `application_env_vars` key for it makes generation of `trial` fail.
