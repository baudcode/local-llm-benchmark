//! Rust port of `warp` from `reference.py`.

use std::slice;

/// Samples an RGB panorama at precomputed coordinates.
///
/// See `INSTRUCTION.md` for the memory layout of every argument.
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
    // TODO: port `warp` from reference.py. This stub writes a black image.
    let _ = (image, px, py);
    let out = slice::from_raw_parts_mut(out, height * width * 3);
    out.fill(0);
    0
}
