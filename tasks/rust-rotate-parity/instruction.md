# Port the panorama warp sampler to Rust

`reference.py` rotates a 360° panorama (equirectangular image). It has two parts:

1. `rotation_coordinates(height, width, R)` computes with NumPy where each output pixel reads from the input.
2. `warp(image, Px, Py)` builds a padded "boundary image", samples it at these coordinates with SciPy `map_coordinates(order=1)`, and converts the result to `uint8`.

Your task: port part 2, the function `warp`, to Rust. The Rust result must be **bit-exact**: each output byte must be equal to the byte that `reference.warp` returns. A difference of 1 in one byte is a failure.

Part 1 stays in Python. Do not port the coordinate computation.

## What to deliver

The work folder is a Rust crate (`Cargo.toml`, `src/lib.rs`). `src/lib.rs` contains a stub that compiles but writes a black image. Replace the stub with a correct port.

Keep these items as they are:

- The package name `rotate_parity`, the library name `rotate_parity`, and the crate type `cdylib` in `Cargo.toml`.
- The exported function name and signature (see below).

The crate must build with `cargo build --release` (Rust 1.98). The build must produce the dynamic library `target/release/librotate_parity.dylib` on macOS (`librotate_parity.so` on Linux). The Rust standard library is sufficient for this task.

Do not change the behaviour of `reference.py`. The grader uses its own copy of that file.

## The function

```rust
#[no_mangle]
pub unsafe extern "C" fn warp_with_coordinates(
    image: *const u8,
    height: usize,
    width: usize,
    px: *const f64,
    py: *const f64,
    out: *mut u8,
) -> i32
```

The equivalent C declaration:

```c
int32_t warp_with_coordinates(const uint8_t *image, size_t height, size_t width,
                              const double *px, const double *py, uint8_t *out);
```

Arguments:

| Argument | Content |
|---|---|
| `image` | The input panorama, `height * width * 3` bytes. Row-major order, RGB interleaved: the byte of row `r`, column `c`, channel `k` is at index `(r * width + c) * 3 + k`. This is the memory of a C-contiguous NumPy `uint8` array of shape `(height, width, 3)`. |
| `height`, `width` | The image size in pixels. `height` is 1 or more. `width` is even, and 2 or more. The sizes are not always in the ratio 2:1. |
| `px` | `height * width` values of type `f64`, row-major: the value for the output pixel in row `r`, column `c` is at index `r * width + c`. This is the array `Px` from `rotation_coordinates`, as a C-contiguous `float64` array. |
| `py` | The array `Py` from `rotation_coordinates`, in the same layout as `px`. |
| `out` | The output buffer, `height * width * 3` bytes, in the same layout as `image`. The caller allocates it. Its initial content is not defined. |

The function must:

- write the result of `reference.warp(image, Px, Py)` to `out`;
- return `0`;
- not change `image`, `px` or `py`, and not write outside the `height * width * 3` bytes of `out`.

The grader calls the function only with coordinates that `rotation_coordinates` returns for a rotation matrix. For these coordinates, `1.5 <= Px <= width + 1.5` and `1.5 <= Py <= height + 1.5`.

## How the result is graded

The grader builds the crate with `cargo build --release` and loads the dynamic library with Python `ctypes`. It compares the output of `warp_with_coordinates` with the output of `reference.warp` for many panoramas and rotations. The comparison is exact (`numpy.array_equal`).

The grader runs the reference with Python 3.12, NumPy 2.2.6 and SciPy 1.16.3.

## Helper

`rust_warp.py` loads the built library with `ctypes` and calls the function with NumPy arrays:

```python
import numpy as np
import reference
import rust_warp

image = np.random.default_rng(0).integers(0, 256, (32, 64, 3), dtype=np.uint8)
Px, Py = reference.rotation_coordinates(32, 64, reference.pry_to_r_mat([5, 4, 0]))
expected = reference.warp(image, Px, Py)
actual = rust_warp.warp(rust_warp.load(), image, Px, Py)
```

Note that `Px` and `Py` from `rotation_coordinates` are not C-contiguous. `rust_warp.warp` converts them with `numpy.ascontiguousarray` before the call, and the grader does the same.

To run Python with the same package versions as the grader:

```sh
uv run --no-project --python 3.12 --default-index https://pypi.org/simple \
  --with numpy==2.2.6 --with scipy==1.16.3 python your_script.py
```

`cargo` is in `~/.cargo/bin`. If the shell does not find it, run `export PATH="$HOME/.cargo/bin:$PATH"`.
