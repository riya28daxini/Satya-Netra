# Government Scheme Fraud Detection Backend

Python FastAPI backend for anomaly detection across MNREGA, PM-Kisan, and PDS using:

- Rule-based anomaly detectors (explainable)
- Graph-derived beneficiary features
- Isolation Forest AI anomaly layer
- Final weighted fraud score out of 100

## Folder structure

`app/`
- `preprocessing.py` reusable cleaning + normalization
- `matching.py` fuzzy identity variation matching
- `anomaly_rules.py` rule detectors
- `graph_features.py` entity graph + feature engineering
- `model.py` Isolation Forest scoring
- `scoring.py` rule+model weighted final score
- `pipeline.py` end-to-end orchestration
- `api.py` FastAPI routes
- `config.py` typed configuration

`sample_data/`
- `beneficiaries_sample.csv`
- `death_records_sample.csv`
- `mnrega_sample.csv`
- `pm_kisan_sample.csv`
- `pds_sample.csv`
- `death_records_upload_sample.csv`

Root:
- `requirements.txt`
- `config.sample.json`

## Supported anomaly detectors

1. Same bank account used by multiple beneficiaries (threshold configurable)
2. Same mobile number used by multiple beneficiaries (threshold configurable)
3. Identity variation (fuzzy name + DOB/age + bank/mobile + address similarity)
4. Payment after death (strongest anomaly)
5. Age impossibility (scheme-wise configurable min/max)
6. Cluster sharing both bank + mobile
7. Address duplication with normalization and thresholds (cross-scheme)

## Graph-derived features used for Isolation Forest

- `num_schemes_enrolled`
- `bank_shared_count`
- `mobile_shared_count`
- `address_shared_count`
- `bank_mobile_cluster_size`
- `matched_death_record_flag`
- `payment_after_death_flag`
- `identity_variation_score`
- `name_similarity_cluster_size`
- `age_impossibility_flag`
- `total_payments`
- `recent_payment_frequency`
- `cross_scheme_presence_flag`

## Final fraud score calculation

The pipeline computes:

1. `rule_score_100`: weighted sum of triggered rule anomalies
2. `isolation_forest_score_norm_100`: Isolation Forest anomaly score normalized to 0..100
3. `final_fraud_score_out_of_100`:

`(rule_score_100 * rule_score_weight) + (isolation_forest_score_norm_100 * model_score_weight)`

Weights are configurable in `config.sample.json`.

## Run locally

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.api:app --reload
```

Open API docs at:

- [http://127.0.0.1:8001/docs](http://127.0.0.1:8001/docs)

## Frontend (simple dashboard)

A lightweight frontend is available in `frontend/` and connects to the FastAPI backend.

Run it with any static server after backend is running:

```bash
cd frontend
python -m http.server 5501
```

Then open:

- [http://127.0.0.1:5501](http://127.0.0.1:5501)

## API endpoints

- `POST /upload-data` (multipart):
  - `mnrega_file` CSV
  - `pm_kisan_file` CSV
  - `pds_file` CSV
  - `death_records_file` CSV
  - optional `config_json` file
- `GET /upload-status`
- `POST /run-detection`
- `GET /fraud-results`
- `GET /beneficiary/{id}`
- `GET /anomaly-summary`

## Quick test files for new upload flow

Use these directly in frontend:

- `mnrega_file` -> `sample_data/mnrega_sample.csv`
- `pm_kisan_file` -> `sample_data/pm_kisan_sample.csv`
- `pds_file` -> `sample_data/pds_sample.csv`
- `death_records_file` -> `sample_data/death_records_upload_sample.csv`

## Example JSON response (truncated)

```json
{
  "beneficiary_id": "B001",
  "full_name": "Ramesh Kumar",
  "schemes": ["MNREGA"],
  "triggered_anomalies": [
    "same_bank_account_multiple_beneficiaries",
    "possible_identity_variation",
    "payment_after_death"
  ],
  "anomaly_details": [
    {
      "type": "payment_after_death",
      "scheme": "MNREGA",
      "payment_date": "2026-02-11",
      "amount": 2100.0,
      "date_of_death": "2026-01-15"
    }
  ],
  "isolation_forest_score": 0.16,
  "final_fraud_score_out_of_100": 91.4,
  "risk_level": "Critical"
}
```
