#!/usr/bin/env bash
# Oracle: apply.sh <workdir> writes the reference query.
set -euo pipefail
cp "$(cd "$(dirname "$0")" && pwd)/query.sql" "$1/query.sql"
