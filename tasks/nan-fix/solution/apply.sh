#!/usr/bin/env bash
# Oracle: apply.sh <workdir> replaces the three scripts with repaired versions.
set -euo pipefail
cp "$(cd "$(dirname "$0")" && pwd)"/files/*.py "$1/"
