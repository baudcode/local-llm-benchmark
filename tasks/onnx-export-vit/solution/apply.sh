#!/usr/bin/env bash
# Oracle: apply.sh <workdir> writes the reference export.py.
set -euo pipefail
cp "$(cd "$(dirname "$0")" && pwd)/files/export.py" "$1/export.py"
