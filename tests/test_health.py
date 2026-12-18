import pytest
from fastapi.testclient import TestClient

from app.core import health
from app.main import core_app as app

client = TestClient(app)


def test_liveness():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "healthy"
    assert response.json()["service"] == "verity"


@pytest.mark.parametrize(
    "postgres,qdrant,expected",
    [
        (True, True, 200),
        (False, True, 503),
        (True, False, 503),
        (False, False, 503),
    ],
)
def test_readiness(
    monkeypatch,
    postgres,
    qdrant,
    expected,
):
    monkeypatch.setattr(health, "check_postgres", lambda: postgres)
    monkeypatch.setattr(health, "check_qdrant", lambda: qdrant)

    response = client.get("/ready")

    assert response.status_code == expected
    assert response.json()["services"] == {
        "postgres": postgres,
        "qdrant": qdrant,
    }


def test_openapi():
    response = client.get("/openapi.json")
    assert response.status_code == 200
    assert response.json()["info"]["title"] == "Verity"
