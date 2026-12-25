"""Shared fixtures. All flows here are synthetic and exist only for testing."""

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app


@pytest.fixture
def flow() -> dict:
    """One valid synthetic network flow."""
    return {
        "timestamp": "2026-12-14 09:00:00",
        "src_ip": "192.168.1.10",
        "dst_ip": "8.8.8.8",
        "src_port": 51234,
        "dst_port": 443,
        "protocol": "tcp",
        "bytes": 1500,
        "packets": 10,
        "duration": 2.0,
    }


@pytest.fixture
def app(tmp_path):
    """An app that sees no trained models, whatever this computer has."""
    return create_app(Settings(data_dir=tmp_path))


@pytest.fixture
def client(app):
    with TestClient(app) as test_client:
        yield test_client
