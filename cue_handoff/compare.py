"""Compare boundaries only when cue identity is unambiguous."""

from collections import defaultdict

from .core import Cue, Finding, Parsed


def _groups(parsed: Parsed) -> dict[int, list[Cue]]:
    by_number = defaultdict(list)
    for cue in parsed.cues:
        by_number[cue.index].append(cue)
    return by_number


def _text(cue: Cue) -> str:
    return " ".join(" ".join(cue.text).split())


def compare(candidate: Parsed, reference: Parsed, tolerance_ms: int = 100) -> tuple[Finding, ...]:
    """Return cue-number differences; do not infer alignment from similar words."""
    if tolerance_ms < 0:
        raise ValueError("Timing tolerance must not be negative.")
    left, right = _groups(candidate), _groups(reference)
    findings = []
    for number in sorted(left.keys() | right.keys()):
        a, b = left.get(number, []), right.get(number, [])
        line = (a or b)[0].line
        if len(a) > 1 or len(b) > 1:
            code, message = "ambiguous-match", "Duplicate cue number; not compared."
        elif not a:
            code, message = "missing-cue", "Cue exists only in the reference (reference line)."
        elif not b:
            code, message = "extra-cue", "Cue exists only in the candidate."
        elif not _text(a[0]) or _text(a[0]) != _text(b[0]):
            code, message = "text-mismatch", "Normalized text differs or is empty; not compared."
        else:
            start = a[0].start_ms - b[0].start_ms
            end = a[0].end_ms - b[0].end_ms
            if max(abs(start), abs(end)) <= tolerance_ms:
                continue
            code = "timing-drift"
            message = f"Candidate minus reference: start {start:+d} ms, end {end:+d} ms."
        findings.append(Finding(code, line, number, message))
    return tuple(findings)
