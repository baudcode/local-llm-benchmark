# Find the key that breaks config generation

A generator makes the serving configuration of one environment from YAML files. You cannot run the
generator. This folder has six variants of environment files. In each variant, exactly one key
makes the generator stop with an error. Find that key in each variant and write the answers to
`answers.json` in the root of the work folder.

## Files

| File | Content |
|---|---|
| `RULES.md` | The rules that the generator applies, with all the cases in which generation fails. They are complete for this folder. |
| `config/services.yaml` | The activation matrix: which service runs in which environment. This file is correct. All cases use it. |
| `catalog.yaml` | The deployments of each service. This file is correct. All cases use it. |
| `cases/case-1/` to `cases/case-6/` | One environment file in each folder. |

Each case folder holds one complete environment file. The file name gives the environment:
`stag.yaml` is the file of the environment `stag`, and `sand.yaml` is the file of the environment
`sand`. The generator is run on that one file, together with `config/services.yaml` and
`catalog.yaml`.

## What is true for each case

- Exactly one key of the environment file makes generation fail. If that one key is removed or
  corrected, generation succeeds.
- All other content of the file is valid for the generator. Some of that content looks unusual
  but does not cause an error. `RULES.md` says what causes an error and what does not.

## The answer for one case

The answer is the **key path** of the key that makes generation fail.

A key path is the list of the mapping keys from the top level of the environment file down to the
key, joined with a dot (`.`). Write override keys and application names as they are in the file,
with their `/` and `-` characters. Do not add quotes, brackets or spaces.

Which key to give:

| Kind of error | Key to give | Example of a path |
|---|---|---|
| A key that is not permitted where it is | That key. | `autoscaling_config.some_key` or `overrides.app_v1/Worker.autoscaling_config.some_key` |
| A value with the wrong type or outside its range | The key that holds the value. | `cpu_max_replicas_per_node`, `overrides.Worker.num_replicas` or `env_vars.SOME_NAME` |
| An `overrides` key that addresses no deployment in this environment | The override key. | `overrides.app_v1/Worker` or `overrides.Worker` |
| An `application_env_vars` key that names no application listed in this environment | The application key. | `application_env_vars.app_v1` |

The paths in this table are examples of the syntax only.

## Answers

`answers.json` is one JSON object. Each key is a case id (the folder name) and each value is the
key path as a string. Give an answer for every case.

```json
{
  "case-1": "overrides.app_v1/Worker",
  "case-2": "cpu_max_replicas_per_node"
}
```

The values in this example are not real answers.

## How the answers are checked

Each answer is compared with the key that makes the real generator fail on that file. Spaces at
the start and at the end of an answer are ignored. All other characters must be the same, and the
letter case must be the same. Each case is checked separately, and the task passes only when all
answers are correct.
