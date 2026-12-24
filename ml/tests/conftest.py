"""Helpers that write tiny synthetic files in the raw UNSW-NB15 format."""

import csv

import pytest

from ml.data.schema import COLUMNS

HOUR = 3600
START = 1421927414  # 2015-01-22T11:50:14Z


def row(**overrides):
    values = dict.fromkeys(COLUMNS, 0) | {
        "srcip": "10.0.0.1",
        "dstip": "10.0.0.2",
        "proto": "tcp",
        "state": "FIN",
        "service": "-",
        "stime": START,
        "ltime": START,
        "attack_cat": "",
    }
    return values | overrides


@pytest.fixture
def make_file(tmp_path):
    def make(*rows, name="part.csv"):
        path = tmp_path / name
        with path.open("w", newline="", encoding="utf-8-sig") as stream:
            csv.DictWriter(stream, COLUMNS).writerows(rows)
        return path

    return make
