import pandas as pd
import pytest

from app.core.config import Settings, get_settings

INGEST = "/api/v1/ingest/csv"
PROCESS = "/api/v1/process/csv"


def upload(client, url, content, name="flows.csv", **kwargs):
    if isinstance(content, dict):
        content = pd.DataFrame([content]).to_csv(index=False).encode()
    return client.post(url, files={"file": (name, content, "text/csv")}, **kwargs)


def test_health(client):
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_ingest_reports_shape(client, flow):
    body = upload(client, INGEST, flow).json()
    assert (body["row_count"], body["column_count"]) == (1, 9)
    assert body["storage"] == "not_stored"


def test_process_returns_summary(client, flow):
    response = upload(client, PROCESS, flow)
    assert response.status_code == 200
    body = response.json()
    assert body["network_summary"]["protocol_distribution"] == {"TCP": 1}
    assert body["preview"][0]["timestamp"] == "2026-12-14T09:00:00Z"


def test_ambiguous_date_needs_date_order(client, flow):
    flow["timestamp"] = "03/07/2017 09:00"
    rejected = upload(client, PROCESS, flow)
    assert rejected.status_code == 422
    assert "date_order" in rejected.json()["detail"]

    accepted = upload(client, PROCESS, flow, params={"date_order": "dmy"})
    assert accepted.json()["preview"][0]["timestamp"] == "2017-07-03T09:00:00Z"


@pytest.mark.parametrize("url", [INGEST, PROCESS])
@pytest.mark.parametrize(
    ("name", "content", "status"),
    [
        ("flows.txt", b"a,b\n1,2\n", 400),
        ("flows.csv", b"", 400),
        ("flows.csv", b"a,b\n", 422),
        ("flows.csv", b"a,b\n1,2\n1,2,3,4\n", 422),
        ("flows.csv", b"a\n\xff\xfe\n", 422),
    ],
)
def test_bad_uploads(client, url, name, content, status):
    assert upload(client, url, content, name).status_code == status


def test_upload_limit_comes_from_settings(app, client, flow):
    app.dependency_overrides[get_settings] = lambda: Settings(max_upload_bytes=10)
    assert upload(client, INGEST, flow).status_code == 413


def test_missing_file_is_a_validation_error(client):
    assert client.post(INGEST).status_code == 422


def test_cors_allows_only_configured_origins(client):
    allowed = client.get("/", headers={"Origin": "http://localhost:3000"})
    blocked = client.get("/", headers={"Origin": "http://evil.example"})
    assert allowed.headers["access-control-allow-origin"] == "http://localhost:3000"
    assert "access-control-allow-origin" not in blocked.headers


def test_settings_read_environment(monkeypatch):
    monkeypatch.setenv("NEXGUARD_CORS_ORIGINS", '["https://example.test"]')
    assert Settings().cors_origins == ["https://example.test"]
