"""Row-level cleaning shared by training and inference.

Nothing here learns from data, so it is safe to run before splitting. Anything
fitted (encoders, scalers) belongs in the model pipeline and sees only training
rows.
"""

import pandas as pd

from ml.data.schema import (
    COLUMNS,
    DIRTY_NUMERIC_COLUMNS,
    IDENTIFIER_COLUMNS,
    normalise_category,
)

CATEGORICAL_FEATURES = ["proto", "state", "service"]

# TCP base sequence numbers are chosen at random for each connection.
RANDOM_COLUMNS = ["stcpb", "dtcpb"]

NUMERIC_FEATURES = [
    c
    for c in COLUMNS
    if c
    not in {
        *IDENTIFIER_COLUMNS,
        *RANDOM_COLUMNS,
        *CATEGORICAL_FEATURES,
        "attack_cat",
        "label",
    }
]
FEATURES = NUMERIC_FEATURES + CATEGORICAL_FEATURES

# In this lab, time-to-live values mostly reveal which network path a machine
# used. Models are evaluated with and without them to measure that shortcut.
TTL_FEATURES = ["sttl", "dttl", "ct_state_ttl"]

# Blank here means "not an HTTP/FTP flow", so the count is genuinely zero.
BLANK_MEANS_ZERO = ["ct_flw_http_mthd", "is_ftp_login", "ct_ftp_cmd"]


def clean_features(chunk: pd.DataFrame) -> pd.DataFrame:
    """Return the model features with consistent types and spelling."""
    features = pd.DataFrame(index=chunk.index)
    for column in NUMERIC_FEATURES:
        values = chunk[column]
        if column in DIRTY_NUMERIC_COLUMNS:
            values = pd.to_numeric(values, errors="coerce").astype("float64")
        if column in BLANK_MEANS_ZERO:
            values = values.fillna(0)
        features[column] = values.astype("float32")
    for column in CATEGORICAL_FEATURES:
        text = chunk[column].astype("string").str.strip().str.lower()
        features[column] = text.replace("-", "unknown").fillna("unknown")
    return features


def clean_labels(chunk: pd.DataFrame) -> pd.DataFrame:
    """Return the attack category and the binary label (1 = attack)."""
    return pd.DataFrame(
        {
            "category": normalise_category(chunk["attack_cat"]),
            "label": chunk["label"].astype("int8"),
        }
    )
