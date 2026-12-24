"""Group flows into short per-host sequences in time order."""

import numpy as np
import pandas as pd


def host_windows(flows: pd.DataFrame, length: int, max_span_seconds: int) -> np.ndarray:
    """Return row positions of shape (windows, length).

    Each window holds consecutive flows from one source host, without overlap.
    Windows spanning too long are dropped, since they join unrelated activity
    (for example, across the gap between the two capture days).
    """
    # Integer codes sort far faster, and in less memory, than address strings.
    codes, _ = pd.factorize(flows["source"], sort=True)
    order = np.lexsort((np.arange(len(flows)), flows["stime"], codes))
    hosts = codes[order]
    starts = np.flatnonzero(np.r_[True, hosts[1:] != hosts[:-1]])
    ends = np.r_[starts[1:], len(order)]

    windows = [
        order[start : start + (end - start) // length * length].reshape(-1, length)
        for start, end in zip(starts, ends, strict=True)
    ]
    positions = np.concatenate(windows)
    times = flows["stime"].to_numpy()[positions]
    return positions[times[:, -1] - times[:, 0] <= max_span_seconds]
