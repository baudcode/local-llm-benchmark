# Provenance

Created 2026-12-05 as the follow-up of `rust-rgb-to-bgr` ("compile that Rust code to WebAssembly and run it"). The user first asked for a browser, then chose Node.js only on 2026-12-05: the browser grader was slower, had two failures without a found cause, and the agent sandbox has Node but possibly no browser.

- **Start code:** `workspace/src/lib.rs` is the output of `rust-rgb-to-bgr/solution/apply.sh`, unchanged. It passes the hidden tests of that task.
- **`hidden_rgb_bgr.rs`** is a copy of `rust-rgb-to-bgr/tests/hidden_rgb_bgr.rs`. Copy it again when that file changes.
- **Expected bytes in `grade_api.mjs`:** a per-pixel index loop and the same LCG as the Rust test, in JavaScript. Not from the oracle.
- **Node.js:** the grader uses `~/.nvm/versions/node/v22.20.0/bin/node` by absolute path. The agent gets the `node` of its `PATH` (Homebrew, 23.7.0 on 2026-12-05).
- **`uses_wasm_memory`:** `grade_api.mjs` wraps `WebAssembly.instantiate`, `instantiateStreaming` and `WebAssembly.Instance` before it imports the module, keeps each exported `Memory`, and looks for the converted 12,288 bytes in it. A JavaScript conversion does not leave them there.
- **`init_needs_wasm`:** the module is imported again from a copy of `pkg/` without `rgb_bgr.wasm`. Node runs from a neutral folder, so a module that loads the file relative to the current folder fails too.
- **Grader proof:** `probe_grader.py`.
