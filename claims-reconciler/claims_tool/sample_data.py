"""Generates synthetic (fictional) healthcare claims sample data.

Produces four CSV files representing two claims batches ("pre" and
"post" a simulated business-rule change) plus payer and patient
reference tables. All data is made up for demonstration purposes
only and does not represent any real person, patient, or company.

The "business-rule change" simulated between the pre and post batch
is a recalculation of paid_amount for non-formulary drug claims
(a reduced reimbursement rate), applied only in the post batch.
Deliberate data-quality issues are injected into both batches so the
reconciliation tool has real findings to report:

  * duplicate claim_id rows within a batch
  * claims whose payer_id or patient_id does not exist in the
    reference tables (orphans)
  * claims present in only one of the two batches (coverage gaps)
  * a small number of null or negative paid_amount values
"""

from __future__ import annotations

import csv
import random
from pathlib import Path

PAYER_TYPES = ["Commercial", "Medicare", "Medicaid", "Self-Pay"]
STATES = ["CA", "TX", "NY", "FL", "OH", "PA", "GA", "NC", "MI", "WA"]
GENDER_CODES = ["F", "M", "U"]
CODE_TYPES = ["NDC", "PROCEDURE"]
FORMULARY_STATUSES = ["formulary", "non_formulary", "not_applicable"]

NDC_CODES = [f"NDC-{n:05d}" for n in (10001, 10002, 10003, 10004, 10005)]
PROCEDURE_CODES = [f"CPT-{n:04d}" for n in (7001, 7002, 7003, 7004, 7005)]

CLAIM_MONTH = "2026-06"


def generate_payers(num_payers: int, rng: random.Random) -> list[dict]:
    payers = []
    for i in range(1, num_payers + 1):
        payers.append(
            {
                "payer_id": f"PAYER-{i:03d}",
                "payer_name": f"Synthetic Payer {i}",
                "payer_type": rng.choice(PAYER_TYPES),
            }
        )
    return payers


def generate_patients(num_patients: int, payers: list[dict], rng: random.Random) -> list[dict]:
    patients = []
    for i in range(1, num_patients + 1):
        home_payer = rng.choice(payers)
        patients.append(
            {
                "patient_id": f"PAT-{i:05d}",
                "state": rng.choice(STATES),
                "birth_year": rng.randint(1935, 2020),
                "gender_code": rng.choice(GENDER_CODES),
                "plan_id": f"PLAN-{home_payer['payer_id'][-3:]}-{rng.randint(1, 3)}",
            }
        )
    return patients


def _base_claim_amount(code_type: str, rng: random.Random) -> float:
    if code_type == "NDC":
        return round(rng.uniform(15.0, 450.0), 2)
    return round(rng.uniform(60.0, 1200.0), 2)


def _build_claim_base(claim_index: int, patients: list[dict], payers: list[dict], rng: random.Random) -> dict:
    patient = rng.choice(patients)
    payer = rng.choice(payers)
    code_type = rng.choice(CODE_TYPES)
    code = rng.choice(NDC_CODES) if code_type == "NDC" else rng.choice(PROCEDURE_CODES)
    day = rng.randint(1, 28)
    return {
        "claim_id": f"CLM-{claim_index:06d}",
        "patient_id": patient["patient_id"],
        "payer_id": payer["payer_id"],
        "plan_id": patient["plan_id"],
        "code": code,
        "code_type": code_type,
        "claim_date": f"{CLAIM_MONTH}-{day:02d}",
        "base_amount": _base_claim_amount(code_type, rng),
        "formulary_status": rng.choice(FORMULARY_STATUSES),
    }


def _apply_rule_v1(base_claim: dict) -> dict:
    """Pricing rule used for the "pre" batch: pay the base amount."""
    row = dict(base_claim)
    row["paid_amount"] = row.pop("base_amount")
    return row


def _apply_rule_v2(base_claim: dict) -> dict:
    """Pricing rule used for the "post" batch: the simulated rule change.

    Non-formulary claims are reimbursed at 80% of the base amount.
    """
    row = dict(base_claim)
    amount = row.pop("base_amount")
    if row["formulary_status"] == "non_formulary":
        amount = round(amount * 0.8, 2)
    row["paid_amount"] = amount
    return row


def _claim_fieldnames() -> list[str]:
    return [
        "claim_id",
        "patient_id",
        "payer_id",
        "plan_id",
        "code",
        "code_type",
        "claim_date",
        "paid_amount",
        "formulary_status",
    ]


def generate_claims_batches(
    patients: list[dict],
    payers: list[dict],
    rng: random.Random,
    num_claims: int = 120,
) -> tuple[list[dict], list[dict]]:
    """Builds the pre and post claim batches, injecting data-quality issues."""
    bases = [_build_claim_base(i, patients, payers, rng) for i in range(1, num_claims + 1)]

    pre_rows = [_apply_rule_v1(b) for b in bases]
    post_rows = [_apply_rule_v2(b) for b in bases]

    # Coverage gap: drop a few claims from "pre" only (new in post).
    drop_from_pre = {row["claim_id"] for row in rng.sample(pre_rows, k=min(3, len(pre_rows)))}
    pre_rows = [row for row in pre_rows if row["claim_id"] not in drop_from_pre]

    # Coverage gap: drop a few different claims from "post" only (retired after pre).
    remaining_post = [row for row in post_rows if row["claim_id"] not in drop_from_pre]
    drop_from_post = {row["claim_id"] for row in rng.sample(remaining_post, k=min(3, len(remaining_post)))}
    post_rows = [row for row in post_rows if row["claim_id"] not in drop_from_post]

    # Duplicate claim_id within each batch.
    for rows in (pre_rows, post_rows):
        sample = rng.sample(rows, k=min(2, len(rows)))
        for row in sample:
            rows.append(dict(row))

    # Orphan claims: point a few rows at a payer_id/patient_id that does not exist.
    for rows in (pre_rows, post_rows):
        sample = rng.sample(rows, k=min(2, len(rows)))
        for row in sample:
            if rng.random() < 0.5:
                row["payer_id"] = "PAYER-999"
            else:
                row["patient_id"] = "PAT-99999"

    # Null / negative paid_amount edge cases.
    for rows in (pre_rows, post_rows):
        sample = rng.sample(rows, k=min(3, len(rows)))
        for idx, row in enumerate(sample):
            if idx % 2 == 0:
                row["paid_amount"] = ""
            else:
                row["paid_amount"] = round(-abs(row["paid_amount"] if row["paid_amount"] != "" else 1.0), 2)

    rng.shuffle(pre_rows)
    rng.shuffle(post_rows)
    return pre_rows, post_rows


def _write_csv(path: Path, rows: list[dict], fieldnames: list[str]) -> None:
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow(row)


def generate_sample(
    outdir: str | Path,
    seed: int = 42,
    num_payers: int = 5,
    num_patients: int = 30,
    num_claims: int = 120,
) -> dict[str, Path]:
    """Generates the four sample CSV files into outdir and returns their paths."""
    outdir = Path(outdir)
    outdir.mkdir(parents=True, exist_ok=True)
    rng = random.Random(seed)

    payers = generate_payers(num_payers, rng)
    patients = generate_patients(num_patients, payers, rng)
    pre_rows, post_rows = generate_claims_batches(patients, payers, rng, num_claims)

    paths = {
        "payers": outdir / "payers.csv",
        "patients": outdir / "patients.csv",
        "claims_pre": outdir / "claims_pre.csv",
        "claims_post": outdir / "claims_post.csv",
    }

    _write_csv(paths["payers"], payers, ["payer_id", "payer_name", "payer_type"])
    _write_csv(
        paths["patients"],
        patients,
        ["patient_id", "state", "birth_year", "gender_code", "plan_id"],
    )
    _write_csv(paths["claims_pre"], pre_rows, _claim_fieldnames())
    _write_csv(paths["claims_post"], post_rows, _claim_fieldnames())

    return paths
