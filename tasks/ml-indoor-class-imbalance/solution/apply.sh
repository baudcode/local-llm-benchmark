#!/bin/bash
# Oracle: the frozen answer from the verified class counts.
set -eu
cp "$(cd "$(dirname "$0")" && pwd)/answer.json" "$1/answer.json"
