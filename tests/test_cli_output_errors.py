"""Command-line failures should name the problem without a traceback."""

import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]


def run_module(*args: str) -> subprocess.CompletedProcess[str]:
    env = os.environ.copy()
    env["PYTHONPATH"] = str(ROOT)
    return subprocess.run(
        [sys.executable, "-m", *args],
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
        timeout=60,
    )


class CliOutputErrorTests(unittest.TestCase):
    def assert_clean_failure(self, result: subprocess.CompletedProcess[str], needle: str) -> None:
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertNotIn("Traceback", result.stderr)
        self.assertTrue(result.stderr.startswith("aevum: "), result.stderr)
        self.assertIn(needle, result.stderr)
        self.assertEqual(result.stderr.count("\n"), 1, result.stderr)

    def test_demo_rejects_existing_directory_without_traceback(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "bundle"
            target.mkdir()
            result = run_module("aevum.demo", str(target))
            self.assert_clean_failure(result, "File exists")

    def test_demo_reports_unwritable_parent_without_traceback(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            parent = Path(tmp) / "ro"
            parent.mkdir()
            parent.chmod(0o555)
            try:
                result = run_module("aevum.demo", str(parent / "bundle"))
            finally:
                parent.chmod(0o755)
            self.assert_clean_failure(result, "Permission denied")

    def test_recovery_refuses_existing_output_without_traceback(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "recovery.jsonl"
            target.write_text("keep\n")
            result = run_module("aevum.recovery", "--out", str(target), "--cases", "2")
            self.assert_clean_failure(result, "File exists")
            self.assertEqual(target.read_text(), "keep\n")

    def test_stress_rejects_unsupported_table_count_without_traceback(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "stress.jsonl"
            result = run_module("aevum.table_study", "stress", "--out", str(target), "--tables", "0")
            self.assert_clean_failure(result, "stress work outside supported range")
            self.assertFalse(target.exists())

    def test_acceptance_reports_unwritable_output_without_traceback(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            parent = Path(tmp) / "ro"
            parent.mkdir()
            parent.chmod(0o555)
            try:
                result = run_module("aevum.acceptance", "run", "--out", str(parent / "acc"))
            finally:
                parent.chmod(0o755)
            self.assert_clean_failure(result, "Permission denied")

    def test_study_reports_missing_panel_without_traceback(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            missing = Path(tmp) / "missing.parquet"
            result = run_module(
                "aevum.study", "--profile", "baselines", "--panel", str(missing), "--out", str(Path(tmp) / "study")
            )
            self.assert_clean_failure(result, "No such file")

    def test_recovery_usage_error_still_exits_2(self) -> None:
        result = run_module("aevum.recovery", "--out", "/tmp/unused-recovery.jsonl", "--cases", "0")
        self.assertEqual(result.returncode, 2)
        self.assertIn("case count must be between 2 and 500", result.stderr)
        self.assertNotIn("Traceback", result.stderr)


if __name__ == "__main__":
    unittest.main()
