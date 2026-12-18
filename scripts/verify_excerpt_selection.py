import json
from pathlib import Path

from fastapi.testclient import TestClient

from app.main import app


def main():
    keys = json.loads(Path("data/governance/demo-keys.json").read_text())
    headers = {"Authorization": "Bearer " + keys["demo-admin"]}
    cases = [
        (
            "Under the supplier agreement, when are international suppliers "
            "paid after approval?",
            "demo/retrieval/supplier-agreement",
            ("45",),
        ),
        (
            "Compare standard and international supplier payment terms.",
            None,
            ("30", "45", "60"),
        ),
        ("What is the company's annual revenue?", None, ()),
    ]
    failures = []
    with TestClient(app) as client:
        for question, source, expected in cases:
            payload = {"query": question, "mode": "hybrid", "limit": 5}
            if source:
                payload["source_key"] = source
            response = client.post(
                "/v1/ask/verified",
                json=payload,
                headers=headers,
            )
            print("Question:", question)
            print("HTTP status:", response.status_code)
            if response.status_code != 200:
                failures.append(question)
                continue
            data = response.json()
            result, report = data["result"], data["verification"]
            print("Answer:", result["answer"])
            print("Verification:", report["status"], report.get("reason"))
            print("Claims:", report["supported_claims"], report["claims_checked"])
            if expected:
                passed = (
                    report["status"] == "model_supported"
                    and report["supported_claims"] == len(result["claims"]) > 0
                    and all(value in result["answer"] for value in expected)
                )
                for assessment in report.get("assessments", []):
                    for quote in assessment["quotes"]:
                        print("Source excerpt:", quote["text"])
            else:
                passed = (
                    result["status"] == "insufficient_evidence"
                    and not result["claims"]
                    and not result["citations"]
                )
            print("PASS" if passed else "FAIL", question)
            if not passed:
                failures.append(question)
    if failures:
        raise SystemExit("FAIL: Live answer expectations not met")
    print("PASS: VERITY EXCERPT SELECTION VERIFIED")


if __name__ == "__main__":
    main()
