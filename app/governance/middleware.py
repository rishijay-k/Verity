import anyio
import psycopg
from starlette.datastructures import Headers
from starlette.responses import JSONResponse

from app.governance.identity import authenticate, current_principal

PUBLIC = {"/health", "/ready"}
AUDITED = {
    "/v1/search",
    "/v1/search/rerank",
    "/v1/ask",
    "/v1/ask/verified",
    "/v1/governance/sources",
}


class GovernanceMiddleware:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] == "websocket":
            await send({"type": "websocket.close", "code": 1008})
            return
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        path = scope.get("path", "")
        if path in PUBLIC and scope.get("method") in {"GET", "HEAD"}:
            await self.app(scope, receive, send)
            return
        headers = Headers(scope=scope)
        values = headers.getlist("authorization")
        header = values[0] if len(values) == 1 else ""
        route = path if path in AUDITED else "other"
        try:
            principal = await anyio.to_thread.run_sync(authenticate, header, route)
        except psycopg.Error:
            response = JSONResponse({"detail": "Authorization unavailable"}, 503)
            await response(scope, receive, send)
            return
        if principal is None:
            response = JSONResponse(
                {"detail": "Authentication required"},
                401,
                headers={"WWW-Authenticate": "Bearer"},
            )
            await response(scope, receive, send)
            return
        if path == "/v1/governance/sources" and principal.role != "admin":
            response = JSONResponse({"detail": "Forbidden"}, 403)
            await response(scope, receive, send)
            return
        token = current_principal.set(principal)
        try:
            await self.app(scope, receive, send)
        finally:
            current_principal.reset(token)
