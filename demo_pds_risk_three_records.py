"""
Demo: PDS land flag uses PM-Kisan land_acres + same Aadhaar as PDS (pds_benefit=1).
Weak flag still uses monthly_electricity_bill on the PDS row.

Run: cd gov-fraud-detection-backend && python demo_pds_risk_three_records.py
"""

from __future__ import annotations

import pandas as pd

from app.config import AppSettings, ThresholdConfig
from app.pipeline import run_detection_pipeline


def _pm(bid: str, aadhaar: str, land: float | None, mobile: str, bank: str) -> dict:
    return {
        "beneficiary_id": bid,
        "aadhaar_number": aadhaar,
        "masked_id": "",
        "full_name": f"Demo PM {bid}",
        "dob": "1980-01-01",
        "age": 45,
        "mobile_number": mobile,
        "bank_account": bank,
        "payment_date": "2026-01-15",
        "payment_amount": 100,
        "enrollment_date": "2020-01-01",
        "scheme_name": "PM-Kisan",
        "address": "1 Demo St",
        "village": "",
        "taluka_block": "",
        "district": "Demo",
        "state": "Demo",
        "land_acres": land,
    }


def _pds(
    bid: str,
    aadhaar: str,
    pds_benefit: int,
    bill: float,
    mobile: str,
    bank: str,
) -> dict:
    return {
        "beneficiary_id": bid,
        "aadhaar_number": aadhaar,
        "masked_id": "",
        "full_name": f"Demo PDS {bid}",
        "dob": "1980-01-01",
        "age": 45,
        "mobile_number": mobile,
        "bank_account": bank,
        "payment_date": "2026-01-15",
        "payment_amount": 100,
        "enrollment_date": "2020-01-01",
        "scheme_name": "PDS",
        "address": "1 Demo St",
        "village": "",
        "taluka_block": "",
        "district": "Demo",
        "state": "Demo",
        "land_acres": None,
        "pds_benefit": pds_benefit,
        "monthly_electricity_bill": bill,
    }


def main() -> None:
    same_aadhaar = "555566667777"
    beneficiaries = pd.DataFrame(
        [
            # A: strong only — PM land high, PDS low bill, same Aadhaar
            _pm("A_PM", same_aadhaar, 70.0, "9000000001", "BANKPM01"),
            _pds("A_PDS", same_aadhaar, 1, 1200, "9000000002", "BANKPDS01"),
            # B: weak only — PDS high bill; no PM land for this Aadhaar
            _pds("B_PDS", "555566667778", 1, 5000, "9000000003", "BANKPDS02"),
            # C: both — PM land high + PDS high bill
            _pm("C_PM", "555566667779", 80.0, "9000000004", "BANKPM03"),
            _pds("C_PDS", "555566667779", 1, 6000, "9000000005", "BANKPDS03"),
        ]
    )
    deaths = pd.DataFrame(
        [
            {
                "death_record_id": "D0",
                "beneficiary_id": "",
                "aadhaar_number": "",
                "full_name": "Unused Death Row",
                "dob": "1900-01-01",
                "date_of_death": "2000-01-01",
                "address": "",
                "district": "",
                "state": "",
            }
        ]
    )
    settings = AppSettings(
        thresholds=ThresholdConfig(fuzzy_name_similarity=100.0, address_similarity=100.0)
    )
    out = run_detection_pipeline(beneficiaries, deaths, settings)
    for rec in sorted(out.beneficiary_results, key=lambda r: r["beneficiary_id"]):
        if not rec["triggered_anomalies"]:
            continue
        print(rec["beneficiary_id"], rec["triggered_anomalies"])


if __name__ == "__main__":
    main()
