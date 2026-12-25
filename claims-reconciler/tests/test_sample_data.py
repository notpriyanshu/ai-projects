import csv
import tempfile
import unittest
from pathlib import Path

from claims_tool.sample_data import generate_sample


def _read_rows(path: Path) -> list[dict]:
    with path.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


class TestGenerateSample(unittest.TestCase):
    def test_creates_expected_files_with_rows(self):
        with tempfile.TemporaryDirectory() as tmp:
            paths = generate_sample(tmp, seed=1, num_claims=30)
            self.assertEqual(
                set(paths.keys()), {"payers", "patients", "claims_pre", "claims_post"}
            )
            for path in paths.values():
                self.assertTrue(path.exists())
                self.assertGreater(path.stat().st_size, 0)

            payers = _read_rows(paths["payers"])
            patients = _read_rows(paths["patients"])
            claims_pre = _read_rows(paths["claims_pre"])
            claims_post = _read_rows(paths["claims_post"])

            self.assertEqual(len(payers), 5)
            self.assertEqual(len(patients), 30)
            self.assertGreater(len(claims_pre), 0)
            self.assertGreater(len(claims_post), 0)

    def test_deterministic_with_same_seed(self):
        with tempfile.TemporaryDirectory() as tmp_a, tempfile.TemporaryDirectory() as tmp_b:
            paths_a = generate_sample(tmp_a, seed=99, num_claims=40)
            paths_b = generate_sample(tmp_b, seed=99, num_claims=40)
            for key in paths_a:
                self.assertEqual(
                    paths_a[key].read_text(encoding="utf-8"),
                    paths_b[key].read_text(encoding="utf-8"),
                )

    def test_injects_expected_data_quality_issues(self):
        with tempfile.TemporaryDirectory() as tmp:
            paths = generate_sample(tmp, seed=2, num_claims=40)
            claims_pre = _read_rows(paths["claims_pre"])
            payer_ids = {row["payer_id"] for row in _read_rows(paths["payers"])}
            patient_ids = {row["patient_id"] for row in _read_rows(paths["patients"])}

            claim_ids = [row["claim_id"] for row in claims_pre]
            has_duplicate = len(claim_ids) != len(set(claim_ids))
            has_orphan = any(
                row["payer_id"] not in payer_ids or row["patient_id"] not in patient_ids
                for row in claims_pre
            )
            has_bad_amount = any(
                row["paid_amount"] == "" or float(row["paid_amount"]) < 0
                for row in claims_pre
            )

            self.assertTrue(has_duplicate)
            self.assertTrue(has_orphan)
            self.assertTrue(has_bad_amount)

    def test_handles_very_small_claim_count_without_error(self):
        # Edge case: fewer claims than the number of anomalies normally injected.
        with tempfile.TemporaryDirectory() as tmp:
            paths = generate_sample(tmp, seed=3, num_payers=2, num_patients=2, num_claims=1)
            claims_pre = _read_rows(paths["claims_pre"])
            claims_post = _read_rows(paths["claims_post"])
            self.assertGreaterEqual(len(claims_pre), 0)
            self.assertGreaterEqual(len(claims_post), 0)


if __name__ == "__main__":
    unittest.main()
