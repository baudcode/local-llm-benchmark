#!/bin/bash
# Hidden grader: analyze, run the hidden widget test, and build for the web.
set -u
WORK="$1"; HERE="$(cd "$(dirname "$0")" && pwd)"
export PATH="$HOME/code/flutter/flutter/bin:$PATH"
TMP="$(mktemp -d)"; trap 'rm -rf "$TMP"' EXIT
result() { echo "{\"checks\": {\"project\": $1, \"analyze\": $2, \"widget_test\": $3, \"build_web\": $4}}" > "${RESULT_FILE:-/dev/null}"; }
b() { [ "$1" -eq 0 ] && echo true || echo false; }
if ! grep -q -E '^name:[[:space:]]*bench_app[[:space:]]*$' "$WORK/pubspec.yaml" 2>/dev/null || [ ! -f "$WORK/lib/main.dart" ]; then
  echo "no bench_app project at the folder root"; result false false false false; exit 1
fi
rsync -a --exclude build --exclude .dart_tool "$WORK/" "$TMP/app/"
cd "$TMP/app" || exit 1
flutter pub get --offline > "$TMP/pub.log" 2>&1 || { tail -5 "$TMP/pub.log"; result true false false false; exit 1; }
flutter analyze --no-fatal-infos --no-fatal-warnings > "$TMP/analyze.log" 2>&1; A=$?
tail -4 "$TMP/analyze.log"
mkdir -p test && cp "$HERE/bench_hidden_test.dart" test/bench_hidden_test.dart
flutter test test/bench_hidden_test.dart > "$TMP/test.log" 2>&1; T=$?
grep -E '\[E\]|All tests passed|Some tests failed|Error' "$TMP/test.log" | tail -8
flutter build web > "$TMP/build.log" 2>&1; W=$?
[ -f build/web/index.html ] && [ -f build/web/main.dart.js ] || W=1
tail -3 "$TMP/build.log"
result true "$(b $A)" "$(b $T)" "$(b $W)"
[ $A -eq 0 ] && [ $T -eq 0 ] && [ $W -eq 0 ]
