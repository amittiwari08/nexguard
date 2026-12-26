"""Score how unusual flows are, with the loaded Isolation Forest."""

import pandas as pd

from app.schemas.analysis import AnomalyResult
from app.services.detector import FlowModel


class AnomalyDetector(FlowModel):
    def score(self, frame: pd.DataFrame) -> list[AnomalyResult]:
        # score_samples is lower for unusual rows, so negate it, as in training.
        return [
            AnomalyResult(is_anomaly=score >= self.threshold, score=score)
            for score in (-self.pipeline.score_samples(frame)).tolist()
        ]
