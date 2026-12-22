# Inference backend capture

Captured after the December 21–22, 2026 benchmark. The local launch script and YAML identify the benchmark endpoint (127.0.0.1:19130) and served alias (sc_4.12bpw). The server process was unavailable to inspect during capture. Configuration files predate the run; their settings are reconstructed from the saved files and installed environment, with speculative decoding corroborated by the benchmark transcripts.

| Setting | Value |
|---|---|
| Model | NemoChonk-Nano-95B-A7B-Preview |
| Weights | turboderp/NemoChonk-Nano-95B-A7B-Preview-exl3, revision sc_4.12bpw |
| Quantization | EXL3 4.12 bpw, seven shards, 49.05 GiB; embedded 4-bit MTP and 6-bit vision weights |
| API server | TabbyAPI, commit 9c601088440e225979cc217473a767878beb024b |
| Inference engine | ExLlamaV3 1.7.5+rocm10.2.torch2.15.0, commit 030a1bd4e710207af7d1020d59dfc69eece2b337 |
| PyTorch | 2.15.0+rocm10.0 |
| ROCm | SDK core 10.2.0, libraries 10.0.0 |
| Triton | 3.8.0+git4cff872c.rocm10.0.0 |
| GPU | AMD Radeon AI PRO R9700 (32 GB) + Radeon RX 7800 XT (16 GB) |
| CPU | AMD Ryzen 9 7950X3D, 16 cores / 32 threads |
| Host RAM | 61 GiB visible to Linux |
| GPU allocation | Automatic layer split, device order 0,1; reserves 768/640 MiB |
| CPU expert offload | 96 of 512 experts per MoE layer; 24 threads; pinned arena |
| Context / cache | 262,144 tokens, Q8 cache, chunk size 1,024, batch size 1 |
| Speculative decoding | Configured embedded MTP, 4 draft tokens, Q8 draft cache |
| Vision | Configured enabled, tower offloaded to host RAM |
| Sampling | Temperature 1.0, top-p 1.0, min-p 0.005, presence penalty 0.0, repetition penalty 1.0 |
| Reasoning | Benchmark requests high; server template default low |
| BLAS | Launcher sets TORCH_BLAS_PREFER_CUBLASLT=0 (rocBLAS path) |

The selected 126 runs report 1,257,234 accepted and 2,134,078 rejected speculative prediction tokens in their transcripts. This corroborates active drafting. The earlier saved server log is from a 32K smoke configuration and does not establish exact runtime settings for the final benchmark.

## Reproduction files

- [TabbyAPI server YAML](nemo-chonk-exl3.yml)
- [Adapted launch script](run-nemo-chonk-exl3.sh) and [runtime environment](runtime-env.sh)
- [Installed Python package versions](installed-packages.txt)
- [Model download provenance](DOWNLOAD-VERIFIED.json) and [shard SHA-256 checksums](SHA256SUMS)
- [Generation settings](generation_config.json) and [chat template](chat_template.jinja)

Model source: https://huggingface.co/turboderp/NemoChonk-Nano-95B-A7B-Preview-exl3

TabbyAPI source: https://github.com/theroyallab/tabbyAPI.git

ExLlamaV3 source: https://github.com/turboderp-org/exllamav3.git

The locally built wheel `exllamav3-1.7.5+rocm10.2.torch2.15.0-cp313-cp313-linux_x86_64.whl` has SHA-256 `bf3bf719783f8204b28ebf5a3d8ae7af661293427e0afcb29a7ceb48aea363cf`, verified against installed package metadata. The engine source checkout has a local version-string change that appends the ROCm/PyTorch build suffix.

The published example replaces the local model path and omits a machine-specific port check. The launcher expects the existing local directory layout, TabbyAPI checkout, Python environment, and downloaded weights. Recreate these prerequisites and adjust filesystem paths before launching on another machine. The package inventory records versions; it is not a portable installation lockfile. No inference server was restarted for the capture.
