import json

from fastapi.testclient import TestClient

from app.main import app
from scripts.governance import KEY_FILE, PROCUREMENT, SECURITY, SUPPLIER


def main():
    keys = json.loads(KEY_FILE.read_text())
    allowed = {"demo-reader": {SUPPLIER, PROCUREMENT}, "other-reader": {SECURITY}}
    with TestClient(app) as client:
        for name, permitted in allowed.items():
            headers = {"Authorization": "Bearer " + keys[name]}
            response = client.post(
                "/v1/search",
                headers=headers,
                json={"query": "supplier payment security access", "limit": 20},
            )
            assert response.status_code == 200, response.status_code
            hits = response.json()["results"]
            assert hits
            assert all(
                source["source_key"] in permitted
                for hit in hits
                for source in hit["sources"]
            )
            print(f"PASS: {name} receives only permitted evidence")
        response = client.post(
            "/v1/ask/verified",
            headers={"Authorization": "Bearer " + keys["demo-reader"]},
            json={"query": "What are the payment terms?", "source_key": SECURITY},
        )
        assert response.status_code == 200
        assert response.json()["result"]["citations"] == []
        assert response.json()["result"]["status"] == "insufficient_evidence"
        print("PASS: Verified-answer path excludes foreign tenant evidence")
        response = client.post(
            "/v1/ask/verified",
            headers={"Authorization": "Bearer " + keys["demo-reader"]},
            json={
                "query": "How many calendar days after approval are suppliers paid?",
                "source_key": SUPPLIER,
            },
        )
        assert response.status_code == 200, response.status_code
        data = response.json()
        assert data["verification"]["status"] == "model_supported"
        assert "45" in data["result"]["answer"]
        assert all(
            source["source_key"] == SUPPLIER
            for item in data["result"]["citations"]
            for source in item["sources"]
        )
        print("PASS: Authorized verified answer")


if __name__ == "__main__":
    main()
