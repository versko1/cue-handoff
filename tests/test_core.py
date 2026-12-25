import unittest

from cue_handoff.core import Limits, check_timeline, parse_srt


def cue(i, start, end, body="A short line."):
    return f"{i}\n00:00:{start} --> 00:00:{end}\n{body}"


def checks(*blocks, limits=Limits()):
    return check_timeline(parse_srt("\n\n".join(blocks)), limits)


class ParsingTests(unittest.TestCase):
    def test_bom_crlf_multiline_and_blank_spaces(self):
        p = parse_srt("\ufeff" + (cue(1, "01,000", "03,000", "Hello\nworld") +
                      "\n \t\n" + cue(2, "03,000", "04,000")).replace("\n", "\r\n"))
        self.assertEqual(p.findings, ())
        self.assertEqual(p.cues[0].text, ("Hello", "world"))
        self.assertEqual(p.cues[1].line, 6)
        self.assertEqual(p.cues[1].start_ms, 3000)

    def test_invalid_time_with_recovery(self):
        p = parse_srt(cue(1, "60,001", "03,000") + "\n\n" + cue(2, "05,000", "07,000"))
        self.assertEqual([c.index for c in p.cues], [2])
        self.assertEqual([(f.code, f.line) for f in p.findings], [("bad-timing", 2)])

    def test_malformed_index(self):
        self.assertEqual(checks(cue("x", "01,000", "03,000"))[0].code, "bad-index")

    def test_blank_file(self):
        self.assertEqual(parse_srt("\ufeff\n   ").findings[0].code, "empty-file")

    def test_missing_text_retains_timing(self):
        p = parse_srt(cue(3, "01,000", "03,000", ""))
        self.assertEqual(len(p.cues), 1)
        self.assertEqual(p.findings[0].code, "empty-text")

    def test_zero_and_reversed_duration(self):
        for end in ("01,000", "00,999"):
            self.assertEqual(checks(cue(1, "01,000", end))[0].code, "nonpositive-duration")

    def test_single_header_has_source_line(self):
        self.assertEqual(parse_srt("\n5").findings[0].line, 2)

    def test_format_requires_comma_and_milliseconds(self):
        for start in ("01.000", "01,00", "01,0000"):
            self.assertEqual(checks(cue(1, start, "03,000"))[0].code, "bad-timing")


class TimelineTests(unittest.TestCase):
    def test_adjacent_intervals_are_valid(self):
        self.assertEqual(checks(cue(1, "00,000", "02,000"), cue(2, "02,000", "04,000")), ())

    def test_overlap_and_out_of_order_are_distinct(self):
        f = checks(cue(1, "02,000", "04,000"), cue(2, "01,000", "03,000"))
        self.assertEqual({x.code for x in f}, {"out-of-order", "overlap"})

    def test_nested_overlap_keeps_longest_active_interval(self):
        f = checks(cue(1, "00,000", "07,000"), cue(2, "01,000", "02,000"),
                   cue(3, "03,000", "04,000"))
        self.assertEqual([(x.code, x.cue) for x in f], [("overlap", 2), ("overlap", 3)])
        self.assertIn("1000 ms", f[-1].message)

    def test_duplicate_numbers(self):
        f = checks(cue(1, "00,000", "02,000"), cue(1, "02,000", "04,000"))
        self.assertEqual([x.code for x in f], ["duplicate-index"])

    def test_reading_checks(self):
        f = checks(cue(1, "00,000", "00,500", "A" * 50 + "\nTwo\nThree"))
        self.assertEqual({x.code for x in f},
                         {"short-duration", "long-line", "too-many-lines", "fast-text"})

    def test_long_duration(self):
        self.assertEqual(checks(cue(1, "00,000", "08,000"))[0].code, "long-duration")

    def test_tags_do_not_count(self):
        self.assertEqual(checks(cue(1, "00,000", "01,000", "<i><b>1234567890</b></i>"),
                                limits=Limits(max_line_characters=10)), ())

    def test_threshold_equal_is_allowed(self):
        self.assertEqual(checks(cue(1, "00,000", "01,000", "A" * 20)), ())

    def test_invalid_limits(self):
        for kwargs in ({"min_duration_ms": 0}, {"max_characters_per_second": float("nan")},
                       {"max_line_characters": -1}, {"max_lines": 0}):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                Limits(**kwargs)


if __name__ == "__main__":
    unittest.main()
