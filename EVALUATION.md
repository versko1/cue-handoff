# Synthetic evaluation

Run from the project directory:

```sh
python -m unittest discover -s tests -v
python evaluate.py
```

Twenty-six manually labeled, synthetic SRT cases exercise the actual command-line entry point with JSON output, including seven clean cases and nineteen cases with findings. Cases check expected exit status, comparison status, and exact finding-code multisets in each report section. There are no external or private caption files.

| Check | Parser-only baseline | Full review |
| --- | ---: | ---: |
| Flagged correctly | 6 | 19 |
| Missed flagged case | 13 | 0 |
| Clean correctly | 7 | 7 |
| False alarm | 0 | 0 |

Actual run: 26/26 exact matches and 25/25 unit and CLI tests passed. The baseline is an ablation that keeps only structural parser findings; it is not a comparison against another product. The additional cases are purposefully constructed for the advertised timing, readability and reference checks. These results demonstrate intended behavior under the chosen policies, not general accuracy on real captions. They do not measure audio synchronization, translation, language-specific typography, subtitle rendering or accessibility certification.

See `fixtures/synthetic_cases.json` for manual expectations and `evaluate.py` for the runnable evaluation.
