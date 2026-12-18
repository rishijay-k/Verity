<!-- verity-release-readme -->
# Verity

**Evidence-grounded retrieval and answer verification, running locally.**

Verity is a portfolio implementation of a governed retrieval-augmented generation
(RAG) system. It retrieves authorized document passages, reranks them, generates
structured claims, checks exact supporting excerpts and evaluates answerability
before returning a cited answer. Unsupported requests can be withheld.

## Core capabilities

- PDF, DOCX, TXT and Markdown document ingestion with content hashing and version history.
- PostgreSQL source of truth; Qdrant dense and sparse derived indexes.
- BGE embeddings, BM25, reciprocal rank fusion and neural reranking.
- Local Gemma 3 generation and evidence review; Qwen3 answerability review.
- Exact quotation validation and narrow deterministic scope/attribute checks.
- API-key authentication, tenant-scoped retrieval and document permissions.
- Local web workspace, repeatable evaluation and sanitized request telemetry.

## Architecture

```mermaid
flowchart TD
  A[Document ingestion] --> B[PostgreSQL: text and versions]
  B --> C[Qdrant: dense and sparse indexes]
  Q[Authenticated request] --> G[Authorized retrieval]
  C --> G
  B --> G
  G --> R[Rank fusion and neural reranking]
  R --> L[Gemma 3: candidate claims]
  L --> V[Evidence verification]
  V --> N[Qwen3 and deterministic answerability checks]
  N --> O[Cited answer or abstention]
```

## Demonstration benchmark

| Metric | Result |
|---|---:|
| Answer evaluations | 24/24 |
| Fact and relevance assertions | 18/18 each |
| Abstention checks | 6/6 |
| Citation integrity | 18/18 returned answers |
| Access-control assertions | 56/56 |
| Retrieval Recall@5, MRR@5, NDCG@5 | 1.00 in each tested mode |
| Median / P95 response latency | 4.258 s / 9.475 s |

These are local results on a small fictional corpus: 12 question types repeated
twice and 27 ranking evaluations. They are not a production accuracy or security
certification. See [benchmark methodology](docs/release-benchmark.md).

## Run the local workspace

Prerequisites: Python 3.12, Docker, PostgreSQL, Qdrant and Ollama. The accepted
local configuration used PostgreSQL on port 15432, Qdrant on 16333, Ollama on
11434, and the web service on 18080. Dependencies: `pyproject.toml`, `requirements.lock.txt`, `requirements.txt`. Infrastructure
configuration: `compose.yaml`.

For a fresh machine, use the existing setup documentation below to install
project dependencies, configure the database and index, migrate and seed the
fictional corpus, then bootstrap local identities. The commands below assume
that initialization has been completed.

```bash
ollama pull gemma3:4b
ollama pull qwen3:4b-instruct
bash scripts/run_web.sh
```

Open http://127.0.0.1:18080/ and enter a locally generated demo key. Do not commit
or share generated credentials. Keep the service bound to loopback.

From a separate terminal in the repository root:

```bash
.venv/bin/python -m ruff check .
.venv/bin/python -m pytest -q
.venv/bin/python scripts/demo_benchmark.py --self-test
.venv/bin/python scripts/demo_benchmark.py --repeats 2
```

The live benchmark assumes the demo corpus, local keys and web service exist.
It writes a private report under `data/evaluation/`.

## Documentation

- [Architecture and boundaries](docs/release-architecture.md)
- [API guide](docs/release-api.md)
- [Benchmark methodology](docs/release-benchmark.md)
- [Local Setup Original](docs/local-setup-original.md)
- [Observability](docs/observability.md)
- [Web Workspace](docs/web-workspace.md)

## Release scope

Local, single-worker demonstration. Model-supported claims are not guaranteed
true. Deterministic intent and comparison guards cover limited explicit financial
rules. Tenant tests do not constitute a security audit. No production SSO, TLS,
distributed tracing, independent continuous dependency monitoring or comprehensive
failover is claimed. No third-party model files or generated keys are distributed.

Built by **Rishijay S Kocher** · [Portfolio](https://rishijay.com)
