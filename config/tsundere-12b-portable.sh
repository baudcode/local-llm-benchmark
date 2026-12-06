#!/usr/bin/env bash
# Start the portable profile's pinned CUDA 12.8 release on the reference workstation.
set -euo pipefail

runtime=$(realpath "${1:?Pass the extracted llama-b12977 CUDA 12.8 release directory}")
weights="$HOME/.local/share/tsundere-12b"
cuda="$HOME/.local/share/bonsai-2.5-27b/cuda-libs/nvidia"
driver=/usr/lib/x86_64-linux-gnu
mounts=()
for lib in "$driver/libcuda.so.1" "$driver/libnvidia-ml.so.1" \
    "$driver/libnvidia-ptxjitcompiler.so.1" "$driver"/libnvidia-gpucomp.so.*; do
    [[ -e "$lib" ]] || continue
    mounts+=(--mount "type=bind,src=$(readlink -f "$lib"),dst=/driver/${lib##*/},readonly")
done

exec docker run --rm --name llm-bench-tsundere-portable --network host \
    --user "$(id -u):$(id -g)" \
    --device /dev/nvidia0 --device /dev/nvidiactl --device /dev/nvidia-uvm \
    "${mounts[@]}" \
    --mount "type=bind,src=$cuda/cuda_runtime/lib,dst=/cuda/runtime,readonly" \
    --mount "type=bind,src=$cuda/cublas/lib,dst=/cuda/cublas,readonly" \
    --mount "type=bind,src=$runtime,dst=/runtime,readonly" \
    --mount "type=bind,src=$weights,dst=/weights,readonly" \
    --env LD_LIBRARY_PATH=/driver:/cuda/runtime:/cuda/cublas \
    inkling-llama-userspace:ubuntu24.04 /runtime/llama-server \
    --model /weights/TSUNDERE-12B-q4_k_m.gguf --alias tsundere-12b --host 127.0.0.1 --port 8083 \
    --ctx-size 32768 --parallel 1 --jinja --no-mmproj --reasoning-budget 256
