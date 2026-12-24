"""Response contracts for the health and CSV endpoints."""

from datetime import datetime

from pydantic import BaseModel


class ServiceInfo(BaseModel):
    name: str
    status: str
    version: str


class HealthResponse(BaseModel):
    status: str
    service: str
    version: str
    message: str


class CsvValidationResponse(BaseModel):
    status: str
    filename: str
    row_count: int
    column_count: int
    columns: list[str]
    storage: str
    message: str


class DatasetSummary(BaseModel):
    total_rows: int
    valid_rows: int
    invalid_rows: int
    validation_rate_percent: float


class NetworkSummary(BaseModel):
    unique_source_ips: int
    unique_destination_ips: int
    total_bytes: int
    total_packets: int
    average_duration_seconds: float
    zero_duration_records: int
    protocol_distribution: dict[str, int]
    top_destination_ports: dict[str, int]


class FlowPreview(BaseModel):
    timestamp: datetime
    protocol: str
    src_port: int
    dst_port: int
    bytes: int
    packets: int
    duration: float
    bytes_per_packet: float
    bytes_per_second: float
    packets_per_second: float


class CsvProcessingResponse(BaseModel):
    status: str
    filename: str
    dataset: DatasetSummary
    invalid_records_by_field: dict[str, int]
    network_summary: NetworkSummary
    derived_features: list[str]
    preview: list[FlowPreview]
    storage: str
    message: str
