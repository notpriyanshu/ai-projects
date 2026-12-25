"""SQL-based profiling and reconciliation checks run against the
in-memory SQLite database built by db.py.

Every function takes an open sqlite3.Connection (with row_factory set
to sqlite3.Row) and returns plain Python lists/dicts so the result can
be consumed by report.py or tests without any further SQL knowledge.
"""

from __future__ import annotations

import sqlite3

CLAIM_TABLES = ("claims_pre", "claims_post")


def row_counts(conn: sqlite3.Connection) -> dict[str, int]:
    counts = {}
    for table in ("payers", "patients", "claims_pre", "claims_post"):
        counts[table] = conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
    return counts


def duplicate_claim_ids(conn: sqlite3.Connection, table: str) -> list[sqlite3.Row]:
    if table not in CLAIM_TABLES:
        raise ValueError(f"unknown claims table: {table}")
    sql = f"""
        SELECT claim_id, COUNT(*) AS occurrences
        FROM {table}
        GROUP BY claim_id
        HAVING COUNT(*) > 1
        ORDER BY occurrences DESC, claim_id
    """
    return conn.execute(sql).fetchall()


def null_or_negative_paid(conn: sqlite3.Connection, table: str) -> list[sqlite3.Row]:
    if table not in CLAIM_TABLES:
        raise ValueError(f"unknown claims table: {table}")
    sql = f"""
        SELECT *
        FROM {table}
        WHERE paid_amount IS NULL OR paid_amount < 0
        ORDER BY claim_id
    """
    return conn.execute(sql).fetchall()


def orphan_claims(conn: sqlite3.Connection, table: str) -> list[sqlite3.Row]:
    if table not in CLAIM_TABLES:
        raise ValueError(f"unknown claims table: {table}")
    sql = f"""
        SELECT *
        FROM {table} AS c
        WHERE c.payer_id NOT IN (SELECT payer_id FROM payers)
           OR c.patient_id NOT IN (SELECT patient_id FROM patients)
        ORDER BY claim_id
    """
    return conn.execute(sql).fetchall()


def coverage_gap_claim_ids(conn: sqlite3.Connection) -> dict[str, list[sqlite3.Row]]:
    pre_only_sql = """
        SELECT * FROM claims_pre
        WHERE claim_id NOT IN (SELECT claim_id FROM claims_post)
        ORDER BY claim_id
    """
    post_only_sql = """
        SELECT * FROM claims_post
        WHERE claim_id NOT IN (SELECT claim_id FROM claims_pre)
        ORDER BY claim_id
    """
    return {
        "pre_only": conn.execute(pre_only_sql).fetchall(),
        "post_only": conn.execute(post_only_sql).fetchall(),
    }


def coverage_gap_patients(conn: sqlite3.Connection) -> dict[str, list[str]]:
    pre_only_sql = """
        SELECT DISTINCT patient_id FROM claims_pre
        WHERE patient_id NOT IN (SELECT patient_id FROM claims_post)
        ORDER BY patient_id
    """
    post_only_sql = """
        SELECT DISTINCT patient_id FROM claims_post
        WHERE patient_id NOT IN (SELECT patient_id FROM claims_pre)
        ORDER BY patient_id
    """
    pre_only = [row["patient_id"] for row in conn.execute(pre_only_sql).fetchall()]
    post_only = [row["patient_id"] for row in conn.execute(post_only_sql).fetchall()]
    return {"pre_only": pre_only, "post_only": post_only}


def paid_amount_delta_by_patient(conn: sqlite3.Connection) -> list[sqlite3.Row]:
    sql = """
        WITH ids AS (
            SELECT DISTINCT patient_id FROM claims_pre
            UNION
            SELECT DISTINCT patient_id FROM claims_post
        ),
        totals AS (
            SELECT
                ids.patient_id AS patient_id,
                COALESCE((SELECT SUM(paid_amount) FROM claims_pre p WHERE p.patient_id = ids.patient_id), 0) AS pre_total,
                COALESCE((SELECT SUM(paid_amount) FROM claims_post q WHERE q.patient_id = ids.patient_id), 0) AS post_total
            FROM ids
        )
        SELECT patient_id, pre_total, post_total, (post_total - pre_total) AS delta
        FROM totals
        ORDER BY ABS(delta) DESC, patient_id
    """
    return conn.execute(sql).fetchall()


def paid_amount_delta_by_payer(conn: sqlite3.Connection) -> list[sqlite3.Row]:
    sql = """
        WITH ids AS (
            SELECT DISTINCT payer_id FROM claims_pre
            UNION
            SELECT DISTINCT payer_id FROM claims_post
        ),
        totals AS (
            SELECT
                ids.payer_id AS payer_id,
                COALESCE((SELECT SUM(paid_amount) FROM claims_pre p WHERE p.payer_id = ids.payer_id), 0) AS pre_total,
                COALESCE((SELECT SUM(paid_amount) FROM claims_post q WHERE q.payer_id = ids.payer_id), 0) AS post_total
            FROM ids
        )
        SELECT payer_id, pre_total, post_total, (post_total - pre_total) AS delta
        FROM totals
        ORDER BY ABS(delta) DESC, payer_id
    """
    return conn.execute(sql).fetchall()


def run_all_checks(conn: sqlite3.Connection) -> dict:
    """Runs every check and returns a single findings dict for reporting."""
    return {
        "row_counts": row_counts(conn),
        "duplicates": {table: duplicate_claim_ids(conn, table) for table in CLAIM_TABLES},
        "null_or_negative": {table: null_or_negative_paid(conn, table) for table in CLAIM_TABLES},
        "orphans": {table: orphan_claims(conn, table) for table in CLAIM_TABLES},
        "coverage_gap_claims": coverage_gap_claim_ids(conn),
        "coverage_gap_patients": coverage_gap_patients(conn),
        "delta_by_patient": paid_amount_delta_by_patient(conn),
        "delta_by_payer": paid_amount_delta_by_payer(conn),
    }
