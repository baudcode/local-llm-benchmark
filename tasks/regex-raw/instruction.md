# Extract updates from raw logs

Submit one Python regular expression. The harness applies `finditer` to the original uncolored log. Return every complete update for 183 files in source order. Each match must begin at `Fetching` and end at the first closing bracket of its timing field. Never span a carriage return or newline. A later update can contain a lower count after a restart.

Example update

    Fetching 183 files:  12%|█▏        | 22/183 [00:30<03:40,  1.37s/it]

Write the expression in `pattern.txt` on one line, up to 4,096 characters. Omit shell quoting, flags and delimiters. Inputs may mix CR, LF and CRLF. The grader uses Python re.finditer on the entire string.

Submit with the built-in agent’s `finish` tool. A public pass ends the run. On failure, review the feedback, edit your answer and call `finish` again. The first attempt gets one example, later attempts get group diagnostics. To stop with partial credit after feedback, use the exact summary `final`. Separate hidden cases determine your score.
