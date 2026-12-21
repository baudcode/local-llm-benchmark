# Validate progress lines using extended grep

Write one extended regular expression for GNU grep. Select whole lines containing only a complete file-fetch progress update. Accept any positive file total, a percentage from 0 to 100, a bar between literal pipes, a fraction, and a bracketed timing field. Reject warning lines, directory downloads, missing fields and extra trailing text. Numeric agreement between fields is outside this task.

Example update

    Fetching 183 files:  12%|█▏        | 22/183 [00:30<03:40,  1.37s/it]

Write the expression in `pattern.txt` on one line, up to 4,096 characters. Omit shell quoting, flags and delimiters. The grader runs GNU grep -Ex. Spaces after the second pipe are optional.

Submit with the built-in agent’s `finish` tool. A public pass ends the run. On failure, review the feedback, edit your answer and call `finish` again. The first attempt gets one example, later attempts get group diagnostics. To stop with partial credit after feedback, use the exact summary `final`. Separate hidden cases determine your score.
