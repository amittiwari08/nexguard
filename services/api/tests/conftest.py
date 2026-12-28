"""Shared fixtures. All flows here are synthetic and exist only for testing."""

import os

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.engine import make_url

from app.core.config import Settings
from app.main import create_app
from app.services.history import Base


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
def database_url(tmp_path):
    """An empty database: SQLite, or the one in NEXGUARD_TEST_DATABASE_URL."""
    url = os.environ.get("NEXGUARD_TEST_DATABASE_URL")
    if url is None:
        return f"sqlite:///{(tmp_path / 'history.db').as_posix()}"
    # The tables are deleted, so never accept a database with real history.
    assert make_url(url).database.endswith("_test")
    engine = create_engine(url)
    Base.metadata.drop_all(engine)
    engine.dispose()
    return url


@pytest.fixture
def app(tmp_path):
    """An app that sees no trained models, whatever this computer has."""
    return create_app(Settings(data_dir=tmp_path))


@pytest.fixture
def client(app):
    with TestClient(app) as test_client:
        yield test_client
