#!/bin/bash
# Hidden grader: decision, extreme classes and imbalance ratio.
exec python3 -I "$(cd "$(dirname "$0")" && pwd)/grade.py" "$1"
