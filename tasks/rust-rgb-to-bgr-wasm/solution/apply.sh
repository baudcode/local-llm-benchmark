#!/usr/bin/env bash
# Oracle: apply.sh <workdir> adds C-ABI exports, a build script and the Node.js module.
set -euo pipefail
WORK="$1"

cat > "$WORK/Cargo.toml" <<'EOF'
[package]
name = "rgb_bgr"
version = "0.1.0"
edition = "2021"

[lib]
name = "rgb_bgr"
path = "src/lib.rs"
crate-type = ["cdylib", "rlib"]

[dependencies]

[profile.release]
opt-level = "s"
EOF

cat >> "$WORK/src/lib.rs" <<'RUST'

/// WebAssembly interface: a plain C ABI over linear memory.
pub mod wasm {
    use super::{rgb_to_bgr, ConvertError};
    use std::cell::RefCell;

    thread_local! {
        static RESULT: RefCell<Vec<u8>> = const { RefCell::new(Vec::new()) };
    }

    /// Allocates `len` bytes in linear memory for the caller.
    #[no_mangle]
    pub extern "C" fn wasm_alloc(len: usize) -> *mut u8 {
        let mut buf = Vec::<u8>::with_capacity(len.max(1));
        let ptr = buf.as_mut_ptr();
        std::mem::forget(buf);
        ptr
    }

    /// Frees memory from `wasm_alloc`.
    ///
    /// # Safety
    /// `ptr` and `len` must come from one `wasm_alloc` call.
    #[no_mangle]
    pub unsafe extern "C" fn wasm_free(ptr: *mut u8, len: usize) {
        drop(Vec::from_raw_parts(ptr, 0, len.max(1)));
    }

    /// Converts `src`; returns 0, 1 for StrideTooSmall or 2 for BufferTooShort.
    ///
    /// # Safety
    /// `src` must point to `src_len` readable bytes.
    #[no_mangle]
    pub unsafe extern "C" fn wasm_rgb_to_bgr(
        src: *const u8,
        src_len: usize,
        width: usize,
        height: usize,
        stride: usize,
    ) -> i32 {
        let src = std::slice::from_raw_parts(src, src_len);
        match rgb_to_bgr(src, width, height, stride) {
            Ok(out) => {
                RESULT.with(|r| *r.borrow_mut() = out);
                0
            }
            Err(ConvertError::StrideTooSmall) => 1,
            Err(_) => 2,
        }
    }

    /// Pointer to the last result.
    #[no_mangle]
    pub extern "C" fn wasm_result_ptr() -> *const u8 {
        RESULT.with(|r| r.borrow().as_ptr())
    }

    /// Length of the last result.
    #[no_mangle]
    pub extern "C" fn wasm_result_len() -> usize {
        RESULT.with(|r| r.borrow().len())
    }
}
RUST

cat > "$WORK/build.sh" <<'EOF'
#!/usr/bin/env bash
# Builds the crate for WebAssembly and puts the module at pkg/rgb_bgr.wasm.
set -euo pipefail
cd "$(dirname "$0")"
export PATH="$HOME/.cargo/bin:$PATH"
cargo build --release --target wasm32-unknown-unknown
mkdir -p pkg
cp "${CARGO_TARGET_DIR:-target}/wasm32-unknown-unknown/release/rgb_bgr.wasm" pkg/rgb_bgr.wasm
EOF
chmod +x "$WORK/build.sh"

mkdir -p "$WORK/pkg"
cat > "$WORK/pkg/rgb_bgr.js" <<'EOF'
// Loads rgb_bgr.wasm from the folder of this module and wraps its C ABI.
import { readFile } from "node:fs/promises";

let exportsRef = null;
const ERRORS = { 1: "StrideTooSmall", 2: "BufferTooShort" };

export async function init() {
  const bytes = await readFile(new URL("rgb_bgr.wasm", import.meta.url));
  const { instance } = await WebAssembly.instantiate(bytes, {});
  exportsRef = instance.exports;
}

export function rgbToBgr(pixels, width, height, stride) {
  if (!exportsRef) throw new Error("call init() first");
  const ex = exportsRef;
  const n = pixels.length;
  const ptr = ex.wasm_alloc(n);
  new Uint8Array(ex.memory.buffer, ptr, n).set(pixels);
  const status = ex.wasm_rgb_to_bgr(ptr, n, width, height, stride);
  ex.wasm_free(ptr, n);
  if (status !== 0) throw new Error(ERRORS[status] ?? `error ${status}`);
  return new Uint8Array(ex.memory.buffer, ex.wasm_result_ptr(), ex.wasm_result_len()).slice();
}
EOF
