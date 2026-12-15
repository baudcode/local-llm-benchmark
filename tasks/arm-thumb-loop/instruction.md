# Complete the unsigned division loop

Complete the routine at .L3. The starter handles division by zero and aligns the divisor. At .L3, r0 holds the unsigned dividend, r1 the shifted divisor, r2 a one-bit mask and r3 the quotient so far (initially zero).

If r0 ≥ r1 unsigned, subtract r1 from r0 and OR r2 into r3. Halve r1 and r2 with logical shifts. Repeat while the mask is nonzero. Finally return the quotient in r0 and remainder in r1. Save the remainder before overwriting it.

For original inputs (100, 7) return (14, 2). For (2, 5) return (0, 2). For (n, 0) preserve the starter's result (0xffffffff, n). All inputs are unsigned 32-bit.

Edit `div.S` directly. Keep the starter directives and put each label on its own line. Use 16-bit Cortex-M0+ Thumb instructions, r0–r7 and flags only. Return with `bx lr`. No memory, stack, calls, multiplication or division instructions. Use ASCII, @ comments and simple labels. Avoid conditional branches to the next instruction. Limits are 1024 bytes and 1500 executed instructions per input.

Check assembly with `clang --target=armv6m-none-eabi -mcpu=cortex-m0plus -mthumb -x assembler -c div.S -o div.o`. Only div.S is graded.

A valid binary earns 5 points, returning earns up to 10, and correct outputs earn up to 45 independently. Once all cases pass, speed earns up to 40 more, decreasing linearly from 80 to 450 mean cycles. Count one cycle per instruction and one extra per taken branch including return.
