# Capture progress fields in Python

Submit a Python regular expression with named groups `percent`, `current`, `total`, `elapsed`, `eta`, `rate` and `unit`. The harness uses full matches on one uncolored update. The denominator must equal the file count in the heading. Preserve numeric strings. Capture the literal question mark for unknown values. An absent ETA must produce a missing group value.

Example update

    Fetching 183 files:  12%|█▏        | 22/183 [00:30<03:40,  1.37s/it]

Write the expression in `pattern.txt` on one line, up to 4,096 characters. Omit shell quoting, flags and delimiters. Use Python re.fullmatch. A time has two or three colon-separated components. ETA follows < and may be absent. The rate is a decimal or ?, and the unit is it/s or s/it.

Submit with the built-in agent’s `finish` tool. A public pass ends the run. On failure, review the feedback, edit your answer and call `finish` again. The first attempt gets one example, later attempts get group diagnostics. To stop with partial credit after feedback, use the exact summary `final`. Separate hidden cases determine your score.
