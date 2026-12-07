#!/usr/bin/env bash
set -eu
exec python3 -I "$(dirname "$0")/grade.py" "$1"
