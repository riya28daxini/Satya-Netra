from io import StringIO
import json
import pandas as pd
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from app.config import AppSettings
from app.pipeline import run_detection_pipeline
from app.schemas import RunDetectionResponse

app = FastAPI(title="Gov Fraud Detection API", version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


class DataStore:
    beneficiaries_df: pd.DataFrame | None = None
    death_df: pd.DataFrame | None = None
    settings = AppSettings()
    results: dict | None = None


store = DataStore()
REQUIRED_BENEFICIARY_COLUMNS = {
    "beneficiary_id",
    "full_name",
    "mobile_number",
    "bank_account",
    "dob",
    "age",
    "payment_date",
    "payment_amount",
    "enrollment_date",
}
REQUIRED_DEATH_COLUMNS = {"death_record_id", "full_name", "dob", "date_of_death"}


def _csv_bytes_to_df(file: UploadFile) -> pd.DataFrame:
    content = file.file.read().decode("utf-8-sig")
    return pd.read_csv(StringIO(content))


def _validate_columns(df: pd.DataFrame, required: set[str], label: str):
    missing = sorted(list(required - set(df.columns)))
    if missing:
        raise HTTPException(
            status_code=400,
            detail=f"{label} is missing required columns: {', '.join(missing)}",
        )


def _prepare_scheme_df(file: UploadFile, scheme_name: str) -> pd.DataFrame:
    df = _csv_bytes_to_df(file)
    _validate_columns(df, REQUIRED_BENEFICIARY_COLUMNS, f"{scheme_name} file")
    df["scheme_name"] = scheme_name
    return df


@app.get("/")
async def root():
    return {"status": "ok", "message": "Gov Fraud Detection API is running"}


@app.get("/health")
async def health():
    return {"status": "ok"}


@app.post("/upload-data")
async def upload_data(
    mnrega_file: UploadFile = File(...),
    pm_kisan_file: UploadFile = File(...),
    pds_file: UploadFile = File(...),
    death_records_file: UploadFile = File(...),
    config_json: UploadFile | None = File(default=None),
):
    mnrega_df = _prepare_scheme_df(mnrega_file, "MNREGA")
    pm_kisan_df = _prepare_scheme_df(pm_kisan_file, "PM-Kisan")
    pds_df = _prepare_scheme_df(pds_file, "PDS")
    store.beneficiaries_df = pd.concat([mnrega_df, pm_kisan_df, pds_df], ignore_index=True)
    store.death_df = _csv_bytes_to_df(death_records_file)
    _validate_columns(store.death_df, REQUIRED_DEATH_COLUMNS, "Death records file")
    if config_json is not None:
        cfg = json.loads(config_json.file.read().decode("utf-8"))
        store.settings = AppSettings(**cfg)
    store.results = None
    return {
        "status": "ok",
        "scheme_rows": {
            "MNREGA": len(mnrega_df),
            "PM-Kisan": len(pm_kisan_df),
            "PDS": len(pds_df),
        },
        "beneficiary_rows": len(store.beneficiaries_df),
        "death_rows": len(store.death_df),
    }


@app.get("/upload-status")
async def upload_status():
    scheme_rows = {"MNREGA": 0, "PM-Kisan": 0, "PDS": 0}
    if store.beneficiaries_df is not None and "scheme_name" in store.beneficiaries_df.columns:
        counts = store.beneficiaries_df["scheme_name"].value_counts().to_dict()
        scheme_rows["MNREGA"] = int(counts.get("MNREGA", 0))
        scheme_rows["PM-Kisan"] = int(counts.get("PM-Kisan", 0))
        scheme_rows["PDS"] = int(counts.get("PDS", 0))
    return {
        "uploaded": store.beneficiaries_df is not None and store.death_df is not None,
        "scheme_rows": scheme_rows,
        "death_rows": 0 if store.death_df is None else int(len(store.death_df)),
    }


@app.post("/run-detection", response_model=RunDetectionResponse)
async def run_detection():
    if store.beneficiaries_df is None or store.death_df is None:
        raise HTTPException(status_code=400, detail="Upload both beneficiaries and death records first.")
    output = run_detection_pipeline(store.beneficiaries_df, store.death_df, store.settings)
    store.results = {
        "beneficiary_results": output.beneficiary_results,
        "anomaly_summary": output.anomaly_summary,
        "graph_feature_table": output.graph_feature_table,
    }
    return RunDetectionResponse(
        status="ok",
        message="Detection completed",
        beneficiary_count=len(output.beneficiary_results),
    )


@app.get("/fraud-results")
async def fraud_results():
    if store.results is None:
        raise HTTPException(status_code=400, detail="Run detection first.")
    return store.results["beneficiary_results"]


@app.get("/beneficiary/{beneficiary_id}")
async def get_beneficiary(beneficiary_id: str):
    if store.results is None:
        raise HTTPException(status_code=400, detail="Run detection first.")
    for row in store.results["beneficiary_results"]:
        if str(row["beneficiary_id"]) == str(beneficiary_id):
            return row
    raise HTTPException(status_code=404, detail="Beneficiary not found")


@app.get("/anomaly-summary")
async def anomaly_summary():
    if store.results is None:
        raise HTTPException(status_code=400, detail="Run detection first.")
    return store.results["anomaly_summary"]
