import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest
from sklearn.preprocessing import MinMaxScaler
from app.config import AppSettings


FEATURE_COLS = [
    "num_schemes_enrolled",
    "high_land_pds_risk_flag",
    "high_consumption_pds_risk_flag",
    "bank_mobile_cluster_size",
    "matched_death_record_flag",
    "payment_after_death_flag",
    "identity_variation_score",
    "name_similarity_cluster_size",
    "age_impossibility_flag",
    "total_payments",
    "recent_payment_frequency",
    "cross_scheme_presence_flag",
]


def run_isolation_forest(features_df: pd.DataFrame, settings: AppSettings) -> pd.DataFrame:
    X = features_df[FEATURE_COLS].fillna(0.0).astype(float)
    model = IsolationForest(
        contamination=settings.iso_forest_contamination,
        random_state=settings.iso_forest_random_state,
        n_estimators=200,
    )
    labels = model.fit_predict(X)
    raw_scores = -model.decision_function(X)
    scaler = MinMaxScaler(feature_range=(0, 100))
    norm_scores = scaler.fit_transform(raw_scores.reshape(-1, 1)).ravel()
    out = features_df.copy()
    out["anomaly_label"] = np.where(labels == -1, "anomaly", "normal")
    out["isolation_forest_score"] = raw_scores
    out["isolation_forest_score_norm_100"] = norm_scores
    return out
