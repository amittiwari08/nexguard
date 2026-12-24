import pandas as pd
import pytest

from app.services.network_processor import process_network_dataframe


def process(*rows, **kwargs):
    return process_network_dataframe(pd.DataFrame(rows), **kwargs)


def test_derived_rates(flow):
    preview = process(flow)["preview"][0]
    assert preview["bytes_per_packet"] == 150
    assert preview["bytes_per_second"] == 750
    assert preview["packets_per_second"] == 5
    assert preview["protocol"] == "TCP"


def test_zero_packets_and_duration_do_not_produce_infinity(flow):
    result = process({**flow, "packets": 0, "duration": 0})
    preview = result["preview"][0]
    assert preview["bytes_per_packet"] == 0
    assert preview["bytes_per_second"] == 0
    assert result["network_summary"]["zero_duration_records"] == 1


def test_column_aliases(flow):
    flow["Source IP"] = flow.pop("src_ip")
    flow["Flow Duration"] = flow.pop("duration")
    assert process(flow)["dataset"]["valid_rows"] == 1


@pytest.mark.parametrize(
    ("field", "bad_value"),
    [
        ("timestamp", "yesterday"),
        ("src_ip", "999.1.1.1"),
        ("dst_port", 70000),
        ("bytes", -1),
        ("packets", 1.5),
        ("duration", float("inf")),
    ],
)
def test_invalid_rows_are_dropped_and_counted(flow, field, bad_value):
    result = process(flow, {**flow, field: bad_value})
    assert result["dataset"]["valid_rows"] == 1
    assert result["invalid_records_by_field"][field] == 1


def test_missing_column_is_named(flow):
    del flow["protocol"]
    with pytest.raises(ValueError, match="protocol"):
        process(flow)


def test_all_rows_invalid(flow):
    with pytest.raises(ValueError, match="No valid network records"):
        process({**flow, "src_ip": "bad"})


def test_date_order_is_forwarded(flow):
    result = process({**flow, "timestamp": "03/07/2017 09:00"}, date_order="dmy")
    assert result["preview"][0]["timestamp"] == "2017-07-03T09:00:00Z"
