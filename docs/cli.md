# `llm-bench` command line

`llm-bench` checks and grades benchmark tasks, and it lets an agent do them with a model. For the task format and the run rules, see the [README](../README.md).

## Install

The package uses the standard library only (Python 3.11 or later). You can run it in two ways:

```sh
python3 -m llm_bench <command>      # from the folder local-llm-benchmarks, no install
llm-bench <command>                 # from any folder, after the install
```

To install the short command:

```sh
uv tool install --editable .
```

The install must be editable, because the package reads `tasks/` and `models.toml` from the folder above it.

## Commands

| Command | Function | Uses the model |
|---|---|---|
| [`list`](#list) | Show each task | no |
| [`models`](#models) | Show each model and agent of `models.toml` | no |
| [`setup`](#set-up-a-deployed-model) | Register a deployed Responses endpoint | no |
| [`check`](#check) | Prove that a task is correct | no |
| [`prepare`](#prepare) | Copy the start files of a task to a work folder | no |
| [`grade`](#grade) | Grade a finished work folder | no |
| [`context`](#context) | Measure the context need of each task | tokenizer; one short request for `codex` |
| [`run`](#run) | Let an agent do tasks with a model | yes |
| [`run --config`](#saved-experiments) | Run a saved experiment | yes |
| [`publish`](#saved-experiments) | Generate result pages and the leaderboard | no |
| [`report`](#report) | Write the result table of a model | no |
| [`clean`](#clean) | Delete the work folders of earlier runs | no |

Each command has `-h` / `--help`.

A `<task>` argument is a folder name in `tasks/`. The commands `check` and `run` also accept `all` and a comma-separated list, for example `nan-fix,yaml-replicas-small`.

### `list`

```sh
llm-bench list
```

Prints one line for each task: id, topic, `human_minutes` and title.

```
duckdb-coco-query                  sql              20 min  DuckDB query: images that hold every class of a set, ...
flutter-bootstrap                  flutter-setup    10 min  Create a Flutter app from an empty folder and make it build and run its tests
```

### `models`

```sh
llm-bench models
```

Prints the models and the agents that `models.toml` defines. Use it to see the names that `--model` and `--agent` accept.

```
model tsundere-12b                 agent codex      context from the server  http://127.0.0.1:8082/v1
agent builtin                      kind  builtin
agent codex                        kind  codex      /Users/.../bin/codex
```

### `check`

```sh
llm-bench check <task | list | all>
```

Proves each task in a temporary folder:

1. It grades the start state. This must fail.
2. It applies `solution/apply.sh` and grades again. This must pass.

Output is one line for each task. For a broken task, the grader results follow as JSON.

```
yaml-replicas: null=fail oracle=pass -> OK
```

Exit code: 0 when all available tasks are `OK`, 1 when one or more are `BROKEN`. Tasks with `skip_reason` are reported as `SKIPPED` without executing the grader or oracle.

A model run counts only for a task that prints `OK`. The first check of a task with a `uv` project in `tests/` also builds the grader environment, which `run` needs.

### `prepare`

```sh
llm-bench prepare <task> <workdir>
```

Copies `workspace/` to `<workdir>` and writes the instruction to `<workdir>/INSTRUCTION.md`. The command makes the folder if it does not exist. It stops with an error if the folder is not empty.

Use `prepare` and `grade` to test an agent that the harness does not start, or to do a task by hand.

### `grade`

```sh
llm-bench grade <task> <workdir>
```

Runs the hidden grader of the task on a work folder and prints the result as JSON:

```json
{
 "task": "zz-trial-b-overfit",
 "passed": false,
 "exit_code": 1,
 "checks": {"valid_json": false, "run_1.overfit": false},
 "log_tail": "cannot read answer.json: ..."
}
```

`passed` is true when the grader exit code is 0 and all checks are true. `exit_code` 124 means that the grader reached `grade_timeout_s`. The harness then stops the grader and all the processes that it started.

The grader gets a minimal environment, not the environment of your shell. See the task rules in the [README](../README.md#task-format).

Exit code: 0 for a pass, 1 for a fail.

### `context`

```sh
llm-bench context --model <name> [--agent <name>] [--context-tokens N]
llm-bench context --endpoint <url> --model-id <served-id> --context-tokens N
```

| Option | Default | Description |
|---|---|---|
| `--model` | necessary with a configured model, `direct` with `--endpoint` | Configured model name or one-off results alias |
| `--agent` | model's configured agent, or `codex` with `--endpoint` | Agent name |
| `--context-tokens` | model or catalog default, 32768 with `--endpoint` | Override managed context or declare the endpoint's configured context |

`context` accepts the same one-off endpoint options as [`run`](#run).

Measures the context that each task needs with this model and this agent. The formula below uses the default reply limit. If the profile sets `max_reply_tokens`, the calculation uses that value.

```
Needed = agent overhead + instruction + context files + 4,000 work reserve + 8,192 for one reply + 2,500 margin
```

- The tokenizer of the endpoint counts the tokens (llama.cpp route `/tokenize`). If the endpoint has no tokenizer, the command estimates 3 characters for each token and says so.
- The agent overhead is the input that the agent sends before the task. For `builtin`, the tokenizer counts it. For `codex`, the command measures it with one short Codex request.

The command writes the Markdown table `runs/<model>/CONTEXT.md` (`CONTEXT-<agent>.md` for an agent that is not `builtin`).

In a terminal, it prints a table with colors:

- The bar shows the share of the context: green below 80%, yellow from 80% to 100%, red above 100%.
- A line marks the context limit, between the tasks that fit and the tasks that do not.
- A narrow terminal gets fewer columns (Workspace text goes first, then Instruction, then Context files).

A pipe or a file gets the Markdown text. See [Environment variables](#environment-variables) to change this.

### `run`

```sh
llm-bench run <task | list | all> --model <name> [--model <name> ...] [--agent <name>] [--context-tokens N] [--runs N] [--time-factor F] [--max-minutes N] [--tokens-per-minute N] [--max-steps N] [-q]
llm-bench run <task | list | all> --endpoint <url> --model-id <served-id> --context-tokens N
```

| Option | Default | Description |
|---|---|---|
| `--model` | necessary with configured models, `direct` with `--endpoint` | Repeat to queue configured models. With `--endpoint`, one alias names the results directory |
| `--endpoint`, `--base-url` | none | Use a running Responses API for this batch. Accepts a base URL or full `/responses` URL |
| `--model-id` | the alias with `--endpoint` | Model ID sent to the endpoint |
| `--api-key-env` | none | Name of the environment variable holding the endpoint's bearer token |
| `--agent` | model's configured agent, or `codex` with `--endpoint` | Agent name |
| `--context-tokens` | model or catalog default, 32768 with `--endpoint` | Override managed context or declare the endpoint's configured context |
| `--runs` | 1 | Number of runs of each task |
| `--time-factor` | 1 | Time limit of a task: its `human_minutes` (or `agent_minutes`) times this factor, at least 10 min. See [Budget of a run](#budget-of-a-run) |
| `--max-minutes` | none | The same time limit for each task, in place of the task time. Turns the default token limit off |
| `--tokens-per-minute` | 100,000 with task times, off with `--max-minutes` | Token limit (prompt + completion) for each minute of the time limit; 0 turns it off. `codex` ignores it |
| `--max-steps` | none with task times, 80 with `--max-minutes` | Maximum number of model replies in one run; 0 turns it off. `codex` ignores it |
| `-q`, `--quiet` | off | Show only the header, problems, the result of each run and the summary |

One-off endpoints write the usual reports and transcripts. Use `setup` to save a reusable model profile.

Sequence:

1. **Context size.** Managed llama.cpp verifies its configured size against the server. External endpoints use their model definition or the server's reported context.
2. **Preflight.** The agent must get a tool call from the endpoint, the sandbox must permit writes to a work folder, and the Python environment of each task must exist. With a problem, no run starts.
3. **For each task:** if it has a `skip_reason` or needs more context than the model has, the runner records a skip. For other tasks, the agent works in a new folder and the grader grades the result.
4. **Stop rule.** The command stops after two INVALID runs in a row.

#### Budget of a run

Each task gets a time budget that scales with the work it needs, as in Terminal-Bench (a time limit for each task) and the token-budget studies of METR and the UK AI Security Institute. A run has no reply limit by default.

- **Time limit:** `human_minutes × time_factor`, at least 10 min. A task can set `agent_minutes` in `task.toml` to use in place of `human_minutes`. With a factor of 1, `rust-rgb-to-bgr` gets 15 min and `rust-rotate-parity` 90 min. The time does not include grading.
- **Token limit (`builtin` only):** 100,000 prompt and completion tokens for each minute of the time limit. The agent checks accumulated usage before each request, so a run can go over the limit by one request when usage is fully reported. The final reply can still execute tools and finish. If the endpoint omits either token count, the agent warns once and counts the usage it received.
- **Budget warning (`builtin` only):** one message to the model when the larger of 3 min and 15 % of the time is left, when 15 % of the tokens or less than two of the largest prompts are left, or when 10 replies are left.
- **Digest:** with task times, the time limit of each task is in the batch digest. A change of `human_minutes` or `agent_minutes` makes a new batch that `publish` does not mix with the old one.
- **Fixed budget:** `--max-minutes` (or `max_minutes` in a config) gives each task the same time, as before. For the built-in agent, the reply limit is then 80 unless `--max-steps` sets it (0 turns it off), and the token limit is off unless `--tokens-per-minute` sets it. Published fixed-budget digests remain valid.

The time limit includes the speed of the endpoint and the hardware. Compare results that used the same hardware, and write the hardware in the description of a config.

The built-in agent requests streamed Chat Completions or Responses replies. Excerpts of reasoning and output deltas supplied by the endpoint appear as progress notes. The complete deltas are written incrementally to the transcript, including partial replies. `--quiet` suppresses the progress notes. The 15-minute socket timeout is an inactivity limit; an active stream can continue until the time limit of the run expires. A task deadline reached during generation stops the request with `time_limit`. Completed replies count toward `--max-steps`, and the grader receives the workspace as it stands at the deadline. Endpoints that return ordinary JSON are also supported.

Output. Each line appears immediately, so you can see where the run is:

```
llm-bench run · model tsundere-12b · agent builtin v7 · context 32,768 tokens
2 runs · limits for each run: human time × 1 (at least 10 min), 100,000 tokens per minute, no reply limit

▸ Preflight
  endpoint       http://127.0.0.1:8082/v1
  agent check    one request with the agent builtin; the model must answer with a tool call
  ✔ agent and endpoint (1.9 s)
  ✔ agent overhead: 598 tokens
  sandbox check  write test and task Python for 2 tasks in ~/.cache/local-llm-bench/preflight
  ✔ sandbox and task Python: 2 tasks

▸ [1/2] nan-fix · training-debug
  context        needs 19,156 of 32,768 tokens (58%)
  work folder    ~/.cache/local-llm-bench/tsundere-12b/nan-fix/20261205-150102/work
  transcript     runs/tsundere-12b/nan-fix-20261205-150102.jsonl
  python         tasks/nan-fix/tests/.venv
  answer files   none; the task changes files that exist
  00:00  · agent builtin started
  00:03  $ cat INSTRUCTION.md  reply 1 · prompt 650 tokens
         ↳ exit 0 · 0.1 s
  00:09  $ python clf_cosine.py  reply 2 · prompt 1,720 tokens
         ↳ exit 1 · ValueError: loss is nan · 4.2 s
  00:15  edit clf_cosine.py  reply 3 · prompt 2,310 tokens
         ↳ edited clf_cosine.py · 0.0 s
  ...
  07:40  · agent stopped: finish · 31 replies · 402,118 prompt tokens · 9,455 completion tokens · 460 s
  07:40  · grading with tests/grade.sh, limit 600 s
  07:52  · checks that did not pass: mlp_momentum
  ✘ nan-fix: fail  checks 2/3  steps 31  460 s  stop=finish

▸ [2/2] yaml-replicas · config
  context        needs 35,602 of 32,768 tokens (109%)
  – yaml-replicas: SKIPPED (needs 35,602 tokens, the model has 32,768)

passed 0 of 1 valid runs, 0 not valid, results in runs/tsundere-12b/RESULTS.md
```

The paths in the real output are absolute. The parts of the output:

| Part | Content |
|---|---|
| Header | Model, agent and its version, context size, number of runs, limits |
| Preflight | The endpoint, the agent check with its time, the agent overhead, the sandbox check. A problem shows as a red `✘` line |
| Task header | Position in the batch, task id and topic |
| Setup lines | Context need, work folder, transcript, Python environment of the task, answer files |
| Action lines | Time since the task started (`mm:ss`), then the action: `$ <command>`, `write <file>`, `edit <file>`, `finish`. A long command is cut to the terminal width |
| Result lines `↳` | Exit code or tool result, and the time that the action took. A failed action is red and shows the last output line |
| Note lines `·` | Agent start and stop, messages of the agent, warnings (yellow), grading |
| Result | `✔` PASS, `✘` fail, `!` INVALID, `–` SKIPPED, with the same text as before |

Differences between the agents:

- `builtin` shows the reply number and the prompt size of each reply.
- `codex` shows each command when Codex starts it, the messages of Codex, the path of its home folder, and the token counts at the end of each turn. Codex does not report the tokens of each reply while it runs.

With `--quiet`, the output is the header, problems, one result line for each run and the summary.

The colors follow the same rules as the `context` table: see [Environment variables](#environment-variables).

Results of one run:

| Result | Meaning |
|---|---|
| `PASS` | The grader exit code is 0 and all checks are true |
| `fail` | The run is valid, but the grader did not pass |
| `INVALID (<reason>)` | The run does not measure the model. It is not in the totals |
| `SKIPPED (<reason>)` | The task is unavailable or exceeds the model's context. Availability skips are excluded from the leaderboard score |

A run is INVALID when the endpoint returned errors, the agent program stopped with an error, the model gave no reply, the prompt reached 95% of the context, or the grader reached its time limit.

Values of `stop=`:

| Value | Meaning | Agent |
|---|---|---|
| `finish` | The agent said that the task is complete | all |
| `time_limit` | The time limit of the task was reached | all |
| `token_limit` | The token limit of the task was reached | `builtin` |
| `max_steps` | `--max-steps` was reached | `builtin` |
| `no_tool_calls` | Three replies in a row had no tool call | `builtin` |
| `api_error` | The endpoint returned errors, or gave no reply | all |
| `agent_error` | The agent program stopped with an error | `codex` |

Exit code: 0 when the batch is complete (also when tasks fail), 2 when the preflight failed or the stop rule stopped the batch.

With multiple `--model` flags, a setup, startup, or preflight failure stops that model's batch. The remaining models still run. The final summary lists incomplete batches and the command exits with 2 if any batch was incomplete.

Do not start two `run` commands for the same local server at the same time. The server divides its speed between them, and the time limit then changes the results.

### Saved experiments

```sh
llm-bench run --config config/<config_name>.toml
llm-bench publish --config config/<config_name>.toml [--batch <stamp>]
```

A saved experiment contains one `[models.<config_name>]` definition and a `[run]` table. Use `tasks` for a comma-separated list of task IDs, `runs` for attempts per task, `time_factor`, `max_minutes`, `tokens_per_minute` and `max_steps` for the [budget of a run](#budget-of-a-run). Use an explicit task list to keep the workload fixed when new tasks are added. Set `agent_version` to make `run` stop when a different version of the agent program is installed, and to make `publish` refuse runs of a different version. To reproduce a version-pinned result, run it from the harness revision with the agent version recorded in the config. See the [reference config](../config/sol-6-2-codex-2026-12-05.toml).

`run --config` appends to `runs/<config_name>/results.jsonl`. Each `run` command is one batch. Each record stores the start stamp of its batch (`batch`), the limits of the run, and `config_digest`: a hash of the settings that change the results. These are the model ID, the endpoint, the context size, the reasoning level, the agent kind, the task list, the number of runs and the limits the agent uses. The description and `agent_version` are not in the hash.

`publish --config` writes `docs/results/<config_name>.md` from one batch and rebuilds [the leaderboard](leaderboard.md). It uses the newest batch whose digest agrees with the config, so earlier batches and runs with other settings do not change the page. `--batch <stamp>` selects an earlier batch with the same digest. If no batch agrees with the config, `publish` stops with an error: run the config again. A batch that stopped early shows its missing tasks as `not run`, and they count as 0 in the score. Run `publish` on its own to rebuild the leaderboard from existing result pages.

A result file that has only records from before the batch fields existed is published as one batch. Its page and its leaderboard row say that the limits are not verified.

The result page shows the agent overhead of the batch: the tokens that the agent sends before the task. The path of the agent program is specific to a machine and comes from `models.toml`, so this number shows when the program was not the same. For example, a wrapper that adds tools has a larger overhead.

### `report`

```sh
llm-bench report --model <name>
```

Reads `runs/<model>/results.jsonl`, writes `runs/<model>/RESULTS.md` again and prints its path. `run` does this after each task, so you need `report` only after you changed the records or the code.

The table has one row for each run, with the agent and its version. Runs in progress, SKIPPED tasks and tasks with no run have a row too. The totals and the topic table have separate rows for each agent.

### `clean`

```sh
llm-bench clean [--model <name>] [--yes]
```

| Option | Default | Description |
|---|---|---|
| `--model` | all | Clean only `~/.cache/local-llm-bench/<name>`. The name is a folder name, so it can be a model that is not in `models.toml` now |
| `--yes` | off | Delete. Without it, the command only shows each entry, its size and the total |

Work folders stay after a run, and they can use many GB. `clean` deletes the entries in `~/.cache/local-llm-bench` (the work folders, the Codex homes and the preflight folder). It keeps the transcripts and the results in `runs/`, and the grader environments in `tasks/*/tests/.venv`. After `clean`, the `workdir` of an old run record points to a folder that does not exist.

Do not use `clean` while `run` works: it deletes the work folder of the current run.

```
   12.8 GB  /Users/<you>/.cache/local-llm-bench/tsundere-12b
   12.9 GB  total. Nothing was deleted. Add --yes to delete.
```

## Definition file `models.toml`

`--model` and `--agent` are names from `models.toml` in the benchmark folder.

```toml
[models.tsundere-12b]
base_url = "http://127.0.0.1:8082/v1"

[models.hosted-example]
base_url = "https://gateway.example/v1"
model_id = "vendor/model-name"
api_key_env = "OPENAI_API_KEY"
context_tokens = 200000
agent = "codex"

[agents.codex]
kind = "codex"
command = "~/path/to/codex"
```

Keys of `[models.<name>]`:

| Key | Necessary | Default | Description |
|---|---|---|---|
| `base_url` | yes, or `codex_login` or `build` | | OpenAI-compatible endpoint, with `/v1` |
| `build` | no | none | Name of a managed llama.cpp build. See [Managed remote llama.cpp](#managed-remote-llamacpp) |
| `codex_login` | no | none | Codex home with a ChatGPT login, for example `~/.codex`. It takes the place of `base_url`. See [Models of a Codex subscription](#models-of-a-codex-subscription) |
| `model_id` | no | the table name | Model name that the endpoint gets |
| `api_key_env` | no | none | Environment variable that holds the API key. It is sent as a Bearer token |
| `context_tokens` | no | catalog default for managed models, otherwise ask the server | Sets the context for managed llama.cpp or declares the size of an external endpoint |
| `max_reply_tokens` | no | 8192 | Positive integer limiting each reply from the built-in agent. The harness reserves this many tokens when checking available context. The [Verilog CORDIC configuration](../config/verilog-cordic.toml) uses 32768. |
| `agent` | no | `builtin` | Agent that `run` and `context` use without `--agent` |
| `reasoning_effort` | no | the default of the model | Reasoning level, for example `low` or `high`. `codex` gets it as `model_reasoning_effort`; `builtin` sends it as `reasoning_effort` in each request. The permitted values are those of the model |

Keys of `[agents.<name>]`:

| Key | Necessary | Default | Description |
|---|---|---|---|
| `kind` | no | the table name | `builtin` or `codex` |
| `command` | no | `codex` on `PATH` | Path of the Codex program; `~` is permitted. Only for the kind `codex` |

The agents `builtin` and `codex` exist without a table. Set `command` to the Codex program itself: a wrapper on `PATH` can add tools and thus change the agent.

The table name of a model is also its folder name in `runs/`. To compare two reasoning levels of one model, make one table for each level, for example `[models.sol-low]` and `[models.sol-high]` with the same `model_id`. Each result record stores the `reasoning_effort` of its run. A key that the format does not have is an error, so a typing mistake cannot go through silently.

## Managed remote llama.cpp

The catalog defaults to Codex on a macOS or Linux controller. The harness uses SSH to build or reuse llama.cpp and manage the server for the batch. The hardware template configures Codex to connect directly to the inference host on the LAN.

On the Linux inference host, enable key-based SSH authentication and install Bash 4.3+, GNU `timeout`, `flock`, Git, CMake, and a C++ toolchain. Enable SSH TCP forwarding if you use the tunnel. Install the SDK for the chosen GPU backend. For the portable profiles that download weights from Hugging Face, the pinned recipe enables HTTPS with OpenSSL, so the build also needs its development headers.

### Run the catalog on your hardware

Copy the [hardware template](../hardware.example.toml) to `hardware.local.toml` beside `models.toml`, then edit the LAN IP, SSH destination, and backend.

```sh
test -e hardware.local.toml || cp hardware.example.toml hardware.local.toml
```

`models.toml` holds the shared model definitions, pinned builds, and benchmark defaults. The Git-ignored `hardware.local.toml` holds the default remote name and each machine's connection, model directory, and build backend. You can also override the shared context there.

```toml
[llama_defaults]
remote = "gpu-pc"
context_tokens = 32768

[remotes.gpu-pc]
ssh = "user@192.168.1.50" # or an alias in ~/.ssh/config
direct_host = "192.168.1.50"
port = 8080              # a free server port on the inference machine
models_dir = "~/models"
cmake_args = ["-DGGML_CUDA=ON"]
```

To connect directly, set `direct_host` to an IP assigned to the inference host. The server binds to that IP and the controller calls it on `port`. The `ssh` destination can still be an alias, and SSH handles build, startup, and shutdown. Direct mode exposes an unauthenticated HTTP endpoint on that interface. Use a trusted LAN and allow the controller through the host firewall. Omit `direct_host` or set it to an empty string to use the SSH tunnel.

Set `cmake_args = []` for a CPU-only build or `cmake_args = ["-DGGML_VULKAN=ON"]` for Vulkan with its SDK installed. Optional `args` under `[remotes.gpu-pc]` can set hardware-specific server flags such as `["--n-gpu-layers", "auto"]`. Portable models use the default remote in your local file. The reference `tsundere-12b-managed` profile uses the optional `workstation` remote and needs the original Docker launcher and runtime. [llama.cpp build options](https://github.com/ggml-org/llama.cpp/blob/b12977/docs/build.md)

From the controller, check noninteractive SSH and the host tools using the destination you configured. If the host is new, connect interactively first to verify its host key.

```sh
ssh -o BatchMode=yes user@192.168.1.50 'bash --version && command -v git cmake c++ timeout flock'
python3 -m llm_bench models
```

The `models` command lists profiles before hardware is configured. Running a managed profile requires its remote. External API and Codex login profiles can run without a hardware file.

Run one smoke task first. Run `check all` once to verify the tasks and prepare their grading environments.

```sh
python3 -m llm_bench check rust-rgb-to-bgr
python3 -m llm_bench run rust-rgb-to-bgr --model tsundere-12b-portable --runs 1
python3 -m llm_bench check all
```

Tsundere, Inkling and TML download their weights on the inference machine on first use. Qwen4 needs the weight shard and Q8_0 Engram under the configured `models_dir`. Run this on the inference machine, adapting the destination to match your local file.

```sh
hf download unsloth/Qwen4-35B-A3B-GGUF \
  --include 'UD-Q4_K_XL/*-00001-of-00002.gguf' 'engram/*Q8_0*' \
  --local-dir ~/models/Qwen4-35B-A3B-GGUF
```

Queue the suite once the Qwen4 files are in place.

```sh
python3 -u -m llm_bench run all --model tsundere-12b-portable --model qwen4-35b-a3b \
  --model inkling-2-mini --model tml-d24-varloop-research --context-tokens 32768 --runs 3 --quiet
```

Context precedence is `--context-tokens`, the model's `context_tokens`, then `[llama_defaults].context_tokens` with local overrides applied. The harness passes the selected size to llama.cpp and checks the actual context per slot before running the benchmark. The CLI override applies to managed models in `run` and `context`. Saved experiments read their own config, without the local hardware overlay.

### Add a model or build

```toml
[llama_builds.b12977]
revision = "b12977"
args = ["-DLLAMA_OPENSSL=ON"]

[models.example]
agent = "codex"
build = "b12977"
hf_repo = "owner/repository:quant"
args = ["--parallel", "1", "--jinja"]
```

- A model chooses a `build` and one weight source, either `hf_repo` or `model_path`. Its optional `remote` overrides the default host. A path can begin with `~/`, `/`, or `{models_dir}/`. The same path prefixes work in separate argument strings, such as a file passed to `--ple`.
- A build pins a Git tag or commit with `revision`. It can set `repo` for a fork, `args` for build-specific CMake options, and `build_timeout_s` (default 7200). A build can instead set `script` for a custom recipe and `server` for its executable path relative to the build directory (default `build/bin/llama-server`). Remote `cmake_args` apply to the bundled recipe. The legacy `[llama_setups.*]` and `[models.*.llama]` syntax still loads.
- Server arguments are applied in defaults, model, then remote order. Set the context with `context_tokens` rather than a raw context flag. The startup timeout (default 600 seconds) includes any weight downloads. See the [llama.cpp server documentation](https://github.com/ggml-org/llama.cpp/blob/master/tools/server/README.md) for flags.
- Builds are cached on each inference machine by recipe contents, executable path and effective build arguments. Models using the same build and machine options share it. Changing the context, model, or server flags reuses that build. `setup.log` records the build key and cache directory. `server.log` records the effective launch flags. Result records include the verified context and link to the launch through `remote_session`.
- Use the same task selection, model revision and quantization, agent, context, and run limits for comparisons. Results record the controller platform and sandbox. Managed inference logs include the effective build arguments and llama.cpp's startup device information. For external endpoints, record the inference hardware and backend with the timing results. Use a separate checkout or model name to keep runs at different context sizes separate.

## Models of a Codex subscription

A model with `codex_login` uses the ChatGPT login of a local Codex, without an API key:

```toml
[models.astra-6-2]
codex_login = "~/.codex"          # Codex home that has the login
model_id = "gpt-6.2-astra"        # model name of Codex
context_tokens = 272000           # necessary
agent = "codex"                   # use Codex CLI
reasoning_effort = "low"          # optional
```

```sh
llm-bench run nan-fix --model astra-6-2
```

For the built-in agent, set `agent = "builtin"` and `api = "responses"` in the model definition. The catalog includes `luna-6` with these settings. The subscription endpoint requires streamed Responses requests.

```sh
llm-bench run hardware-search --model luna-6
```

How it works:

- The harness starts a local proxy on `127.0.0.1` for the time of the command. The agent sends its requests to the proxy with no credentials. The proxy adds the login and sends the request to the ChatGPT backend of Codex.
- The login stays out of the sandbox. The agent cannot read `~/.codex`, and the Codex home of the run has no login.
- The proxy reads `auth.json` for each request and never writes it. It does not renew the login. If the login is expired, the command stops and tells you to start `codex` one time.
- The proxy accepts only `POST /v1/responses` below a random path that changes with each command.

Rules and limits:

- Do not use a dot in the table name (`[models.astra-6.2]` is a nested table in TOML). Use `astra-6-2`.
- `reasoning_effort` accepts the levels of the model. For `gpt-6.2-sol` and `gpt-6.2-astra` these are `low`, `medium`, `high`, `xhigh`, `max` and `ultra`. No level turns reasoning off.
- The endpoint has no tokenizer, so the context table uses the estimate of 3 characters for each token. Codex reports exact agent overhead. The built-in agent estimates it.
- The runs use the limits of the ChatGPT plan.
- A second login, for example in `~/.codex-personal`, works with a second model table.

## Set up a deployed model

```sh
llm-bench setup lan-model --endpoint http://192.168.1.50:8080/v1 \
  --model-id YOUR_SERVED_MODEL_ID --context-tokens 32768
llm-bench run rust-rgb-to-bgr --model lan-model --runs 1
```

`setup my-model` prompts for the URL if you omit `--endpoint`. It accepts either an API base URL or the full Responses URL. Set `--model-id` if the server advertises a different ID and `--context-tokens` if the configured context window differs from 32,768 tokens. For authenticated endpoints, pass `--api-key-env` with the name of the environment variable holding the API key. The profile is saved in `models.local/` and defaults to Codex. Use `setup ... --agent builtin` to save a built-in agent profile. Codex needs a Responses endpoint that streams tool calls.

An already running llama.cpp server can be registered at its LAN URL or at `http://127.0.0.1:8080/v1` when it runs on the controller. For a one-off run, pass `--endpoint` to [`run`](#run) and skip registration.

## Agents

| Agent | Program | Request format | Limits |
|---|---|---|---|
| `builtin` | `llm_bench/agents/builtin.py`: tools `bash`, `write_file`, `edit_file`, `finish` | Responses (`/responses`) or Chat Completions (`/chat/completions`) | replies and time |
| `codex` | Codex CLI, `codex exec` | Responses (`/responses`) | time |

### Controller setup

The controller runs the agents and graders. Install Python 3.11 or later and the tools required by the selected graders, such as Cargo, `rsync`, `uv`, or Flutter.

- **macOS** uses `sandbox-exec`. Keep the checkout under `~/code` so the profile hides the task repository.
- **Linux** uses Bubblewrap. Install the distribution's `bubblewrap` package and make `bwrap` available on `PATH`. The kernel and host policy must permit unprivileged user namespaces. The preflight reports sandbox startup failures. The agent namespace exposes its work folder, any generated Codex home, and read-only system tools and task Python. It retains the controller network for model endpoints and the Codex proxy. [Bubblewrap documentation](https://github.com/containers/bubblewrap/blob/main/README.md)
- On Linux, `run --no-sandbox` skips Bubblewrap for either agent. Agent commands then have the controller user's filesystem access. Results record the sandbox backend as `none`.
- For Linux Flutter tasks, install the pinned SDK at `~/code/flutter/flutter` and prewarm its tools, web artifacts and offline pub packages before the benchmark. Each Flutter run receives a writable copy of the prewarmed SDK cache. For Codex, use the native executable or a system installation whose runtime files are available inside the sandbox.

Check a task and benchmark it through the normal entry point.

```sh
python3 -m llm_bench check rust-rgb-to-bgr
python3 -m llm_bench run rust-rgb-to-bgr --model tsundere-12b-portable
```

Grader scripts run on the controller with the harness's minimal environment.

## Files

| Path | Written by | Content |
|---|---|---|
| `runs/<model>/results.jsonl` | `run` | One JSON record for each run or skip |
| `runs/<model>/<task>-<stamp>.jsonl` | `run` | Transcript of one run. For `codex`, the session file of Codex |
| `runs/<model>/RESULTS.md` | `run`, `report` | Result table |
| `runs/<model>/CONTEXT.md`, `CONTEXT-<agent>.md` | `context` | Context need of each task |
| `~/.cache/local-llm-bench/<model>/<task>/<stamp>/work` | `run` | Work folder of one run. It stays after the run; `clean` deletes it |
| `/tmp/lb-*` on Linux, `/private/tmp/lb-*` on macOS | `run` | Private `TMPDIR` for one run. The harness removes it after the agent stops |
| `~/.cache/local-llm-bench/preflight/work` | `run` | Work folder of the preflight checks |
| `~/.cache/local-llm-bench/<model>/<task>/<stamp>/codex-home-*` | `run` with `codex` | Codex home of one run, with `stderr.log` |

`runs/` is not in git.

Fields of a run record: `task`, `topic`, `model`, `stamp`, `passed`, `invalid` (reason, or an empty string), `checks`, `agent_name`, `agent_version`, `agent` (the counters: `steps`, `tool_calls`, `prompt_tokens`, `completion_tokens`, `max_prompt_tokens`, `stop_reason`, `seconds`, `finish_rejections`, `cut_outputs`, `budget_warning`, `api_errors`, `partial_reply`), `workdir`, `transcript`, `log_tail`, `batch` (start stamp of the `run` command), `config_digest` (hash of the settings of the batch), `max_minutes`, `max_steps`, `time_factor`, `tokens_per_minute` (the budget of the batch; `max_minutes` is null with task times), `time_limit_minutes` and `token_limit` (the limits of this run), `agent_overhead_tokens`. The counter `stop_reason` can also be `token_limit`. A record without `agent_name` is from the built-in agent. A record without `batch` is from before the batch fields existed.

New records also include `controller_platform`, `sandbox_backend`, and the effective `context_tokens`. Managed llama.cpp records link to build and server logs through `remote_session`.

## Environment variables

| Variable | Effect |
|---|---|
| The variable that `api_key_env` names | API key of the model. If it is not set, the command stops with an error |
| `NO_COLOR` | Any value removes the colors from the `context` table and the `run` output |
| `FORCE_COLOR` | Any value gives the `context` table to a pipe or a file, and colors to the `run` output there |
| `COLUMNS` | Terminal width for the `context` table and the `run` output |

`NO_COLOR` has priority over `FORCE_COLOR`. With the two variables set, a pipe gets the table without colors.

## Exit codes

| Code | Meaning |
|---|---|
| 0 | The command is complete |
| 1 | `check`: a task is broken. `grade`: the answer did not pass. Any command: a definition error (`error: ...`), a work folder that is not empty, or an unknown task id (Python `FileNotFoundError`) |
| 2 | `run`: the preflight failed, or two runs in a row were INVALID. Any command: wrong arguments |

## Examples

Add a model and run all tasks:

```sh
# 1. Add [models.my-model] to models.toml, then:
llm-bench models
llm-bench check all                      # builds the grader environments
llm-bench context --model my-model       # which tasks fit the context
llm-bench run all --model my-model --runs 3
```

Compare two agents on the same model:

```sh
llm-bench run all --model tsundere-12b-portable
llm-bench run all --model tsundere-12b-portable --agent builtin
llm-bench report --model tsundere-12b-portable    # one total for each agent
```

Do one task by hand:

```sh
llm-bench prepare nan-fix /tmp/nan-fix
# ... work in /tmp/nan-fix ...
llm-bench grade nan-fix /tmp/nan-fix
```

## Sharing results

Before running a public experiment, use a loopback endpoint or local tunnel and a neutral model alias. Keep credentials, hostnames and machine paths in ignored local files. Choose public settings before recording the batch because editing a replay config can break its digest.

1. Set the repository email with `git config --local user.email '<your GitHub noreply address>'`. Check the author and committer with `git log -1 --format=fuller`.
2. Run `publish --config`. It checks the config and generated page for common privacy risks before writing the page. Direct endpoints appear as “External API”.
3. Review the full diff, including embedded patches, comments, package lists and scripts. Share relevant hardware, engine versions and checksums. Replace local paths with placeholders and omit unrelated services, raw logs, transcripts and environment dumps. Label adapted examples and keep original evidence private.
4. Fetch the latest main branch and run `python3 -m llm_bench.privacy origin/main..HEAD`. It checks each commit touching `config/`, `docs/results/` or `docs/leaderboard.md`, including author and committer emails. Fix the original commits before pushing. A later deletion leaves earlier versions visible.

To automate step 4, run `git config --local core.hooksPath .githooks` in a checkout without existing hooks. Otherwise integrate the pre-push script with your current hooks. New branches assume the remote has a local tracking ref for main. The checks use patterns and can miss secrets, custom hostnames and identifying details. Review the diff even when they pass.
