# Verilog CORDIC Sine/Cosine

Implement a compact synthesizable Verilog-2005 iterative rotation CORDIC that computes sine and cosine from a 16-bit phase input where one full turn equals 65536 counts. Keep the port names, widths and directions from `cordic.v`. The phase is unsigned and both outputs are signed.

## Verification and completion

Run `python3 verify.py` before submitting. Use the supplied verifier as the authority for clock timing and numerical checks. It simulates all 65,536 phases in RTL, checks reset and busy behavior, and reports the Yosys cell count. Leave `verify.py` and `verify.v` unchanged.

**When verification passes with fewer than 1,500 cells, call `finish` immediately.** You do not need a perfect area score.

If verification passes at 1,500 cells or more, further optimization is optional. Save a copy of the passing `cordic.v` before optimizing. Run the verifier after every change. If a change fails, restore the last passing version and verify it again before submitting. Correctness takes priority over area.

## Functional Requirements

Compute `round(16384 * sin(2*pi*phase/65536))` and `round(16384 * cos(2*pi*phase/65536))` with tolerance +/-5 integer each.

The grader samples 512 phases after synthesis. Timing and the two outputs earn proportional credit independently. It samples both outputs at edge 16 even if `done` is incorrect.

## Synthesis (5 points)

The mapped design must contain at least one D flip-flop. An empty module earns zero points.

The module must be synthesizable. No multipliers, dividers, modulo, real numbers, initial blocks, preprocessor directives, system tasks (except $signed and $unsigned), external files, or simulation tricks. No attributes, strings, or escaped identifiers. Single file cordic.v, max 64 KiB.

## Reset (5 points)

Synchronous active-high reset aborts any in-progress work and clears done.

## Protocol (10 points)

Accept a one-cycle start pulse on the rising edge while idle. Ignore start while busy. Assert done high for exactly one cycle at rising edge 16 after the acceptance edge (acceptance edge is edge 0). Outputs are valid on that done cycle only. Next start is possible at edge 17.

Drive `start` and `phase` before edge 0. Sample `done` after the registered updates at each rising edge. It must be low at edges 0 through 15, high at edge 16, and low again at edge 17.

## Sine Output (25 points)

sin_out must be correct within +/-5 for all 65536 phase values.

## Cosine Output (25 points)

cos_out must be correct within +/-5 for all 65536 phase values.

## Area (30 points, only scored after full correctness)

Earn `30 * clamp((4000 - gates) / 3000, 0, 1)` points. Yosys runs `synth -top cordic -flatten -noabc` followed by `abc -g simple` and `clean`. Each mapped cell counts once, including flip-flops. Lower counts are better.

## Algorithm Hints

Reduce to +/- quarter turn by negating initial x for the middle half of the phase range. Use 15 CORDIC rotations i=0..14 with signed arithmetic right shifts. The atan table in phase units is shown below.

```
[8192, 4836, 2555, 1297, 651, 326, 163, 81, 41, 20, 10, 5, 3, 1, 1]
```

Initialize x to 159188 (approximately `16384 * 16 * 0.607252935`, with four fractional guard bits). Use signed 20-bit arithmetic internally. Round on the final cycle.

## Files

- `cordic.v` — your implementation (port skeleton provided)
- `smoke.v` — optional smoke testbench for Icarus Verilog
