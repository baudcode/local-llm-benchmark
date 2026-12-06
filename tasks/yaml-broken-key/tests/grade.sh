#!/usr/bin/env bash
# Hidden grader: grade.sh <workdir>. Exit 0 = pass.
set -euo pipefail
WORKDIR="$(cd "$1" && pwd)"
TASK_DIR="${TASK_DIR:-$(cd "$(dirname "$0")/.." && pwd)}"
export UV_INDEX_URL="https://pypi.org/simple" UV_DEFAULT_INDEX="https://pypi.org/simple"
exec uv run --quiet --project "$TASK_DIR/tests" --frozen python -I "$TASK_DIR/tests/grade.py" "$WORKDIR"
