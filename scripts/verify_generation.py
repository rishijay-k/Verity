import json
import re

from fastapi.testclient import TestClient

from app.main import core_app as app

SOURCE = "demo/retrieval/supplier-agreement"


def main():
    with TestClient(app) as client:
        response = client.post(
            "/v1/ask",
            json={
                "query": "Within how many calendar days "
                "are international suppliers paid "
                "after approval under this agreement?",
                "source_key": SOURCE,
                "candidate_limit": 10,
                "limit": 3,
            },
        )
        assert response.status_code == 200, response.text
        data = response.json()
        print(json.dumps(data, indent=2))
        assert data["status"] == "answered"
        assert re.search(r"\b45\b", data["answer"]), data["answer"]
        assert data["citations"]
        assert data["verification_status"] == "references_only"
        available = {item["evidence_id"] for item in data["citations"]}
        for claim in data["claims"]:
            assert claim["evidence_ids"]
            assert set(claim["evidence_ids"]).issubset(available)
        assert all(
            source["source_key"] == SOURCE
            for item in data["citations"]
            for source in item["sources"]
        )
        print("PASS: Local LLM answer generation")
        print("PASS: Structured answer schema")
        print("PASS: Expected demonstration answer")
        print("PASS: Citation reference validation")
        print("PASS: Source metadata preserved")
        response = client.post(
            "/v1/ask",
            json={
                "query": "What is the company revenue?",
                "source_key": "demo/nonexistent-source",
            },
        )
        assert response.status_code == 200, response.text
        result = response.json()
        assert result["status"] == "insufficient_evidence"
        assert result["citations"] == []
        assert result["generation_ms"] == 0
        print("PASS: Empty evidence abstention")
        print("PASS: Unnecessary LLM call avoided")
        print("Generation ms:", data["generation_ms"])
    print("PASS: End-to-end RAG application")


if __name__ == "__main__":
    main()
