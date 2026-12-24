"""Profiler tests on tiny synthetic files."""

from ml.data.profile import profile
from ml.data.schema import COLUMNS
from ml.tests.conftest import HOUR, START, row


def test_schema_has_49_unique_columns():
    assert len(COLUMNS) == len(set(COLUMNS)) == 49


def test_labels_are_normalised_and_grouped_by_hour(make_file):
    path = make_file(
        row(),
        row(attack_cat=" Fuzzers ", label=1),
        row(attack_cat="Backdoors", label=1, stime=START + HOUR),
        row(attack_cat="Backdoor", label=1, stime=START + HOUR),
    )
    result = profile([path])
    assert result["categories"] == {"Backdoor": 2, "Normal": 1, "Fuzzers": 1}
    assert result["categories_by_hour"]["2015-01-22T11Z"] == {"Fuzzers": 1, "Normal": 1}
    assert result["label_category_disagreements"] == 0


def test_label_disagreement_is_counted(make_file):
    result = profile([make_file(row(attack_cat="DoS", label=0), row(label=1))])
    assert result["label_category_disagreements"] == 2


def test_bad_values_are_counted(make_file):
    path = make_file(
        row(sport="0x000b", ct_ftp_cmd=" ", is_ftp_login=""), row(sload="inf")
    )
    result = profile([path])
    assert result["unparseable_numeric"] == {"sport": 1, "ct_ftp_cmd": 1}
    assert result["missing"]["is_ftp_login"] == 1
    assert result["infinite"] == {"sload": 1}


def test_duplicates_are_found_across_chunks_and_files(make_file):
    first = make_file(row(), row(sport=5), name="1.csv")
    second = make_file(row(), row(dur=9), name="2.csv")
    result = profile([first, second], chunk_rows=1)
    assert result["total_rows"] == 4
    assert result["exact_duplicate_rows"] == 1
    assert result["duplicate_rows_ignoring_identifiers"] == 2


def test_backward_time_steps_are_counted_across_chunks(make_file):
    path = make_file(row(stime=START + 5), row(stime=START), row(stime=START + 9))
    assert profile([path], chunk_rows=1)["files"][0]["backward_time_steps"] == 1
