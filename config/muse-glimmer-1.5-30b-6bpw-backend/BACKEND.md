# Muse Glimmer 1.5 30B inference backend and reproduction

The December 23, 2026 run completed all 126 graded attempts against one local TabbyAPI endpoint. It used six concurrent workers, 20 minutes and 80 replies per attempt, and a 32,768-token maximum reply. The recorded batch `20261223-012344` has config digest `062e24d5773f` and ran for approximately 4 hours and 2 minutes of elapsed wall time. The leaderboard agent time is the sum of mean times per task, so it differs from elapsed time with concurrent workers.

## Inference settings

The following settings were reconstructed after the benchmark from the saved server configuration and launcher, which predate the run, and from the installed engine environment. The endpoint advertised the model and context at the start of the run. The server was subsequently restarted, so the exact live server state during the benchmark was not captured independently.

| Setting | Value |
|---|---|
| Model | Muse-Glimmer-1.5-30B, dense with vision support |
| Quantized weights | Honkware/Muse-Glimmer-1.5-30B-exl3-6.0bpw, EXL3 6.0 bpw |
| Weight revision | `7fe4158bda3ceae841381726fcfe1fa39d3cb777` |
| GPU | AMD Radeon AI PRO R9700 (32 GB), single GPU |
| Controller CPU | AMD Ryzen 9 7950X3D, 16 cores / 32 threads |
| Controller memory | 61 GiB visible to Linux |
| Controller | Linux x86-64, Bubblewrap task sandbox |
| API server | TabbyAPI, commit `9c601088440e225979cc217473a767878beb024b` |
| Inference engine | ExLlamaV3 1.7.5+rocm10.2.torch2.15.0, commit `030a1bd4e710207af9d1020d59dfc69eece2b337` |
| PyTorch | 2.15.0+rocm10.0 |
| Triton | 3.8.0+git4cff872c.rocm10.0.0 |
| Context | 262,144 tokens per sequence subject to the shared cache |
| Shared cache | 1,048,576 tokens, Q8 |
| Maximum batch size | 6 concurrent generation sequences |
| Prefill chunk size | 4,096 |
| GPU allocation reserve | 1,024 MiB |
| Draft decoding | Disabled |
| Vision | Enabled, with vision weight offload to host RAM |
| Sampling defaults | Temperature 1.0, top-p 0.95, top-k 64, min-p 0.0, repetition penalty 1.0, presence and frequency penalties 0.0 |
| Reasoning | Benchmark requests high, server template default low |
| BLAS | `TORCH_BLAS_PREFER_CUBLASLT=0` |

The three weight shards were hashed after the run. All three SHA-256 digests match the downloaded artifact metadata for the recorded revision. See [SHA256SUMS](SHA256SUMS). The engine source checkout has a local version-string change that appends the ROCm/PyTorch build suffix.

- Model source: https://huggingface.co/Honkware/Muse-Glimmer-1.5-30B-exl3-6.0bpw
- API server source: https://github.com/theroyallab/tabbyAPI
- Inference engine source: https://github.com/turboderp-org/exllamav3

## Task revisions

The benchmark used harness revision `dc5c7f4c14595370ead87ed12f0a88babb527c3b` with the following local task fixes restored from a saved working tree. These fixes are proposed independently. Use them together with the base revision to reproduce the same task inputs and grader setup.

- `e85f50f46cb0f821c44dc02d7612ddc9fec82ed5` ([PR 21](https://github.com/baudcode/local-llm-benchmark/pull/21)) moves the `nan-analysis` case-generation environment out of the grader directory.
- `811dc46c8bae88d3aa27a9ef74c771e475ebf962` ([PR 22](https://github.com/baudcode/local-llm-benchmark/pull/22)) re-enables both indoor dataset tasks with download guidance.
- `39ef70359a170cffe7ba11835cc431759e616329` ([PR 23](https://github.com/baudcode/local-llm-benchmark/pull/23)) restores the full ARM Thumb-1 unsigned division task and documents it.

All 42 graders passed validation before the run. The benchmark results include all three attempts per task, including failures at the time or reply limits.

## Replay

Use the [adapted server YAML](server.example.yml) with the pinned TabbyAPI and ExLlamaV3 revisions above. Set `model_dir` to the directory that contains the downloaded model folder and select the intended GPU. The server must listen on the loopback address configured in the [experiment](../muse-glimmer-1.5-30b-6bpw.toml). The shared cache permits six streams, subject to the total token capacity.

The harness CLI runs tasks serially. The [adapted parallel launcher](run-parallel.py) reads the saved experiment and uses six workers around the existing harness run and grading functions, scheduling one attempt of each task in turn for three rounds. Each worker may issue one model request at a time. It preserves the recorded limits and stops submitting further attempts if two consecutive completions are invalid. It writes the aggregate report after the workers finish.

From the repository root, with the three task fixes applied and the server started, run:

```sh
python3 -m llm_bench check all
PYTHONPATH=. python3 -u config/muse-glimmer-1.5-30b-6bpw-backend/run-parallel.py
python3 -m llm_bench publish --config config/muse-glimmer-1.5-30b-6bpw.toml
```
