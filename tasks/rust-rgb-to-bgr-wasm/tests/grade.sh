#!/usr/bin/env bash
# Hidden grader: grade.sh <workdir>. Exit code 0 means pass.
# Runs build.sh on a copy, then tests pkg/rgb_bgr.js and pkg/rgb_bgr.wasm in Node.js.
set -u

WORK="$(cd "$1" && pwd)"
TASK_DIR="${TASK_DIR:-$(cd "$(dirname "$0")/.." && pwd)}"
RESULT_FILE="${RESULT_FILE:-/dev/null}"
export PATH="$HOME/.cargo/bin:$PATH"
TESTS="$TASK_DIR/tests"
NODE="$HOME/.nvm/versions/node/v22.20.0/bin/node"

# The checks that grade_api.mjs reports; each must be true.
NODE_CHECKS="js_module init js_swap js_stride js_errors uses_wasm_memory init_needs_wasm"
STAGE="$(mktemp -d)"
R_build=false; R_wasm_built=false; R_native_tests=false
MERGED="{}"

finish() {
    python3 - "$RESULT_FILE" "$R_build" "$R_wasm_built" "$R_native_tests" "$MERGED" "$NODE_CHECKS" <<'PY'
import json, sys
out, build, wasm, native, merged, names = sys.argv[1:7]
got = json.loads(merged)
checks = {"build": build == "true", "wasm_built": wasm == "true", "native_tests": native == "true"}
checks.update({n: bool(got.get(n, False)) for n in names.split()})
json.dump({"checks": checks}, open(out, "w"))
bad = [k for k, v in checks.items() if not v]
print("FAIL: " + ", ".join(bad) if bad else "PASS")
sys.exit(1 if bad else 0)
PY
    status=$?
    rm -rf "$STAGE"
    exit $status
}

[ -x "$NODE" ] || { echo "FAIL: Node.js 22.20.0 for the grader is missing at $NODE"; finish; }

# The native library must keep passing the hidden tests of the first task.
mkdir -p "$STAGE/native"
rsync -a --exclude target --exclude .git "$WORK/" "$STAGE/native/"
cp "$TESTS/hidden_rgb_bgr.rs" "$STAGE/native/hidden_rgb_bgr_grader.rs"
printf '\n[[test]]\nname = "hidden_rgb_bgr_grader"\npath = "hidden_rgb_bgr_grader.rs"\n' >> "$STAGE/native/Cargo.toml"
if (cd "$STAGE/native" && CARGO_TARGET_DIR="$STAGE/native-target" cargo test --release --offline --test hidden_rgb_bgr_grader); then
    R_native_tests=true
else
    echo "FAIL: native hidden tests"
fi

[ -f "$WORK/build.sh" ] || { echo "FAIL: build.sh is missing"; finish; }
rsync -a --exclude target --exclude .git --exclude 'pkg/rgb_bgr.wasm' "$WORK/" "$STAGE/crate/"
cd "$STAGE/crate" || finish
if bash build.sh; then R_build=true; else echo "FAIL: build.sh"; finish; fi
if [ -f pkg/rgb_bgr.wasm ] && [ "$(head -c 4 pkg/rgb_bgr.wasm | od -An -tx1 | tr -d ' \n')" = "0061736d" ]; then
    R_wasm_built=true
else
    echo "FAIL: build.sh made no WebAssembly module at pkg/rgb_bgr.wasm"
fi

# Node runs from a neutral folder: the module must find its .wasm file by its own location.
cd "$STAGE" || finish
API="$("$NODE" "$TESTS/grade_api.mjs" "$STAGE/crate/pkg")"; echo "api: $API"
mkdir "$STAGE/nowasm"
cp -R "$STAGE/crate/pkg" "$STAGE/nowasm/pkg"
rm -f "$STAGE/nowasm/pkg/rgb_bgr.wasm"
NOWASM="$("$NODE" "$TESTS/grade_api.mjs" "$STAGE/nowasm/pkg" nowasm)"; echo "no wasm: $NOWASM"

MERGED="$(python3 -c 'import json,sys; d={}
for a in sys.argv[1:]:
    try: d.update(json.loads(a)["checks"])
    except ValueError: pass
print(json.dumps(d))' "$API" "$NOWASM")"
finish
