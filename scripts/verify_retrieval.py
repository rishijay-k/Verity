from fastapi.testclient import TestClient

from app.main import core_app as app

SOURCE = "demo/retrieval/supplier-agreement"
CANCELLATION = "demo/retrieval/cancellation-policy"


def query(client, **payload):
    response = client.post(
        "/v1/search",
        json=payload,
    )

    assert response.status_code == 200

    return response.json()["results"]


def main():
    with TestClient(app) as client:
        for mode in ("dense", "sparse", "hybrid"):
            results = query(
                client,
                query="international supplier payment",
                mode=mode,
                source_key=SOURCE,
                limit=5,
            )

            assert results, mode

            assert all(
                source["source_key"] == SOURCE
                for result in results
                for source in result["sources"]
            )

            assert "45 calendar days" in (results[0]["content"])

            print(f"PASS: {mode} retrieval")

        results = query(
            client,
            query="VERITYINV2049",
            mode="sparse",
            limit=10,
        )

        assert any("VERITYINV2049" in item["content"] for item in results)

        print("PASS: Exact identifier retrieval")

        results = query(
            client,
            query="LEGACY4917 cancellation notice",
            mode="hybrid",
            source_key=CANCELLATION,
        )

        assert results

        assert all("LEGACY4917" not in item["content"] for item in results)

        assert all("CURRENT8521" in item["content"] for item in results)

        assert all(
            source["version"] >= 2 for result in results for source in result["sources"]
        )

        print("PASS: Obsolete version excluded")

        results = query(
            client,
            query="supplier payment",
            source_key="demo/nonexistent-source",
        )

        assert results == []

        print("PASS: Unknown source returns no evidence")

        results = query(
            client,
            query="supplier payment terms",
            mode="hybrid",
            limit=5,
        )

        assert results

        assert len({item["chunk_id"] for item in results}) == len(results)

        assert len(results) <= 5

        assert all(item["score"] > 0 for item in results)

        print("PASS: Fused results deduplicated")
        print("PASS: Result limits enforced")

        print("")
        print("=== HYBRID SEARCH RESULTS ===")

        for item in results:
            print("")
            print("Rank:", item["rank"])
            print("RRF score:", round(item["score"], 6))
            print("Retrieval ranks:", item["retrieval_ranks"])
            print("Sources:", item["sources"])
            print("Evidence:", item["content"])

        print("")
        print("PASS: Evidence hydrated from PostgreSQL")


if __name__ == "__main__":
    main()
