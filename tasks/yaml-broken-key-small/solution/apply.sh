#!/usr/bin/env bash
# Oracle: apply.sh <workdir> derives the answers from the work folder with the rules of RULES.md.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
export UV_INDEX_URL="https://pypi.org/simple" UV_DEFAULT_INDEX="https://pypi.org/simple"
exec uv run --quiet --project "$HERE" --frozen python -I "$HERE/solve.py" "$1"
