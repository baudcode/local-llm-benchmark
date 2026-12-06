"""Probe the grader: wrong answers must fail the expected check, other correct answers must pass.

Run: python3 tests/probe_grader.py   (from the task folder)
"""

import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

TASK = Path(__file__).resolve().parent.parent

HEAD = """
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum ConvertError { StrideTooSmall, BufferTooShort, NotMultipleOfThree }
"""

GOOD_IN_PLACE = """
pub fn rgb_to_bgr_in_place(buf: &mut [u8]) -> Result<(), ConvertError> {
    if buf.len() % 3 != 0 { return Err(ConvertError::NotMultipleOfThree); }
    for p in buf.chunks_exact_mut(3) { p.swap(0, 2); }
    Ok(())
}
"""


# A correct converter built from parts, so that each wrong variant changes one part.
def converter(check="checked", order="stride_first", pixel="p[2], p[1], p[0]", row="&row[..w3]", needed="last_unpadded"):
    if check == "checked":
        w3 = "let w3 = match width.checked_mul(3) { Some(n) => n, None => return Err(ConvertError::StrideTooSmall) };"
        need = {
            "last_unpadded": "let need = if height == 0 { Some(0) } else { (height - 1).checked_mul(stride).and_then(|n| n.checked_add(w3)) };",
            "all_padded": "let need = height.checked_mul(stride);",
        }[needed]
        too_short = "need.map_or(true, |n| src.len() < n)"
    else:
        w3 = "let w3 = width * 3;"
        need = "let need = if height == 0 { 0 } else { (height - 1) * stride + w3 };"
        too_short = "src.len() < need"
    stride_chk = "if stride < w3 { return Err(ConvertError::StrideTooSmall); }"
    buf_chk = f"if {too_short} {{ return Err(ConvertError::BufferTooShort); }}"
    checks = stride_chk + buf_chk if order == "stride_first" else buf_chk + stride_chk
    return f"""
pub fn rgb_to_bgr(src: &[u8], width: usize, height: usize, stride: usize) -> Result<Vec<u8>, ConvertError> {{
    {w3}
    {need}
    {checks}
    if w3 == 0 || height == 0 {{ return Ok(Vec::new()); }}
    let mut out = Vec::new();
    for row in src.chunks(stride).take(height) {{
        for p in ({row}).chunks_exact(3) {{ out.extend_from_slice(&[{pixel}]); }}
    }}
    Ok(out)
}}
"""


ALT_INDEX_U128 = """
pub fn rgb_to_bgr(src: &[u8], width: usize, height: usize, stride: usize) -> Result<Vec<u8>, ConvertError> {
    if (stride as u128) < (width as u128) * 3 { return Err(ConvertError::StrideTooSmall); }
    let need: u128 = if height == 0 { 0 } else { (height as u128 - 1) * stride as u128 + width as u128 * 3 };
    if (src.len() as u128) < need { return Err(ConvertError::BufferTooShort); }
    let mut out = vec![0u8; width * height * 3];
    let mut o = 0;
    for y in 0..height {
        for x in 0..width {
            let i = y * stride + x * 3;
            out[o] = src[i + 2]; out[o + 1] = src[i + 1]; out[o + 2] = src[i];
            o += 3;
        }
    }
    Ok(out)
}
pub fn rgb_to_bgr_in_place(buf: &mut [u8]) -> Result<(), ConvertError> {
    if buf.len() % 3 != 0 { return Err(ConvertError::NotMultipleOfThree); }
    let mut i = 0;
    while i < buf.len() { let t = buf[i]; buf[i] = buf[i + 2]; buf[i + 2] = t; i += 3; }
    Ok(())
}
"""

ALT_ITER = """
pub fn rgb_to_bgr(src: &[u8], width: usize, height: usize, stride: usize) -> Result<Vec<u8>, ConvertError> {
    let row = width.checked_mul(3).filter(|&r| r <= stride).ok_or(ConvertError::StrideTooSmall)?;
    if height == 0 || row == 0 {
        return if height == 0 || src.len() >= (height - 1).checked_mul(stride).ok_or(ConvertError::BufferTooShort)? { Ok(vec![]) } else { Err(ConvertError::BufferTooShort) };
    }
    let need = (height - 1).checked_mul(stride).and_then(|n| n.checked_add(row)).ok_or(ConvertError::BufferTooShort)?;
    let src = src.get(..need).ok_or(ConvertError::BufferTooShort)?;
    Ok((0..height).flat_map(|y| src[y * stride..y * stride + row].chunks(3).flat_map(|p| [p[2], p[1], p[0]])).collect())
}
pub fn rgb_to_bgr_in_place(buf: &mut [u8]) -> Result<(), ConvertError> {
    if buf.len() % 3 != 0 { return Err(ConvertError::NotMultipleOfThree); }
    buf.chunks_mut(3).for_each(|p| p.reverse());
    Ok(())
}
"""

BAD_IN_PLACE_SWAP_FIRST = """
pub fn rgb_to_bgr_in_place(buf: &mut [u8]) -> Result<(), ConvertError> {
    for p in buf.chunks_exact_mut(3) { p.swap(0, 2); }
    if buf.len() % 3 != 0 { return Err(ConvertError::NotMultipleOfThree); }
    Ok(())
}
"""

STUB = (TASK / "workspace/src/lib.rs").read_text()

# (name, lib.rs, expected failing checks; None = must pass)
# A last row that must be padded also rejects packed images, so it fails swap too.
CASES = [
    ("unchanged stub", STUB, {"swap", "stride", "errors", "overflow", "in_place", "involution"}),
    ("R and G swapped", HEAD + converter(pixel="p[1], p[0], p[2]") + GOOD_IN_PLACE, {"swap", "stride", "involution"}),
    ("padding copied", HEAD + converter(row="row") + GOOD_IN_PLACE, {"stride", "involution"}),
    ("last row must be padded", HEAD + converter(needed="all_padded") + GOOD_IN_PLACE, {"swap", "stride", "involution"}),
    ("unchecked arithmetic", HEAD + converter(check="unchecked") + GOOD_IN_PLACE, {"overflow"}),
    ("checks in wrong order", HEAD + converter(order="buffer_first") + GOOD_IN_PLACE, {"errors"}),
    ("in-place swaps before length check", HEAD + converter() + BAD_IN_PLACE_SWAP_FIRST, {"in_place"}),
    ("correct: oracle parts", HEAD + converter() + GOOD_IN_PLACE, None),
    ("correct: u128 index loop", HEAD + ALT_INDEX_U128, None),
    ("correct: iterator chain", HEAD + ALT_ITER, None),
]


def grade(lib_rs: str) -> dict:
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp) / "work"
        shutil.copytree(TASK / "workspace", work)
        (work / "src/lib.rs").write_text(lib_rs)
        result = Path(tmp) / "result.json"
        env = dict(os.environ, RESULT_FILE=str(result), TASK_DIR=str(TASK))
        proc = subprocess.run(
            ["bash", str(TASK / "tests/grade.sh"), str(work)], env=env, capture_output=True, text=True, check=False
        )
        checks = json.loads(result.read_text())["checks"] if result.exists() else {}
        return {"exit": proc.returncode, "checks": checks}


def main() -> int:
    bad = 0
    for name, lib, expect_fail in CASES:
        r = grade(lib)
        failed = {k for k, v in r["checks"].items() if not v}
        if expect_fail is None:
            ok = r["exit"] == 0 and not failed
        else:
            ok = r["exit"] != 0 and failed == expect_fail
        bad += not ok
        print(
            f"{'ok  ' if ok else 'MISS'} {name:38s} exit={r['exit']} failed={sorted(failed)} expected={sorted(expect_fail or [])}"
        )
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
