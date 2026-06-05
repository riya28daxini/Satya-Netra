All-anomaly test pack (Gov Fraud Detection)
==========================================

Upload in the web UI (or API /upload-data), in order:
  MNREGA:     test_mnrega.csv
  PM-Kisan:   test_pm_kisan.csv
  PDS:        test_pds.csv
  Deaths:     test_death_records.csv

Then run detection.

Expected triggers (beneficiary_id -> anomaly types)
---------------------------------------------------
PAY1       payment_after_death
AGE1       age_impossibility (MNREGA: age below min)
IDV1, IDV2 possible_identity_variation (paired) + bank_mobile_cluster (same bank+mobile pair)
BM1, BM2   bank_mobile_cluster (second distinct pair)
PM_AGE     age_impossibility (PM-Kisan: age above max 95)
PDS_LAND   high_land_pds_risk_flag (land from PM-Kisan PM_LINK_LAND, same Aadhaar 999111222401)
PDS_BILL   high_consumption_pds_risk_flag only (no PM land link for that Aadhaar)
PDS_BOTH   high_land_pds_risk_flag (PM_LINK_BOTH) + high_consumption_pds_risk_flag
PDS_AGE    age_impossibility (PDS: age above max 110)

Cross-scheme rule: high_land_pds_risk_flag uses land_acres on PM-Kisan rows only,
matched to PDS rows by identical aadhaar_number with pds_benefit = 1.

Notes
-----
- Removed rule types (not in this build): same_bank_account_multiple_beneficiaries,
  same_mobile_multiple_beneficiaries, repeated_address.
- PDS risk columns: land_acres, pds_benefit, monthly_electricity_bill (see app/preprocessing.py for aliases).
