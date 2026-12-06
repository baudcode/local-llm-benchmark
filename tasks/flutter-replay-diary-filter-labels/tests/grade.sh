#!/bin/bash
# Hidden grader: unzip the answer, put the hidden tests in place, analyze and test.
set -u
WORK="$1"; HERE="$(cd "$(dirname "$0")" && pwd)"
export PATH="$HOME/code/flutter/flutter/bin:$PATH"
TMP="$(mktemp -d)"; trap 'rm -rf "$TMP"' EXIT
result() { echo "{\"checks\": {\"zip\": $1, \"analyze\": $2, \"fail_to_pass\": $3, \"pass_to_pass\": $4}}" > "${RESULT_FILE:-/dev/null}"; }
if [ ! -f "$WORK/app_out.zip" ]; then echo "app_out.zip is missing"; result false false false false; exit 1; fi
python3 - "$WORK/app_out.zip" "$TMP/app" <<'PY' || { echo "bad zip"; result false false false false; exit 1; }
import sys, zipfile
from pathlib import Path
src, dst = sys.argv[1], Path(sys.argv[2]); dst.mkdir()
with zipfile.ZipFile(src) as z:
    for info in z.infolist():
        target = (dst / info.filename).resolve()
        if not str(target).startswith(str(dst.resolve())): raise SystemExit("unsafe path in zip")
    z.extractall(dst)
if not (dst / "pubspec.yaml").exists(): raise SystemExit("pubspec.yaml is not at the zip root")
PY
cd "$TMP/app" || exit 1
rm -rf test .dart_tool build
cp -R "$HERE/hidden_test" test
flutter pub get --offline >/dev/null 2>&1 || flutter pub get >/dev/null 2>&1 || { echo "pub get failed"; result true false false false; exit 1; }
[ -f l10n.yaml ] && flutter gen-l10n >/dev/null 2>&1
flutter analyze --no-fatal-infos --no-fatal-warnings > "$TMP/analyze.log" 2>&1; A=$?
tail -5 "$TMP/analyze.log"
F2P=$(cat "$HERE/fail_to_pass.txt" | tr '\n' ' ')
flutter test $F2P > "$TMP/f2p.log" 2>&1; F=$?
grep -E '\[E\]|All tests passed|Some tests failed' "$TMP/f2p.log" | tail -12
P2P=$(cd test && find . -name '*_test.dart' | sed 's#^\./#test/#' | grep -v -x -F -f "$HERE/fail_to_pass.txt" | sort | tr '\n' ' ')
flutter test $P2P > "$TMP/p2p.log" 2>&1; P=$?
grep -E '\[E\]|All tests passed|Some tests failed' "$TMP/p2p.log" | tail -12
b() { [ "$1" -eq 0 ] && echo true || echo false; }
result true "$(b $A)" "$(b $F)" "$(b $P)"
[ $A -eq 0 ] && [ $F -eq 0 ] && [ $P -eq 0 ]
