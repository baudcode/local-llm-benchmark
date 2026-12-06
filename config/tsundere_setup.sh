#!/usr/bin/env bash
set -euo pipefail

launcher="$HOME/.local/share/tsundere-12b/run-container.sh"
runtime="$HOME/.local/share/inkling-2-mini/runtime/llama-b12844/llama-server"
if [[ ! -x "$launcher" || ! -x "$runtime" ]]; then
    printf 'Expected existing Tsundere container launcher and b12844 runtime at %s and %s\n' "$launcher" "$runtime" >&2
    exit 1
fi

mkdir -p build/bin
cat > build/bin/llama-server <<'BASH'
#!/usr/bin/env bash
set -euo pipefail

weights="$HOME/.local/share/tsundere-12b"
args=()
for arg; do
    if [[ "$arg" == "$weights/"* ]]; then
        arg=/weights/${arg#"$weights/"}
    fi
    args+=("$arg")
done
exec "$weights/run-container.sh" "llm-bench-tsundere-$$" /runtime/llama-server "${args[@]}"
BASH
chmod +x build/bin/llama-server
