# Convert an RGB image buffer to BGR in Rust

The work folder is a Rust library crate, `rgb_bgr`. `src/lib.rs` contains the error type `ConvertError` and two stub functions. The stubs compile, but they do not convert. Replace the stubs with correct implementations.

Keep these items as they are:

- The package name and the library name `rgb_bgr` in `Cargo.toml`.
- The names and signatures of the two functions.
- The name and the three variants of `ConvertError`, and its derives.

The crate must build with `cargo build --release` (Rust 1.98). Use the Rust standard library only. Do not add dependencies.

## Image layout

An image has `width` columns and `height` rows. Each pixel has 3 bytes. In RGB order, the bytes are red, green, blue. In BGR order, the bytes are blue, green, red.

A source buffer can have padding at the end of each row. `stride` is the distance in bytes from the start of one row to the start of the next row. The pixel of row `y`, column `x` starts at byte `y * stride + x * 3`. The padding bytes are not part of the image. Their values have no meaning.

The last row does not need padding. Thus the smallest valid source buffer has `(height - 1) * stride + width * 3` bytes when `height` is 1 or more. A source buffer can be longer than this. Ignore the extra bytes.

## `rgb_to_bgr`

```rust
pub fn rgb_to_bgr(src: &[u8], width: usize, height: usize, stride: usize)
    -> Result<Vec<u8>, ConvertError>
```

Returns a new **packed** BGR image: `width * height * 3` bytes, rows one after the other, with no padding. The output pixel of row `y`, column `x` starts at byte `(y * width + x) * 3`.

Do these checks in this order:

1. If `stride < width * 3`, return `Err(ConvertError::StrideTooSmall)`.
2. If `src` has fewer bytes than the smallest valid source buffer, return `Err(ConvertError::BufferTooShort)`.

If `width` or `height` is 0 and the checks pass, return an empty vector. With `height` 0, the smallest valid source buffer has 0 bytes.

## `rgb_to_bgr_in_place`

```rust
pub fn rgb_to_bgr_in_place(buf: &mut [u8]) -> Result<(), ConvertError>
```

`buf` is a packed RGB image. Change it to BGR in place.

If the length of `buf` is not a multiple of 3, return `Err(ConvertError::NotMultipleOfThree)` and do not change `buf`. An empty buffer is valid.

## Rules for both functions

- Never panic. Return an `Err` for each invalid input that is given above.
- The sizes can be so large that `width * 3` or the smallest buffer length does not fit in a `usize`. Use the true mathematical values in the checks. For example, if `width * 3` is larger than `usize::MAX`, then `stride < width * 3` is true.
- Do not change the bytes of `src`.

## How the result is graded

A hidden test suite calls the two functions with many images (different sizes, strides and contents) and with invalid inputs. It compares each result with the expected bytes or the expected error.

`cargo` is in `~/.cargo/bin`. If the shell does not find it, run `export PATH="$HOME/.cargo/bin:$PATH"`.
