import pandas as pd
import pytest

from app.services.timestamps import parse_timestamps


def parse_one(value, date_order=None):
    return parse_timestamps(pd.Series([value]), date_order).iloc[0]


def test_iso_and_timezone_offsets_become_utc():
    assert parse_one("2017-07-03 09:00:00") == pd.Timestamp("2017-07-03T09:00Z")
    assert parse_one("2017-07-03T09:00:00+05:30") == pd.Timestamp("2017-07-03T03:30Z")


@pytest.mark.parametrize("value", [1421927414, "1421927414", 1421927414.0])
def test_epoch_seconds_are_not_read_as_nanoseconds(value):
    assert parse_one(value) == pd.Timestamp("2015-01-22T11:50:14Z")


def test_ambiguous_dates_are_rejected():
    with pytest.raises(ValueError, match="Ambiguous"):
        parse_one("03/07/2017 09:00")


@pytest.mark.parametrize(
    ("order", "expected"), [("dmy", "2017-07-03"), ("mdy", "2017-03-07")]
)
def test_explicit_order_resolves_ambiguity(order, expected):
    assert parse_one("03/07/2017 09:00", order) == pd.Timestamp(f"{expected}T09:00Z")


def test_order_is_inferred_from_an_unambiguous_row():
    result = parse_timestamps(pd.Series(["03/07/2017 09:00", "13/07/2017 09:00"]))
    assert list(result.dt.strftime("%Y-%m-%d")) == ["2017-07-03", "2017-07-13"]


def test_contradictory_orders_are_rejected():
    with pytest.raises(ValueError, match="mix"):
        parse_timestamps(pd.Series(["13/07/2017 09:00", "07/13/2017 09:00"]))


def test_wrong_explicit_order_gives_nat_not_a_swap():
    assert pd.isna(parse_one("13/07/2017 09:00", "mdy"))


def test_twelve_hour_clock():
    assert parse_one("13/07/2017 02:30:00 PM") == pd.Timestamp("2017-07-13T14:30Z")


@pytest.mark.parametrize("value", ["not a date", "", None, 42, "inf"])
def test_unusable_values_become_nat(value):
    result = parse_timestamps(pd.Series([value, "2017-07-03"]))
    assert result.isna().tolist() == [True, False]
