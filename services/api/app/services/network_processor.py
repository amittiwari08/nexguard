
import ipaddress
import re

import numpy as np
import pandas as pd

from app.services.timestamps import DateOrder, parse_timestamps

# =========================================================
# NEXGUARD NETWORK DATA PROCESSOR
# =========================================================

REQUIRED_COLUMNS = [
    "timestamp",
    "src_ip",
    "dst_ip",
    "src_port",
    "dst_port",
    "protocol",
    "bytes",
    "packets",
    "duration",
]

COLUMN_ALIASES = {
    "time": "timestamp",
    "flow_timestamp": "timestamp",
    "date_time": "timestamp",

    "source_ip": "src_ip",
    "source_ip_address": "src_ip",
    "srcip": "src_ip",

    "destination_ip": "dst_ip",
    "destination_ip_address": "dst_ip",
    "dstip": "dst_ip",

    "source_port": "src_port",
    "srcport": "src_port",

    "destination_port": "dst_port",
    "dstport": "dst_port",

    "proto": "protocol",

    "total_bytes": "bytes",
    "flow_bytes": "bytes",
    "bytes_transferred": "bytes",

    "total_packets": "packets",
    "flow_packets": "packets",
    "packet_count": "packets",

    "flow_duration": "duration",
    "duration_seconds": "duration",
}

DERIVED_FEATURES = [
    "bytes_per_packet",
    "bytes_per_second",
    "packets_per_second",
    "hour_of_day",
    "day_of_week",
    "is_src_private",
    "is_dst_private",
    "is_common_web_port",
]


# =========================================================
# 1. COLUMN NORMALIZATION
# =========================================================

def normalize_column_name(column: str) -> str:
    name = str(column).strip().lower()
    name = re.sub(r"[^a-z0-9]+", "_", name)
    return name.strip("_")


def normalize_dataframe(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()

    rename_map = {}

    for column in df.columns:
        normalized = normalize_column_name(column)

        canonical = COLUMN_ALIASES.get(
            normalized,
            normalized,
        )

        rename_map[column] = canonical

    df = df.rename(columns=rename_map)

    if df.columns.duplicated().any():
        raise ValueError(
            "Duplicate columns found after normalization."
        )

    missing = [
        column
        for column in REQUIRED_COLUMNS
        if column not in df.columns
    ]

    if missing:
        raise ValueError(
            "Missing required network columns: "
            + ", ".join(missing)
        )

    return df


# =========================================================
# 2. IP ADDRESS VALIDATION
# =========================================================

def is_valid_ip(value) -> bool:
    try:
        ipaddress.ip_address(str(value).strip())
        return True

    except (ValueError, TypeError):
        return False


def is_private_ip(value) -> bool:
    try:
        return ipaddress.ip_address(
            str(value).strip()
        ).is_private

    except (ValueError, TypeError):
        return False


# =========================================================
# 3. MAIN PROCESSING FUNCTION
# =========================================================

def process_network_dataframe(
    original_df: pd.DataFrame,
    date_order: DateOrder | None = None,
) -> dict:

    if original_df.empty:
        raise ValueError("The uploaded dataset is empty.")

    # Normalize input columns
    df = normalize_dataframe(original_df)

    total_rows = len(df)

    # -----------------------------------------------------
    # A. TIMESTAMP VALIDATION
    # -----------------------------------------------------

    timestamp = parse_timestamps(df["timestamp"], date_order)

    # -----------------------------------------------------
    # B. IP VALIDATION
    # -----------------------------------------------------

    src_ip = df["src_ip"].astype("string").str.strip()
    dst_ip = df["dst_ip"].astype("string").str.strip()

    valid_src_ip = src_ip.map(is_valid_ip)
    valid_dst_ip = dst_ip.map(is_valid_ip)

    # -----------------------------------------------------
    # C. PORT VALIDATION
    # -----------------------------------------------------

    src_port = pd.to_numeric(
        df["src_port"],
        errors="coerce",
    )

    dst_port = pd.to_numeric(
        df["dst_port"],
        errors="coerce",
    )

    valid_src_port = (
        src_port.notna()
        & np.isfinite(src_port)
        & src_port.between(0, 65535)
        & src_port.mod(1).eq(0)
    )

    valid_dst_port = (
        dst_port.notna()
        & np.isfinite(dst_port)
        & dst_port.between(0, 65535)
        & dst_port.mod(1).eq(0)
    )

    # -----------------------------------------------------
    # D. PROTOCOL VALIDATION
    # -----------------------------------------------------

    protocol = (
        df["protocol"]
        .astype("string")
        .str.strip()
        .str.upper()
    )

    valid_protocol = (
        protocol.notna()
        & protocol.ne("")
    )

    # -----------------------------------------------------
    # E. NUMERIC TRAFFIC VALIDATION
    # -----------------------------------------------------

    byte_count = pd.to_numeric(
        df["bytes"],
        errors="coerce",
    )

    packet_count = pd.to_numeric(
        df["packets"],
        errors="coerce",
    )

    duration = pd.to_numeric(
        df["duration"],
        errors="coerce",
    )

    valid_bytes = (
        byte_count.notna()
        & np.isfinite(byte_count)
        & byte_count.ge(0)
        & byte_count.mod(1).eq(0)
    )

    valid_packets = (
        packet_count.notna()
        & np.isfinite(packet_count)
        & packet_count.ge(0)
        & packet_count.mod(1).eq(0)
    )

    valid_duration = (
        duration.notna()
        & np.isfinite(duration)
        & duration.ge(0)
    )

    # -----------------------------------------------------
    # F. COMBINE VALIDATION RESULTS
    # -----------------------------------------------------

    validity = pd.DataFrame({
        "timestamp": timestamp.notna(),
        "src_ip": valid_src_ip,
        "dst_ip": valid_dst_ip,
        "src_port": valid_src_port,
        "dst_port": valid_dst_port,
        "protocol": valid_protocol,
        "bytes": valid_bytes,
        "packets": valid_packets,
        "duration": valid_duration,
    }, index=df.index)

    valid_mask = validity.all(axis=1)

    valid_rows = int(valid_mask.sum())
    invalid_rows = total_rows - valid_rows

    invalid_by_field = {
        column: int((~validity[column]).sum())
        for column in validity.columns
    }

    if valid_rows == 0:
        raise ValueError(
            "No valid network records found. "
            "Check the uploaded CSV data."
        )

    # -----------------------------------------------------
    # G. CREATE CLEAN DATAFRAME
    # -----------------------------------------------------

    clean = pd.DataFrame({
        "timestamp": timestamp.loc[valid_mask],
        "src_ip": src_ip.loc[valid_mask],
        "dst_ip": dst_ip.loc[valid_mask],
        "src_port": src_port.loc[valid_mask].astype("int64"),
        "dst_port": dst_port.loc[valid_mask].astype("int64"),
        "protocol": protocol.loc[valid_mask].astype(str),
        "bytes": byte_count.loc[valid_mask].astype("int64"),
        "packets": packet_count.loc[valid_mask].astype("int64"),
        "duration": duration.loc[valid_mask].astype("float64"),
    }).reset_index(drop=True)

    # -----------------------------------------------------
    # H. FEATURE ENGINEERING
    # -----------------------------------------------------

    safe_packets = clean["packets"].replace(0, np.nan)
    safe_duration = clean["duration"].replace(0, np.nan)

    clean["bytes_per_packet"] = (
        clean["bytes"] / safe_packets
    ).fillna(0.0)

    clean["bytes_per_second"] = (
        clean["bytes"] / safe_duration
    ).fillna(0.0)

    clean["packets_per_second"] = (
        clean["packets"] / safe_duration
    ).fillna(0.0)

    clean["hour_of_day"] = clean["timestamp"].dt.hour

    clean["day_of_week"] = clean["timestamp"].dt.day_of_week

    clean["is_src_private"] = clean["src_ip"].map(
        is_private_ip
    )

    clean["is_dst_private"] = clean["dst_ip"].map(
        is_private_ip
    )

    clean["is_common_web_port"] = clean["dst_port"].isin(
        [80, 443]
    )

    # -----------------------------------------------------
    # I. NETWORK SUMMARY
    # -----------------------------------------------------

    protocol_distribution = {
        str(key): int(value)
        for key, value in clean["protocol"]
        .value_counts()
        .to_dict()
        .items()
    }

    top_destination_ports = {
        str(int(key)): int(value)
        for key, value in clean["dst_port"]
        .value_counts()
        .head(5)
        .to_dict()
        .items()
    }

    network_summary = {
        "unique_source_ips": int(clean["src_ip"].nunique()),
        "unique_destination_ips": int(clean["dst_ip"].nunique()),

        "total_bytes": int(clean["bytes"].sum()),
        "total_packets": int(clean["packets"].sum()),

        "average_duration_seconds": round(
            float(clean["duration"].mean()),
            4,
        ),

        "zero_duration_records": int(
            clean["duration"].eq(0).sum()
        ),

        "protocol_distribution": protocol_distribution,
        "top_destination_ports": top_destination_ports,
    }

    # -----------------------------------------------------
    # J. SAFE DATA PREVIEW
    # -----------------------------------------------------

    preview_columns = [
        "timestamp",
        "protocol",
        "src_port",
        "dst_port",
        "bytes",
        "packets",
        "duration",
        "bytes_per_packet",
        "bytes_per_second",
        "packets_per_second",
    ]

    preview_df = clean[preview_columns].head(5).copy()

    preview_df["timestamp"] = (
        preview_df["timestamp"].dt.strftime(
            "%Y-%m-%dT%H:%M:%SZ"
        )
    )

    preview = preview_df.to_dict(orient="records")

    # -----------------------------------------------------
    # K. FINAL STRUCTURED RESPONSE
    # -----------------------------------------------------

    return {
        "status": "processed",

        "dataset": {
            "total_rows": total_rows,
            "valid_rows": valid_rows,
            "invalid_rows": invalid_rows,

            "validation_rate_percent": round(
                (valid_rows / total_rows) * 100,
                2,
            ),
        },

        "invalid_records_by_field": invalid_by_field,

        "network_summary": network_summary,

        "derived_features": DERIVED_FEATURES,

        "preview": preview,

        "storage": "not_stored",

        "message": (
            "Network data preprocessing completed. "
            "No attack classification or forecasting "
            "has been performed."
        ),
    }
