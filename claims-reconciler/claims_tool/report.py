"""Builds the markdown reconciliation report from a findings dict
produced by reconcile.run_all_checks, and writes it to disk.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path

SAMPLE_LIMIT = 5


def _row_to_dict(row: sqlite3.Row) -> dict:
    return {key: row[key] for key in row.keys()}


def _rows_to_table(rows: list, limit: int = SAMPLE_LIMIT) -> str:
    if not rows:
        return "_None found._\n"
    dict_rows = [_row_to_dict(r) if isinstance(r, sqlite3.Row) else r for r in rows]
    columns = list(dict_rows[0].keys())
    lines = ["| " + " | ".join(columns) + " |", "| " + " | ".join("---" for _ in columns) + " |"]
    for row in dict_rows[:limit]:
        lines.append("| " + " | ".join(str(row[c]) for c in columns) + " |")
    table = "\n".join(lines) + "\n"
    if len(dict_rows) > limit:
        table += f"\n_Showing {limit} of {len(dict_rows)} rows._\n"
    return table


def build_report(findings: dict) -> str:
    lines: list[str] = []
    lines.append("# Healthcare Claims Reconciliation Report")
    lines.append("")
    lines.append(
        "This report was generated from fictional, synthetic claims data. "
        "It is not derived from any real patient, provider, or payer records."
    )
    lines.append("")

    # Row counts
    lines.append("## Row Counts")
    lines.append("")
    counts = findings["row_counts"]
    lines.append("| Table | Rows |")
    lines.append("| --- | --- |")
    for table, count in counts.items():
        lines.append(f"| {table} | {count} |")
    lines.append("")

    # Duplicates
    lines.append("## Duplicate claim_id (category: duplicate)")
    lines.append("")
    for table, rows in findings["duplicates"].items():
        lines.append(f"### {table}")
        lines.append("")
        lines.append(f"Count: {len(rows)}")
        lines.append("")
        lines.append(_rows_to_table(rows))
        lines.append("")

    # Null or negative paid amounts
    lines.append("## Null or Negative paid_amount (category: data quality)")
    lines.append("")
    for table, rows in findings["null_or_negative"].items():
        lines.append(f"### {table}")
        lines.append("")
        lines.append(f"Count: {len(rows)}")
        lines.append("")
        lines.append(_rows_to_table(rows))
        lines.append("")

    # Orphans
    lines.append("## Orphan Claims (category: orphan)")
    lines.append("")
    lines.append(
        "Claims whose payer_id or patient_id has no matching row in the "
        "payers or patients reference tables."
    )
    lines.append("")
    for table, rows in findings["orphans"].items():
        lines.append(f"### {table}")
        lines.append("")
        lines.append(f"Count: {len(rows)}")
        lines.append("")
        lines.append(_rows_to_table(rows))
        lines.append("")

    # Coverage gaps
    lines.append("## Coverage Gaps (category: coverage gap)")
    lines.append("")
    gap_claims = findings["coverage_gap_claims"]
    lines.append("### Claims present in claims_pre but missing from claims_post")
    lines.append("")
    lines.append(f"Count: {len(gap_claims['pre_only'])}")
    lines.append("")
    lines.append(_rows_to_table(gap_claims["pre_only"]))
    lines.append("")
    lines.append("### Claims present in claims_post but missing from claims_pre")
    lines.append("")
    lines.append(f"Count: {len(gap_claims['post_only'])}")
    lines.append("")
    lines.append(_rows_to_table(gap_claims["post_only"]))
    lines.append("")

    gap_patients = findings["coverage_gap_patients"]
    lines.append("### Patients present in one batch but missing from the other")
    lines.append("")
    lines.append(
        f"Patients only in claims_pre: {len(gap_patients['pre_only'])} "
        f"(e.g. {gap_patients['pre_only'][:SAMPLE_LIMIT]})"
    )
    lines.append("")
    lines.append(
        f"Patients only in claims_post: {len(gap_patients['post_only'])} "
        f"(e.g. {gap_patients['post_only'][:SAMPLE_LIMIT]})"
    )
    lines.append("")

    # Amount deltas
    lines.append("## Paid Amount Deltas (category: amount delta)")
    lines.append("")
    lines.append(
        "Difference in total paid_amount between the post and pre batch, "
        "quantifying the impact of the simulated business-rule change."
    )
    lines.append("")
    lines.append("### By patient (largest absolute delta first)")
    lines.append("")
    lines.append(_rows_to_table(findings["delta_by_patient"]))
    lines.append("")
    lines.append("### By payer (largest absolute delta first)")
    lines.append("")
    lines.append(_rows_to_table(findings["delta_by_payer"]))
    lines.append("")

    return "\n".join(lines)


def write_report(path: str | Path, findings: dict) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    content = build_report(findings)
    path.write_text(content, encoding="utf-8")
    return path
