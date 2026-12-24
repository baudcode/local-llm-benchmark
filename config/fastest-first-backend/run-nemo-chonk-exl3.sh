#!/usr/bin/env bash
# run-nemo-chonk-exl3.sh — launch the NemoChonk-Nano-95B-A7B-Preview EXL3
# sc_4.12bpw server (text-only, dual GPU: R9700 + RX 7800 XT) in the
# foreground, with server logs visible in the shell.
#
# Before launching, free both GPUs for this model.
#
# Stop:  Ctrl-C
set -euo pipefail

server_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
source "$server_dir/runtime-env.sh"

PORT=19130

if ss -tln | grep -q ":$PORT "; then
  echo "port $PORT already in use - NemoChonk server may already be running"
  exit 1
fi

cd "$server_dir/tabbyAPI"
export HIP_VISIBLE_DEVICES=0,1
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True
export PYTHONFAULTHANDLER=1
# Avoid hipBLASLt's unsupported-shape fallback on the dual-GPU RDNA path.
# PyTorch then uses rocBLAS directly, as it already does after the warning.
export TORCH_BLAS_PREFER_CUBLASLT=0
exec "$server_dir/.venv-nemo/bin/python" main.py --config "$server_dir/nemo-chonk-exl3.yml" "$@"