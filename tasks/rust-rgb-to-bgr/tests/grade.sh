#!/usr/bin/env bash
# Hidden grader: grade.sh <workdir>. Exit code 0 means pass.
# Builds a copy of the crate and runs the hidden test file. Test name prefixes map to checks.
set -u

WORK="$(cd "$1" && pwd)"
TASK_DIR="${TASK_DIR:-$(cd "$(dirname "$0")/.." && pwd)}"
RESULT_FILE="${RESULT_FILE:-/dev/null}"
export PATH="$HOME/.cargo/bin:$PATH"

STAGE="$(mktemp -d)"
CHECKS="build no_dependencies swap stride errors overflow in_place involution"
for c in $CHECKS; do eval "R_$c=false"; done

finish() {
    local json="" ok=true
    for c in $CHECKS; do
        eval "v=\$R_$c"
        json="$json\"$c\": $v, "
        $v || ok=false
    done
    printf '{"checks": {%s}}\n' "${json%, }" > "$RESULT_FILE"
    rm -rf "$STAGE"
    $ok && exit 0
    exit 1
}

[ -f "$WORK/Cargo.toml" ] || { echo "FAIL: Cargo.toml is missing"; finish; }
rsync -a --exclude target --exclude .git "$WORK/" "$STAGE/crate/"
cd "$STAGE/crate" || finish
export CARGO_TARGET_DIR="$STAGE/target"

if cargo build --release --offline; then R_build=true; else echo "FAIL: cargo build --release"; finish; fi
if [ -z "$(cargo tree --offline --edges normal --prefix none --depth 1 | tail -n +2)" ]; then
    R_no_dependencies=true
else
    echo "FAIL: the crate has dependencies"
fi

# The test comes from the task folder, never from the work folder.
mkdir -p grader_tests
cp "$TASK_DIR/tests/hidden_rgb_bgr.rs" grader_tests/hidden_rgb_bgr.rs
printf '\n[[test]]\nname = "hidden_rgb_bgr"\npath = "grader_tests/hidden_rgb_bgr.rs"\n' >> Cargo.toml
if ! cargo test --release --offline --test hidden_rgb_bgr --no-run; then echo "FAIL: hidden tests do not compile"; finish; fi

for c in swap stride errors overflow in_place involution; do
    if cargo test --release --offline --test hidden_rgb_bgr "${c}_" -- --test-threads=1; then
        eval "R_$c=true"
    else
        echo "FAIL: check $c"
    fi
done
finish
