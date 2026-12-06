#!/usr/bin/env bash
# Oracle: apply.sh <workdir> writes the reference implementation.
set -euo pipefail
WORK="$1"
mkdir -p "$WORK/src"
cat > "$WORK/src/lib.rs" <<'RUST'
//! Conversion of 8-bit RGB image buffers to BGR.

/// The reasons why a conversion can fail.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum ConvertError {
    /// `stride` is smaller than `width * 3`.
    StrideTooSmall,
    /// `src` has fewer bytes than the image needs.
    BufferTooShort,
    /// The buffer length is not a multiple of 3.
    NotMultipleOfThree,
}

/// Converts an RGB image with padded rows to a packed BGR image.
pub fn rgb_to_bgr(
    src: &[u8],
    width: usize,
    height: usize,
    stride: usize,
) -> Result<Vec<u8>, ConvertError> {
    let row_bytes = match width.checked_mul(3) {
        Some(n) if n <= stride => n,
        _ => return Err(ConvertError::StrideTooSmall),
    };
    let needed = match height {
        0 => Some(0),
        h => (h - 1).checked_mul(stride).and_then(|n| n.checked_add(row_bytes)),
    };
    match needed {
        Some(n) if n <= src.len() => {}
        _ => return Err(ConvertError::BufferTooShort),
    }
    if row_bytes == 0 || height == 0 {
        return Ok(Vec::new());
    }
    let mut out = Vec::with_capacity(row_bytes * height);
    for row in src.chunks(stride).take(height) {
        for px in row[..row_bytes].chunks_exact(3) {
            out.extend_from_slice(&[px[2], px[1], px[0]]);
        }
    }
    Ok(out)
}

/// Converts a packed RGB buffer to BGR in place.
pub fn rgb_to_bgr_in_place(buf: &mut [u8]) -> Result<(), ConvertError> {
    if buf.len() % 3 != 0 {
        return Err(ConvertError::NotMultipleOfThree);
    }
    for px in buf.chunks_exact_mut(3) {
        px.swap(0, 2);
    }
    Ok(())
}
RUST
