# Handle unsigned division special cases

Write only the fast paths for unsigned 32-bit division. The inputs are n in r0 and d in r1. Return the quotient in r0 and the remainder in r1. Every test falls in this list. Apply the first matching rule.

| Condition | r0 | r1 |
|---|---|---|
| d = 0 | 0xffffffff | n |
| d = 1 | n | 0 |
| n = d | 1 | 0 |
| n < d | 0 | n |

No general division loop is needed. A register containing zero can be complemented to produce all ones.

Edit `div.S` directly. Keep the starter directives and put each label on its own line. Use 16-bit Cortex-M0+ Thumb instructions, r0–r7 and flags only. Return with `bx lr`. No memory, stack, calls, multiplication or division instructions. Use ASCII, @ comments and simple labels. Avoid conditional branches to the next instruction. Limits are 1024 bytes and 1500 executed instructions per input.

Check assembly with `clang --target=armv6m-none-eabi -mcpu=cortex-m0plus -mthumb -x assembler -c div.S -o div.o`. Only div.S is graded.

A valid binary earns 5 points, returning earns up to 10, and correct outputs earn up to 45 independently. Once all cases pass, speed earns up to 40 more, decreasing linearly from 7 to 40 mean cycles. Count one cycle per instruction and one extra per taken branch including return.
