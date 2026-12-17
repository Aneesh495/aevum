"""Exercise the documented verifier against an empty stress stream."""
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]


class StressVerifierCLI(unittest.TestCase):
    def test_nonpositive_table_count_cannot_certify_empty_evidence(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "empty.jsonl"
            output.touch()
            for count in ("0", "-3"):
                with self.subTest(count=count):
                    result = subprocess.run(
                        [sys.executable, "-m", "aevum.verify", "stress", str(output), "--count", count],
                        cwd=ROOT, capture_output=True, text=True, timeout=10,
                    )
                    self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
                    self.assertIn("stress table count must be a positive integer", result.stderr)
                    self.assertEqual(result.stdout, "")

    def test_positive_count_still_requires_the_requested_work(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "empty.jsonl"
            output.touch()
            result = subprocess.run(
                [sys.executable, "-m", "aevum.verify", "stress", str(output), "--count", "1"],
                cwd=ROOT, capture_output=True, text=True, timeout=10,
            )
            self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
            self.assertIn("incomplete stress work: 0 of 1", result.stderr)
            self.assertEqual(result.stdout, "")


if __name__ == "__main__":
    unittest.main()
