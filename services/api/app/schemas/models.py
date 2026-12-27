"""Response contracts for model information and comparison."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel


class ModelSummary(BaseModel):
    name: str
    title: str
    family: Literal["baseline", "trees", "deep_learning"]
    learning: Literal["baseline", "supervised", "anomaly"]
    uses_ttl: bool
    file_available: bool
    loaded: bool
    role: Literal["detector", "anomaly_detector"] | None
    # None when the model is not loaded, so there is nothing to check.
    matches_report: bool | None


class DetectionScores(BaseModel):
    threshold: float | None
    precision: float
    recall: float
    f1: float
    false_positive_rate: float
    false_positives: int
    false_negatives: int
    roc_auc: float
    pr_auc: float


class ClassScores(BaseModel):
    precision: float
    recall: float
    f1: float
    flows: int


class ConfusionMatrix(BaseModel):
    classes: list[str]
    rows_actual_columns_predicted: list[list[int]]


class SplitScores(BaseModel):
    detection: DetectionScores
    accuracy: float | None = None
    macro_f1: float | None = None
    calibration_error: float | None = None
    per_class: dict[str, ClassScores] | None = None
    confusion_matrix: ConfusionMatrix | None = None


class HostCheck(BaseModel):
    """False alarms on normal traffic, split by who sent it."""

    attacker_machines: float
    other_machines: float


class ModelDetail(ModelSummary):
    scored_on: Literal["flows", "windows"]
    train_seconds: float
    # Known only for loaded models.
    classes: list[str] | None
    features: list[str] | None
    host_check: HostCheck | None
    validation: SplitScores
    test: SplitScores


class SplitSummary(BaseModel):
    rows: int
    attack_rate: float
    categories: dict[str, int]


class DatasetSummary(BaseModel):
    name: str
    validation_start: datetime
    test_start: datetime
    exact_duplicates_removed: int
    features: list[str]
    splits: dict[str, SplitSummary]


class GlobalExplanation(BaseModel):
    """Average absolute SHAP value of the strongest features, per class."""

    model: str
    flows_per_group: int
    mean_absolute_shap_by_class: dict[str, dict[str, float]]


class DetectorRow(BaseModel):
    name: str
    title: str
    family: str
    learning: str
    uses_ttl: bool
    scored_on: Literal["flows", "windows"]
    precision: float
    recall: float
    f1: float
    false_positive_rate: float
    pr_auc: float
    macro_f1: float | None
    host_check: HostCheck | None


class ForecasterRow(BaseModel):
    name: str
    mae: float
    rmse: float
    high_risk_precision: float
    high_risk_recall: float


class ForecastComparison(BaseModel):
    horizon_minutes: int
    test_forecasts: int
    models: list[ForecasterRow]


class ModelComparison(BaseModel):
    dataset: str
    split: Literal["test"]
    max_false_positive_rate: float
    notes: list[str]
    detectors: list[DetectorRow]
    forecasting: ForecastComparison
