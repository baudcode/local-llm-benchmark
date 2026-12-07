# Audit an FFT figure

Inspect the attached `spectra.png`. A colleague is trying to show a narrow signal tone and compare the in-band noise in two cases. Review the rendered figure and submit your diagnosis as `answer.json`.

Use these fields in the root JSON object. Use the listed strings exactly. Report frequencies in kHz and levels in dB. Give a short explanation of your observations in the `notes` string for the figure's author.

| Field | Value |
|---|---|
| `clipped_noise` | `top`, `bottom`, `both`, or `neither`, based on where the plotted noise trace runs below the visible range |
| `lower_axis_limit_db` | Numeric lower y-axis limit of the top panel |
| `peak_symbol` | `point_marker`, `stem_with_cap`, or `absent`, based on the dedicated symbol at the signal level |
| `band_guide_khz` | Numeric x-position of the vertical line indicating the upper edge of the evaluation band |
| `band_guide_labeled` | Boolean indicating whether the intended meaning of that guide is explained on the figure |
| `tone_guide` | `overlaps_peak`, `offset_from_peak`, or `absent`, describing the vertical tone guides in relation to the peaks |
| `tone_khz` | Array of two numeric tone-guide positions, top panel first |
| `legend_present` | Boolean indicating whether the figure has a legend for its plot elements |
| `notes` | Brief explanation of the visual issues and their effect on readability |

## Optional signal-analysis bonus

Add a `bonus` object to the same file. Name the most likely cause of the apparent floor in the bottom trace in `bottom_floor`. Use a short diagnostic label and explain your evidence in `notes`.

For a numerical check, `windowed_power.csv` contains a separate FFT power estimate from the same time records, with linear bin powers from 20 Hz through 20 kHz. For each panel, find the strongest bin and sum its power and the power of the three bins on each side. Compute SINAD as ten times the base-10 logarithm of the ratio of signal power to remaining in-band power. Compute SQNR the same way after excluding bins within three bins of each integer harmonic of the tone from the denominator. Report `top_sqnr_db`, `top_sinad_db`, `bottom_sqnr_db`, and `bottom_sinad_db` as numbers in the bonus object. Compare them with the values shown in the figure in your notes.

The structured visual checks determine the pass. The notes are for human review, and the grader reports the bonus separately.
