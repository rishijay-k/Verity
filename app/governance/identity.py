import hashlib
import re
from contextvars import ContextVar
from dataclasses import dataclass

import psycopg
from psycopg.rows import dict_row

from app.core.config import DATABASE_URL


@dataclass(frozen=True, slots=True)
class Principal:
    principal_id: str
    tenant_id: str
    role: str


# None is reserved for trusted, in-process maintenance and baseline tests.
current_principal: ContextVar[Principal | None] = ContextVar(
    "verity_principal", default=None
)

KEY_PATTERN = re.compile(r"vty_[A-Za-z0-9_-]{43}")


def key_hash(key: str) -> str:
    return hashlib.sha256(key.encode("ascii")).hexdigest()


def authenticate(header: str, route: str) -> Principal | None:
    parts = header.split()
    valid = (
        len(parts) == 2
        and parts[0].lower() == "bearer"
        and KEY_PATTERN.fullmatch(parts[1]) is not None
    )
    with psycopg.connect(DATABASE_URL, row_factory=dict_row) as conn:
        row = None
        if valid:
            row = conn.execute(
                """
                SELECT principal_id, tenant_id, role
                FROM verity.principals
                WHERE key_hash = %s AND enabled
                """,
                (key_hash(parts[1]),),
            ).fetchone()
        principal = Principal(**row) if row else None
        allowed = principal is not None and (
            route != "/v1/governance/sources" or principal.role == "admin"
        )
        conn.execute(
            """
            INSERT INTO verity.security_events
                (principal_id, tenant_id, route, decision)
            VALUES (%s, %s, %s, %s)
            """,
            (
                principal.principal_id if principal else None,
                principal.tenant_id if principal else None,
                route,
                "allow" if allowed else "deny",
            ),
        )
        return principal
