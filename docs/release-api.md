# Local API guide

Base URL: `http://127.0.0.1:18080`. Keep the service on loopback. Protected
requests require `Authorization: Bearer <local-demo-key>`; generate and store
keys locally rather than copying them into source code.

| Method | Path | Purpose |
|---|---|---|
| GET | `/ready` | Infrastructure readiness |
| POST | `/v1/search` | Dense, sparse or hybrid retrieval |
| POST | `/v1/search/rerank` | Retrieval with neural reranking |
| POST | `/v1/ask` | Baseline answer with references |
| POST | `/v1/ask/verified` | Evidence and answerability checks |

Example verified request body:

```json
{"query":"What are the standard supplier payment terms?","mode":"hybrid","limit":5}
```

Optional `source_key` restricts retrieval to an authorized logical source. The
verified endpoint returns a `result` and `verification` object. An answered
result contains claims and citations; an insufficient-evidence result withholds
claims and citations. Model-supported does not mean guaranteed correct.

Operational headers on the current web release include
`X-Verity-Request-ID`, `X-Verity-Answerability-Revision`, and
`X-Verity-Observability-Revision`. See the application's source models for the
full request and response schemas.
