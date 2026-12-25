import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


def cue(number=1, start="00:00:00,000", end="00:00:01,000", text="Hello there"):
    return f"{number}\n{start} --> {end}\n{text}\n"


class CliTests(unittest.TestCase):
    def run_cli(self, data, reference=None, args=()):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "candidate.srt"
            path.write_bytes(data.encode() if isinstance(data, str) else data)
            cmd = [sys.executable, "-m", "cue_handoff", str(path), "--json", *args]
            if reference is not None:
                ref = Path(root) / "reference.srt"
                ref.write_text(reference, encoding="utf-8")
                cmd += ["--reference", str(ref)]
            return subprocess.run(cmd, capture_output=True, text=True, check=False)

    def test_clean(self):
        proc = self.run_cli(cue())
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(json.loads(proc.stdout)["candidate_cues"], 1)

    def test_drift_after_whitespace_normalizing(self):
        proc = self.run_cli(cue(start="00:00:00,150", end="00:00:01,150", text="Hello\nthere"), cue())
        self.assertEqual(proc.returncode, 1, proc.stderr)
        finding, = json.loads(proc.stdout)["comparison"]
        self.assertEqual(finding["code"], "timing-drift")
        self.assertIn("+150 ms", finding["message"])

    def test_tolerance_boundary(self):
        proc = self.run_cli(cue(end="00:00:01,100"), cue())
        self.assertEqual(proc.returncode, 0, proc.stderr)

    def test_mismatch_and_missing_and_extra(self):
        proc = self.run_cli(cue(text="Other text") + "\n" + cue(number=3, start="00:00:01,000", end="00:00:02,000"),
                            cue() + "\n" + cue(number=2, start="00:00:01,000", end="00:00:02,000"))
        self.assertEqual([row["code"] for row in json.loads(proc.stdout)["comparison"]],
                         ["text-mismatch", "missing-cue", "extra-cue"])

    def test_reference_duplicates_do_not_match(self):
        proc = self.run_cli(cue(), cue() + "\n" + cue())
        finding, = json.loads(proc.stdout)["comparison"]
        self.assertEqual(finding["code"], "ambiguous-match")
        self.assertEqual(proc.returncode, 1)

    def test_bad_reference(self):
        proc = self.run_cli(cue(), cue(start="bad"))
        report = json.loads(proc.stdout)
        self.assertEqual(report["comparison_status"], "skipped-parse-errors")
        self.assertEqual(report["reference_errors"][0]["code"], "bad-timing")
        self.assertEqual(proc.returncode, 1)

    def test_invalid_encoding(self):
        proc = self.run_cli(b"\xff")
        self.assertEqual(proc.returncode, 2)
        self.assertFalse(proc.stdout)

    def test_negative_tolerance(self):
        proc = self.run_cli(cue(), args=("--tolerance-ms", "-1"))
        self.assertEqual(proc.returncode, 2)
        self.assertIn("must not be negative", proc.stderr)
