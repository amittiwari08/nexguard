import numpy as np
import pandas as pd

from ml.evaluation.host_check import false_alarms_by_host


def test_a_host_detector_is_exposed():
    sources = pd.Series(["175.45.176.1"] * 4 + ["59.166.0.1"] * 4)
    labels = np.array([1, 1, 0, 0, 0, 0, 0, 0])
    alerts = sources.str.startswith("175").to_numpy(dtype=bool)
    result = false_alarms_by_host(alerts, labels, sources)
    assert result["recall"] == 1
    assert result["attacker_hosts_false_alarm_rate"] == 1
    assert result["other_hosts_false_alarm_rate"] == 0
