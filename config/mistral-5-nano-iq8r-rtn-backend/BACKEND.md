# Mistral 5 Nano IQ8R-RTN with the built-in agent

On December 24, 2026, the built-in agent v7 passed 115 of 126 runs (91.27%). Each of the 42 tasks had three valid attempts. All 42 grader checks passed before the suite started. The separate Rust smoke test is excluded.

## Inference settings

The [experiment](../mistral-5-nano-iq8r-rtn.toml) requests **medium** reasoning effort through the Responses API. The [Radiance server configuration](radiance-server.yaml) maps `medium` to **high**. The leaderboard displays the client request. The server allowed four simultaneous sequences of 262,144 tokens each. All four workers shared one endpoint, so requests competed for inference time within each attempt's 20-minute limit.

| Component | Recorded setup |
|---|---|
| Model | [StillDeadcode/mistral-5-nano-iq8r-rtn](https://huggingface.co/StillDeadcode/mistral-5-nano-iq8r-rtn/tree/a306a8d7d421d3bf1e27083e0341843e9950e331), revision `a306a8d7d421d3bf1e27083e0341843e9950e331` |
| File | `mistral-5-nano-iq8r-rtn.rad`, 59,231,729,872 bytes |
| SHA-256 | `be890654dc21d9ca4970650c10ec5e19ca51053cc3f8bfa77937a3f72ff30073` |
| Server | `docker.io/stilldeadcode/radiance:2.11.0` under Podman |
| Image digest | `sha256:b56da29bb34220667a785a6f0c576ab4ba8d5a371dfea884c1f62b3f79502c51` |
| Hardware | One Radeon AI PRO R9700 (32 GiB), Ryzen 9 7950X3D, 61 GiB visible host RAM |
| Controller | Fedora Linux x86-64, Bubblewrap |
| Harness and tasks | `8011ab149dd03dad469d91e8bd9bf63fd7f470d5` |
| Per-attempt limits | 20 minutes, 80 replies, 8,192 output tokens per reply |

The server example retains the model mount point inside the container. Mount the indicated weights there and serve the model on the loopback address in the experiment. The server supplied no separate prefill or decode durations. The output rate on the result page includes tool calls and API latency.

## How the workers ran

The controller assigned every fourth task in the pinned list to each worker. Each worker completed all three attempts of a task before moving to the next task. The harness assigned a separate settings digest to each task list. Three workers started within the same second.

| Worker | Original batch | Original digest | Tasks | Passed |
|---:|---|---|---:|---:|
| 1 | `20261224-095515` | `217a6f43a569` | 11 | 32 / 33 |
| 2 | `20261224-095513` | `c0a861151798` | 11 | 27 / 33 |
| 3 | `20261224-095513` | `7c869cd358c5` | 10 | 26 / 30 |
| 4 | `20261224-095513` | `6453ef59ed70` | 10 | 30 / 30 |

The standard run command on the result page runs the suite sequentially. To repeat the parallel schedule, start with a clean checkout at the recorded harness revision, copy the experiment TOML from this PR, and follow the [controller setup](../../docs/cli.md#controller-setup). Start the server with the linked settings. The following example uses private output directories for each process.

```sh
set -eu
name=mistral-5-nano-iq8r-rtn
mkdir -p models.local
sed -n '/^\[models\./,$p' "config/$name.toml" > "models.local/$name.toml"
python3 -m llm_bench check rust-rgb-to-bgr
python3 -m llm_bench run rust-rgb-to-bgr --model "$name" --agent builtin --runs 1
python3 -m llm_bench check all

python3 - <<'PYTHON'
from pathlib import Path
import subprocess
import sys
import tomllib

config = Path("config/mistral-5-nano-iq8r-rtn.toml")
tasks = tomllib.loads(config.read_text())["run"]["tasks"].split(",")
command = """
import sys
from llm_bench import paths
from llm_bench.cli import main
paths.RUNS /= sys.argv.pop(1)
raise SystemExit(main())
"""
workers = []
for i in range(4):
    folder = f"worker-{i + 1}"
    args = [sys.executable, "-u", "-c", command, folder, "run", ",".join(tasks[i::4]),
            "--model", config.stem, "--agent", "builtin", "--runs", "3",
            "--max-minutes", "20", "--max-steps", "80"]
    with Path(f"{folder}.log").open("x") as log:
        workers.append(subprocess.Popen(args, stdout=log, stderr=subprocess.STDOUT))
statuses = [worker.wait() for worker in workers]
if any(statuses):
    raise SystemExit(f"Worker exit codes: {statuses}")
PYTHON
```

## Verify the published score offline

The [recorded results](recorded-results.jsonl) preserve the original batch, digest, attempt timestamp, grader checks and agent counters. The export excludes transcripts, work directories and grader logs.

In a fresh checkout of this PR, run the following from the repository root. [The verification script](combine.py) recomputes each worker's digest, checks the task order and repetitions, and checks for duplicate attempts. It writes a local copy for the single-batch publisher with the full task list's digest and the earliest start time suffixed with `-parallel`. Each copy retains its source identifiers as `source_batch` and `source_config_digest`.

```sh
PYTHONPATH=. python3 config/mistral-5-nano-iq8r-rtn-backend/combine.py
python3 -m llm_bench publish --config config/mistral-5-nano-iq8r-rtn.toml --batch 20261224-095513-parallel
git diff --exit-code -- docs/results/mistral-5-nano-iq8r-rtn.md docs/leaderboard.md
```
