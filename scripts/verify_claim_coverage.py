import json
from pathlib import Path

from fastapi.testclient import TestClient

from app.generation.models import AnswerDraft, AnswerResponse, DraftClaim
from app.generation.service import render_answer
from app.main import app
from app.verification.service import verify_answer

SOURCE = "demo/retrieval/supplier-agreement"
QUESTION = (
    "Under the supplier agreement, when are international suppliers "
    "paid after approval?"
)


def main():
    keys = json.loads(Path("data/governance/demo-keys.json").read_text())
    headers = {"Authorization": "Bearer " + keys["demo-admin"]}
    with TestClient(app) as client:
        response = client.post(
            "/v1/ask/verified",
            headers=headers,
            json={"query": QUESTION, "source_key": SOURCE, "limit": 5},
        )
        assert response.status_code == 200, response.status_code
        scoped = response.json()
        print("Scoped verification:", scoped["verification"])
        assert scoped["verification"]["status"] == "model_supported"
        assert "45" in scoped["result"]["answer"]
        print("PASS: Scoped browser question")

        # Force two distinct, verbatim claims using the authenticated citation.
        base = AnswerResponse.model_validate(scoped["result"])
        citation = next(e for e in base.citations if "VERITYINV2049" in e.content)
        texts = (
            "Reference VERITYINV2049.",
            "International suppliers receive payment within "
            "45 calendar days after approval.",
        )
        claims = [
            DraftClaim(text=text, evidence_ids=[citation.evidence_id]) for text in texts
        ]
        base.claims = claims
        base.answer = render_answer(AnswerDraft(status="answered", claims=claims))
        result = verify_answer(base)
        print("Two-claim verification:", result.verification.model_dump())
        assert result.verification.status == "model_supported"
        assert result.verification.supported_claims == 2
        assert [a.claim_index for a in result.verification.assessments] == [0, 1]
        print("PASS: Two distinct claims independently assessed")

        base.claims[1].text = (
            "International suppliers receive payment within "
            "90 calendar days after approval."
        )
        rejected = verify_answer(base)
        assert rejected.verification.status == "withheld"
        assert rejected.result.claims == [] and rejected.result.citations == []
        print("PASS: Unsupported multi-claim answer withheld")

        response = client.post(
            "/v1/ask/verified",
            headers=headers,
            json={"query": QUESTION, "mode": "hybrid", "limit": 5},
        )
        assert response.status_code == 200, response.status_code
        data = response.json()
        print("Unscoped verification:", data["verification"])
        print("Unscoped answer:", data["result"]["answer"])
        assert data["verification"]["status"] == "model_supported", data[
            "verification"
        ]["reason"]
        assert "45" in data["result"]["answer"]
        print("PASS: Original unscoped browser question")


if __name__ == "__main__":
    main()
