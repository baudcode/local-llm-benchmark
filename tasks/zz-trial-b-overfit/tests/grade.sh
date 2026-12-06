#!/bin/bash
# Hidden grader: grade.sh <workdir>. Reads answer.json; needs the standard library only.
exec python3 -I "$(cd "$(dirname "$0")" && pwd)/grade.py" "$1"
