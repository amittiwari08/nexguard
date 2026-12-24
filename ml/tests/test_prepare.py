import pandas as pd

from ml.data.prepare import GAP_SECONDS, TEST_START, VALIDATION_START, prepare
from ml.data.schema import COLUMNS, IDENTIFIER_COLUMNS
from ml.features.preprocess import FEATURES, clean_features
from ml.tests.conftest import START, row

VALIDATION = int(VALIDATION_START.timestamp())
TEST = int(TEST_START.timestamp())


def test_identifiers_and_labels_are_not_features():
    assert not set(FEATURES) & {*IDENTIFIER_COLUMNS, "attack_cat", "label"}


def test_clean_features_handles_blanks_and_spelling():
    raw = pd.DataFrame([row(ct_ftp_cmd=" ", is_ftp_login=None, proto=" TCP ")])
    clean = clean_features(raw[COLUMNS])
    assert list(clean.columns) == FEATURES
    assert clean.loc[0, ["ct_ftp_cmd", "is_ftp_login"]].tolist() == [0, 0]
    assert clean.loc[0, "proto"] == "tcp"
    assert clean.loc[0, "service"] == "unknown"


def test_split_is_chronological_with_gaps_and_no_duplicates(make_file, tmp_path):
    path = make_file(
        row(stime=START),
        row(stime=START),
        row(stime=VALIDATION - 1, attack_cat="DoS", label=1),
        row(stime=VALIDATION),
        row(stime=VALIDATION + GAP_SECONDS),
        row(stime=TEST - 1),
        row(stime=TEST + 5),
        row(stime=TEST + GAP_SECONDS, dur=3),
    )
    summary = prepare([path], tmp_path / "out", chunk_rows=1)

    assert summary["exact_duplicates_removed"] == 1
    assert summary["rows_removed_in_gaps"] == 2
    frames = {
        name: pd.read_parquet(tmp_path / "out" / f"{name}.parquet")
        for name in ("train", "validation", "test")
    }
    assert {name: len(frame) for name, frame in frames.items()} == {
        "train": 2,
        "validation": 2,
        "test": 1,
    }
    minutes = pd.read_parquet(tmp_path / "out" / "minutes.parquet")
    assert minutes.to_numpy().sum() == 7  # duplicates out, gap rows kept
    assert minutes["DoS"].sum() == 1
    assert frames["train"]["stime"].max() < frames["validation"]["stime"].min()
    assert frames["validation"]["stime"].max() < frames["test"]["stime"].min()
    assert summary["splits"]["validation"]["share_identical_to_a_train_row"] == 1
    assert summary["splits"]["test"]["share_identical_to_a_train_row"] == 0
