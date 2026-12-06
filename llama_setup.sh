#!/usr/bin/env bash
# Invoked by llm-bench from an empty build directory.
set -euo pipefail

if (( $# < 2 )); then
    echo "Usage: llama_setup.sh <git-repository> <tag-or-commit> [cmake-options...]" >&2
    exit 2
fi

repo=$1
ref=$2
shift 2

git init source
git -C source fetch --depth 1 -- "$repo" "$ref"
git -C source checkout --detach FETCH_HEAD
cmake -S source -B build -DCMAKE_BUILD_TYPE=Release "$@"
cmake --build build --config Release --target llama-server --parallel
