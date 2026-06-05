from collections import defaultdict
import pandas as pd
from rapidfuzz import fuzz
from app.config import AppSettings
from app.matching import find_identity_variations


def detect_payment_after_death(beneficiaries: pd.DataFrame, deaths: pd.DataFrame) -> pd.DataFrame:
    b = beneficiaries.copy()
    d = deaths.copy()

    keyed = b.merge(
        d[["death_record_id", "beneficiary_id", "aadhaar_number", "date_of_death"]],
        on=["beneficiary_id", "aadhaar_number"],
        how="left",
        suffixes=("", "_death"),
    )

    unresolved = keyed[keyed["date_of_death"].isna()].copy()
    if not unresolved.empty:
        candidates = unresolved.merge(
            d[["death_record_id", "norm_name", "dob", "norm_address", "date_of_death"]],
            on=["norm_name", "dob"],
            how="left",
            suffixes=("", "_death2"),
        )
        addr_sim = candidates.apply(
            lambda r: fuzz.token_sort_ratio(r["norm_address"], r["norm_address_death2"])
            if pd.notna(r["norm_address_death2"])
            else 0,
            axis=1,
        )
        candidates["date_of_death"] = candidates["date_of_death"].fillna(
            candidates["date_of_death_death2"].where(addr_sim >= 75)
        )
        keyed.loc[unresolved.index, "date_of_death"] = candidates["date_of_death"].values

    result = keyed[
        (keyed["date_of_death"].notna()) & (keyed["payment_date"] > keyed["date_of_death"])
    ].copy()
    return result[
        [
            "beneficiary_id",
            "full_name",
            "scheme_name",
            "payment_date",
            "payment_amount",
            "date_of_death",
        ]
    ]


def detect_age_impossibility(beneficiaries: pd.DataFrame, settings: AppSettings) -> pd.DataFrame:
    rows = []
    for scheme, rule in settings.age_rules.items():
        scheme_df = beneficiaries[beneficiaries["scheme_name"] == scheme].copy()
        if scheme_df.empty:
            continue
        invalid = scheme_df[(scheme_df["age"] < rule.min_age) | (scheme_df["age"] > rule.max_age)].copy()
        if invalid.empty:
            continue
        invalid["reason"] = invalid["age"].map(
            lambda a: f"age={a} outside [{rule.min_age}, {rule.max_age}] for {scheme}"
        )
        rows.append(invalid[["beneficiary_id", "scheme_name", "age", "reason"]])
    if not rows:
        return pd.DataFrame(columns=["beneficiary_id", "scheme_name", "age", "reason"])
    return pd.concat(rows, ignore_index=True)


LAND_STRONG_TYPE = "high_land_pds_risk_flag"
CONSUMPTION_WEAK_TYPE = "high_consumption_pds_risk_flag"


def _pds_benefit_is_one(val) -> bool:
    if pd.isna(val):
        return False
    try:
        return float(val) == 1.0
    except (TypeError, ValueError):
        return str(val).strip() == "1"


def _norm_aadhaar_key(val) -> str | None:
    if pd.isna(val):
        return None
    s = str(val).strip()
    return s if s else None


def _append_pds_risk_flags(
    beneficiaries: pd.DataFrame,
    flags_by_beneficiary: dict[str, list[dict]],
    land_threshold: float,
    electricity_bill_threshold: float,
) -> None:
    has_bill = "monthly_electricity_bill" in beneficiaries.columns
    has_land_col = "land_acres" in beneficiaries.columns

    pm = beneficiaries[beneficiaries["scheme_name"] == "PM-Kisan"]
    pm_high_land_aadhaars: set[str] = set()
    if has_land_col and not pm.empty:
        for aad_raw, g in pm.groupby("aadhaar_number"):
            aad_key = _norm_aadhaar_key(aad_raw)
            if aad_key is None:
                continue
            mx = pd.to_numeric(g["land_acres"], errors="coerce").max()
            if pd.notna(mx) and float(mx) > land_threshold:
                pm_high_land_aadhaars.add(aad_key)

    pds_active_aadhaars: set[str] = set()
    pds = beneficiaries[beneficiaries["scheme_name"] == "PDS"]
    if not pds.empty and "pds_benefit" in beneficiaries.columns:
        for _, row in pds.iterrows():
            aad_key = _norm_aadhaar_key(row["aadhaar_number"])
            if aad_key is None:
                continue
            if _pds_benefit_is_one(row["pds_benefit"]):
                pds_active_aadhaars.add(aad_key)

    land_risk_aadhaars = pm_high_land_aadhaars & pds_active_aadhaars

    land_reason = (
        "High PM-Kisan landholding (same Aadhaar) linked to active PDS beneficiary"
    )

    if has_land_col and land_risk_aadhaars:
        for _, row in beneficiaries.iterrows():
            aad_key = _norm_aadhaar_key(row["aadhaar_number"])
            if aad_key is None or aad_key not in land_risk_aadhaars:
                continue
            sch = row["scheme_name"]
            bid = row["beneficiary_id"]
            if sch == "PM-Kisan":
                la = row["land_acres"]
                if pd.isna(la) or float(la) <= land_threshold:
                    continue
                flags_by_beneficiary[bid].append({"type": LAND_STRONG_TYPE, "reason": land_reason})
            elif sch == "PDS" and _pds_benefit_is_one(row.get("pds_benefit")):
                flags_by_beneficiary[bid].append({"type": LAND_STRONG_TYPE, "reason": land_reason})

    for _, row in pds.iterrows():
        bid = row["beneficiary_id"]
        if not _pds_benefit_is_one(row.get("pds_benefit")):
            continue
        if has_bill:
            bill = row["monthly_electricity_bill"]
            if pd.notna(bill) and float(bill) > electricity_bill_threshold:
                flags_by_beneficiary[bid].append(
                    {
                        "type": CONSUMPTION_WEAK_TYPE,
                        "reason": "High electricity bill beneficiary also receiving PDS",
                    }
                )


def detect_bank_mobile_clusters(beneficiaries: pd.DataFrame) -> list[dict]:
    valid = beneficiaries[(beneficiaries["norm_bank"] != "") & (beneficiaries["norm_mobile"] != "")]
    grouped = valid.groupby(["norm_bank", "norm_mobile"])["beneficiary_id"].nunique()
    suspicious = grouped[grouped >= 2]
    clusters = []
    for (bank, mobile), size in suspicious.items():
        members = valid[(valid["norm_bank"] == bank) & (valid["norm_mobile"] == mobile)]
        clusters.append(
            {
                "anomaly_type": "bank_mobile_cluster",
                "bank_account": bank,
                "mobile_number": mobile,
                "cluster_size": int(size),
                "members": members[["beneficiary_id", "full_name", "scheme_name"]]
                .drop_duplicates()
                .to_dict("records"),
            }
        )
    return clusters


def run_rule_detectors(
    beneficiaries: pd.DataFrame, deaths: pd.DataFrame, settings: AppSettings
) -> dict:
    identity_variations = find_identity_variations(
        beneficiaries, settings.thresholds.fuzzy_name_similarity, settings.thresholds.address_similarity
    )
    payment_after_death = detect_payment_after_death(beneficiaries, deaths)
    age_invalid = detect_age_impossibility(beneficiaries, settings)
    bank_mobile_clusters = detect_bank_mobile_clusters(beneficiaries)

    flags_by_beneficiary: dict[str, list[dict]] = defaultdict(list)

    _append_pds_risk_flags(
        beneficiaries,
        flags_by_beneficiary,
        settings.thresholds.high_land_threshold_acres,
        settings.thresholds.high_electricity_bill_threshold,
    )

    for pair in identity_variations:
        flags_by_beneficiary[pair.beneficiary_id_1].append(
            {
                "type": "possible_identity_variation",
                "paired_with": pair.beneficiary_id_2,
                "confidence": round(pair.confidence, 2),
                "reason": pair.reason,
            }
        )
        flags_by_beneficiary[pair.beneficiary_id_2].append(
            {
                "type": "possible_identity_variation",
                "paired_with": pair.beneficiary_id_1,
                "confidence": round(pair.confidence, 2),
                "reason": pair.reason,
            }
        )

    for _, row in payment_after_death.iterrows():
        flags_by_beneficiary[row["beneficiary_id"]].append(
            {
                "type": "payment_after_death",
                "scheme": row["scheme_name"],
                "payment_date": str(row["payment_date"].date()),
                "amount": float(row["payment_amount"]),
                "date_of_death": str(row["date_of_death"].date()),
            }
        )

    for _, row in age_invalid.iterrows():
        flags_by_beneficiary[row["beneficiary_id"]].append(
            {"type": "age_impossibility", "scheme": row["scheme_name"], "reason": row["reason"]}
        )

    for cluster in bank_mobile_clusters:
        for m in cluster["members"]:
            flags_by_beneficiary[m["beneficiary_id"]].append(
                {
                    "type": "bank_mobile_cluster",
                    "cluster_size": cluster["cluster_size"],
                    "bank_account": cluster["bank_account"],
                    "mobile_number": cluster["mobile_number"],
                }
            )

    return {
        "identity_variations": [vars(v) for v in identity_variations],
        "payment_after_death": payment_after_death.to_dict("records"),
        "age_impossibility": age_invalid.to_dict("records"),
        "bank_mobile_clusters": bank_mobile_clusters,
        "flags_by_beneficiary": dict(flags_by_beneficiary),
    }
