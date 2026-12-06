//! Hidden tests for rgb_bgr. Test name prefixes map to grader checks.

use rgb_bgr::{rgb_to_bgr, rgb_to_bgr_in_place, ConvertError};

struct Lcg(u64);

impl Lcg {
    fn byte(&mut self) -> u8 {
        self.0 = self.0.wrapping_mul(6364136223846793005).wrapping_add(1442695040888963407);
        (self.0 >> 33) as u8
    }
    fn bytes(&mut self, n: usize) -> Vec<u8> {
        (0..n).map(|_| self.byte()).collect()
    }
}

fn expected(src: &[u8], width: usize, height: usize, stride: usize) -> Vec<u8> {
    let mut out = vec![0u8; width * height * 3];
    for y in 0..height {
        for x in 0..width {
            for k in 0..3 {
                out[(y * width + x) * 3 + k] = src[y * stride + x * 3 + (2 - k)];
            }
        }
    }
    out
}

fn min_len(width: usize, height: usize, stride: usize) -> usize {
    if height == 0 { 0 } else { (height - 1) * stride + width * 3 }
}

fn check_case(seed: u64, width: usize, height: usize, stride: usize, extra: usize) {
    let mut rng = Lcg(seed);
    let src = rng.bytes(min_len(width, height, stride) + extra);
    let before = src.clone();
    let got = rgb_to_bgr(&src, width, height, stride);
    assert_eq!(got, Ok(expected(&src, width, height, stride)), "w={width} h={height} stride={stride} extra={extra}");
    assert_eq!(src, before);
}

#[test]
fn swap_single_pixel() {
    assert_eq!(rgb_to_bgr(&[1, 2, 3], 1, 1, 3), Ok(vec![3, 2, 1]));
}

#[test]
fn swap_two_pixels_known() {
    assert_eq!(rgb_to_bgr(&[10, 20, 30, 40, 50, 60], 2, 1, 6), Ok(vec![30, 20, 10, 60, 50, 40]));
}

#[test]
fn swap_packed_random() {
    for (i, &(w, h)) in [(1, 1), (7, 3), (3, 7), (64, 1), (1, 64), (640, 480)].iter().enumerate() {
        check_case(100 + i as u64, w, h, w * 3, 0);
    }
}

#[test]
fn swap_zero_sizes() {
    assert_eq!(rgb_to_bgr(&[], 0, 0, 0), Ok(vec![]));
    assert_eq!(rgb_to_bgr(&[], 5, 0, 15), Ok(vec![]));
    assert_eq!(rgb_to_bgr(&[], 0, 5, 0), Ok(vec![]));
    assert_eq!(rgb_to_bgr(&[9; 8], 0, 3, 4), Ok(vec![]));
}

#[test]
fn stride_known_padding() {
    // 2x2 image, stride 8: two padding bytes (0xEE) after row 0, none after row 1.
    let src = [1, 2, 3, 4, 5, 6, 0xEE, 0xEE, 7, 8, 9, 10, 11, 12];
    assert_eq!(rgb_to_bgr(&src, 2, 2, 8), Ok(vec![3, 2, 1, 6, 5, 4, 9, 8, 7, 12, 11, 10]));
}

#[test]
fn stride_random_padded() {
    let cases = [(7, 3, 22), (7, 3, 26), (1, 5, 4), (13, 11, 64), (640, 480, 1924), (33, 2, 100)];
    for (i, &(w, h, s)) in cases.iter().enumerate() {
        check_case(200 + i as u64, w, h, s, 0);
    }
}

#[test]
fn stride_exact_min_len_last_row_unpadded() {
    // The buffer ends exactly after the last pixel; the last row has no padding.
    check_case(300, 5, 4, 20, 0);
    assert_eq!(rgb_to_bgr(&vec![0u8; min_len(5, 4, 20)], 5, 4, 20).map(|v| v.len()), Ok(60));
}

#[test]
fn stride_extra_trailing_bytes_ignored() {
    check_case(310, 4, 3, 12, 7);
    check_case(311, 4, 3, 17, 1);
}

#[test]
fn errors_small_stride() {
    assert_eq!(rgb_to_bgr(&[0; 100], 4, 2, 11), Err(ConvertError::StrideTooSmall));
    assert_eq!(rgb_to_bgr(&[0; 100], 1, 1, 0), Err(ConvertError::StrideTooSmall));
    // Both conditions hold: the stride check comes first.
    assert_eq!(rgb_to_bgr(&[0; 2], 4, 2, 11), Err(ConvertError::StrideTooSmall));
}

#[test]
fn errors_buffer_too_short() {
    let need = min_len(5, 4, 20);
    assert_eq!(rgb_to_bgr(&vec![0u8; need - 1], 5, 4, 20), Err(ConvertError::BufferTooShort));
    assert_eq!(rgb_to_bgr(&[1, 2], 1, 1, 3), Err(ConvertError::BufferTooShort));
    assert_eq!(rgb_to_bgr(&[], 1, 1, 3), Err(ConvertError::BufferTooShort));
}

#[test]
fn overflow_width_times_three() {
    let w = usize::MAX / 2;
    assert_eq!(rgb_to_bgr(&[0; 16], w, 1, usize::MAX), Err(ConvertError::StrideTooSmall));
}

#[test]
fn overflow_min_len() {
    assert_eq!(rgb_to_bgr(&[0; 16], 1, usize::MAX, 3), Err(ConvertError::BufferTooShort));
    assert_eq!(rgb_to_bgr(&[0; 16], 2, 3, usize::MAX / 2), Err(ConvertError::BufferTooShort));
}

#[test]
fn in_place_matches_packed() {
    for (i, n) in [0usize, 1, 2, 17, 307_200].iter().enumerate() {
        let mut rng = Lcg(400 + i as u64);
        let src = rng.bytes(n * 3);
        let mut buf = src.clone();
        assert_eq!(rgb_to_bgr_in_place(&mut buf), Ok(()));
        assert_eq!(buf, expected(&src, *n, 1, n * 3), "pixels={n}");
    }
}

#[test]
fn in_place_rejects_bad_length_unchanged() {
    for n in [1usize, 2, 4, 5, 3001] {
        let mut buf: Vec<u8> = (0..n as u32).map(|v| v as u8).collect();
        let before = buf.clone();
        assert_eq!(rgb_to_bgr_in_place(&mut buf), Err(ConvertError::NotMultipleOfThree), "len={n}");
        assert_eq!(buf, before, "len={n}");
    }
}

#[test]
fn involution_twice_is_identity() {
    let mut rng = Lcg(500);
    let src = rng.bytes(min_len(9, 6, 31));
    let once = rgb_to_bgr(&src, 9, 6, 31).unwrap();
    let twice = rgb_to_bgr(&once, 9, 6, 27).unwrap();
    assert_eq!(twice, expected(&src, 9, 6, 31).chunks(3).flat_map(|p| [p[2], p[1], p[0]]).collect::<Vec<_>>());
    let mut buf = once.clone();
    rgb_to_bgr_in_place(&mut buf).unwrap();
    assert_eq!(buf, twice);
}
