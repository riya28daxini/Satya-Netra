import pandas as pd
from app.config import AppSettings


RULE_WEIGHTS = {
    "payment_after_death": 45,
    "bank_mobile_cluster": 16,
    "high_land_pds_risk_flag": 3,
    "high_consumption_pds_risk_flag": 1,
    "possible_identity_variation": 14,
    "age_impossibility": 18,
}


def _risk_level(score: float) -> str:
    if score >= 80:
        return "Critical"
    if score >= 60:
        return "High"
    if score >= 35:
        return "Medium"
    return "Low"


def add_final_scores(df: pd.DataFrame, settings: AppSettings) -> pd.DataFrame:
    df = df.copy()
    rule_scores = []
    for _, row in df.iterrows():
        score = 0.0
        for t in row["triggered_anomalies"]:
            score += RULE_WEIGHTS.get(t, 5)
        if "payment_after_death" in row["triggered_anomalies"]:
            score += settings.scoring.payment_after_death_bonus
        if len(row["triggered_anomalies"]) >= 3:
            score += settings.scoring.high_severity_rule_bonus
        rule_scores.append(min(score, 100.0))
    df["rule_score_100"] = rule_scores
    df["final_fraud_score_out_of_100"] = (
        df["rule_score_100"] * settings.scoring.rule_score_weight
        + df["isolation_forest_score_norm_100"] * settings.scoring.model_score_weight
    ).clip(0, 100)
    df["risk_level"] = df["final_fraud_score_out_of_100"].map(_risk_level)
    return df
