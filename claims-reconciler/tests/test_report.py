import tempfile
import unittest
from pathlib import Path

from claims_tool import reconcile, report
from tests.test_reconcile import build_fixture_conn


class TestReport(unittest.TestCase):
    def setUp(self):
        self.conn = build_fixture_conn()
        self.findings = reconcile.run_all_checks(self.conn)

    def test_build_report_contains_expected_sections(self):
        text = report.build_report(self.findings)
        for heading in (
            "# Healthcare Claims Reconciliation Report",
            "## Row Counts",
            "## Duplicate claim_id",
            "## Null or Negative paid_amount",
            "## Orphan Claims",
            "## Coverage Gaps",
            "## Paid Amount Deltas",
        ):
            self.assertIn(heading, text)

    def test_build_report_lists_known_duplicate(self):
        text = report.build_report(self.findings)
        self.assertIn("CLM-3", text)

    def test_build_report_handles_no_findings(self):
        # Edge case: every category empty should render a placeholder, not crash.
        empty_findings = {
            "row_counts": {"payers": 0, "patients": 0, "claims_pre": 0, "claims_post": 0},
            "duplicates": {"claims_pre": [], "claims_post": []},
            "null_or_negative": {"claims_pre": [], "claims_post": []},
            "orphans": {"claims_pre": [], "claims_post": []},
            "coverage_gap_claims": {"pre_only": [], "post_only": []},
            "coverage_gap_patients": {"pre_only": [], "post_only": []},
            "delta_by_patient": [],
            "delta_by_payer": [],
        }
        text = report.build_report(empty_findings)
        self.assertIn("_None found._", text)

    def test_write_report_creates_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            out_path = Path(tmp) / "nested" / "reconciliation_report.md"
            written = report.write_report(out_path, self.findings)
            self.assertTrue(written.exists())
            content = written.read_text(encoding="utf-8")
            self.assertIn("# Healthcare Claims Reconciliation Report", content)


if __name__ == "__main__":
    unittest.main()
