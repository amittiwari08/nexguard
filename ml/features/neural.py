"""Input encoding for neural networks. Fit on training rows only."""

import numpy as np
from sklearn.compose import ColumnTransformer
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import FunctionTransformer, OneHotEncoder, StandardScaler

from ml.features.preprocess import CATEGORICAL_FEATURES


def signed_log(values):
    """Compress huge ranges (bytes run from 0 to millions), keeping the sign."""
    return np.sign(values) * np.log1p(np.abs(values))


def neural_encoder(columns: list[str]) -> ColumnTransformer:
    """Networks need inputs on similar scales, unlike trees."""
    numeric = [c for c in columns if c not in CATEGORICAL_FEATURES]
    scale = make_pipeline(
        FunctionTransformer(signed_log, feature_names_out="one-to-one"),
        StandardScaler(),
    )
    one_hot = OneHotEncoder(
        handle_unknown="infrequent_if_exist",
        min_frequency=500,
        sparse_output=False,
        dtype=np.float32,
    )
    return ColumnTransformer(
        [("numeric", scale, numeric), ("text", one_hot, CATEGORICAL_FEATURES)]
    )
