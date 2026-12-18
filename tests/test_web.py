import json

import pytest
from fastapi.testclient import TestClient

from app.web.main import app
from scripts.governance import KEY_FILE


@pytest.mark.parametrize("path", ["/", "/assets/workspace.js", "/assets/workspace.css"])
def test_public_assets(path):
    with TestClient(app) as client:
        response = client.get(path)
    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    assert response.headers["x-content-type-options"] == "nosniff"
    assert "frame-ancestors 'none'" in response.headers["content-security-policy"]
    assert "vty_" not in response.text


@pytest.mark.parametrize("path", ["/v1/search", "/v1/ask/verified"])
def test_web_cannot_bypass_auth(path):
    with TestClient(app) as client:
        response = client.post(path, json={"query": "supplier payment"})
    assert response.status_code == 401


def test_web_health():
    with TestClient(app) as client:
        assert client.get("/health").status_code == 200
        assert client.get("/ready").status_code == 200


def test_reader_cannot_list_admin_sources():
    key = json.loads(KEY_FILE.read_text())["demo-reader"]
    with TestClient(app) as client:
        response = client.get(
            "/v1/governance/sources", headers={"Authorization": f"Bearer {key}"}
        )
    assert response.status_code == 403


def test_authenticated_search_through_web():
    key = json.loads(KEY_FILE.read_text())["demo-reader"]
    with TestClient(app) as client:
        response = client.post(
            "/v1/search",
            headers={"Authorization": f"Bearer {key}"},
            json={"query": "supplier", "source_key": "demo/nonexistent-source"},
        )
    assert response.status_code == 200
    assert response.json()["result_count"] == 0
