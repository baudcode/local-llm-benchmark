#!/usr/bin/env bash
# Hidden grader: grade.sh <workdir>. Exit code 0 means pass.
# Builds a copy of the work folder from scratch, then runs a headless test of `hello_gui::draw`.
# It opens no window. The build needs about 0.6 GB of temporary disk space.
set -u

WORK="$(cd "$1" && pwd)"
TASK_DIR="${TASK_DIR:-$(cd "$(dirname "$0")/.." && pwd)}"
RESULT_FILE="${RESULT_FILE:-/dev/null}"

export PATH="$HOME/.cargo/bin:$PATH"

BUILD=false
BINARY=false
EFRAME=false
CENTRED=false
STAGE="$(mktemp -d)"

finish() {
    printf '{"checks": {"build": %s, "binary": %s, "eframe_0_37": %s, "text_centred": %s}}\n' \
        "$BUILD" "$BINARY" "$EFRAME" "$CENTRED" > "$RESULT_FILE"
    rm -rf "$STAGE"
    if $BUILD && $BINARY && $EFRAME && $CENTRED; then exit 0; fi
    exit 1
}

if [ ! -f "$WORK/Cargo.toml" ]; then
    echo "FAIL: Cargo.toml is missing"
    finish
fi

# The build uses a copy, so the work folder does not change and its target/ folder has no effect.
rsync -a --exclude target --exclude .git "$WORK/" "$STAGE/crate/"
cd "$STAGE/crate" || finish
export CARGO_TARGET_DIR="$STAGE/target"

if cargo build --release; then BUILD=true; else echo "FAIL: cargo build --release"; finish; fi
if [ -x "$CARGO_TARGET_DIR/release/hello-gui" ]; then BINARY=true; else echo "FAIL: no binary target/release/hello-gui"; fi
if cargo tree --edges normal --prefix none --depth 1 | grep -qE '^eframe v0\.37\.[0-9]+'; then
    EFRAME=true
else
    echo "FAIL: eframe 0.37 is not a dependency"
fi

# The test comes from the task folder, never from the work folder.
mkdir -p grader_tests
cp "$TASK_DIR/tests/hidden_centered.rs" grader_tests/hidden_centered.rs
printf '\n[[test]]\nname = "hidden_centered"\npath = "grader_tests/hidden_centered.rs"\n' >> Cargo.toml
if cargo test --release --test hidden_centered -- --nocapture; then CENTRED=true; else echo "FAIL: hidden test"; fi

finish
