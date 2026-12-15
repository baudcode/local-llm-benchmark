# Align an unsigned divisor without overflow

Given unsigned 32-bit n in r0 and d in r1 with 1 ≤ d ≤ n, find the largest k such that d × 2ᵏ ≤ n. Return d × 2ᵏ in r0 and 2ᵏ in r1. The entry label stays udivmod for compatibility.

For (100, 7) return (56, 8). For (5, 5) return (5, 1). For (0xffffffff, 1) return (0x80000000, 0x80000000).

Start with a mask of 1. Double the divisor and mask together while the divisor is at most floor(n/2). Compare unsigned before shifting to avoid overflow. Stop after alignment.

Edit `div.S` directly. Keep the starter directives and put each label on its own line. Use 16-bit Cortex-M0+ Thumb instructions, r0–r7 and flags only. Return with `bx lr`. No memory, stack, calls, multiplication or division instructions. Use ASCII, @ comments and simple labels. Avoid conditional branches to the next instruction. Limits are 1024 bytes and 1500 executed instructions per input.

Check assembly with `clang --target=armv6m-none-eabi -mcpu=cortex-m0plus -mthumb -x assembler -c div.S -o div.o`. Only div.S is graded.

A valid binary earns 5 points, returning earns up to 10, and correct outputs earn up to 45 independently. Once all cases pass, speed earns up to 40 more, decreasing linearly from 65 to 220 mean cycles. Count one cycle per instruction and one extra per taken branch including return.
