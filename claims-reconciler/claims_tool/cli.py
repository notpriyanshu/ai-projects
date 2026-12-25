"""Command line entry point for the claims reconciliation tool.

Usage examples (run from the project root):

    python -m claims_tool --generate-sample
    python -m claims_tool --reconcile
    python -m claims_tool --generate-sample --reconcile
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from claims_tool import db, reconcile, report
from claims_tool.data_dictionary import write_data_dictionary
from claims_tool.sample_data import generate_sample


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="claims_tool",
        description=(
            "Reconciles two synthetic claims batches (pre/post a simulated "
            "business-rule change) and writes a markdown report and data "
            "dictionary."
        ),
    )
    parser.add_argument(
        "--generate-sample",
        action="store_true",
        help="Generate synthetic sample claims CSVs into --data-dir.",
    )
    parser.add_argument(
        "--reconcile",
        action="store_true",
        help="Load CSVs from --data-dir into SQLite and write the reconciliation report.",
    )
    parser.add_argument(
        "--data-dir",
        default="data",
        help="Directory to write/read the sample CSV files (default: data).",
    )
    parser.add_argument(
        "--report-dir",
        default="reports",
        help="Directory to write the report and data dictionary (default: reports).",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=42,
        help="Random seed used for sample data generation (default: 42).",
    )
    parser.add_argument(
        "--num-claims",
        type=int,
        default=120,
        help="Number of synthetic claims to generate per batch (default: 120).",
    )
    return parser


def _csv_paths(data_dir: Path) -> dict[str, Path]:
    return {
        "payers": data_dir / "payers.csv",
        "patients": data_dir / "patients.csv",
        "claims_pre": data_dir / "claims_pre.csv",
        "claims_post": data_dir / "claims_post.csv",
    }


def run_generate_sample(data_dir: Path, seed: int, num_claims: int) -> None:
    paths = generate_sample(data_dir, seed=seed, num_claims=num_claims)
    print(f"Sample data written to {data_dir}:")
    for name, path in paths.items():
        print(f"  {name}: {path}")


def run_reconcile(data_dir: Path, report_dir: Path) -> None:
    paths = _csv_paths(data_dir)
    missing = [str(p) for p in paths.values() if not p.exists()]
    if missing:
        raise FileNotFoundError(
            "Missing sample data file(s): "
            + ", ".join(missing)
            + ". Run with --generate-sample first."
        )

    conn = db.connect()
    db.load_all(conn, paths)
    findings = reconcile.run_all_checks(conn)

    report_path = report.write_report(report_dir / "reconciliation_report.md", findings)
    dictionary_path = write_data_dictionary(report_dir / "data_dictionary.md")

    print(f"Reconciliation report written to {report_path}")
    print(f"Data dictionary written to {dictionary_path}")


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if not args.generate_sample and not args.reconcile:
        parser.print_help()
        return 1

    data_dir = Path(args.data_dir)
    report_dir = Path(args.report_dir)

    if args.generate_sample:
        run_generate_sample(data_dir, args.seed, args.num_claims)

    if args.reconcile:
        run_reconcile(data_dir, report_dir)

    return 0


if __name__ == "__main__":
    sys.exit(main())
