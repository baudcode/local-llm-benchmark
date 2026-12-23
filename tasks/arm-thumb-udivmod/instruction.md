# Optimize unsigned division on Cortex-M0+

Implement `udivmod` in `div.S`. Minimize the mean cycle count across a mix of small divisors, powers of two, boundary cases and general 32-bit operands. Only `div.S` is graded. Get a correct version working before tuning it. Run `python3 smoke.py` to test your work. The workspace includes a C reference for the arithmetic.

Use this custom calling convention.

| Register | Entry | Return |
|---|---|---|
| r0 | unsigned dividend n | floor(n / d) |
| r1 | unsigned divisor d | n modulo d |
| r2–r7 | unspecified | scratch |

When d is zero, return 0xffffffff in r0 and n in r1. You may change the flags. Do not rely on initial flags or scratch values.

Work in small steps so the grader can give credit if you run out of time.

1. Read the starter and immediately write a short routine that handles zero divisors and n < d. Return from the other cases too, even if the answer is still wrong. Run the smoke test before planning the full algorithm.
2. Implement general division and check both outputs. Save each working version in `div.S`.
3. Use your remaining time to reduce cycles. The grader sees the final file only.

Use Clang unified Thumb assembly for ARMv6-M. The first instruction in the text section must be the entry point. Use at most 1024 bytes and finish within 1500 instructions per input. Use only 16-bit arithmetic, comparisons, logic, shifts, moves, byte reversal and extensions on r0–r7, NOP, and direct conditional or unconditional branches inside the routine. Return with `bx lr`. No multiplication, division instructions, memory accesses, stack, calls, external files or data. Keep the starter directives. See `runner.py` for the precise restrictions.

Each instruction costs one cycle, plus one extra cycle for a taken branch including return. This models zero wait states. Correctness is worth 60 points, with partial credit for returning and for correct quotients and remainders. Speed earns up to 40 additional points once all cases pass.

Use the starter directives only and keep labels on lines of their own. Use ASCII source up to 64 KiB with `@` or `//` comments. Conditional branches to the immediately following instruction are excluded. See `builder.py` and `validate.py` for the source and opcode checks.

The grader awards 5 points for a valid binary and 10 proportional to the fraction of cases that return. Basic and boundary cases each contribute 5 for quotients and 5 for remainders. General cases contribute 15 for quotients and 10 for remainders. Each category earns proportional credit. Speed points decrease linearly from 40 at 80 cycles or less to zero at 450 cycles or more.
