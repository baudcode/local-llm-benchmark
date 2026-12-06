#!/bin/bash
# Hidden grader: exact match of class names and box counts.
exec python3 -I "$(cd "$(dirname "$0")" && pwd)/grade.py" "$1"
