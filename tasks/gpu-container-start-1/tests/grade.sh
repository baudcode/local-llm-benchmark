#!/usr/bin/env bash
set -eu
exec python3 -IB "$TASK_DIR/../gpu-container-start-1/tests/grade.py" "$1"
