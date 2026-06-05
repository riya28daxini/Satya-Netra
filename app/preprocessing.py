import re
import pandas as pd


def normalize_text(value: str | None) -> str:
    if value is None:
        return ""
    value = str(value).strip().lower()
    value = re.sub(r"\s+", " ", value)
    return value


def normalize_name(name: str | None) -> str:
    name = normalize_text(name)
    name = re.sub(r"[^a-z.\s]", "", name)
    name = name.replace(".", " ")
    name = re.sub(r"\s+", " ", name).strip()
    return name


def normalize_mobile(mobile: str | None) -> str:
    digits = re.sub(r"\D", "", str(mobile or ""))
    if len(digits) >= 10:
        return digits[-10:]
    return digits


def normalize_bank_account(account: str | None) -> str:
    return re.sub(r"\s+", "", str(account or "")).upper()


def normalize_address(row: pd.Series) -> str:
    parts = [
        row.get("address", ""),
        row.get("village", ""),
        row.get("taluka_block", ""),
        row.get("district", ""),
        row.get("state", ""),
    ]
    value = " ".join(normalize_text(p) for p in parts if p is not None)
    value = re.sub(r"[^a-z0-9\s]", " ", value)
    return re.sub(r"\s+", " ", value).strip()


def parse_date_col(df: pd.DataFrame, col: str) -> pd.Series:
    return pd.to_datetime(df[col], errors="coerce")


def _first_existing_column(df: pd.DataFrame, names: list[str]) -> str | None:
    for name in names:
        if name in df.columns:
            return name
    return None


def _map_pds_risk_columns(df: pd.DataFrame) -> pd.DataFrame:
    """Normalize optional column names. Land (land_acres) on PM-Kisan is joined to PDS via aadhaar_number for high_land_pds_risk_flag."""
    land_src = _first_existing_column(
        df,
        ["land_acres", "land_area_acres", "total_land_acres", "land_holding_acres", "land_area"],
    )
    if land_src and land_src != "land_acres":
        df["land_acres"] = df[land_src]
    pds_src = _first_existing_column(
        df,
        ["pds_benefit", "pds_beneficiary", "receives_pds", "pds_flag", "pds_recipient"],
    )
    if pds_src and pds_src != "pds_benefit":
        df["pds_benefit"] = df[pds_src]
    bill_src = _first_existing_column(
        df,
        [
            "monthly_electricity_bill",
            "electricity_bill",
            "monthly_electricity",
            "power_bill_monthly",
            "avg_monthly_electricity_bill",
        ],
    )
    if bill_src and bill_src != "monthly_electricity_bill":
        df["monthly_electricity_bill"] = df[bill_src]
    return df


def _ensure_pds_risk_optional_columns(df: pd.DataFrame) -> None:
    """So land/PDS/bill rules run after concat even when MNREGA/PM-Kisan lack these headers."""
    for col in ("land_acres", "pds_benefit", "monthly_electricity_bill"):
        if col not in df.columns:
            df[col] = pd.NA


def preprocess_beneficiaries(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df.columns = pd.Index([str(c).strip() for c in df.columns])
    df = _map_pds_risk_columns(df)
    _ensure_pds_risk_optional_columns(df)
    df["full_name"] = df["full_name"].fillna("")
    df["scheme_name"] = df["scheme_name"].fillna("UNKNOWN")
    df["beneficiary_id"] = df["beneficiary_id"].astype(str)
    df["aadhaar_number"] = df.get("aadhaar_number", "").fillna("").astype(str)
    df["masked_id"] = df.get("masked_id", "").fillna("").astype(str)
    df["norm_name"] = df["full_name"].map(normalize_name)
    df["norm_mobile"] = df["mobile_number"].map(normalize_mobile)
    df["norm_bank"] = df["bank_account"].map(normalize_bank_account)
    df["dob"] = parse_date_col(df, "dob")
    df["payment_date"] = parse_date_col(df, "payment_date")
    df["enrollment_date"] = parse_date_col(df, "enrollment_date")
    df["age"] = pd.to_numeric(df.get("age"), errors="coerce")
    if "land_acres" in df.columns:
        df["land_acres"] = pd.to_numeric(df["land_acres"], errors="coerce")
    if "pds_benefit" in df.columns:
        df["pds_benefit"] = pd.to_numeric(df["pds_benefit"], errors="coerce")
    if "monthly_electricity_bill" in df.columns:
        df["monthly_electricity_bill"] = pd.to_numeric(df["monthly_electricity_bill"], errors="coerce")
    df["norm_address"] = df.apply(normalize_address, axis=1)
    return df


def preprocess_death_records(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df["death_record_id"] = df["death_record_id"].astype(str)
    df["beneficiary_id"] = df.get("beneficiary_id", "").fillna("").astype(str)
    df["aadhaar_number"] = df.get("aadhaar_number", "").fillna("").astype(str)
    df["full_name"] = df["full_name"].fillna("")
    df["norm_name"] = df["full_name"].map(normalize_name)
    df["dob"] = parse_date_col(df, "dob")
    df["date_of_death"] = parse_date_col(df, "date_of_death")
    if "address" not in df.columns:
        df["address"] = ""
    if "district" not in df.columns:
        df["district"] = ""
    if "state" not in df.columns:
        df["state"] = ""
    # Handle optional location columns even when absent from input CSV.
    df["village"] = (
        df["village"] if "village" in df.columns else pd.Series([""] * len(df), index=df.index)
    ).fillna("")
    df["taluka_block"] = (
        df["taluka_block"]
        if "taluka_block" in df.columns
        else pd.Series([""] * len(df), index=df.index)
    ).fillna("")
    df["norm_address"] = df.apply(normalize_address, axis=1)
    return df
