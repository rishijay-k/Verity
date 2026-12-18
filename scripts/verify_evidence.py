import json

from fastapi.testclient import TestClient

from app.generation.models import AnswerResponse, DraftClaim
from app.main import core_app as app
from app.verification.service import verify_answer

SOURCE = "demo/retrieval/supplier-agreement"


def main():
    with TestClient(app) as client:
        response = client.post(
            "/v1/ask/verified",
            json={
                "query": "How many calendar days after approval are suppliers paid?",
                "source_key": SOURCE,
                "limit": 3,
                "candidate_limit": 10,
            },
        )
        assert response.status_code == 200, response.text
        data = response.json()
        print(json.dumps(data, indent=2))
        assert data["verification"]["status"] == "model_supported", data
        assert "45" in data["result"]["answer"]
        assert data["verification"]["assessments"]
        print("PASS: Model-supported answer and exact evidence quotations")

        value = AnswerResponse.model_validate(data["result"])
        value.claims = [
            DraftClaim(
                text="International suppliers receive payment within 90 calendar days.",
                evidence_ids=[value.citations[0].evidence_id],
            )
        ]
        value.answer = value.claims[0].text
        rejected = verify_answer(value)
        assert rejected.verification.status == "withheld", rejected
        assert rejected.result.claims == []
        assert rejected.result.citations == []
        print("PASS: Contradictory numeric claim withheld")

        response = client.post(
            "/v1/ask/verified",
            json={
                "query": "Company revenue?",
                "source_key": "demo/nonexistent-source",
            },
        )
        assert response.status_code == 200, response.text
        data = response.json()
        assert data["result"]["status"] == "insufficient_evidence"
        assert data["verification"]["status"] == "not_applicable"
        print("PASS: Empty evidence abstention")
    print("PASS: End-to-end verified answer API")


if __name__ == "__main__":
    main()
