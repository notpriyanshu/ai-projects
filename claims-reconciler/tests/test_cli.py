import tempfile
import unittest
from pathlib import Path

from claims_tool import cli


class TestCli(unittest.TestCase):
    def test_generate_sample_writes_csv_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            data_dir = Path(tmp) / "data"
            exit_code = cli.main(
                ["--generate-sample", "--data-dir", str(data_dir), "--seed", "7", "--num-claims", "25"]
            )
            self.assertEqual(exit_code, 0)
            for name in ("payers.csv", "patients.csv", "claims_pre.csv", "claims_post.csv"):
                self.assertTrue((data_dir / name).exists())

    def test_generate_then_reconcile_writes_report_and_dictionary(self):
        with tempfile.TemporaryDirectory() as tmp:
            data_dir = Path(tmp) / "data"
            report_dir = Path(tmp) / "reports"
            exit_code = cli.main(
                [
                    "--generate-sample",
                    "--reconcile",
                    "--data-dir", str(data_dir),
                    "--report-dir", str(report_dir),
                    "--seed", "11",
                    "--num-claims", "50",
                ]
            )
            self.assertEqual(exit_code, 0)
            report_path = report_dir / "reconciliation_report.md"
            dict_path = report_dir / "data_dictionary.md"
            self.assertTrue(report_path.exists())
            self.assertTrue(dict_path.exists())
            self.assertIn("Reconciliation Report", report_path.read_text(encoding="utf-8"))
            self.assertIn("Data Dictionary", dict_path.read_text(encoding="utf-8"))

    def test_no_action_flags_returns_error_code(self):
        # Edge case: running with no flags should not silently do nothing.
        exit_code = cli.main([])
        self.assertEqual(exit_code, 1)

    def test_reconcile_without_sample_data_raises(self):
        # Edge case: reconciling against a directory with no CSVs should fail clearly.
        with tempfile.TemporaryDirectory() as tmp:
            empty_dir = Path(tmp) / "no_data_here"
            with self.assertRaises(FileNotFoundError):
                cli.main(["--reconcile", "--data-dir", str(empty_dir)])


if __name__ == "__main__":
    unittest.main()
