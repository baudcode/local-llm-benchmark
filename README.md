# Local LLM benchmarks

Local LLM Benchmarks compares coding models and agents on real programming tasks. Each run gives the agent a fresh working directory and an instruction, then grades the resulting files with a task-specific test suite.

[View the leaderboard](docs/leaderboard.md) · [Browse the tasks](tasks/)

## Benchmark tasks

The suite includes 22 published tasks. Each task below links to the instructions the agent receives.

The experimental [Cortex-M0+ division benchmarks](tasks/arm-thumb-udivmod/README.md) cover three independent stages and a complete unsigned-division implementation. They report partial credit and modeled cycles and require Clang with ARM support, ld.lld and uv.

The built-in agent can tackle [eight hardware shopping tasks](docs/hardware-search.md) spanning frozen markets from GPU selection to tower assembly.

The five [regex benchmarks](docs/regex-benchmarks.md) cover GNU grep, Python captures, raw logs and a download monitor. The built-in agent gets feedback on each submission. The report shows how its answers scored on unseen cases before and after each round of feedback. Run all five with the [local endpoint configuration](config/regex-feedback.toml).

The experimental [Verilog CORDIC benchmark](tasks/verilog-cordic/instruction.md) grades a sine and cosine core after synthesis. It requires Yosys with ABC and Icarus Verilog (`iverilog` and `vvp`) on the controller's benchmark path. Use the same tool versions for gate count comparisons. The reference was tested with Yosys 0.69 and Icarus Verilog 13.0.

Run `python3 -m llm_bench check verilog-cordic` to validate the grader. The [example configuration](config/verilog-cordic.toml) targets a local Qwen endpoint at `127.0.0.1:19095`. Run it with `python3 -m llm_bench run --config config/verilog-cordic.toml` for up to 240 replies, 32,768 tokens per reply and 25 minutes. The agent can run `python3 verify.py` in its workspace to check all 65,536 phases. The independent grader checks 512 phases after synthesis.

| Area | Tasks |
|---|---|
| SQL | [Query COCO images and bounding boxes with DuckDB](tasks/duckdb-coco-query/instruction.md) |
| Flutter | [Bootstrap an app](tasks/flutter-bootstrap/instruction.md), [customize diary colors](tasks/flutter-replay-diary-colors/instruction.md), [simplify diary controls](tasks/flutter-replay-diary-filter-labels/instruction.md), [improve drink icon contrast](tasks/flutter-replay-drink-icon-contrast/instruction.md), [add a 1-litre bottle preset](tasks/flutter-replay-drink-large-bottle/instruction.md) |
| Dataset analysis | [Count bounding boxes by class](tasks/ml-indoor-class-counts/instruction.md), [assess class imbalance](tasks/ml-indoor-class-imbalance/instruction.md) |
| Training debugging | [Diagnose failed training runs](tasks/nan-analysis/instruction.md), [repair unstable training scripts](tasks/nan-fix/instruction.md), [identify overfitting from loss curves](tasks/zz-trial-b-overfit/instruction.md) |
| ONNX export | Export [ResNet-18](tasks/onnx-export-resnet/instruction.md) and a [Vision Transformer](tasks/onnx-export-vit/instruction.md) with dynamic batch sizes |
| PyTorch data loading | [Build a detection dataset and collate function from a Parquet index](tasks/torch-dataset-loader/instruction.md) |
| Rust and WebAssembly | [Build a desktop GUI](tasks/rust-gui-hello/instruction.md), [convert padded RGB to packed BGR](tasks/rust-rgb-to-bgr/instruction.md), [call the converter from Node.js via WebAssembly](tasks/rust-rgb-to-bgr-wasm/instruction.md), [port a panorama warp with bit-exact output](tasks/rust-rotate-parity/instruction.md) |
| Deployment YAML | Compute replica counts and autoscaling ([full](tasks/yaml-replicas/instruction.md), [small](tasks/yaml-replicas-small/instruction.md)) and find the key that breaks config generation ([full](tasks/yaml-broken-key/instruction.md), [small](tasks/yaml-broken-key-small/instruction.md)) |

## Features

- **Managed llama.cpp inference** with pinned builds, SSH startup and teardown, and either a direct connection or an SSH tunnel.
- **Deployed APIs** via `llm-bench setup`. Codex uses streaming Responses. The built-in agent also supports Chat Completions.
- **Local Codex CLI** with isolated per-run homes and support for an existing Codex login through the harness's local proxy.
- **Repeatable grading** with isolated agent workspaces, graders kept outside the workspace, and reference solutions that verify each task.
- **Batch runs and reports** with context-budget checks, time limits that scale with each task, saved transcripts, and Markdown summaries by topic and agent.

## Quick start

Run Codex and the graders on your Mac or Linux workstation and connect directly to llama.cpp on the same machine or on your LAN. On the controller, install Python 3.11+, the native Codex executable, and Cargo for the smoke task. Use `codex` on `PATH` or set `command` under `[agents.codex]`. Linux controllers also need Bubblewrap and unprivileged user namespaces. Clone under `~/code` for the macOS sandbox. [Controller setup](docs/cli.md#controller-setup)

```sh
mkdir -p ~/code
cd ~/code
git clone git@github.com:baudcode/local-llm-benchmark.git
cd local-llm-benchmark
python3 -m llm_bench check rust-rgb-to-bgr
```

### Connect to a running llama.cpp server

Pass the endpoint, served model ID, and context window straight to `run`. For a server running on the controller, use `http://127.0.0.1:8080/v1`. For authentication, export the key in your shell and add `--api-key-env BENCH_API_KEY`. [Endpoint options](docs/cli.md#run)

```sh
python3 -m llm_bench run rust-rgb-to-bgr --endpoint http://192.168.1.50:8080/v1 \
  --model-id YOUR_SERVED_MODEL_ID --context-tokens 32768 --runs 1
```

The harness writes results to `runs/direct/` by default. Pass `--model <alias>` to choose another results directory. To reuse an endpoint by name, register it once with [`llm-bench setup`](docs/cli.md#set-up-a-deployed-model).

### Build and start llama.cpp over SSH

```sh
test -e hardware.local.toml || cp hardware.example.toml hardware.local.toml
```

The template uses direct connections on a trusted LAN. In `hardware.local.toml`, set the SSH destination, `direct_host` to the inference host's LAN IP, and the backend. The harness uses the pinned build in `models.toml` and downloads the portable profile's weights on first use. Omit `direct_host` to route requests through an SSH tunnel. [SSH and backend setup](docs/cli.md#run-the-catalog-on-your-hardware)

```sh
ssh -o BatchMode=yes user@192.168.1.50 true
python3 -m llm_bench run rust-rgb-to-bgr --model tsundere-12b-portable --runs 1
```

### Run the suite

```sh
python3 -m llm_bench check all
```

Replace `rust-rgb-to-bgr` with `all` in your run command and use `--runs 3`. Use `--agent builtin` to compare against the built-in agent. With configured models, repeat `--model` to queue more models. Tasks that exceed the model's context window are skipped.

## Commands

```sh
python3 -m llm_bench list
python3 -m llm_bench check all                 # each task: start state fails, oracle passes
python3 -m llm_bench prepare <task> <workdir>  # start files + INSTRUCTION.md for an agent
python3 -m llm_bench grade <task> <workdir>    # grade a finished work folder
python3 -m llm_bench models                    # models and agents of models.toml
python3 -m llm_bench clean [--model <name>] [--yes]  # delete old work folders (without --yes: show only)
```

Each command, option, output and exit code: [docs/cli.md](docs/cli.md).

`llm_bench` uses the standard library only (Python 3.11 or later). To get the short command `llm-bench`, install the package with `uv tool install --editable .` The editable install gives the package access to the repository's tasks and configuration.

## Leaderboard

The [leaderboard](docs/leaderboard.md) links each experiment to its per-task results and rerun configuration. Run a saved experiment and rebuild its Markdown results with the commands below.

```sh
python3 -m llm_bench run --config config/sol-6-2-codex-2026-12-05.toml
python3 -m llm_bench publish --config config/sol-6-2-codex-2026-12-05.toml
```

Each `run` command is one batch. `publish` uses the newest batch that was made with the settings of the config, so earlier attempts and runs with other limits do not change the page. See the [experiment commands](docs/cli.md#saved-experiments) for the configuration format.

## Task format

```
tasks/<task-id>/
  task.toml        topic, title, human_minutes, grade_timeout_s, outputs, context_files, [agent_minutes]
  instruction.md   the full text that the agent gets
  workspace/       start files, copied to the work folder
  tests/grade.sh   hidden grader: grade.sh <workdir>, exit 0 = pass
  solution/apply.sh  oracle: apply.sh <workdir> writes the reference answer
```

Rules for a task:

- The agent sees `instruction.md` and `workspace/` only. Do not give it `tests/` or `solution/`.
- `grade.sh` grades the result, not the method. A different correct answer must pass.
- `grade.sh` can write `{"checks": {"<name>": true}}` to `$RESULT_FILE`. A task passes when the exit code is 0 and all checks are true.
- A grader can include a nonnegative integer `score` in the same object. Valid passing runs retain the score and the model report ranks scores within each task, lowest first.
- The grader pins its own environment (a `uv` project in `tests/`, or a fixed tool version). It does not use packages from the work folder.
- The grader gets a minimal environment: `PATH` with the tools, `HOME`, `LANG`, `TERM`, `PUB_CACHE`, `RESULT_FILE`, `TASK_DIR` and `TMPDIR`. It does not get the other variables of your shell, for example API keys or AWS credentials. Use `$TMPDIR` (`mktemp` does this) for temporary files: the harness deletes it after each grade, also after a time-out. At the time limit, the harness stops the grader and all the processes that it started.
- `check` must print `OK` before a model run counts. A start state that passes, or an oracle that fails, is a broken task.
- `human_minutes` is the time that an engineer who knows the stack needs.
- `human_minutes` also sets the time limit of the agent: `human_minutes × time_factor`, at least 10 min. Set the optional `agent_minutes` when the agent needs a different base time, for example for a long build that a human does not wait for. See [the budget of a run](docs/cli.md#budget-of-a-run).
- `outputs` is the list of answer files that the agent must make, relative to the work folder. The agent gets a message when it stops while one of them does not exist. Use `[]` when the task only changes files that exist.
- `context_files` is the list of work folder files that the model must read and hold together to do the task (rules, code to change). Use `app.zip:path` for a member of a zip. Do not list data files that a program must process.
- Use `images` to list paths relative to `workspace/` to attach to the initial prompt. These tasks require an agent with image input support and a vision-capable endpoint. Agents without image input support skip them.
- Set `skip_reason` in `task.toml` when an external dependency makes a task temporarily unavailable. `list`, `check`, and `run` show the reason. Remove the key to re-enable the task.
- A task has nothing that is specific to one model or one agent.

## Models and agents

`models.toml` defines each model and each agent. No model or endpoint is fixed in the code.

```toml
[models.tsundere-12b]
base_url = "http://127.0.0.1:8082/v1"   # OpenAI-compatible endpoint (necessary)
# model_id = "tsundere-12b"             # name that the endpoint gets; default: the table name
# api_key_env = "OPENAI_API_KEY"        # environment variable with the API key
# context_tokens = 32768                # default: ask a llama.cpp server
agent = "codex"                        # default agent for this profile
# reasoning_effort = "low"              # reasoning level; default: the default of the model

[agents.codex]
kind = "codex"
command = "~/path/to/codex"             # default: `codex` on PATH
```

The agents `builtin`, `codex`, and `graff` exist without a table.

A model of a Codex subscription (for example `gpt-6.2-sol`) uses `codex_login = "~/.codex"` in place of `base_url`. A local proxy adds the ChatGPT login outside the sandbox. See [docs/cli.md](docs/cli.md#models-of-a-codex-subscription).

| Agent | Program | Wire format | Limits |
|---|---|---|---|
| `builtin` | `llm_bench/agents/builtin.py`: tools `bash`, `write_file`, `edit_file` and `finish` | Chat Completions or Responses | replies and time |
| `codex` | Codex CLI, `codex exec` | Responses | time only; Codex has no reply limit |
| `graff` | CodeGraff CLI in one-shot mode | Chat Completions | time only |

With `graff` on your PATH, select it with `--agent graff`. The endpoint must support streaming tool calls. The adapter was verified with Graff 0.302.74.120.

```sh
python3 -m llm_bench run rust-rgb-to-bgr --agent graff \
  --endpoint http://127.0.0.1:8080/v1 --model-id YOUR_SERVED_MODEL_ID --context-tokens 32768 --runs 1
```

Rules that are the same for each agent:

- Agent commands run in the controller sandbox. The harness hides the task sources, host credentials, and other runs, and provides a private `TMPDIR` for each run. Pinned task Python environments are available read-only. Codex, Graff, and their tools use the same outer sandbox. On Linux, shared tool installations are read-only and Flutter tasks get a private SDK cache.
- The first prompt points to `INSTRUCTION.md` and names the answer files.
- If an answer file is missing, the built-in agent refuses `finish` and Codex gets up to 3 follow-up messages. Graff runs one turn before grading.
- Codex and Graff get a fresh home folder for each run.

Set `command` of the Codex agent to the Codex program itself. A wrapper on `PATH` can add tools and thus change the agent.

## Context size

```sh
python3 -m llm_bench context --model <name> [--agent <name>]
```

This writes `runs/<model>/CONTEXT.md` (`CONTEXT-<agent>.md` for an agent that is not `builtin`).

In a terminal, the command prints a table with colors: a bar shows the share of the context for each task (green below 80%, yellow to 100%, red above), and a line marks the context limit. A narrow terminal gets fewer columns. A pipe or a file gets the Markdown text. `NO_COLOR=1` removes the colors and `FORCE_COLOR=1` gives the table to a pipe.

A task needs: agent overhead + instruction + `context_files` + 4,000 tokens work reserve + one full reply (8,192) + a margin (2,500). The agent overhead is the input that the agent sends before the task. For `builtin`, the tokenizer of the endpoint counts it. For `codex`, the harness measures it with one short Codex request. `run` does not start a task that needs more than the context of the model. The table shows it as SKIPPED, in the section "Tasks that do not fit this model".

If `context_tokens` is not in `models.toml` and the server does not give a context size, the command stops with an error.

## Model runs

```sh
python3 -m llm_bench run all --model <name> [--agent <name>]   # or one task id, or a comma-separated list
python3 -m llm_bench report --model <name>                     # writes runs/<model>/RESULTS.md
```

`run` shows each stage while it works: the preflight, the folders of each task, each command of the agent with its result, and the grade. Use `--quiet` for one line for each run. `run` writes `runs/<model>/results.jsonl`, one transcript for each run and the table `RESULTS.md`. Each record has `agent_name` and `agent_version`. A record without `agent_name` is from the built-in agent. The table has one total and one topic row for each agent.

A run is INVALID when it does not measure the model: the endpoint returned errors, the agent program stopped with an error, the model gave no reply, the prompt reached 95% of the context, or the grader reached its time limit. INVALID runs are not in the totals. `run` does a preflight check first (endpoint, tool call, sandbox and Python of each task), and it stops after two INVALID runs in a row.

## Tests

```sh
python3 -m unittest discover tests
```

## Run rules

- Run each task 3 to 5 times for each model. Report the mean and the rate of "all runs pass".
- Compare two models on the same tasks with paired differences. Compare them with the same agent.
- Report each topic separately. Do not average the topics into one number.
- Read the transcript of a task that all models fail. The task is possibly broken.
