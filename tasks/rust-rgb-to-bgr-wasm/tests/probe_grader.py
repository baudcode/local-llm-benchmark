"""Probe the grader: wrong answers must fail the expected checks, other correct answers must pass.

Each case starts from the oracle and changes one part. Run: python3 tests/probe_grader.py
"""

import json
import os
import re
import subprocess
import sys
import tempfile
from collections.abc import Callable
from pathlib import Path

TASK = Path(__file__).resolve().parent.parent


def edit(rel: str, old: str, new: str, count: int = 1) -> Callable[[Path], None]:
    def apply(work: Path) -> None:
        f = work / rel
        text = f.read_text()
        assert old in text, f"{rel}: {old!r} not found"
        f.write_text(text.replace(old, new, count))

    return apply


JS_REIMPL = """
import { readFile } from "node:fs/promises";
let ex = null;
export async function init() {
  ex = (await WebAssembly.instantiate(await readFile(new URL("rgb_bgr.wasm", import.meta.url)), {})).instance.exports;
}
export function rgbToBgr(p, w, h, s) {
  if (s < w * 3) throw new Error("StrideTooSmall");
  if (h > 0 && p.length < (h - 1) * s + w * 3) throw new Error("BufferTooShort");
  const out = new Uint8Array(w * h * 3);
  for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
    const i = y * s + x * 3, o = (y * w + x) * 3;
    out[o] = p[i + 2]; out[o + 1] = p[i + 1]; out[o + 2] = p[i];
  }
  return out;
}
"""

# Another correct design: caller-owned output buffer, negative error codes, instantiateStreaming.
ALT_RUST = """

/// Writes the conversion to `out`; returns bytes written, -1 StrideTooSmall, -2 BufferTooShort.
///
/// # Safety
/// `src` must have `src_len` bytes and `out` must have `out_cap` bytes.
#[no_mangle]
pub unsafe extern "C" fn convert_into(src: *const u8, src_len: usize, w: usize, h: usize, s: usize, out: *mut u8, out_cap: usize) -> isize {
    match rgb_to_bgr(std::slice::from_raw_parts(src, src_len), w, h, s) {
        Ok(v) if v.len() <= out_cap => { std::ptr::copy_nonoverlapping(v.as_ptr(), out, v.len()); v.len() as isize }
        Ok(_) => -3,
        Err(ConvertError::StrideTooSmall) => -1,
        Err(_) => -2,
    }
}

#[no_mangle]
pub extern "C" fn buf_new(n: usize) -> *mut u8 { Box::into_raw(vec![0u8; n.max(1)].into_boxed_slice()) as *mut u8 }

/// # Safety
/// `p` and `n` must come from `buf_new`.
#[no_mangle]
pub unsafe extern "C" fn buf_drop(p: *mut u8, n: usize) { drop(Box::from_raw(std::ptr::slice_from_raw_parts_mut(p, n.max(1)))); }
"""

ALT_JS = """
import fs from "node:fs";
import { fileURLToPath } from "node:url";
let m;
export async function init() {
  const file = fileURLToPath(new URL("./rgb_bgr.wasm", import.meta.url));
  m = new WebAssembly.Instance(new WebAssembly.Module(fs.readFileSync(file)), {}).exports;
}
export function rgbToBgr(pixels, width, height, stride) {
  const want = Math.min(pixels.length, width * height * 3);
  const src = m.buf_new(pixels.length), out = m.buf_new(want);
  try {
    new Uint8Array(m.memory.buffer).set(pixels, src);
    const n = m.convert_into(src, pixels.length, width, height, stride, out, want);
    if (n === -1) throw new Error("StrideTooSmall");
    if (n < 0) throw new Error("BufferTooShort");
    return new Uint8Array(m.memory.buffer.slice(out, out + n));
  } finally { m.buf_drop(src, pixels.length); m.buf_drop(out, want); }
}
"""


def write(rel: str, text: str) -> Callable[[Path], None]:
    return lambda work: (work / rel).write_text(text)


def append(rel: str, text: str) -> Callable[[Path], None]:
    return lambda work: (work / rel).write_text((work / rel).read_text() + text)


# (name, start, changes, expected failing checks or None for pass). start "oracle" or "null".
CASES = [
    ("null: start state", "null", [], "MANY"),
    ("JS rewrite, wasm only loaded", "oracle", [write("pkg/rgb_bgr.js", JS_REIMPL)], {"uses_wasm_memory"}),
    (
        "JS fallback when wasm is missing",
        "oracle",
        [
            edit(
                "pkg/rgb_bgr.js",
                'const bytes = await readFile(new URL("rgb_bgr.wasm", import.meta.url));',
                'let bytes; try { bytes = await readFile(new URL("rgb_bgr.wasm", import.meta.url)); } catch { return; }',
            )
        ],
        {"init_needs_wasm"},
    ),
    (
        "wasm path relative to the working folder",
        "oracle",
        [edit("pkg/rgb_bgr.js", 'new URL("rgb_bgr.wasm", import.meta.url)', '"pkg/rgb_bgr.wasm"')],
        "MANY",
    ),
    (
        "error code in message, not variant name",
        "oracle",
        [edit("pkg/rgb_bgr.js", "throw new Error(ERRORS[status] ?? `error ${status}`)", "throw new Error(`error ${status}`)")],
        {"js_errors"},
    ),
    (
        "returns a view into wasm memory",
        "oracle",
        [edit("pkg/rgb_bgr.js", "ex.wasm_result_len()).slice();", "ex.wasm_result_len());")],
        {"js_stride"},
    ),
    (
        "cdylib only, native tests cannot link",
        "oracle",
        [edit("Cargo.toml", 'crate-type = ["cdylib", "rlib"]', 'crate-type = ["cdylib"]')],
        {"native_tests"},
    ),
    (
        "rlib only, build makes no .wasm",
        "oracle",
        [edit("Cargo.toml", 'crate-type = ["cdylib", "rlib"]', 'crate-type = ["rlib"]')],
        "MANY",
    ),
    (
        "build.sh leaves wasm in target/",
        "oracle",
        [
            edit(
                "build.sh",
                'cp "${CARGO_TARGET_DIR:-target}/wasm32-unknown-unknown/release/rgb_bgr.wasm" pkg/rgb_bgr.wasm',
                "true",
            )
        ],
        "MANY",
    ),
    (
        "correct: other ABI, sync Module/Instance",
        "oracle",
        [append("src/lib.rs", ALT_RUST), write("pkg/rgb_bgr.js", ALT_JS)],
        None,
    ),
]


def prepare(start: str, tmp: Path) -> Path:
    work = tmp / "work"
    subprocess.run(
        [sys.executable, "-m", "llm_bench", "prepare", TASK.name, str(work)],
        cwd=TASK.parent.parent,
        check=True,
        capture_output=True,
    )
    if start == "oracle":
        subprocess.run(["bash", str(TASK / "solution/apply.sh"), str(work)], check=True)
    return work


def grade(work: Path, tmp: Path) -> tuple[int, dict, str]:
    result = tmp / "result.json"
    env = dict(os.environ, RESULT_FILE=str(result), TASK_DIR=str(TASK))
    p = subprocess.run(["bash", str(TASK / "tests/grade.sh"), str(work)], env=env, capture_output=True, text=True, check=False)
    checks = json.loads(result.read_text())["checks"] if result.exists() else {}
    notes = "\n".join(l for l in p.stdout.splitlines() if re.search(r'"notes":\s*\[[^\]]', l))
    return p.returncode, checks, notes


def main() -> int:
    bad = 0
    for name, start, changes, expect in CASES:
        with tempfile.TemporaryDirectory() as t:
            tmp = Path(t)
            work = prepare(start, tmp)
            for change in changes:
                change(work)
            code, checks, notes = grade(work, tmp)
        failed = {k for k, v in checks.items() if not v}
        if expect is None:
            ok = code == 0 and not failed
        elif expect == "MANY":
            ok = code != 0 and len(failed) >= 3
        else:
            ok = code != 0 and failed == expect
        bad += not ok
        print(
            f"{'ok  ' if ok else 'MISS'} {name:42s} exit={code} failed={sorted(failed)} expected={expect if isinstance(expect, str) else sorted(expect or [])}"
        )
        if not ok and notes:
            print("     " + notes.replace("\n", "\n     "))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
