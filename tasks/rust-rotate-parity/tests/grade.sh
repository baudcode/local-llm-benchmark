#!/usr/bin/env bash
# Hidden grader: grade.sh <workdir>. Exit code 0 means pass.
# Builds the cdylib from a copy of the work folder, then compares it with the reference.
set -u

WORK="$(cd "$1" && pwd)"
TASK_DIR="${TASK_DIR:-$(cd "$(dirname "$0")/.." && pwd)}"
RESULT_FILE="${RESULT_FILE:-/dev/null}"
NUMPY_VERSION=2.2.6
SCIPY_VERSION=1.16.3
PYTHON_VERSION=3.12

export PATH="$HOME/.cargo/bin:$PATH"
unset UV_INDEX UV_INDEX_URL UV_EXTRA_INDEX_URL UV_DEFAULT_INDEX PIP_INDEX_URL PIP_EXTRA_INDEX_URL

fail_build() {
    echo "FAIL: $1"
    echo '{"checks": {"build": false}}' > "$RESULT_FILE"
    exit 1
}

STAGE="$(mktemp -d)"
trap 'rm -rf "$STAGE"' EXIT

[ -f "$WORK/Cargo.toml" ] || fail_build "Cargo.toml is missing"
rsync -a --exclude target --exclude .git --exclude .venv --exclude __pycache__ "$WORK/" "$STAGE/crate/"

export CARGO_TARGET_DIR="$STAGE/target"
(cd "$STAGE/crate" && cargo build --release) || fail_build "cargo build --release failed"

LIBRARY=""
for name in librotate_parity.dylib librotate_parity.so rotate_parity.dll; do
    [ -f "$CARGO_TARGET_DIR/release/$name" ] && LIBRARY="$CARGO_TARGET_DIR/release/$name"
done
[ -n "$LIBRARY" ] || fail_build "the build made no rotate_parity dynamic library"

# The test and the reference come from the task folder, never from the work folder.
mkdir "$STAGE/test"
cp "$TASK_DIR/tests/test_parity.py" "$TASK_DIR/workspace/reference.py" "$STAGE/test/"
cd "$STAGE/test" || exit 1
PYTHONDONTWRITEBYTECODE=1 uv run --no-config --no-project --python "$PYTHON_VERSION" \
    --default-index https://pypi.org/simple \
    --with "numpy==$NUMPY_VERSION" --with "scipy==$SCIPY_VERSION" \
    python test_parity.py "$LIBRARY" "$RESULT_FILE"
