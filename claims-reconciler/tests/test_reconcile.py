import unittest

from claims_tool import db, reconcile

CLAIM_COLUMNS = (
    "claim_id", "patient_id", "payer_id", "plan_id", "code",
    "code_type", "claim_date", "paid_amount", "formulary_status",
)


def _insert_claim(conn, table, row):
    placeholders = ", ".join("?" for _ in CLAIM_COLUMNS)
    conn.execute(
        f"INSERT INTO {table} ({', '.join(CLAIM_COLUMNS)}) VALUES ({placeholders})",
        [row[c] for c in CLAIM_COLUMNS],
    )


def build_fixture_conn():
    """A small, hand-crafted dataset with known duplicates, an orphan,
    coverage gaps, and amount deltas so expected results can be checked
    by hand rather than depending on the random sample generator.
    """
    conn = db.connect()
    db.create_tables(conn)

    conn.executemany(
        "INSERT INTO payers (payer_id, payer_name, payer_type) VALUES (?, ?, ?)",
        [
            ("PAYER-001", "Synthetic Payer 1", "Commercial"),
            ("PAYER-002", "Synthetic Payer 2", "Medicare"),
        ],
    )
    conn.executemany(
        "INSERT INTO patients (patient_id, state, birth_year, gender_code, plan_id) VALUES (?, ?, ?, ?, ?)",
        [
            ("PAT-001", "CA", 1980, "F", "PLAN-1"),
            ("PAT-002", "TX", 1975, "M", "PLAN-2"),
            ("PAT-003", "NY", 1990, "U", "PLAN-1"),
            ("PAT-004", "FL", 1965, "F", "PLAN-1"),
            ("PAT-005", "OH", 1988, "M", "PLAN-2"),
        ],
    )

    pre_rows = [
        dict(zip(CLAIM_COLUMNS, v))
        for v in [
            ("CLM-1", "PAT-001", "PAYER-001", "PLAN-1", "CODE-A", "NDC", "2026-01-01", 100.0, "formulary"),
            ("CLM-2", "PAT-002", "PAYER-002", "PLAN-2", "CODE-B", "PROCEDURE", "2026-01-02", 200.0, "not_applicable"),
            ("CLM-3", "PAT-001", "PAYER-001", "PLAN-1", "CODE-C", "NDC", "2026-01-03", 50.0, "non_formulary"),
            ("CLM-3", "PAT-001", "PAYER-001", "PLAN-1", "CODE-C", "NDC", "2026-01-03", 50.0, "non_formulary"),
            ("CLM-4", "PAT-999", "PAYER-001", "PLAN-1", "CODE-D", "NDC", "2026-01-04", 30.0, "formulary"),
            ("CLM-5", "PAT-003", "PAYER-001", "PLAN-1", "CODE-E", "NDC", "2026-01-05", -10.0, "non_formulary"),
            ("CLM-6", "PAT-002", "PAYER-002", "PLAN-2", "CODE-F", "PROCEDURE", "2026-01-06", None, "not_applicable"),
            ("CLM-7", "PAT-003", "PAYER-001", "PLAN-1", "CODE-G", "NDC", "2026-01-07", 40.0, "formulary"),
            ("CLM-9", "PAT-004", "PAYER-001", "PLAN-1", "CODE-I", "NDC", "2026-01-09", 15.0, "formulary"),
        ]
    ]
    post_rows = [
        dict(zip(CLAIM_COLUMNS, v))
        for v in [
            ("CLM-1", "PAT-001", "PAYER-001", "PLAN-1", "CODE-A", "NDC", "2026-01-01", 100.0, "formulary"),
            ("CLM-2", "PAT-002", "PAYER-002", "PLAN-2", "CODE-B", "PROCEDURE", "2026-01-02", 250.0, "not_applicable"),
            ("CLM-3", "PAT-001", "PAYER-001", "PLAN-1", "CODE-C", "NDC", "2026-01-03", 50.0, "non_formulary"),
            ("CLM-4", "PAT-999", "PAYER-001", "PLAN-1", "CODE-D", "NDC", "2026-01-04", 30.0, "formulary"),
            ("CLM-5", "PAT-003", "PAYER-001", "PLAN-1", "CODE-E", "NDC", "2026-01-05", -10.0, "non_formulary"),
            ("CLM-6", "PAT-002", "PAYER-002", "PLAN-2", "CODE-F", "PROCEDURE", "2026-01-06", None, "not_applicable"),
            ("CLM-8", "PAT-002", "PAYER-002", "PLAN-2", "CODE-H", "PROCEDURE", "2026-01-08", 20.0, "formulary"),
            ("CLM-10", "PAT-005", "PAYER-002", "PLAN-2", "CODE-J", "PROCEDURE", "2026-01-10", 10.0, "formulary"),
        ]
    ]

    for row in pre_rows:
        _insert_claim(conn, "claims_pre", row)
    for row in post_rows:
        _insert_claim(conn, "claims_post", row)
    conn.commit()
    return conn


class TestReconcile(unittest.TestCase):
    def setUp(self):
        self.conn = build_fixture_conn()

    def test_row_counts(self):
        counts = reconcile.row_counts(self.conn)
        self.assertEqual(
            counts,
            {"payers": 2, "patients": 5, "claims_pre": 9, "claims_post": 8},
        )

    def test_duplicate_claim_ids_found_in_pre_only(self):
        pre_dupes = reconcile.duplicate_claim_ids(self.conn, "claims_pre")
        post_dupes = reconcile.duplicate_claim_ids(self.conn, "claims_post")
        self.assertEqual(len(pre_dupes), 1)
        self.assertEqual(pre_dupes[0]["claim_id"], "CLM-3")
        self.assertEqual(pre_dupes[0]["occurrences"], 2)
        self.assertEqual(post_dupes, [])  # edge case: no duplicates at all

    def test_null_or_negative_paid(self):
        bad = reconcile.null_or_negative_paid(self.conn, "claims_pre")
        bad_ids = {row["claim_id"] for row in bad}
        self.assertEqual(bad_ids, {"CLM-5", "CLM-6"})

    def test_orphan_claims_detects_missing_patient(self):
        orphans = reconcile.orphan_claims(self.conn, "claims_pre")
        self.assertEqual([row["claim_id"] for row in orphans], ["CLM-4"])

    def test_coverage_gap_claim_ids(self):
        gaps = reconcile.coverage_gap_claim_ids(self.conn)
        pre_only_ids = {row["claim_id"] for row in gaps["pre_only"]}
        post_only_ids = {row["claim_id"] for row in gaps["post_only"]}
        self.assertEqual(pre_only_ids, {"CLM-7", "CLM-9"})
        self.assertEqual(post_only_ids, {"CLM-8", "CLM-10"})

    def test_coverage_gap_patients(self):
        gaps = reconcile.coverage_gap_patients(self.conn)
        self.assertEqual(gaps["pre_only"], ["PAT-004"])
        self.assertEqual(gaps["post_only"], ["PAT-005"])

    def test_paid_amount_delta_by_patient(self):
        rows = {row["patient_id"]: row for row in reconcile.paid_amount_delta_by_patient(self.conn)}
        self.assertAlmostEqual(rows["PAT-002"]["pre_total"], 200.0)
        self.assertAlmostEqual(rows["PAT-002"]["post_total"], 270.0)
        self.assertAlmostEqual(rows["PAT-002"]["delta"], 70.0)
        # Duplicate CLM-3 rows inflate the pre-batch total for PAT-001.
        self.assertAlmostEqual(rows["PAT-001"]["pre_total"], 200.0)
        self.assertAlmostEqual(rows["PAT-001"]["post_total"], 150.0)

    def test_paid_amount_delta_by_payer(self):
        rows = {row["payer_id"]: row for row in reconcile.paid_amount_delta_by_payer(self.conn)}
        self.assertAlmostEqual(rows["PAYER-001"]["pre_total"], 275.0)
        self.assertAlmostEqual(rows["PAYER-001"]["post_total"], 170.0)
        self.assertAlmostEqual(rows["PAYER-002"]["pre_total"], 200.0)
        self.assertAlmostEqual(rows["PAYER-002"]["post_total"], 280.0)

    def test_unknown_table_name_rejected(self):
        # Edge case: only the two known claims tables are valid inputs.
        with self.assertRaises(ValueError):
            reconcile.duplicate_claim_ids(self.conn, "payers")

    def test_run_all_checks_returns_all_sections(self):
        findings = reconcile.run_all_checks(self.conn)
        self.assertEqual(
            set(findings.keys()),
            {
                "row_counts", "duplicates", "null_or_negative", "orphans",
                "coverage_gap_claims", "coverage_gap_patients",
                "delta_by_patient", "delta_by_payer",
            },
        )


if __name__ == "__main__":
    unittest.main()
