#!/usr/bin/env bash
# Oracle: apply.sh <workdir> writes the reference answers.
set -euo pipefail
cp "$(cd "$(dirname "$0")" && pwd)/answers.json" "$1/answers.json"
