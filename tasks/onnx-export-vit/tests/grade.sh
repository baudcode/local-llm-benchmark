#!/usr/bin/env bash
# Hidden grader: grade.sh <workdir>. Runs export.py and the checks in the pinned uv project of this folder.
set -u
WORKDIR="$1"
TASK_DIR="${TASK_DIR:-$(cd "$(dirname "$0")/.." && pwd)}"
exec uv run --quiet --frozen --project "$TASK_DIR/tests" python "$TASK_DIR/tests/grade.py" "$WORKDIR"
