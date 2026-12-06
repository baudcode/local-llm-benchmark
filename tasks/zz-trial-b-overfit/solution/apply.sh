#!/bin/bash
# Oracle: apply.sh <workdir> computes answer.json from the run files in the work folder.
set -eu
exec python3 -I "$(cd "$(dirname "$0")" && pwd)/solve.py" "$1"
