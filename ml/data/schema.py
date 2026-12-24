"""Column names, types and label rules for the raw UNSW-NB15 CSVs.

The raw files have no header row, so the order here must match the dataset's
published feature list exactly.
"""

from collections.abc import Iterator
from pathlib import Path

import pandas as pd

COLUMNS = (
    "srcip sport dstip dsport proto state dur sbytes dbytes sttl dttl sloss dloss "
    "service sload dload spkts dpkts swin dwin stcpb dtcpb smeansz dmeansz "
    "trans_depth res_bdy_len sjit djit stime ltime sintpkt dintpkt tcprtt synack "
    "ackdat is_sm_ips_ports ct_state_ttl ct_flw_http_mthd is_ftp_login ct_ftp_cmd "
    "ct_srv_src ct_srv_dst ct_dst_ltm ct_src_ltm ct_src_dport_ltm ct_dst_sport_ltm "
    "ct_dst_src_ltm attack_cat label"
).split()

TEXT_COLUMNS = ["srcip", "dstip", "proto", "state", "service", "attack_cat"]

# Numeric columns that may hold blanks or non-decimal text. They are read as text
# so bad values can be counted. All others are read as numbers, and pandas raises
# an error if they are not.
DIRTY_NUMERIC_COLUMNS = [
    "sport",
    "dsport",
    "ct_flw_http_mthd",
    "is_ftp_login",
    "ct_ftp_cmd",
]

# These identify the lab's machines or the moment of capture, not behaviour.
IDENTIFIER_COLUMNS = ["srcip", "sport", "dstip", "dsport", "stime", "ltime"]

NORMAL = "Normal"


def read_chunks(path: Path, chunk_rows: int = 100_000) -> Iterator[pd.DataFrame]:
    """Yield a raw file in pieces so memory use does not grow with file size."""
    as_text = set(TEXT_COLUMNS + DIRTY_NUMERIC_COLUMNS)
    dtypes = {c: "string" if c in as_text else "float64" for c in COLUMNS}
    with pd.read_csv(
        path,
        names=COLUMNS,
        header=None,
        dtype=dtypes,
        encoding="utf-8-sig",
        chunksize=chunk_rows,
    ) as reader:
        yield from reader


def normalise_category(attack_cat: pd.Series) -> pd.Series:
    """Unify label spelling: stray spaces, "Backdoors", and blank for normal."""
    return (
        attack_cat.str.strip()
        .replace({"Backdoors": "Backdoor", "": NORMAL})
        .fillna(NORMAL)
    )
