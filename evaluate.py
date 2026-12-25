"""Replay manually labeled synthetic captions through the public CLI."""

import json
from pathlib import Path
import subprocess
import sys
import tempfile
from collections import Counter

ROOT = Path(__file__).resolve().parent
STRUCTURAL = {"bad-index", "bad-timing", "nonpositive-duration", "empty-text", "empty-file"}
CHANNELS = ("timeline", "comparison", "reference_errors")


def main():
    cases = json.loads((ROOT / "fixtures/synthetic_cases.json").read_text(encoding="utf-8"))["cases"]
    exact = 0
    missed = []
    baseline_counts = Counter()
    full_counts = Counter()
    results = []
    with tempfile.TemporaryDirectory() as temp:
        for case in cases:
            candidate = Path(temp) / "candidate.srt"
            candidate.write_bytes(case["candidate"].encode("utf-8"))
            args = [sys.executable, "-m", "cue_handoff", str(candidate), "--json"]
            if case["reference"] is not None:
                ref = Path(temp) / "reference.srt"
                ref.write_bytes(case["reference"].encode("utf-8"))
                args += ["--reference", str(ref)]
            run = subprocess.run(args, cwd=ROOT, text=True, capture_output=True, timeout=15)
            report = json.loads(run.stdout)
            actual = {"exit_code": run.returncode, "comparison_status": report["comparison_status"]}
            for key in CHANNELS:
                actual[key] = sorted(finding["code"] for finding in report[key])
            expected = case["expected"].copy()
            for key in CHANNELS:
                expected[key] = sorted(expected[key])
            matches = actual == expected
            exact += matches
            if not matches:
                missed.append(case["name"])
            # Ablation baseline: keep only parser-level findings, ignore timeline
            # policy and comparisons. This is not a competing product benchmark.
            truth = expected["exit_code"] == 1
            baseline = any(code in STRUCTURAL for key in CHANNELS for code in actual[key])
            predicted = actual["exit_code"] == 1
            for counts, answer in ((baseline_counts, baseline), (full_counts, predicted)):
                counts[("tp" if truth else "fp") if answer else ("fn" if truth else "tn")] += 1
            results.append({"name": case["name"], "exact_match": matches, "expected": expected, "actual": actual})
    print(json.dumps({"cases": len(cases), "exact_matches": exact, "mismatches": missed,
                      "parser_only_baseline": dict(sorted(baseline_counts.items())),
                      "full_review": dict(sorted(full_counts.items())), "results": results}, indent=2))
    return int(bool(missed))


if __name__ == "__main__":
    sys.exit(main())
