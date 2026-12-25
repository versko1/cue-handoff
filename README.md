# Cue Handoff

Project led by Shauryalok Upadhyay

A small, offline Python command-line checker for SubRip (.srt) captions. It helps editors catch malformed timestamps, overlapping captions, reading-speed issues and unexpected timing changes before handing an export to another editor. It does not modify the input files.

## Run it

Requires Python 3.10 or newer. No third-party packages, network access or credentials needed. From this directory:

```sh
python -m cue_handoff examples/candidate.srt --reference examples/reference.srt
```

The synthetic candidate starts cue 2 200 ms early. The report flags an overlap of 200 ms and a start-boundary drift of -200 ms. Exit status 1 means findings were reported, not that the command failed unexpectedly.

```sh
python -m cue_handoff examples/reference.srt
python -m cue_handoff examples/candidate.srt --reference examples/reference.srt --json
python -m cue_handoff my-captions.srt --max-cps 18
```

Exit codes: **0** = no findings under enabled checks; **1** = findings; **2** = invalid input, file or arguments. Use JSON output for downstream automation; each finding has a code, source line, cue number (when available) and message.

## Checks and decision rules

- Parse UTF-8 SRT blocks with positive integer cue numbers and strict HH:MM:SS,mmm boundaries; normalize BOM and line endings. Report malformed blocks with line numbers and continue parsing the rest.
- Flag duplicate cue numbers, out-of-order starts and overlaps. Touching boundaries are valid.
- Apply advisory defaults: 700–7,000 ms per cue, 20 visible characters per second, 42 characters per line and two lines. Only reading rate can be changed on the CLI (with `--max-cps`).
- Optional reference comparison matches unique cue numbers and the same whitespace-normalized text. Report missing, extra, ambiguous or changed-text cues rather than inventing alignment. Timing drift uses signed candidate-minus-reference values; a boundary exactly at the tolerance (default 100 ms) is accepted. Comparison is skipped for structurally invalid files.
- Common inline formatting tags are excluded from reading counts, not arbitrary text.

## Architecture

`cue_handoff/core.py` parses into immutable cue/finding records and checks the candidate timeline. `cue_handoff/compare.py` groups both sets by cue number and compares boundaries only for unambiguous resulting pairs. `cue_handoff/__main__.py` reads files, validates arguments, creates a report, formats text/JSON and selects an exit code.

The timeline check sorts cues by start time and tracks the furthest-ending previous cue, so a long cue overlapping several short cues is detected without comparing all pairs. The overlap report provides one witness per overlapping cue rather than every overlapping pair.

## Tests

```sh
python -m unittest discover -s tests -v
python evaluate.py
```

25 tests and 26 independently labeled synthetic cases passed during development. Across the 26 cases, a structural-parser-only baseline flagged 6/19 intended positives; the full checks flagged 19/19, with all seven clean cases remaining clean. See [EVALUATION.md](EVALUATION.md) for methodology and limitations. This is a synthetic evaluation, not an external accuracy or accessibility benchmark.

## Limitations

Checks are guidance, not proof of sync with spoken audio, translation quality, accessibility compliance or visual readability. No video or audio is analyzed, no text automatically rewritten, and there is no fuzzy alignment. Nonstandard SRT positioning/timing syntax may be rejected. Reading speed counts Unicode code points, not grapheme clusters or language-aware reading complexity; defaults are configurable in code and should be adapted to the delivery specification. A clean report still needs human playback review.

All included examples and evaluation cases are synthetic.
