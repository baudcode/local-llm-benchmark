#!/usr/bin/env bash
# Oracle: apply.sh <workdir> writes the reference detection_dataset.py.
set -euo pipefail
cp "$(cd "$(dirname "$0")" && pwd)/files/detection_dataset.py" "$1/detection_dataset.py"
