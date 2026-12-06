# Provenance

Created 2026-12-05 from a task idea of the user ("a Rust function that converts an image from RGB to BGR").

- **Expected answers:** `hidden_rgb_bgr.rs` computes them with its own per-pixel index loop (`expected`), not with the oracle. The input bytes come from a fixed 64-bit LCG in the test file. Two cases (`[1,2,3]` and the 2×2 stride-8 image) have hand-checked bytes: each is a reversal of 3-byte groups that one can read directly.
- **Error cases** follow the rules of `instruction.md`: stride check before buffer check; the smallest buffer is `(height-1)*stride + width*3`; overflowing sizes are compared with their true values.
- **Scope decision (user, 2026-12-05):** stride and typed errors are in scope, so that a plain swap does not pass.
- **Grader proof:** `probe_grader.py` grades 7 wrong and 3 other correct implementations. Each wrong one fails exactly the expected checks.
