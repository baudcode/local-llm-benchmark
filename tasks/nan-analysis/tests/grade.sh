#!/usr/bin/env bash
# Hidden grader: grade.sh <workdir>. Reads answers.json; needs the standard library only.
set -u
WORKDIR="$1"
TASK_DIR="${TASK_DIR:-$(cd "$(dirname "$0")/.." && pwd)}"
exec python3 "$TASK_DIR/tests/grade.py" "$WORKDIR"
