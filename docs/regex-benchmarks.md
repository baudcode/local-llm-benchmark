# Regex benchmarks

Run the five graders and then the [saved experiment](../config/regex-feedback.toml) from the repository root.

```sh
python3 -m llm_bench check regex-bre,regex-ere,regex-captures,regex-raw,regex-monitor
python3 -m llm_bench run --config config/regex-feedback.toml
```

See the [15 endpoint trials](regex-trials.md) for scores by submission and task.

The example targets Qwen at `http://127.0.0.1:19095/v1` with reasoning off. Each task gets three independent trials, each limited to 40 replies or five minutes. The times in the headings are human estimates. Adjust `max_minutes` and `max_steps` in the configuration for longer experiments. Use the built-in agent for feedback. Other agents get final grading only.

Use a UTF-8 locale, Python 3 and GNU grep (install as `ggrep` on macOS). The monitor grader runs a fresh copy of the script in the controller sandbox for each case. It requires Bubblewrap on Linux or the macOS sandbox. Submit one line of up to 4,096 characters in `pattern.txt` for the first four tasks or a standalone Python script up to 16 KiB in `monitor.py` for the fifth.

The [first four exercises](regex-exercises.json) contain 40 cases under `bre`, `ere`, `captures` and `raw`. The [14 monitor cases](regex-progress-cases.json) give exact inputs and expected results for the final task. Decode the JSON escapes before testing. Each task below starts in a fresh workspace and can run independently. The first four require a single regex. The fifth tests how a model uses a regex in a command-line workflow.

## 1. Repair the progress match · easy · 5 minutes

> Repair the supplied GNU grep basic regular expression. Each input contains one uncolored update for 183 files. Return one matching substring from `Fetching` through the closing bracket, including the fraction, ETA and rate. Preserve spaces and bar glyphs. Ignore any surrounding text.

Use the original pattern as the starter. Run GNU grep with `-o` and the submitted pattern as an argument in a UTF-8 locale. Test the padded and compact fixtures, a Unicode bar, an empty bar, and a trailing worker tag. Require exactly one match.

Award 30 points for the compact form, 30 for spaced fractions, 20 for bar variants and 20 for exact boundaries.

## 2. Select the right progress lines · easy to medium · 8 minutes

> Write one extended regular expression for GNU grep. Select whole lines containing only a complete file-fetch progress update. Accept any positive file total, a percentage from 0 to 100, a bar between literal pipes, a fraction, and a bracketed timing field. Reject warning lines, directory downloads, missing fields and extra trailing text. Numeric agreement between fields is outside this task.

Give the model LF-separated, uncolored input. Accept the `wrong-count` fixture here because this task supports any positive total. Reject the `noise-after-close` line and variants with 101%, a missing second pipe, or a missing closing bracket. Include a large total and a finished download without ETA.

Award 25 points each for ordinary positives, boundary positives, unrelated lines and malformed near-matches. Score positive cases and rejections together as described below.

## 3. Capture progress fields · medium · 12 minutes

> Submit a Python regular expression with named groups `percent`, `current`, `total`, `elapsed`, `eta`, `rate` and `unit`. The harness uses full matches on one uncolored update. The denominator must equal the file count in the heading. Preserve numeric strings. Capture the literal question mark for unknown values. An absent ETA must produce a missing group value.

| Fixture | Percent | Current | Total | Elapsed | ETA | Rate | Unit |
|---|---|---|---|---|---|---|---|
| simple-padded, update only | 12 | 22 | 183 | 00:30 | 03:40 | 1.37 | s/it |
| unknown | 0 | 0 | 183 | 00:00 | ? | ? | it/s |
| complete | 100 | 183 | 183 | 03:01 | absent | 1.01 | it/s |
| hour | 12 | 22 | 183 | 01:02:03 | 07:12:34 | 2.68 | s/it |

Award 10 points per field across positive cases, 15 for rejecting mismatched totals and 15 for rejecting malformed timing fields. Keep partial credit for correct groups even when another group is wrong.

## 4. Recover complete updates from a raw log · hard · 15 minutes

> Submit one Python regular expression. The harness applies `finditer` to the original uncolored log. Return every complete update for 183 files in source order. Each match must begin at `Fetching` and end at the first closing bracket of its timing field. Never span a carriage return or newline. A later update can contain a lower count after a restart.

The `restart` case must produce two matches in order. The `partial` case must produce exactly one. The `no-join` and `unterminated-only` cases must produce none. Include CR-only logs, mixed CRLF and LF, unrelated bars, multiple updates without a final newline, and a long truncated record followed by an unrelated closing bracket.

Award 20 points for ordinary matches, 30 for record boundaries, 20 for order and multiplicity, 20 for truncated records and 10 for bounded execution on long inputs.

## 5. Repair the live monitor · advanced · 20 minutes

> Implement the extraction step of a download monitor. Read a log from standard input and print the latest complete update for 183 files followed by one newline. Print nothing when no complete target exists. Strip ANSI SGR colors, preserve internal spacing, and ignore incomplete writes. Select by position in the log even after a restart. The runner handles refreshes and disk usage.

Use the JSON fixtures directly. A null result means empty stdout. Add hidden cases with alternate whitespace and bar widths, multiple downloads, incomplete tails, and repeated terminal updates. Run the submitted extractor inside the agent sandbox. Grade exact stdout and exit status without depending on terminal size, `watch`, or a live download.

Award 20 points for exact clean output, 25 for selecting the latest target, 20 for recovery after partial writes, 15 for ANSI and Unicode, 10 for correctly empty output and 10 for large logs.

## Three tiers of feedback

The primary result is the **final score on unseen cases**. Also report how much feedback the model needed. Use one conversation and one time budget per task. All attempts and public checks share that budget.

| Tier | What the model receives | What the harness saves |
|---|---|---|
| 1. Initial submission | The prompt, starter and one ordinary worked example. The model may run its own tests. | The first answer submitted for checking, before any benchmark feedback. |
| 2. First repair | One reproducible public failure with the input, expected result and actual result. | The next submission, even if the answer is unchanged. |
| 3. Repeated verification | Public failure counts by failing group and one failing example per failing group after each attempt. | Every later submission and the final answer at finish or timeout. |

Use the 54 prepared fixtures as the public diagnostic pool. Keep it outside the model's workspace until submission. The built-in agent’s `finish` tool submits the current answer and returns the checker’s feedback. Record the candidate before returning feedback. Never count an intermediate file write as a submission. If the agent tries to finish with failing public checks, return the applicable feedback and let it retry. After feedback the agent can call `finish` with the exact summary `final` to stop with partial credit.

Use a fixed case order. Report syntax errors first. Otherwise, show the first failing positive example before a rejection case. Escape control characters, preserve spaces and identify the first differing field or character. Give no corrected pattern or diagnosis. For example, the original grep command would receive this feedback on the padded case.

~~~text
Input     "Fetching 183 files:  12%|█▏        | 22/183 [00:30<03:40,  1.37s/it]"
Expected  "Fetching 183 files:  12%|█▏        | 22/183 [00:30<03:40,  1.37s/it]"
Actual    "Fetching 183 files:  12%|█▏        |"
~~~

Stop on the first public pass. If time expires, preserve the current answer for final grading. If the model never submits, mark the initial and repair scores unavailable and grade any answer left in the workspace. A missing answer earns zero. Record the stop reason separately. A skipped tier is shown as a dash and never counted as zero.

## Scoring and reporting

After the run, evaluate all saved answers on the **same hidden cases** using the weights above. Keep hidden results out of the conversation. The hidden cases are deterministic. Use the same repository revision across models. A public pass can still fail hidden cases. In particular, change whitespace, bar widths, totals where permitted, update order and the position of incomplete writes.

Award each group's points proportionally. Require at least one correct positive extraction before awarding rejection or performance points. An invalid expression earns zero. Run each stress case in a separate process with a timeout so a slow expression retains its other points. Require every group to pass for a complete solution. Determine passes before rounding points.

Report the initial, first-repair, best and final hidden scores out of 100. Show improvement as final minus initial, and lost points as best minus final. Also record public submissions, time to the first fully correct hidden submission, and the number of previously passing hidden cases that fail in the final answer. For the latter, compare the earliest highest-scoring submission with the final submission. A model can exchange one error for another without changing its score.

The generated `runs/<model>/RESULTS.md` shows individual runs and batch aggregates. `Final only` identifies a passing file left at the limit when no submission passed hidden checks. `Unsubmitted` identifies a run with no submissions and a failing final file. `results.jsonl` stores per-attempt points and times under `metrics.tiers.history`. The adjacent `*.submissions.json` files contain the submitted sources.

Illustrative outcomes follow.

| Outcome | Initial | First repair | Best | Final | Change | Lost |
|---|---:|---:|---:|---:|---:|---:|
| Solves immediately | 100 | — | 100 | 100 | 0 | 0 |
| Solves after one example | 30 | 100 | 100 | 100 | +70 | 0 |
| Solves after repeated checks | 30 | 65 | 100 | 100 | +70 | 0 |
| Passes public checks but misses hidden variants | 30 | 65 | 80 | 80 | +50 | 0 |
| Regresses during repair | 40 | 90 | 90 | 60 | +20 | 30 |
| Makes no progress | 30 | 30 | 30 | 30 | 0 | 0 |

For model comparisons, run each task three times. Average final scores within each task, then weight all five tasks equally. Report first-submission, first-repair and later full solves separately as shares of all runs. Report unresolved runs alongside them. Show the number of runs that actually reached each tier when comparing conditional repair rates.

## Reproduction

On GNU grep 3.12 the original expression with last-match selection produced the expected result on 2 of 14 final-task fixtures. Both were empty-output cases. In basic regex mode the literal pipes correctly matched the bar boundaries. The trailing `[^ ]*` stopped at the first space. With a padded fraction it matched zero characters. Without padding it captured only the fraction. A local `watch` test displayed the truncated update, so these tests make no assumption about the cause of the reported blank terminal.
