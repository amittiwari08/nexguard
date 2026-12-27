"""Model information and comparison endpoints.

Every score comes from the reports written by the training scripts.
"""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request

from app.schemas.models import (
    ClassScores,
    DatasetSummary,
    DetectorRow,
    ForecastComparison,
    ForecasterRow,
    GlobalExplanation,
    HostCheck,
    ModelComparison,
    ModelDetail,
    ModelSummary,
    SplitScores,
)
from app.services.model_store import CATALOG, ModelStore

router = APIRouter(prefix="/api/v1/models", tags=["models"])
reports_router = APIRouter(prefix="/api/v1", tags=["reports"])

NOTES = [
    "Every attack in this dataset comes from four machines. Compare false alarms on "
    "their normal traffic with other machines' before trusting the overall rate.",
    "Models scored on windows judge ten flows at once, so their scores are not "
    "directly comparable with models scored on single flows.",
    "This is simulated lab traffic from 2015, not evidence of performance on a "
    "real network.",
]


def get_store(request: Request) -> ModelStore:
    return request.app.state.model_store


StoreDep = Annotated[ModelStore, Depends(get_store)]


def summarise(store: ModelStore, name: str) -> ModelSummary:
    entry = CATALOG[name]
    return ModelSummary(
        name=name,
        title=entry.title,
        family=entry.family,
        learning=entry.learning,
        uses_ttl=uses_ttl(name),
        file_available=store.file_available(name),
        loaded=name in store.loaded,
        role=store.roles.get(name),
        matches_report=store.matches_report(name),
    )


def uses_ttl(name: str) -> bool:
    return name != "majority_baseline" and not name.endswith("_no_ttl")


def host_check(store: ModelStore, name: str) -> HostCheck | None:
    checked = store.report("host_check").get(name)
    if checked is None:
        return None
    return HostCheck(
        attacker_machines=checked["attacker_hosts_false_alarm_rate"],
        other_machines=checked["other_hosts_false_alarm_rate"],
    )


def split_scores(split: dict) -> SplitScores:
    scores = {
        "detection": split["detection"],
        "calibration_error": split.get("probabilities", {}).get("calibration_error"),
    }
    # Anomaly detectors only separate normal from unusual, not attack types.
    if classification := split.get("classification"):
        scores |= {
            "accuracy": classification["accuracy"],
            "macro_f1": classification["macro_f1"],
            "confusion_matrix": classification["confusion_matrix"],
            "per_class": {
                name: ClassScores(
                    precision=values["precision"],
                    recall=values["recall"],
                    f1=values["f1-score"],
                    flows=int(values["support"]),
                )
                for name, values in classification["per_class"].items()
            },
        }
    return SplitScores(**scores)


@router.get("")
def list_models(store: StoreDep) -> list[ModelSummary]:
    """List every detection model, and show which ones the API has loaded."""
    return [summarise(store, name) for name in CATALOG]


# Declared before "/{name}", which would otherwise capture "comparison".
@router.get("/comparison")
def compare_models(store: StoreDep) -> ModelComparison:
    """Compare every model on the test set, which was not used for any choice."""
    detectors = []
    for name, entry in CATALOG.items():
        test = store.result(name)["test"]
        scores = test["detection"]
        detectors.append(
            DetectorRow(
                name=name,
                title=entry.title,
                family=entry.family,
                learning=entry.learning,
                uses_ttl=uses_ttl(name),
                scored_on=entry.scored_on,
                precision=scores["precision"],
                recall=scores["recall"],
                f1=scores["f1"],
                false_positive_rate=scores["false_positive_rate"],
                pr_auc=scores["pr_auc"],
                macro_f1=test.get("classification", {}).get("macro_f1"),
                host_check=host_check(store, name),
            )
        )
    forecasting = store.report("forecasting")
    return ModelComparison(
        dataset="UNSW-NB15",
        split="test",
        max_false_positive_rate=store.report("classical_ml")["max_false_positive_rate"],
        notes=NOTES,
        detectors=detectors,
        forecasting=ForecastComparison(
            horizon_minutes=forecasting["horizon_minutes"],
            test_forecasts=forecasting["forecast_times"]["test"],
            models=[
                ForecasterRow(name=name, **result["test"])
                for name, result in forecasting["results"].items()
            ],
        ),
    )


@router.get("/{name}")
def model_detail(name: str, store: StoreDep) -> ModelDetail:
    """Describe one model, including its scores for every attack category."""
    if name not in CATALOG:
        raise HTTPException(404, f"Unknown model. Choose from: {', '.join(CATALOG)}.")
    result = store.result(name)
    loaded = store.loaded.get(name, {})
    seconds = result.get("train_seconds")
    if seconds is None:
        seconds = result["training"]["train_seconds"]
    return ModelDetail(
        **summarise(store, name).model_dump(),
        scored_on=CATALOG[name].scored_on,
        train_seconds=seconds,
        classes=loaded.get("classes"),
        features=loaded.get("features"),
        host_check=host_check(store, name),
        validation=split_scores(result["validation"]),
        test=split_scores(result["test"]),
    )


@reports_router.get("/dataset")
def dataset_summary(store: StoreDep) -> DatasetSummary:
    """Describe the training, validation and test data."""
    return DatasetSummary(name="UNSW-NB15", **store.report("dataset"))


@reports_router.get("/explain/summary")
def global_explanation(store: StoreDep) -> GlobalExplanation:
    """Show which features matter most for each class, over many test flows."""
    return GlobalExplanation(**store.report("explainability"))
