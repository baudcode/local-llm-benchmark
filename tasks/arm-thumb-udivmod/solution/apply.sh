#!/usr/bin/env bash
set -euo pipefail
DEST="${1:?usage: apply.sh <workspace>}"
SRC="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cp "$SRC/div.S" "$DEST/div.S"
