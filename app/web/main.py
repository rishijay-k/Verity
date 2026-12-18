from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse

from app.main import app as protected_api
from app.observability.telemetry import TelemetryMiddleware
from app.verification.intent import ANSWERABILITY_REVISION

ROOT = Path(__file__).resolve().parent / "static"
app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
HEADERS = {
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Content-Security-Policy": (
        "default-src 'none'; script-src 'self'; style-src 'self'; "
        "connect-src 'self'; base-uri 'none'; frame-ancestors 'none'; "
        "form-action 'none'"
    ),
}


@app.get("/", include_in_schema=False)
def workspace():
    return FileResponse(ROOT / "index.html", headers=HEADERS)


@app.get("/assets/workspace.js", include_in_schema=False)
def javascript():
    return FileResponse(ROOT / "workspace.js", headers=HEADERS)


@app.get("/assets/workspace.css", include_in_schema=False)
def stylesheet():
    return FileResponse(ROOT / "workspace.css", headers=HEADERS)


@app.middleware("http")
async def answerability_revision_header(request, call_next):
    response = await call_next(request)
    response.headers["X-Verity-Answerability-Revision"] = ANSWERABILITY_REVISION
    return response


# All other requests go through the existing protected API, never core_app.
app.mount("/", protected_api)


app.add_middleware(TelemetryMiddleware)
