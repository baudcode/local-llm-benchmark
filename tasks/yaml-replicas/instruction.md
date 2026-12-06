# Answer questions about a deployment configuration

A generator makes the serving configuration of one environment from the YAML files in this
folder. You cannot run the generator. Read the files, apply the rules, and answer the questions in
`questions.json`. Write the answers to `answers.json` in the root of the work folder.

## Files

| File | Content |
|---|---|
| `RULES.md` | The rules that the generator applies. They are complete for this folder. |
| `config/services.yaml` | The activation matrix: which service runs in which environment, and with how many replicas. |
| `config/envs/stag.yaml`, `config/envs/sand.yaml` | The environment files of the environments `stag` and `sand`. |
| `catalog.yaml` | The deployments of each service and the sizing that each deployment declares for itself. |
| `questions.json` | The questions. |

## Questions

`questions.json` is a list. Each question has these keys:

| Key | Meaning |
|---|---|
| `id` | The id of the question, for example `q01`. |
| `environment` | The environment: `stag` or `sand`. |
| `application` | The application name, as `RULES.md` defines it. |
| `deployment` | The deployment name, or `null` when the question is about the application as a whole. |
| `field` | The fact to give. See the table below. |
| `variable` | Only for the field `env_var`: the name of the environment variable. |
| `question` | The same question as a sentence. |

Each question asks for one fact about the configuration that the generator writes for that
environment. Generation succeeds for both environment files. A question with a deployment always
names a deployment of an application that is listed in that environment.

| `field` | Answer |
|---|---|
| `listed` | `true` if the application is listed in the environment, `false` if it is not. |
| `num_replicas` | The generated `num_replicas` of the deployment: an integer for a fixed replica count, or the string `"auto"` when autoscaling is on. |
| `autoscaling_enabled` | `true` if autoscaling is on for the deployment, `false` if it has a fixed replica count. |
| `min_replicas` | The generated autoscaling `min_replicas` of the deployment, as an integer. `null` if autoscaling is off. |
| `max_replicas` | The generated autoscaling `max_replicas` of the deployment, as an integer. `null` if autoscaling is off. |
| `target_ongoing_requests` | The generated autoscaling `target_ongoing_requests` of the deployment, as an integer. `null` if autoscaling is off. |
| `env_var` | The value of the variable in the generated environment of the application, as a string. `null` if the variable is not set. |

## Answers

`answers.json` is one JSON object. Each key is a question id and each value is the answer.
Give an answer for every question.

```json
{
  "q01": 4,
  "q02": "auto",
  "q03": true,
  "q04": null,
  "q05": "some text"
}
```

The values in this example are not real answers.

## How the answers are checked

Each answer is compared with the value from the real generator. The value and the JSON type must
be the same: `2` is not `"2"`, `true` is not `1`, and `"auto"` is a string. Each question is checked
separately, and the task passes only when all answers are correct.
