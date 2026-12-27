# Neutrino‑2 dual-GPU benchmark

On 24 December 2026, Neutrino‑2 passed **38 of 100 recorded trials (38%)**. The suite planned 123 trials across 41 text tasks. A harness crash left 23 trials unrecorded. The image task, `fft-plot-audit`, was skipped because the endpoint accepts text only.

| Area | Passed | Recorded |
|---|---:|---:|
| ARM assembly | 0 | 12 |
| Configuration | 6 | 6 |
| Fixed-point | 0 | 3 |
| Flutter replay | 2 | 12 |
| Flutter setup | 3 | 3 |
| Hardware shopping | 5 | 24 |
| ML data analysis | 3 | 6 |
| ONNX export | 4 | 6 |
| Regex | 6 | 10 |
| Rust GUI | 2 | 3 |
| Rust image processing | 0 | 3 |
| SQL | 0 | 3 |
| Training debugging | 7 | 9 |

Of the 33 tasks with all three trials recorded, eight passed all three and 15 failed all three. The separate `rust-rgb-to-bgr` smoke test passed 8/8 checks.

The harness ran at `bda49bf` with built-in agent v7, a 131,072-token context, and per-task time limits. Two RTX 5070 Ti GPUs each hosted one Neutrino‑2 instance and ran separate task lists. GPU 1 completed 63/63 trials. GPU 0 recorded 37/60 before the harness tried to write to a directory on the second `regex-ere` trial and raised `IsADirectoryError`. Two `regex-ere` trials and all three trials for each of the following tasks were left unrecorded: `regex-raw`, `rust-rgb-to-bgr`, `rust-rotate-parity`, `torch-dataset-loader`, `verilog-cordic`, `yaml-broken-key`, and `yaml-replicas-small`.

In a separate single-stream throughput test on one RTX 5070 Ti with Fermion 0.3.28, median decode was 117.8 tokens/s with speculative decoding disabled and 116.5 tokens/s with it enabled. Each mode had three trials using the same 2,287-token prompt, 179 generated tokens, and a 32K context. Dual-GPU suite speedup remains unmeasured.

[Per-trial results (CSV)](neutrino-2-pr11-dual.csv)
