from dataclasses import dataclass
import pandas as pd
from rapidfuzz import fuzz


@dataclass
class MatchResult:
    beneficiary_id_1: str
    beneficiary_id_2: str
    confidence: float
    reason: str


def _address_sim(a: str, b: str) -> float:
    if not a or not b:
        return 0.0
    return float(fuzz.token_sort_ratio(a, b))


def find_identity_variations(
    beneficiaries: pd.DataFrame, name_threshold: float, address_threshold: float
) -> list[MatchResult]:
    pairs: list[MatchResult] = []
    records = beneficiaries[
        [
            "beneficiary_id",
            "norm_name",
            "dob",
            "age",
            "norm_bank",
            "norm_mobile",
            "norm_address",
            "scheme_name",
        ]
    ].drop_duplicates(subset=["beneficiary_id", "scheme_name"])
    rows = records.to_dict("records")
    n = len(rows)
    for i in range(n):
        for j in range(i + 1, n):
            a, b = rows[i], rows[j]
            if a["beneficiary_id"] == b["beneficiary_id"]:
                continue
            name_sim = float(fuzz.token_set_ratio(a["norm_name"], b["norm_name"]))
            if name_sim < name_threshold:
                continue

            reason_parts: list[str] = [f"high name similarity={name_sim:.1f}"]
            score = name_sim * 0.45

            same_dob = pd.notna(a["dob"]) and pd.notna(b["dob"]) and a["dob"] == b["dob"]
            if same_dob:
                score += 20
                reason_parts.append("same DOB")

            age_close = pd.notna(a["age"]) and pd.notna(b["age"]) and abs(a["age"] - b["age"]) <= 1
            if age_close:
                score += 8
                reason_parts.append("age close")

            same_bank = a["norm_bank"] and a["norm_bank"] == b["norm_bank"]
            if same_bank:
                score += 14
                reason_parts.append("same bank account")

            same_mobile = a["norm_mobile"] and a["norm_mobile"] == b["norm_mobile"]
            if same_mobile:
                score += 14
                reason_parts.append("same mobile")

            addr_sim = _address_sim(a["norm_address"], b["norm_address"])
            if addr_sim >= address_threshold:
                score += 12
                reason_parts.append(f"similar address={addr_sim:.1f}")

            confidence = min(score, 100.0)
            if confidence >= 55:
                pairs.append(
                    MatchResult(
                        beneficiary_id_1=a["beneficiary_id"],
                        beneficiary_id_2=b["beneficiary_id"],
                        confidence=confidence,
                        reason=", ".join(reason_parts),
                    )
                )
    return pairs
