# Demonstration benchmark

This is the accepted pre-observability live benchmark on a synthetic document
corpus, using the `answerability-v5-exact-coverage` revision. It is not a large
independent evaluation. The local observability revision was verified separately.

- 12 distinct scenarios, each answered twice: 24/24 passed.
- 9 queries per retrieval mode: 27 source-level ranking evaluations.
- Recall@5, MRR@5 and NDCG@5: 1.0 for dense, sparse and hybrid.
- Fact-check and relevance proxy: 18/18 each. These are case-specific assertions,
  not general semantic truth judgments.
- Abstention: 6/6; citation integrity: 18/18 returned answers.
- Access-control assertions: 56/56; no execution errors.
- End-to-end median: 4258.29 ms.
- P95 (nearest rank): 9474.66 ms, 24 samples.

Reproduce on the initialized local demo corpus:

```bash
.venv/bin/python scripts/demo_benchmark.py --self-test
.venv/bin/python scripts/demo_benchmark.py --repeats 2
```

The report is stored in ignored `data/evaluation/benchmark.json`. It may include
queries and answers, so only aggregate results are presented here. Results vary
by hardware, inference state, corpus and model. The narrow financial guards were
developed against these scenarios; broader and held-out tests are needed before
claiming generalization or production readiness.
