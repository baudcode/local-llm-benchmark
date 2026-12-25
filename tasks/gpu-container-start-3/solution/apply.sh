#!/usr/bin/env bash
set -eu
cp "$(dirname "$0")/answer.json" "$1/answer.json"
cp "$(dirname "$0")/worker.container" "$1/worker.container"
