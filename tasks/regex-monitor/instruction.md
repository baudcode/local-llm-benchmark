# Monitor latest complete file fetch

Implement the extraction step of a download monitor. Read a log from standard input and print the latest complete update for 183 files followed by one newline. Print nothing when no complete target exists. Strip ANSI SGR colors, preserve internal spacing, and ignore incomplete writes. Select by position in the log even after a restart. The runner handles refreshes and disk usage.

Example update

    Fetching 183 files:  12%|█▏        | 22/183 [00:30<03:40,  1.37s/it]

Write a standalone Python 3 script in `monitor.py` (standard library only, up to 16 KiB). Input is UTF-8. Records can be separated by CR, LF or CRLF. A complete update ends at the closing bracket of its timing field.

Submit with the built-in agent’s `finish` tool. A public pass ends the run. On failure, review the feedback, edit your answer and call `finish` again. The first attempt gets one example, later attempts get group diagnostics. To stop with partial credit after feedback, use the exact summary `final`. Separate hidden cases determine your score.
