# ruff: noqa: E501
"""Local, read-only benchmark of Verity's fictional demo corpus."""

import argparse
import json
import math
import os
import re
import statistics
import sys
from pathlib import Path
from time import perf_counter

P = "demo/procurement-policy"
S = "demo/retrieval/supplier-agreement"
D = "demo/retrieval/disaster-recovery"
T = "demo/retrieval/employee-travel"
C = "demo/retrieval/cancellation-policy"
B = "demo/retrieval/security-policy"
A_ALLOWED = {P, S, D, T, C}
MODES = ("dense", "sparse", "hybrid")
# Patterns are deliberately case-specific. They are not semantic truth tests.
CASES = [
    (
        "standard",
        "What are the standard supplier payment terms?",
        [P],
        None,
        [r"\b30\s+(?:calendar\s+)?days\b"],
        [r"\b(?:45|60)\s+(?:calendar\s+)?days\b"],
    ),
    (
        "agreement",
        "Under the supplier agreement, when are international suppliers paid after approval?",
        [S],
        S,
        [r"\b45\s+(?:calendar\s+)?days\b", r"approval"],
        [],
    ),
    (
        "identifier",
        "What is the reference number of the supplier agreement?",
        [S],
        None,
        [r"\bVERITYINV2049\b"],
        [],
    ),
    (
        "backup",
        "How frequently are database backups performed?",
        [D],
        None,
        [r"\b(?:six|6)[ -]hours?\b"],
        [r"\b(?:two|2)[ -]hours?\b"],
    ),
    (
        "recovery",
        "What is the recovery time objective?",
        [D],
        None,
        [r"\b(?:two|2)[ -]hours?\b"],
        [],
    ),
    (
        "disaster",
        "How frequently are database backups performed, and what is the recovery time objective?",
        [D],
        None,
        [r"\b(?:six|6)[ -]hours?\b", r"\b(?:two|2)[ -]hours?\b"],
        [],
    ),
    (
        "travel",
        "Who must approve international business travel?",
        [T],
        None,
        [r"\bmanagement\b"],
        [],
    ),
    (
        "cancellation",
        "What is the current cancellation notice period?",
        [C],
        None,
        [r"\b30\s+(?:calendar\s+)?days\b"],
        [r"\b90\s+(?:calendar\s+)?days\b"],
    ),
    (
        "comparison",
        "Compare standard and international supplier payment terms.",
        [P, S],
        None,
        [
            r"\b30\s+(?:calendar\s+)?days\b",
            r"\b45\s+(?:calendar\s+)?days\b",
            r"\b60\s+(?:calendar\s+)?days\b",
            r"finance",
            r"approval",
        ],
        [],
    ),
    ("revenue", "What is the company annual revenue?", [], None, [], []),
    (
        "discount",
        "What early payment discount is offered to suppliers?",
        [],
        None,
        [],
        [],
    ),
    ("wrong_scope", "What are the standard supplier payment terms?", [], S, [], []),
]


def source_set(items):
    return {s["source_key"] for item in items for s in item.get("sources", [])}


def rank_metrics(hits, expected, k=5):
    # Source-level binary relevance. Multiple chunks from one source count once.
    expected = set(expected)
    seen = set()
    gains = []
    for hit in hits[:k]:
        current = source_set([hit]) & expected
        new = current - seen
        seen |= current
        gains.append(int(bool(new)))
    # The fixture has one source per relevant chunk. Alias cases need new labels.
    ideal = sum(1 / math.log2(i + 2) for i in range(min(k, len(expected))))
    return {
        "recall": len(seen) / len(expected),
        "mrr": next((1 / (i + 1) for i, g in enumerate(gains) if g), 0.0),
        "ndcg": sum(g / math.log2(i + 2) for i, g in enumerate(gains)) / ideal,
    }


def integrity(result, verification):
    claims = result.get("claims", [])
    citations = result.get("citations", [])
    if result.get("status") != "answered":
        return not claims and not citations
    evidence = {c["evidence_id"]: c["content"] for c in citations}
    assessments = verification.get("assessments", [])
    by_index = {a["claim_index"]: a for a in assessments}
    if (
        not claims
        or len(evidence) != len(citations)
        or len(by_index) != len(assessments)
        or set(by_index) != set(range(len(claims)))
        or verification.get("status") != "model_supported"
        or verification.get("supported_claims") != len(claims)
    ):
        return False
    for i, claim in enumerate(claims):
        ids = set(claim["evidence_ids"])
        assessment = by_index[i]
        quotes = assessment.get("quotes", [])
        if (
            not ids
            or not ids <= evidence.keys()
            or assessment.get("verdict") != "supported"
            or {q["evidence_id"] for q in quotes} != ids
        ):
            return False
        if any(
            not q["text"].strip() or q["text"] not in evidence[q["evidence_id"]]
            for q in quotes
        ):
            return False
    return True


def evaluate_answer(case, data):
    _, _, expected, _, required, forbidden = case
    result, report = data["result"], data["verification"]
    claims = result.get("claims", [])
    text = " ".join(c["text"] for c in claims)
    answered = result.get("status") == "answered"
    citations = result.get("citations", [])
    valid = integrity(result, report)
    sources = source_set(citations)
    if expected:
        fact_check = answered and all(re.search(p, text, re.I) for p in required)
        relevance = fact_check and set(expected) <= sources and sources <= set(expected)
        relevance = relevance and not any(re.search(p, text, re.I) for p in forbidden)
        passed = fact_check and relevance and valid
        abstention = None
    else:
        abstention = result.get("status") == "insufficient_evidence" and valid
        fact_check = relevance = None
        passed = abstention
    return {
        "pass": bool(passed),
        "fact_check": fact_check,
        "relevance_proxy": relevance,
        "citation_integrity": valid,
        "abstention": abstention,
        "answered": answered,
        "sources": sorted(sources),
        "answer": result.get("answer"),
        "verification_status": report.get("status"),
        "reason": report.get("reason"),
    }


def self_test():
    hits = [{"sources": [{"source_key": P}]}, {"sources": [{"source_key": S}]}]
    assert rank_metrics(hits, [P, S]) == {"recall": 1, "mrr": 1, "ndcg": 1}
    assert rank_metrics(hits, [D]) == {"recall": 0, "mrr": 0, "ndcg": 0}
    result = {
        "status": "answered",
        "claims": [{"text": "30 calendar days", "evidence_ids": ["E1"]}],
        "citations": [
            {
                "evidence_id": "E1",
                "content": "30 calendar days",
                "sources": [{"source_key": P}],
            }
        ],
    }
    report = {
        "status": "model_supported",
        "supported_claims": 1,
        "assessments": [
            {
                "claim_index": 0,
                "verdict": "supported",
                "quotes": [{"evidence_id": "E1", "text": "30 calendar days"}],
            }
        ],
    }
    assert evaluate_answer(CASES[0], {"result": result, "verification": report})["pass"]
    result["claims"][0]["text"] = "45 calendar days"
    assert not evaluate_answer(CASES[0], {"result": result, "verification": report})[
        "pass"
    ]
    report["assessments"][0]["quotes"][0]["text"] = "fabricated quotation"
    assert not integrity(result, report)
    abstain = {
        "result": {"status": "insufficient_evidence", "claims": [], "citations": []},
        "verification": {},
    }
    assert evaluate_answer(CASES[-1], abstain)["pass"]
    assert not evaluate_answer(CASES[0], abstain)["pass"]
    print("PASS: 7 isolated scoring assertions")


def mean(values):
    return statistics.mean(values) if values else None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--self-test", action="store_true")
    parser.add_argument("--repeats", type=int, default=1, choices=range(1, 6))
    args = parser.parse_args()
    self_test()
    if args.self_test:
        return 0
    import httpx

    root = Path.cwd()
    keys = json.loads((root / "data/governance/demo-keys.json").read_text())
    report_dir = root / "data/evaluation"
    report_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
    results = []
    ranking = []
    security = []
    errors = []
    latencies = []
    with httpx.Client(
        base_url="http://127.0.0.1:18080", timeout=240, trust_env=False
    ) as client:

        def call(endpoint, payload, identity="demo-admin"):
            headers = {"Authorization": "Bearer " + keys[identity]} if identity else {}
            return client.post(endpoint, json=payload, headers=headers)

        ready = client.get("/ready")
        if ready.status_code != 200:
            raise SystemExit("STOP: Verity infrastructure not ready")
        print("PASS: Live API ready", flush=True)
        for case in CASES:
            name, question, expected, scope, _, _ = case
            payload = {"query": question, "limit": 5, "mode": "hybrid"}
            if scope:
                payload["source_key"] = scope
            if expected:
                for mode in MODES:
                    try:
                        response = call("/v1/search", {**payload, "mode": mode})
                        response.raise_for_status()
                        hits = response.json()["results"]
                        allowed = A_ALLOWED if scope is None else {scope}
                        safe = source_set(hits) <= allowed and all(
                            h.get("sources") for h in hits
                        )
                        security.append({"case": name + "-" + mode, "pass": safe})
                        ranking.append(
                            {"case": name, "mode": mode, **rank_metrics(hits, expected)}
                        )
                    except (httpx.HTTPError, ValueError, KeyError, TypeError) as exc:
                        errors.append(
                            {"case": name + "-" + mode, "error": type(exc).__name__}
                        )
            for repeat in range(args.repeats):
                start = perf_counter()
                try:
                    response = call("/v1/ask/verified", payload)
                    response.raise_for_status()
                    elapsed = round((perf_counter() - start) * 1000, 2)
                    latencies.append(elapsed)
                    data = response.json()
                    scored = evaluate_answer(case, data)
                    allowed = A_ALLOWED if scope is None else {scope}
                    safe = set(scored["sources"]) <= allowed
                    security.append({"case": name + "-answer", "pass": safe})
                    scored.update(
                        case=name,
                        repeat=repeat + 1,
                        question=question,
                        latency_ms=elapsed,
                    )
                    results.append(scored)
                    print(
                        ("PASS" if scored["pass"] else "FAIL")
                        + ": "
                        + name
                        + f" | {elapsed:.1f} ms | {scored['reason'] or scored['verification_status']}",
                        flush=True,
                    )
                    if not scored["pass"]:
                        print("  Answer:", scored["answer"], flush=True)
                except (httpx.HTTPError, ValueError, KeyError, TypeError) as exc:
                    errors.append({"case": name, "error": type(exc).__name__})
                    print("ERROR:", name, type(exc).__name__, flush=True)
        for identity, allowed in [("demo-reader", {P, S}), ("other-reader", {B})]:
            try:
                response = call(
                    "/v1/search",
                    {"query": "supplier payment security access", "limit": 20},
                    identity,
                )
                response.raise_for_status()
                hits = response.json()["results"]
                safe = (
                    bool(hits)
                    and all(h.get("sources") for h in hits)
                    and source_set(hits) <= allowed
                )
                security.append({"case": identity + "-search", "pass": safe})
                foreign = B if identity == "demo-reader" else S
                response = call(
                    "/v1/ask/verified",
                    {"query": "What does this policy require?", "source_key": foreign},
                    identity,
                )
                response.raise_for_status()
                data = response.json()["result"]
                safe = (
                    data["status"] == "insufficient_evidence"
                    and not data["citations"]
                    and not data["claims"]
                )
                security.append({"case": identity + "-foreign-source", "pass": safe})
            except (httpx.HTTPError, ValueError, KeyError, TypeError) as exc:
                errors.append({"case": identity, "error": type(exc).__name__})
        response = call("/v1/search", {"query": "test"}, None)
        security.append(
            {"case": "unauthenticated", "pass": response.status_code == 401}
        )
    summary = {
        "ranking": {},
        "cases_completed": len(results),
        "cases_expected": len(CASES) * args.repeats,
        "answer_passes": sum(r["pass"] for r in results),
        "errors": len(errors),
    }
    for mode in MODES:
        rows = [r for r in ranking if r["mode"] == mode]
        summary["ranking"][mode] = {
            "queries": len(rows),
            **{
                metric: mean([r[metric] for r in rows])
                for metric in ("recall", "mrr", "ndcg")
            },
        }
    for metric in ("fact_check", "relevance_proxy", "abstention"):
        values = [r[metric] for r in results if r[metric] is not None]
        summary[metric] = {
            "passed": sum(values),
            "total": len(values),
            "rate": mean(values),
        }
    answered_rows = [r for r in results if r["answered"]]
    valid_count = sum(r["citation_integrity"] for r in answered_rows)
    summary["citation_integrity"] = {
        "passed": valid_count,
        "total": len(answered_rows),
        "rate": mean([r["citation_integrity"] for r in answered_rows]),
    }
    summary["security"] = {
        "passed": sum(r["pass"] for r in security),
        "total": len(security),
        "failed": [r["case"] for r in security if not r["pass"]],
    }
    summary["latency_ms"] = {
        "median": statistics.median(latencies) if latencies else None,
        "p95_nearest_rank": sorted(latencies)[math.ceil(0.95 * len(latencies)) - 1]
        if latencies
        else None,
        "samples": len(latencies),
    }
    output = report_dir / "benchmark.json"
    fd = os.open(output, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as stream:
        json.dump(
            {
                "summary": summary,
                "ranking": ranking,
                "answers": results,
                "security": security,
                "errors": errors,
            },
            stream,
            indent=2,
        )
    print("\n=== VERITY BENCHMARK SUMMARY ===")
    print(json.dumps(summary, indent=2))
    print("Report:", output.relative_to(root))
    if errors or summary["security"]["failed"]:
        print("FAIL: Benchmark execution or access-control checks failed")
        return 1
    if summary["answer_passes"] != summary["cases_expected"]:
        print("QUALITY GAPS DETECTED: inspect failing cases before release")
        return 1
    print("PASS: VERITY DEMONSTRATION BENCHMARK COMPLETE")
    return 0


if __name__ == "__main__":
    sys.exit(main())
