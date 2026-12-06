# Call the Rust RGB-to-BGR converter from Node.js through WebAssembly

The work folder is a Rust library crate, `rgb_bgr`. `src/lib.rs` contains a finished and tested function:

```rust
pub fn rgb_to_bgr(src: &[u8], width: usize, height: usize, stride: usize)
    -> Result<Vec<u8>, ConvertError>
```

It converts an RGB image with padded rows (`stride` bytes from the start of one row to the start of the next row) to a packed BGR image. It returns `Err(ConvertError::StrideTooSmall)` or `Err(ConvertError::BufferTooShort)` for invalid input. Read its documentation and code in `src/lib.rs`.

Your task: compile this Rust code to WebAssembly and make it available to Node.js through a JavaScript module. The conversion must run in the WebAssembly module. Do not write the conversion again in JavaScript.

## What to deliver

| File | Content |
|---|---|
| `build.sh` | A script that builds the WebAssembly module and writes it to `pkg/rgb_bgr.wasm`. The grader runs `bash build.sh` in the root of the work folder. |
| `pkg/rgb_bgr.js` | An ES module that loads `rgb_bgr.wasm` and exports the JavaScript API below. |

You can change `Cargo.toml` and add code to `src/lib.rs`. Keep these items:

- The package name and the library name `rgb_bgr`.
- The Rust functions `rgb_to_bgr` and `rgb_to_bgr_in_place` and the type `ConvertError`, with their behaviour. The grader runs the native Rust tests of the library again with `cargo test --release`, so the crate must still build as a normal Rust library for the host.

Build rules:

- Use the target `wasm32-unknown-unknown`. It is installed. Rust is 1.98.
- Use the Rust standard library only. Do not add crates. There is no network access, so `wasm-bindgen`, `wasm-pack` and other downloads are not available.
- Use no npm packages. `pkg/rgb_bgr.js` can import only built-in Node.js modules (`node:fs`, `node:url` and so on).

## JavaScript API of `pkg/rgb_bgr.js`

```js
export async function init();
export function rgbToBgr(pixels, width, height, stride);
```

- `init()` loads and instantiates `rgb_bgr.wasm` from the same folder as `rgb_bgr.js`, whatever the current working folder is. If the file cannot be loaded, the promise must reject.
- `rgbToBgr(pixels, width, height, stride)` calls the Rust function `rgb_to_bgr` in the WebAssembly module.
  - `pixels` is a `Uint8Array`. `width`, `height` and `stride` are non-negative integers below 2^31.
  - On success, it returns a new `Uint8Array` with the packed BGR bytes. The caller can keep this array after later calls.
  - On an error, it throws an `Error`. Its `message` is the name of the variant: `"StrideTooSmall"` or `"BufferTooShort"`.
  - It does not change `pixels`.
  - It works again after an error, and it works for many calls in sequence. Do not leak the memory of each call.
- The grader calls `init()` one time and then calls `rgbToBgr` many times, with images up to 640 × 480 pixels.

Example:

```js
import { init, rgbToBgr } from "./pkg/rgb_bgr.js";
await init();
rgbToBgr(new Uint8Array([1, 2, 3]), 1, 1, 3); // Uint8Array [3, 2, 1]
```

## How the result is graded

The grader copies the work folder, runs `bash build.sh`, and imports `pkg/rgb_bgr.js` in Node.js 22.20. It then:

- tests `init` and `rgbToBgr` with many images, strides and invalid inputs;
- makes sure that the converted bytes are in the memory of the WebAssembly module;
- copies `pkg/` without `rgb_bgr.wasm` to another folder, imports the module from there, and makes sure that `init()` rejects.

## Tips

- `cargo` is in `~/.cargo/bin`. If the shell does not find it, run `export PATH="$HOME/.cargo/bin:$PATH"`.
- `node` is on the `PATH`. Use it to test your module with a short script.
