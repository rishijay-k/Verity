import math

from fastapi.testclient import TestClient

from app.main import core_app as app
from app.reranking.service import ENGINE

QUERY = "What are the supplier payment terms?"

RELEVANT = {
    "demo/retrieval/supplier-agreement",
    "demo/procurement-policy",
}


def is_relevant(hit):
    return any(source["source_key"] in RELEVANT for source in hit["sources"])


def precision_at_two(hits):
    return sum(is_relevant(hit) for hit in hits[:2]) / 2


def main():
    print("=== CROSS-ENCODER MODEL SMOKE TEST ===")

    passages = [
        "Suppliers must be paid within 30 days.",
        "Employees must use multi-factor authentication.",
    ]

    scores = ENGINE.score(QUERY, passages)

    assert len(scores) == 2
    assert all(math.isfinite(s) for s in scores)
    assert scores[0] > scores[1]

    print("Relevant passage score:", scores[0])
    print("Unrelated passage score:", scores[1])
    print("PASS: Neural relevance discrimination")

    with TestClient(app) as client:
        baseline = client.post(
            "/v1/search",
            json={
                "query": QUERY,
                "mode": "hybrid",
                "limit": 5,
            },
        )

        assert baseline.status_code == 200

        response = client.post(
            "/v1/search/rerank",
            json={
                "query": QUERY,
                "candidate_limit": 30,
                "limit": 5,
            },
        )

        assert response.status_code == 200

        data = response.json()
        hits = data["results"]

        assert hits
        assert len(hits) <= 5

        assert [hit["rank"] for hit in hits] == list(range(1, len(hits) + 1))

        values = [hit["rerank_score"] for hit in hits]

        assert values == sorted(values, reverse=True)

        print("PASS: Neural ranking order")
        print("PASS: Candidate and result limits")

        print("")
        print("=== RERANKED EVIDENCE ===")

        for hit in hits:
            print("")
            print("Rank:", hit["rank"])
            print("Original rank:", hit["original_rank"])
            print("RRF score:", round(hit["score"], 6))
            print(
                "Neural score:",
                round(hit["rerank_score"], 6),
            )
            print("Sources:", hit["sources"])
            print("Evidence:", hit["content"])

        print("")
        print("=== DEMONSTRATION QUALITY METRICS ===")

        before = precision_at_two(baseline.json()["results"])

        after = precision_at_two(hits)

        print("Baseline precision@2:", before)
        print("Reranked precision@2:", after)
        print("Candidates:", data["candidate_count"])
        print("Retrieval ms:", data["retrieval_ms"])
        print("Reranking ms:", data["reranking_ms"])

        scoped = client.post(
            "/v1/search/rerank",
            json={
                "query": QUERY,
                "source_key": ("demo/retrieval/supplier-agreement"),
            },
        )

        assert scoped.status_code == 200
        assert scoped.json()["results"]

        assert all(
            source["source_key"] == "demo/retrieval/supplier-agreement"
            for hit in scoped.json()["results"]
            for source in hit["sources"]
        )

        print("PASS: Source filtering preserved")

        unknown = client.post(
            "/v1/search/rerank",
            json={
                "query": QUERY,
                "source_key": "demo/nonexistent-source",
            },
        )

        assert unknown.status_code == 200
        assert unknown.json()["result_count"] == 0

        print("PASS: Empty evidence handled")

    print("PASS: End-to-end reranking API")


if __name__ == "__main__":
    main()
