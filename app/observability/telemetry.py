"""Bounded, local-only HTTP telemetry. Never inspect request or response bodies."""

import json
import logging
import os
import tempfile
import threading
import time
import uuid
from pathlib import Path

import anyio
from starlette.datastructures import MutableHeaders

ROUTES = frozenset(
    {
        "/",
        "/health",
        "/ready",
        "/assets/workspace.js",
        "/assets/workspace.css",
        "/v1/search",
        "/v1/search/rerank",
        "/v1/ask",
        "/v1/ask/verified",
        "/v1/governance/sources",
    }
)
METHODS = frozenset({"GET", "POST", "HEAD", "OPTIONS", "PUT", "DELETE", "PATCH"})
BUCKETS = (10, 50, 100, 250, 500, 1000, 2500, 5000, 10000, 30000)
REVISION = "observability-v1-local"
ROOT = Path(__file__).resolve().parents[2]
LOG = logging.getLogger("uvicorn.error")


class Metrics:
    def __init__(self, path: Path):
        self.path = path
        self.lock = threading.Lock()
        self.started = time.time()
        self.active = 0
        self.rows = {}
        self.readiness = None

    def begin(self):
        with self.lock:
            self.active += 1

    def finish(self, route, method, status, elapsed_ms):
        route = route if route in ROUTES else "other"
        method = method if method in METHODS else "other"
        status = status if 100 <= status <= 599 else 500
        elapsed_ms = max(0.0, elapsed_ms)
        with self.lock:
            self.active -= 1
            key = (route, method, status // 100)
            row = self.rows.setdefault(
                key,
                {
                    "count": 0,
                    "sum_ms": 0.0,
                    "max_ms": 0.0,
                    "buckets": [0] * (len(BUCKETS) + 1),
                },
            )
            row["count"] += 1
            row["sum_ms"] += elapsed_ms
            row["max_ms"] = max(row["max_ms"], elapsed_ms)
            idx = next(
                (i for i, b in enumerate(BUCKETS) if elapsed_ms <= b), len(BUCKETS)
            )
            row["buckets"][idx] += 1
            if route == "/ready" and method == "GET":
                self.readiness = {"http_status": status, "checked_at": time.time()}
            try:
                self._persist()
            except OSError:
                # Telemetry failure must not turn a valid answer into an error.
                LOG.warning("verity.telemetry snapshot_write_failed")

    def _persist(self):
        payload = {
            "revision": REVISION,
            "pid": os.getpid(),
            "started_at": self.started,
            "updated_at": time.time(),
            "in_flight": self.active,
            "last_readiness": self.readiness,
            "bucket_upper_ms": [*BUCKETS, None],
            "requests": [
                {"route": r, "method": m, "status_class": f"{s}xx", **v}
                for (r, m, s), v in sorted(self.rows.items())
            ],
        }
        self.path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        fd, name = tempfile.mkstemp(dir=self.path.parent, prefix=".metrics-")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as stream:
                json.dump(payload, stream, separators=(",", ":"))
            os.replace(name, self.path)
        finally:
            if os.path.exists(name):
                os.unlink(name)


class TelemetryMiddleware:
    def __init__(self, app, metrics=None):
        self.app = app
        self.metrics = (
            metrics
            if metrics is not None
            else Metrics(
                ROOT / "data" / "observability" / f"metrics-{os.getpid()}.json"
            )
        )

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        route = scope.get("path", "")
        route = route if route in ROUTES else "other"
        method = scope.get("method", "")
        method = method if method in METHODS else "other"
        request_id = uuid.uuid4().hex
        started = time.perf_counter()
        status = 500
        self.metrics.begin()

        async def traced_send(message):
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
                headers = MutableHeaders(scope=message)
                headers["X-Verity-Request-ID"] = request_id
                headers["X-Verity-Observability-Revision"] = REVISION
            await send(message)

        try:
            await self.app(scope, receive, traced_send)
        except BaseException:
            status = 500
            raise
        finally:
            elapsed = (time.perf_counter() - started) * 1000
            with anyio.CancelScope(shield=True):
                await anyio.to_thread.run_sync(
                    self.metrics.finish, route, method, status, elapsed
                )
            LOG.info(
                "verity.request id=%s route=%s method=%s status=%d ms=%.1f",
                request_id,
                route,
                method,
                status,
                elapsed,
            )
