#!/bin/bash
# Oracle: create the project offline and write the counter app.
set -eu
export PATH="$HOME/code/flutter/flutter/bin:$PATH"
SOL="$(cd "$(dirname "$0")" && pwd)"
cd "$1"
flutter create --offline --project-name bench_app --platforms web . >/dev/null
cp "$SOL/main.dart" lib/main.dart
rm -f test/widget_test.dart
