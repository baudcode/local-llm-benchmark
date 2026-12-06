#!/bin/bash
# Oracle: the frozen result of count_classes.py on the verified dataset zip.
set -eu
cp "$(cd "$(dirname "$0")" && pwd)/result.json" "$1/result.json"
