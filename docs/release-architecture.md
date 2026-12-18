# Architecture and operational boundaries

## Data plane

Document extraction creates content-hashed sources, logical versions and text
chunks. PostgreSQL stores the authoritative source records and version history.
Qdrant stores derived dense and sparse search indexes. Retrieval combines dense
BGE and sparse BM25 signals using reciprocal rank fusion; a neural cross-encoder
reranks candidate passages. Current-version and document-permission filters are
part of the authorized retrieval path.

## Answer plane

Gemma 3 generates structured claims linked to server-assigned evidence IDs.
Verification checks model assessments, exact supporting quotations and numerical
consistency. Qwen3 reviews answerability. Deterministic checks additionally cover
explicit financial attributes and supplier scopes, and a narrow exact-coverage
guard preserves qualifying verified payment rules in comparisons. The final
answer retains supporting citations or withholds the answer. This is not a
formal proof or an independent factual oracle.

## Control plane

API keys identify demo principals with tenant and document permissions. The web
workspace mounts the protected API and stores its key in browser memory only.
The service binds to loopback and does not implement production identity federation.

## Observability

The local middleware emits sanitized request events, correlation IDs, status
classes and latency histograms. Process snapshots are not durable audit logs and
reset on restart. Readiness is the last observed readiness response, not an
independent continuous monitor. See [observability](observability.md).

## Failure and release boundaries

Keep local source and index services available. Evidence or answerability failures
can cause intentional abstention. Local inference time and memory consumption
vary by hardware, model and cache state. Distributed tracing, production failover,
load testing, adversarial security testing and broader independent evaluation are
future work. Private documents, credentials and telemetry do not belong in Git.
