"""Loads the sample CSV files into an in-memory SQLite database.

The SCHEMA dictionary below is the single source of truth for table
structure: it is used both to create the SQLite tables and to build
the auto-generated data dictionary (see data_dictionary.py).
"""

from __future__ import annotations

import csv
import sqlite3
from pathlib import Path

# table -> list of (column, sql_type, description, example_value)
_CLAIM_COLUMNS = [
    ("claim_id", "TEXT", "Identifier for the claim line", "CLM-000042"),
    ("patient_id", "TEXT", "Identifier of the patient the claim is for", "PAT-00007"),
    ("payer_id", "TEXT", "Identifier of the payer billed for the claim", "PAYER-002"),
    ("plan_id", "TEXT", "Identifier of the patient's plan at time of claim", "PLAN-002-1"),
    ("code", "TEXT", "NDC drug code or CPT procedure code billed", "NDC-10003"),
    ("code_type", "TEXT", "Whether code is an NDC (pharmacy) or PROCEDURE code", "NDC"),
    ("claim_date", "TEXT", "Date of service, ISO format (YYYY-MM-DD)", "2026-06-14"),
    ("paid_amount", "REAL", "Amount paid on the claim in US dollars; may be null or negative on bad data", "128.50"),
    ("formulary_status", "TEXT", "Formulary status applied to the claim", "non_formulary"),
]

SCHEMA: dict[str, list[tuple[str, str, str, str]]] = {
    "payers": [
        ("payer_id", "TEXT", "Unique identifier for a payer/insurer", "PAYER-003"),
        ("payer_name", "TEXT", "Fictional payer/insurer name", "Synthetic Payer 3"),
        ("payer_type", "TEXT", "Category of payer", "Commercial"),
    ],
    "patients": [
        ("patient_id", "TEXT", "Unique identifier for a synthetic patient", "PAT-00012"),
        ("state", "TEXT", "Two-letter US state abbreviation (fictional)", "CA"),
        ("birth_year", "INTEGER", "Synthetic birth year used only to derive age", "1985"),
        ("gender_code", "TEXT", "Single-letter gender code (synthetic)", "F"),
        ("plan_id", "TEXT", "Identifier of the patient's enrolled plan", "PLAN-002-1"),
    ],
    "claims_pre": list(_CLAIM_COLUMNS),
    "claims_post": list(_CLAIM_COLUMNS),
}

_INT_COLUMNS = {"birth_year"}
_REAL_COLUMNS = {"paid_amount"}


def connect() -> sqlite3.Connection:
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    return conn


def create_tables(conn: sqlite3.Connection) -> None:
    for table, columns in SCHEMA.items():
        column_defs = ", ".join(f"{name} {sql_type}" for name, sql_type, _, _ in columns)
        conn.execute(f"CREATE TABLE {table} ({column_defs})")
    conn.commit()


def _convert(column: str, value: str):
    if value == "" or value is None:
        return None
    if column in _INT_COLUMNS:
        return int(value)
    if column in _REAL_COLUMNS:
        return float(value)
    return value


def load_csv_into_table(conn: sqlite3.Connection, table: str, csv_path: str | Path) -> int:
    """Reads csv_path and inserts its rows into table. Returns rows inserted."""
    columns = [name for name, _, _, _ in SCHEMA[table]]
    placeholders = ", ".join("?" for _ in columns)
    insert_sql = f"INSERT INTO {table} ({', '.join(columns)}) VALUES ({placeholders})"

    rows_inserted = 0
    with open(csv_path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for record in reader:
            values = [_convert(col, record.get(col, "")) for col in columns]
            conn.execute(insert_sql, values)
            rows_inserted += 1
    conn.commit()
    return rows_inserted


def load_all(conn: sqlite3.Connection, paths: dict[str, str | Path]) -> dict[str, int]:
    """Creates all tables and loads each CSV path keyed by table name."""
    create_tables(conn)
    counts = {}
    for table in SCHEMA:
        counts[table] = load_csv_into_table(conn, table, paths[table])
    return counts
