"""Command-line entry point for Cue Handoff."""

import argparse
from dataclasses import asdict
import json
from pathlib import Path
import sys

from .compare import compare
from .core import Limits, check_timeline, parse_srt


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Review a UTF-8 SRT without changing it.")
    parser.add_argument("candidate", type=Path)
    parser.add_argument("--reference", type=Path)
    parser.add_argument("--tolerance-ms", type=int, default=100)
    parser.add_argument("--max-cps", type=float, default=20)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    try:
        limits = Limits(max_characters_per_second=args.max_cps)
        if args.tolerance_ms < 0:
            raise ValueError("Timing tolerance must not be negative.")
        candidate = parse_srt(args.candidate.read_text(encoding="utf-8-sig"))
        reference = (parse_srt(args.reference.read_text(encoding="utf-8-sig"))
                     if args.reference is not None else None)
    except (OSError, ValueError) as error:
        parser.exit(2, f"cue-handoff: {error}\n")

    report = {
        "candidate_cues": len(candidate.cues),
        "timeline": [asdict(f) for f in check_timeline(candidate, limits)],
        "reference_errors": [],
        "comparison": [],
        "comparison_status": "not-requested",
    }
    if reference is not None:
        report["reference_errors"] = [asdict(f) for f in reference.findings]
        if candidate.findings or reference.findings:
            report["comparison_status"] = "skipped-parse-errors"
        else:
            report["comparison_status"] = "complete"
            report["comparison"] = [asdict(f) for f in compare(candidate, reference, args.tolerance_ms)]

    flagged = any(report[key] for key in ("timeline", "reference_errors", "comparison"))
    if args.json:
        print(json.dumps(report, ensure_ascii=True, indent=2))
    else:
        print(f"Candidate cues: {report['candidate_cues']}")
        print(f"Reference comparison: {report['comparison_status']}")
        for key in ("timeline", "reference_errors", "comparison"):
            for finding in report[key]:
                cue = f" cue {finding['cue']}" if finding["cue"] is not None else ""
                print(f"{key} line {finding['line']}{cue}: {finding['code']}: {finding['message']}")
        if not flagged:
            print("No findings under the selected checks.")
    return int(flagged)


if __name__ == "__main__":
    sys.exit(main())
