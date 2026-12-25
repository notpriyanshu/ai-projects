import csv
import unittest
from pathlib import Path

from claims_tool import db

SAMPLE_DIR = Path(__file__).resolve().parent.parent / "sample_data"


def _row_count(path: Path) -> int:
    with path.open(newline="", encoding="utf-8") as f:
        return sum(1 for _ in csv.DictReader(f))


class TestDb(unittest.TestCase):
    def test_create_tables_matches_schema(self):
        conn = db.connect()
        db.create_tables(conn)
        tables = {
            row["name"]
            for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")
        }
        self.assertEqual(tables, set(db.SCHEMA.keys()))

    def test_load_csv_into_table_counts_match_file(self):
        conn = db.connect()
        db.create_tables(conn)
        inserted = db.load_csv_into_table(conn, "payers", SAMPLE_DIR / "payers.csv")
        expected = _row_count(SAMPLE_DIR / "payers.csv")
        self.assertEqual(inserted, expected)
        self.assertEqual(
            conn.execute("SELECT COUNT(*) FROM payers").fetchone()[0], expected
        )

    def test_load_all_loads_every_table(self):
        conn = db.connect()
        paths = {
            "payers": SAMPLE_DIR / "payers.csv",
            "patients": SAMPLE_DIR / "patients.csv",
            "claims_pre": SAMPLE_DIR / "claims_pre.csv",
            "claims_post": SAMPLE_DIR / "claims_post.csv",
        }
        counts = db.load_all(conn, paths)
        for table in db.SCHEMA:
            self.assertEqual(
                conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0],
                counts[table],
            )

    def test_null_paid_amount_converted_to_none(self):
        conn = db.connect()
        db.create_tables(conn)
        db.load_csv_into_table(conn, "claims_pre", SAMPLE_DIR / "claims_pre.csv")
        row = conn.execute(
            "SELECT paid_amount FROM claims_pre WHERE claim_id = 'CLM-000012'"
        ).fetchone()
        self.assertIsNone(row["paid_amount"])

    def test_birth_year_converted_to_integer(self):
        # Edge case: numeric-looking CSV text must become a real integer, not stay a string.
        conn = db.connect()
        db.create_tables(conn)
        db.load_csv_into_table(conn, "patients", SAMPLE_DIR / "patients.csv")
        row = conn.execute(
            "SELECT birth_year FROM patients WHERE patient_id = 'PAT-00001'"
        ).fetchone()
        self.assertIsInstance(row["birth_year"], int)
        self.assertEqual(row["birth_year"], 1980)


if __name__ == "__main__":
    unittest.main()
