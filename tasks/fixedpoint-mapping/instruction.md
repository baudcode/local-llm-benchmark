# Map a fourth-order modulator to fixed point

Design a streaming fixed-point implementation of the floating-point architecture in `arch_params.json`. Minimize the weighted arithmetic per output sample while preserving signal quality. Choose the coefficient representation, state widths, scaling, rounding, saturation and order of operations.

The floating-point equations are `y = C·x + D1·u_float`, `v = +1 if y >= 0 else -1`, and `x_next = A·x + B1·u_float + B2·v`. The mapping receives the raw signed Q15 code `u`. The corresponding input to the floating-point equations is `u_float = u / 32768`. The output must be an integer `-1` or `+1` for every sample. The four state registers start at zero. The grader supplies samples one at a time and commits all four new register values simultaneously. Design one update that works for different input streams.

## Deliverable

Write `mapping.json` with these four keys.

- `state_bits` holds the signed widths of the four state registers, each from 2 through 32 bits.
- `ops` holds a list of operations in execution order. Each row is `[name, opcode, width, operand, ...]`. Names must be unique identifiers. Operands are signed integer literals or strings naming `u`, `s0` through `s3`, or a previous operation.
- `next` is a list of four operands specifying the next state registers.
- `output` specifies the output operand.

Operations use signed arithmetic at the declared width. An out-of-range value fails grading. Shifts require a literal count from zero up to width minus one. Right shifts are arithmetic. The input and state registers enter operations sign-extended. A value narrowed to 32 bits must fit when used.

| Opcode | Operands | Result |
|---|---|---|
| `add`, `sub`, `mul` | left, right | Sum, difference, or product |
| `shl`, `shr` | value, shift | Left or right shift |
| `ge` | left, right | 1 if left is greater than or equal to right, otherwise 0 |
| `select` | condition, if nonzero, if zero | One of the two operands |

For example, `["positive", "ge", 32, "s3", 0]` followed by `["bit", "select", 32, "positive", 1, -1]` selects a bit from a register's sign.

## Grading

Run `python3 evaluate.py mapping.json` for feedback on the four public tones. The evaluator uses only the Python standard library. The hidden grader uses additional tones. It requires at least 112 dB SQNR on every tone in the 20 Hz–20 kHz band, input-to-output tone gain from 0.98 through 1.02, and DC tracking. The evaluator reports SINAD as well. Testing uses the supplied evaluator's fixed spectral measurement, regardless of how you design the model.

The weighted operation count is the score for passing mappings. Lower is better. Each 32-bit operation costs 1. Each 64-bit operation costs 2, except a 64-bit multiply, which costs 8. Every listed operation executes once per sample and counts toward the score. Constants and reading or committing registers do not add arithmetic cost. The grader reports the operation counts and total state width. The score is a measure of arithmetic complexity, in points rather than hardware cycles.
