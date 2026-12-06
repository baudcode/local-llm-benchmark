#!/bin/bash
# Oracle: the reference result of the original session.
set -eu
cp "$(cd "$(dirname "$0")" && pwd)/app_after.zip" "$1/app_out.zip"
