import pytest

from app.generation.models import Evidence
from app.generation.ollama_client import ModelInvalidOutput
from app.verification.judge import (
    ExcerptDecision,
    candidate_excerpts,
    resolve_excerpt_decision,
)


def evidence(key, text):
    return Evidence(
        evidence_id=key,
        chunk_id=key,
        document_id=key,
        content=text,
        locator="section:1",
        page=None,
        heading=None,
        start_offset=0,
        end_offset=len(text),
        sources=[],
    )


def test_exact_source_slices_preserve_line_breaks():
    item = evidence("E1", "Payment is due\nwithin 30 days. Approval is required.")
    candidates = candidate_excerpts([item])
    assert candidates["S1"].text == "Payment is due\nwithin 30 days."
    assert all(q.text in item.content for q in candidates.values())


def test_server_resolves_both_citations():
    candidates = candidate_excerpts(
        [
            evidence("E1", "Standard terms are 30 days."),
            evidence("E2", "International terms are 45 days."),
        ]
    )
    result = resolve_excerpt_decision(
        ExcerptDecision(verdict="supported", excerpt_ids=["S1", "S2"]),
        candidates,
        {"E1", "E2"},
    )
    assert [q.evidence_id for q in result.quotes] == ["E1", "E2"]
    assert [q.text for q in result.quotes] == [
        "Standard terms are 30 days.",
        "International terms are 45 days.",
    ]


@pytest.mark.parametrize("ids", [[], ["S9"], ["S1", "S1"], ["S1"]])
def test_incomplete_or_invalid_selection_rejected(ids):
    candidates = candidate_excerpts(
        [
            evidence("E1", "Standard terms are 30 days."),
            evidence("E2", "International terms are 45 days."),
        ]
    )
    with pytest.raises(ModelInvalidOutput):
        resolve_excerpt_decision(
            ExcerptDecision(verdict="supported", excerpt_ids=ids),
            candidates,
            {"E1", "E2"},
        )


@pytest.mark.parametrize("verdict", ["contradicted", "insufficient"])
def test_negative_verdict_never_releases_quotes(verdict):
    result = resolve_excerpt_decision(
        ExcerptDecision(verdict=verdict, excerpt_ids=["S1"]),
        candidate_excerpts([evidence("E1", "Payment in 30 days.")]),
        {"E1"},
    )
    assert result.verdict == verdict
    assert result.quotes == []
