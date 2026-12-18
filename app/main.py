from datetime import UTC, datetime

from fastapi import FastAPI
from fastapi.responses import JSONResponse

from app.api.ask import router as ask_router
from app.api.governance import router as governance_router
from app.api.rerank import router as rerank_router
from app.api.search import router as search_router
from app.api.verified_ask import router as verified_ask_router
from app.core import health
from app.governance.middleware import GovernanceMiddleware

app = FastAPI(
    title="Verity",
    description="Enterprise Knowledge Intelligence Engine",
    version="0.1.0",
)


@app.get("/health")
def liveness():
    return {
        "status": "healthy",
        "service": "verity",
        "timestamp": datetime.now(UTC).isoformat(),
    }


@app.get("/ready")
def readiness():
    services = {
        "postgres": health.check_postgres(),
        "qdrant": health.check_qdrant(),
    }

    ready = all(services.values())

    return JSONResponse(
        status_code=200 if ready else 503,
        content={
            "status": "ready" if ready else "not_ready",
            "services": services,
        },
    )


app.include_router(search_router)

app.include_router(rerank_router)

app.include_router(ask_router)

app.include_router(verified_ask_router)


# VERITY GOVERNANCE WRAPPER
app.include_router(governance_router)
core_app = app
app = GovernanceMiddleware(core_app)
