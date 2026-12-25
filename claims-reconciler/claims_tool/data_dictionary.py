"""Auto-generates a markdown data dictionary from db.SCHEMA.

Keeping SCHEMA as the single source of truth means the data
dictionary can never drift from the tables actually created in
SQLite: there is nothing to hand-maintain.
"""

from __future__ import annotations

from pathlib import Path

from claims_tool.db import SCHEMA


def build_data_dictionary() -> str:
    lines: list[str] = []
    lines.append("# Data Dictionary")
    lines.append("")
    lines.append(
        "Generated automatically from the table schema used to load the "
        "sample claims data into SQLite. Example values are illustrative "
        "and come from fictional sample data."
    )
    lines.append("")

    for table, columns in SCHEMA.items():
        lines.append(f"## {table}")
        lines.append("")
        lines.append("| Column | Type | Description | Example |")
        lines.append("| --- | --- | --- | --- |")
        for name, sql_type, description, example in columns:
            lines.append(f"| {name} | {sql_type} | {description} | {example} |")
        lines.append("")

    return "\n".join(lines)


def write_data_dictionary(path: str | Path) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(build_data_dictionary(), encoding="utf-8")
    return path
