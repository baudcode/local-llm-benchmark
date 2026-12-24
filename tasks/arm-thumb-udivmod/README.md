# Cortex-M0+ unsigned division benchmark

## Independent tasks

Each task starts in a fresh workspace and earns up to 100 points. No task depends on a previous submission. The loop stage supplies the setup code, so its score measures completion of a partially implemented routine. The full task starts with assembly directives and requires the complete routine.

| Task | Work to complete | Reference mean cycles | Reference points |
|---|---|---:|---:|
| [arm-thumb-cases](../arm-thumb-cases/instruction.md) | Handle zero, one, equality and dividends smaller than the divisor | 9.79 | 97 |
| [arm-thumb-align](../arm-thumb-align/instruction.md) | Align the divisor and return its bit mask without overflow | 56.73 | 100 |
| [arm-thumb-loop](../arm-thumb-loop/instruction.md) | Complete the shift and subtract loop after supplied initialization | 193.35 | 88 |
| [arm-thumb-udivmod](instruction.md) | Implement and optimize the complete unsigned division routine | 193.35 | 88 |

Run these commands from the repository root with a configured model alias.

```sh
python3 -m llm_bench check arm-thumb-cases,arm-thumb-align,arm-thumb-loop,arm-thumb-udivmod
python3 -m llm_bench run arm-thumb-cases,arm-thumb-align,arm-thumb-loop --model <alias> --runs 1 --max-minutes 12
python3 -m llm_bench run arm-thumb-udivmod --model <alias> --runs 1
```

The tasks share a common grader, emulator and dependency lock through relative links. Keep the four task directories together. Each task has 10 basic, 20 boundary and 480 seeded cases. The special-case tests divide the seeded inputs evenly among the four rules. Alignment tests vary operand bit lengths. The loop and full tasks charge cycles for the whole routine. The first and second outputs earn separate credit, including for the aligned divisor and mask. Compare raw cycle scores within a task. Each prompt states its speed thresholds.

## Grading

Use a Linux controller with Python 3.11+, uv, Clang with ARM support and ld.lld on the harness PATH. The check installs Unicorn from the frozen lock file and verifies that each starter fails and each reference passes. Allow 150 seconds for grading. The built-in agent checks time between replies, so a long final request can overrun the budget.

The hidden grader runs the submitted source through the trusted copies of the workspace tools. The loop and full tasks test 10 basic cases, 20 boundary cases and 120 seeded cases apiece for uniform divisors, powers of two, divisors up to 256 and divisors up to 65535. Nonreturns count as wrong for both outputs. A valid run retains integer `points` even on failure. Only complete correctness earns speed points and a raw `score` equal to total modeled cycles across all 510 calls. Lower raw scores are better. The mean and worst cycle metrics on partial submissions cover correct calls only.

Unicorn executes the code. A hook accounts for one cycle per instruction and a further cycle for each taken branch, including return. This follows the zero-wait-state figures for the permitted subset in [Arm DDI 0484C, table 3-1](https://support.arm.com/documentation/ddi0484/c/CHDCICDF). The task excludes multiplication and uses a custom register convention. Hardware measurements can differ.

## Calibration

From this directory run `../arm-thumb-loop/tests/.venv/bin/python -B tests/baseline.py` after the check. It compiles the supplied restoring division loop with Clang at -O3, verifies both outputs on the grading inputs and counts dynamic instructions. The C routine uses the standard ABI and stack. Its instruction count is a lower bound on modeled cycles. This comparison includes differences in algorithm and calling convention.

With Clang 23.1.6 the supplied C routine executed 282,332 instructions (553.6 per call). The 48-byte assembly reference took 98,607 modeled cycles (193.35 per call, 454 worst case), earning 88/100. The speed scale leaves room for faster solutions. Use the same compiler version for comparisons.
