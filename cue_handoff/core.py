"""Pure parsing and timeline checks for simple SubRip blocks."""

from dataclasses import dataclass
import re


INDEX_RE = re.compile(r"[0-9]{1,9}")
STAMP = r"([0-9]{2}):([0-5][0-9]):([0-5][0-9]),([0-9]{3})"
TIMING_RE = re.compile(STAMP + r"[ \t]+-->[ \t]+" + STAMP)
BLANK_RE = re.compile(r"\n(?:[ \t]*\n)+")
# Common inline formatting only. Do not erase arbitrary angle-bracketed text.
TAG_RE = re.compile(r"</?(?:b|i|u)>|</font>|<font\s+color=[^<>]*>", re.IGNORECASE)


@dataclass(frozen=True)
class Cue:
    index: int
    line: int
    start_ms: int
    end_ms: int
    text: tuple[str, ...]


@dataclass(frozen=True)
class Finding:
    code: str
    line: int
    cue: int | None
    message: str


@dataclass(frozen=True)
class Parsed:
    cues: tuple[Cue, ...]
    findings: tuple[Finding, ...]


@dataclass(frozen=True)
class Limits:
    min_duration_ms: int = 700
    max_duration_ms: int = 7000
    max_characters_per_second: float = 20
    max_line_characters: int = 42
    max_lines: int = 2

    def __post_init__(self) -> None:
        if not (0 < self.min_duration_ms <= self.max_duration_ms):
            raise ValueError("Duration limits must be positive and ordered.")
        if (not 0 < self.max_characters_per_second < float("inf")
                or self.max_line_characters < 1 or self.max_lines < 1):
            raise ValueError("Reading limits must be finite and positive.")


def _milliseconds(fields: tuple[str, ...]) -> int:
    hours, minutes, seconds, ms = map(int, fields)
    return ((hours * 60 + minutes) * 60 + seconds) * 1000 + ms


def parse_srt(source: str) -> Parsed:
    """Parse common SubRip syntax, preserving original 1-based line numbers."""
    source = source.removeprefix("\ufeff").replace("\r\n", "\n").replace("\r", "\n")
    cues: list[Cue] = []
    findings: list[Finding] = []
    first = 0
    offset_line = 1

    def consume(block: str, line: int) -> None:
        rows = block.split("\n")
        while rows and not rows[0].strip():
            rows.pop(0)
            line += 1
        while rows and not rows[-1].strip():
            rows.pop()
        if not rows:
            return
        if not INDEX_RE.fullmatch(rows[0].strip()) or int(rows[0]) < 1:
            findings.append(Finding("bad-index", line, None, "Expected a positive cue number."))
            return
        index = int(rows[0])
        match = TIMING_RE.fullmatch(rows[1].strip()) if len(rows) >= 2 else None
        if not match:
            findings.append(Finding("bad-timing", line + min(1, len(rows) - 1), index,
                                    "Use HH:MM:SS,mmm --> HH:MM:SS,mmm."))
            return
        start = _milliseconds(match.groups()[:4])
        end = _milliseconds(match.groups()[4:])
        if end <= start:
            findings.append(Finding("nonpositive-duration", line + 1, index,
                                    "End must be later than start."))
            return
        # Boundary checks still work when the text is missing.
        if len(rows) < 3:
            findings.append(Finding("empty-text", line, index, "Cue has no caption text."))
        cues.append(Cue(index, line, start, end, tuple(rows[2:])))

    for separator in BLANK_RE.finditer(source):
        consume(source[first:separator.start()], offset_line)
        offset_line += source.count("\n", first, separator.end())
        first = separator.end()
    consume(source[first:], offset_line)
    if not cues and not findings:
        findings.append(Finding("empty-file", 1, None, "No caption cues found."))
    return Parsed(tuple(cues), tuple(findings))


def check_timeline(parsed: Parsed, limits: Limits = Limits()) -> tuple[Finding, ...]:
    """Report structural and reading checks; touching intervals do not overlap."""
    findings = list(parsed.findings)
    seen: set[int] = set()
    prior: Cue | None = None
    for cue in parsed.cues:
        def add(code: str, message: str) -> None:
            findings.append(Finding(code, cue.line, cue.index, message))

        if cue.index in seen:
            add("duplicate-index", "Cue number already appeared.")
        seen.add(cue.index)
        if prior is not None and cue.start_ms < prior.start_ms:
            add("out-of-order", f"Starts before preceding cue {prior.index}.")
        prior = cue
        duration = cue.end_ms - cue.start_ms
        if duration < limits.min_duration_ms:
            add("short-duration", f"Shows for {duration} ms.")
        if duration > limits.max_duration_ms:
            add("long-duration", f"Shows for {duration} ms.")
        visible = [TAG_RE.sub("", line).strip() for line in cue.text]
        if len(visible) > limits.max_lines:
            add("too-many-lines", f"Has {len(visible)} caption lines.")
        longest = max(map(len, visible), default=0)
        if longest > limits.max_line_characters:
            add("long-line", f"Longest line has {longest} visible characters.")
        rate = sum(map(len, visible)) * 1000 / duration
        if rate > limits.max_characters_per_second:
            add("fast-text", f"Reading rate is {rate:.1f} characters per second.")

    furthest: Cue | None = None
    for cue in sorted(parsed.cues, key=lambda c: (c.start_ms, c.line)):
        if furthest is not None and cue.start_ms < furthest.end_ms:
            overlap = min(cue.end_ms, furthest.end_ms) - cue.start_ms
            findings.append(Finding("overlap", cue.line, cue.index,
                                    f"Overlaps cue {furthest.index} by {overlap} ms."))
        if furthest is None or cue.end_ms > furthest.end_ms:
            furthest = cue
    return tuple(sorted(findings, key=lambda f: (f.line, f.code)))
