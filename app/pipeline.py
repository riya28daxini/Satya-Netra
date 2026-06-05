from dataclasses import dataclass
import pandas as pd
from app.anomaly_rules import run_rule_detectors
from app.config import AppSettings
from app.graph_features import build_entity_graph, derive_graph_features
from app.model import run_isolation_forest
from app.preprocessing import preprocess_beneficiaries, preprocess_death_records
from app.scoring import add_final_scores


@dataclass
class DetectionOutput:
    beneficiary_results: list[dict]
    anomaly_summary: dict
    graph_feature_table: list[dict]


def run_detection_pipeline(
    beneficiaries_df: pd.DataFrame, deaths_df: pd.DataFrame, settings: AppSettings
) -> DetectionOutput:
    b = preprocess_beneficiaries(beneficiaries_df)
    d = preprocess_death_records(deaths_df)

    rules = run_rule_detectors(b, d, settings)
    graph = build_entity_graph(b)
    features = derive_graph_features(b, rules["flags_by_beneficiary"], graph)
    modeled = run_isolation_forest(features, settings)
    scored = add_final_scores(modeled, settings)

    columns = [
        "beneficiary_id",
        "full_name",
        "state",
        "district",
        "schemes",
        "triggered_anomalies",
        "anomaly_details",
        "isolation_forest_score",
        "final_fraud_score_out_of_100",
        "risk_level",
    ]
    beneficiary_results = scored[columns].sort_values("final_fraud_score_out_of_100", ascending=False)

    return DetectionOutput(
        beneficiary_results=beneficiary_results.to_dict("records"),
        anomaly_summary={
            "identity_variation_pairs": len(rules["identity_variations"]),
            "payment_after_death_cases": len(rules["payment_after_death"]),
            "age_impossibility_cases": len(rules["age_impossibility"]),
            "bank_mobile_clusters": len(rules["bank_mobile_clusters"]),
            "raw_rule_outputs": rules,
        },
        graph_feature_table=modeled.to_dict("records"),
    )
