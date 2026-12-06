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
///
/// TODO: this stub copies the input. Replace it.
pub fn rgb_to_bgr(
    src: &[u8],
    width: usize,
    height: usize,
    stride: usize,
) -> Result<Vec<u8>, ConvertError> {
    let _ = (width, height, stride);
    Ok(src.to_vec())
}

/// Converts a packed RGB buffer to BGR in place.
///
/// TODO: this stub does nothing. Replace it.
pub fn rgb_to_bgr_in_place(buf: &mut [u8]) -> Result<(), ConvertError> {
    let _ = buf;
    Ok(())
}
