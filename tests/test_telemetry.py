import json
import re
from concurrent.futures import ThreadPoolExecutor

from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient

from app.observability.telemetry import Metrics, TelemetryMiddleware


def test_headers_and_no_sensitive_data(tmp_path):
    metrics = Metrics(tmp_path / "private" / "metrics.json")
    app = FastAPI()

    @app.post("/v1/ask/verified")
    def answer():
        return {"answer": "secret response"}

    app.add_middleware(TelemetryMiddleware, metrics=metrics)
    with TestClient(app) as client:
        first = client.post(
            "/v1/ask/verified?secret=query",
            json={"query": "secret question"},
            headers={
                "Authorization": "Bearer secret-token",
                "X-Verity-Request-ID": "secret-input-id",
            },
        )
        second = client.post("/v1/ask/verified")
        client.get("/secret-path")
    assert first.status_code == 200
    request_id = first.headers["X-Verity-Request-ID"]
    assert re.fullmatch(r"[a-f0-9]{32}", request_id)
    assert request_id != second.headers["X-Verity-Request-ID"]
    assert first.headers["X-Verity-Observability-Revision"]
    text = metrics.path.read_text()
    assert "secret" not in text
    assert request_id not in text
    data = json.loads(text)
    assert sum(r["count"] for r in data["requests"]) == 3
    assert any(r["route"] == "other" for r in data["requests"])
    assert metrics.path.stat().st_mode & 0o777 == 0o600


def test_readiness_and_failure(tmp_path):
    metrics = Metrics(tmp_path / "metrics.json")
    app = FastAPI()

    @app.get("/ready")
    def ready():
        raise HTTPException(503)

    @app.get("/health")
    def health():
        raise RuntimeError("private exception")

    app.add_middleware(TelemetryMiddleware, metrics=metrics)
    with TestClient(app, raise_server_exceptions=False) as client:
        assert client.get("/ready").status_code == 503
        assert client.get("/health").status_code == 500
    data = json.loads(metrics.path.read_text())
    assert data["last_readiness"]["http_status"] == 503
    assert data["in_flight"] == 0
    assert all(r["status_class"] == "5xx" for r in data["requests"])
    assert "private exception" not in metrics.path.read_text()


def test_concurrent_updates(tmp_path):
    metrics = Metrics(tmp_path / "metrics.json")

    def request(i):
        metrics.begin()
        metrics.finish("/v1/search", "POST", 200, i)

    with ThreadPoolExecutor(max_workers=8) as pool:
        list(pool.map(request, range(40)))
    data = json.loads(metrics.path.read_text())
    row = data["requests"][0]
    assert row["count"] == sum(row["buckets"]) == 40
    assert row["sum_ms"] == sum(range(40))
    assert row["max_ms"] == 39
    assert data["in_flight"] == 0


def test_snapshot_failure_does_not_break_response(tmp_path):
    blocked = tmp_path / "file"
    blocked.write_text("not a directory")
    metrics = Metrics(blocked / "metrics.json")
    app = FastAPI()

    @app.get("/health")
    def health():
        return {"status": "ok"}

    app.add_middleware(TelemetryMiddleware, metrics=metrics)
    with TestClient(app) as client:
        assert client.get("/health").status_code == 200
    assert metrics.active == 0


def test_mounted_protection_preserved(tmp_path):
    metrics = Metrics(tmp_path / "metrics.json")
    protected = FastAPI()

    @protected.post("/v1/search")
    def search():
        raise HTTPException(401, headers={"WWW-Authenticate": "Bearer"})

    app = FastAPI()
    app.mount("/", protected)
    app.add_middleware(TelemetryMiddleware, metrics=metrics)
    with TestClient(app) as client:
        response = client.post("/v1/search")
    assert response.status_code == 401
    assert response.headers["WWW-Authenticate"] == "Bearer"
    assert response.headers["X-Verity-Request-ID"]
    assert json.loads(metrics.path.read_text())["requests"][0]["status_class"] == "4xx"


def test_log_redacts_unknown_paths(tmp_path, caplog):
    metrics = Metrics(tmp_path / "metrics.json")
    app = FastAPI()
    app.add_middleware(TelemetryMiddleware, metrics=metrics)
    with caplog.at_level("INFO", logger="uvicorn.error"):
        with TestClient(app) as client:
            client.get("/private-name?token=private-token")
    logs = [r.getMessage() for r in caplog.records if r.name == "uvicorn.error"]
    assert any("route=other" in line for line in logs)
    assert all("private" not in line for line in logs)
