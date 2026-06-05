from pathlib import Path
from pydantic import BaseModel, ConfigDict, Field


class ThresholdConfig(BaseModel):
    model_config = ConfigDict(protected_namespaces=())
    shared_bank_min_beneficiaries: int = 3
    shared_mobile_min_beneficiaries: int = 3
    shared_address_min_beneficiaries: int = 4
    fuzzy_name_similarity: float = 82.0
    address_similarity: float = 80.0
    high_land_threshold_acres: float = 50.0
    high_electricity_bill_threshold: float = 3000.0


class SchemeAgeRule(BaseModel):
    model_config = ConfigDict(protected_namespaces=())
    min_age: int
    max_age: int


class ScoringWeights(BaseModel):
    model_config = ConfigDict(protected_namespaces=())
    rule_score_weight: float = 0.6
    model_score_weight: float = 0.4
    payment_after_death_bonus: float = 25.0
    high_severity_rule_bonus: float = 10.0


class AppSettings(BaseModel):
    model_config = ConfigDict(protected_namespaces=())
    thresholds: ThresholdConfig = ThresholdConfig()
    age_rules: dict[str, SchemeAgeRule] = Field(
        default_factory=lambda: {
            "MNREGA": SchemeAgeRule(min_age=18, max_age=100),
            "PM-Kisan": SchemeAgeRule(min_age=18, max_age=95),
            "PDS": SchemeAgeRule(min_age=0, max_age=110),
        }
    )
    iso_forest_contamination: float = 0.08
    iso_forest_random_state: int = 42
    scoring: ScoringWeights = ScoringWeights()

    @classmethod
    def from_file(cls, path: str | Path) -> "AppSettings":
        import json

        with open(path, "r", encoding="utf-8") as fp:
            raw = json.load(fp)
        return cls(**raw)
