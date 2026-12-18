# Local observability

The web ASGI entrypoint emits sanitized request events via the Uvicorn error
logger, creates server-generated request IDs, and maintains a local process
snapshot of request counts, status classes, cumulative latency, maxima and
non-cumulative latency histogram buckets. Readiness is the last observed
GET /ready status, not an independent continuous dependency probe. Snapshots
are updated after requests and are not durable audit logs. Each process has
its own file; restart resets counters. This is a single-worker local design.
The CLI requires the actual server PID; old snapshots may be deleted manually.
No new HTTP metrics endpoint is exposed to tenants. Standard Uvicorn access
logging is disabled in run_web.sh. Telemetry excludes payloads, raw paths,
query strings, user identities, credentials and document contents. Existing
application and third-party error logging are not changed by this module.
A snapshot write error is logged without failing the request. This is not
centralized tracing, production monitoring or a dependency failover system.

Run a readiness request and inspect `data/observability/metrics-<pid>.json` or
use `python -m scripts.observability_report --pid <pid>`.
