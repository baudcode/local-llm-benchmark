#!/usr/bin/env bash
# Hidden grader: grade.sh <workdir>. Runs grade.py and the checks in the pinned uv project of this folder.
set -u
WORKDIR="$1"
export TASK_DIR="${TASK_DIR:-$(cd "$(dirname "$0")/.." && pwd)}"
export RESULT_FILE="${RESULT_FILE:-/dev/null}"
exec uv run --quiet --frozen --project "$TASK_DIR/tests" python -IB "$TASK_DIR/tests/grade.py" "$WORKDIR"
