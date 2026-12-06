#!/usr/bin/env bash
# Oracle: apply.sh <workdir> writes the reference Rust port.
set -euo pipefail

WORK="$1"
mkdir -p "$WORK/src"
cat > "$WORK/src/lib.rs" <<'RUST'
//! Rust port of `warp` from `reference.py`, with the same output bytes.

use std::slice;

/// Maps a pixel of the boundary image to the source pixel that it copies.
///
/// The boundary image has `height + 2` rows and `width + 2` columns. Columns
/// wrap around the seam and the pole rows mirror the first or last row.
fn padded_location(y: usize, x: usize, height: usize, width: usize) -> (usize, usize) {
    if y == 0 || y == height + 1 {
        let edge_row = if y == 0 { 0 } else { height - 1 };
        if x == 0 {
            (edge_row, 0)
        } else if x == width + 1 {
            (edge_row, width - 1)
        } else if x <= width / 2 {
            (edge_row, width - x)
        } else {
            // The reference fills the second half of both pole rows from row 0.
            (0, width - x)
        }
    } else if x == 0 {
        (y - 1, width - 1)
    } else if x == width + 1 {
        (y - 1, 0)
    } else {
        (y - 1, x - 1)
    }
}

/// Splits a 1-based coordinate into a 0-based index and SciPy's two linear weights.
///
/// SciPy computes the second weight as one minus the first weight.
fn split(coordinate: f64, last: usize) -> (usize, f64, f64) {
    let base = coordinate.floor();
    let weight0 = 1.0 - (coordinate - base);
    let index = (base as usize).saturating_sub(1).min(last);
    (index, weight0, 1.0 - weight0)
}

/// Samples an RGB panorama at precomputed coordinates.
///
/// Returns 0 on success and 1 for a null pointer or an unsupported size.
///
/// # Safety
///
/// `image` and `out` must point to `height * width * 3` bytes. `px` and `py`
/// must point to `height * width` values of type `f64`.
#[no_mangle]
pub unsafe extern "C" fn warp_with_coordinates(
    image: *const u8,
    height: usize,
    width: usize,
    px: *const f64,
    py: *const f64,
    out: *mut u8,
) -> i32 {
    if image.is_null() || px.is_null() || py.is_null() || out.is_null() {
        return 1;
    }
    if height == 0 || width < 2 || width % 2 != 0 {
        return 1;
    }
    let pixels = height * width;
    let image = slice::from_raw_parts(image, pixels * 3);
    let px = slice::from_raw_parts(px, pixels);
    let py = slice::from_raw_parts(py, pixels);
    let out = slice::from_raw_parts_mut(out, pixels * 3);

    for (index, target) in out.chunks_exact_mut(3).enumerate() {
        let (x0, wx0, wx1) = split(px[index], width);
        let (y0, wy0, wy1) = split(py[index], height);
        let corners = [
            (padded_location(y0, x0, height, width), wy0, wx0),
            (padded_location(y0, x0 + 1, height, width), wy0, wx1),
            (padded_location(y0 + 1, x0, height, width), wy1, wx0),
            (padded_location(y0 + 1, x0 + 1, height, width), wy1, wx1),
        ];
        for (channel, value) in target.iter_mut().enumerate() {
            // Same operation order as SciPy: row weight, column weight, then the sum.
            let mut sum = 0.0;
            for ((row, col), wy, wx) in corners {
                let sample = image[(row * width + col) * 3 + channel] as f64 / 255.0;
                sum += (sample * wy) * wx;
            }
            *value = (sum * 255.0) as u8;
        }
    }
    0
}
RUST
