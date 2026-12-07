# Fixed-point mapping benchmark

The model receives the floating-point CRFB coefficients and a standard-library
evaluator. It submits a straight-line signed integer update. The hidden grader
loads the trusted evaluator from the task source, runs the public and hidden
tone cases and a DC step sequence, and records the lower-is-better arithmetic
score for passing submissions. No MCU, firmware toolchain, or Python package
installation is required.

## Arithmetic baseline

The reference in `solution/baseline.py` uses Q30 coefficients and Q28 states.
It skips zero coefficients, shifts for unity coefficients, shares the input
product across the first two states, and chooses between pre-rounded constants
for the two feedback polarities. It retains the original grouping and rounding
of the matrix products and clamps the states to ±4 in state units.

The baseline costs **134 points per sample** for 55 operations. It has five
64-bit multiplies, eight 64-bit comparisons, eight 64-bit selects, 17 64-bit
adds, six 64-bit left shifts, five 64-bit right shifts, and six 32-bit
operations. It stores four 32-bit state registers. On the ten graded tones,
its minimum SQNR and SINAD are both 114.461 dB, at about 19.04 kHz and amplitude
0.59.

A second mapping passed the same checks at 94 points with the same minimum
SQNR and SINAD. For each of the two state pairs, it extracts the unity
contribution from the near-unity coefficient and reuses the rounded resonator
product in both updates. This also removes the six wide left shifts used to
express unity terms in the direct form.

The draft's CSD coefficient experiment is evidence about quantization error.
It uses the original multiply-based update, so its reported SQNR cannot be
used to assign a shift/add score. The task scores only the submitted update
that produced the measured bitstream. The arithmetic weights are a ranking
rule and are expressed in points per sample.

Run `python3 -m llm_bench check fixedpoint-mapping` to validate the starter and
reference solution. Passing model runs include a score in the model's
`results.jsonl` and the scored-runs section of its `RESULTS.md`.
