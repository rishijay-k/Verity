import json

import psycopg
import pytest
from fastapi.testclient import TestClient
from psycopg.rows import dict_row

from app.core.config import DATABASE_URL
from app.governance.identity import Principal, current_principal
from app.main import app
from app.retrieval.repository import active_versions
from scripts.governance import KEY_FILE, PROCUREMENT, SECURITY, SUPPLIER


def headers(name):
    key = json.loads(KEY_FILE.read_text())[name]
    return {"Authorization": "Bearer " + key}


def sources(name, tenant, role, source_key=None):
    token = current_principal.set(Principal(name, tenant, role))
    try:
        with psycopg.connect(DATABASE_URL, row_factory=dict_row) as conn:
            active = active_versions(conn, source_key)
        return {item.source_key for refs in active.values() for item in refs}
    finally:
        current_principal.reset(token)


@pytest.mark.parametrize(
    "path", ["/v1/search", "/v1/search/rerank", "/v1/ask", "/v1/ask/verified"]
)
def test_anonymous_denied(path):
    with TestClient(app) as client:
        assert client.post(path, json={"query": "test"}).status_code == 401


def test_invalid_key():
    with TestClient(app) as client:
        response = client.post(
            "/v1/search",
            json={"query": "test"},
            headers={"Authorization": "Bearer invalid"},
        )
    assert response.status_code == 401


def test_health_public():
    with TestClient(app) as client:
        assert client.get("/health").status_code == 200


def test_reader_admin_route_denied():
    with TestClient(app) as client:
        assert (
            client.get(
                "/v1/governance/sources", headers=headers("demo-reader")
            ).status_code
            == 403
        )


def test_admin_sources_tenant_scoped():
    with TestClient(app) as client:
        response = client.get("/v1/governance/sources", headers=headers("demo-admin"))
    assert response.status_code == 200
    assert SUPPLIER in response.json()["sources"]
    assert SECURITY not in response.json()["sources"]


def test_reader_source_grants():
    assert sources("demo-reader", "demo-a", "reader") == {SUPPLIER, PROCUREMENT}


def test_other_tenant_source_grants():
    assert sources("other-reader", "demo-b", "reader") == {SECURITY}


def test_admin_cannot_access_other_tenant():
    assert not sources("demo-admin", "demo-a", "admin", SECURITY)


def test_foreign_tenant_grant_rejected():
    with psycopg.connect(DATABASE_URL) as conn:
        with pytest.raises(psycopg.errors.ForeignKeyViolation), conn.transaction():
            conn.execute(
                "INSERT INTO verity.source_grants VALUES (%s, %s, %s)",
                ("demo-reader", "demo-a", SECURITY),
            )


def test_denied_source_returns_no_evidence():
    with TestClient(app) as client:
        result = client.post(
            "/v1/search",
            headers=headers("demo-reader"),
            json={"query": "security", "source_key": SECURITY},
        )
    assert result.status_code == 200
    assert result.json()["results"] == []


def test_denied_answer_abstains_without_model():
    with TestClient(app) as client:
        result = client.post(
            "/v1/ask",
            headers=headers("other-reader"),
            json={"query": "payment terms", "source_key": SUPPLIER},
        )
    assert result.status_code == 200
    assert result.json()["status"] == "insufficient_evidence"
    assert result.json()["citations"] == []
    assert result.json()["generation_ms"] == 0


def test_audit_decisions():
    with TestClient(app) as client:
        client.post("/v1/search", json={"query": "test"})
        client.get("/v1/governance/sources", headers=headers("demo-reader"))
    with psycopg.connect(DATABASE_URL) as conn:
        assert conn.execute(
            """
            SELECT EXISTS(SELECT 1 FROM verity.security_events
                WHERE decision = 'deny' AND principal_id IS NULL)
            """
        ).fetchone()[0]
        assert conn.execute(
            """
            SELECT EXISTS(SELECT 1 FROM verity.security_events
                WHERE decision = 'deny' AND principal_id = 'demo-reader')
            """
        ).fetchone()[0]


def test_disabled_or_removed_identity_denied_by_resolver():
    assert not sources("nonexistent", "demo-a", "admin")
