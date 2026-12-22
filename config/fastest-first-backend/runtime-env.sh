# Source after setting server_dir to the absolute path of this directory.
export XDG_CACHE_HOME="$server_dir/cache"
export HF_HOME="$XDG_CACHE_HOME/huggingface"
export TRITON_CACHE_DIR="$XDG_CACHE_HOME/triton"
export TORCH_EXTENSIONS_DIR="$XDG_CACHE_HOME/torch-extensions"
export MIOPEN_USER_DB_PATH="$XDG_CACHE_HOME/miopen"
export TMPDIR="$server_dir/tmp"
mkdir -p "$XDG_CACHE_HOME" "$MIOPEN_USER_DB_PATH" "$TMPDIR"
