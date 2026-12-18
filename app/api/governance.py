import psycopg
from fastapi import APIRouter, HTTPException
from psycopg.rows import dict_row

from app.core.config import DATABASE_URL
from app.governance.identity import current_principal

router = APIRouter(prefix="/v1/governance", tags=["Governance"])


@router.get("/sources")
def list_sources():
    principal = current_principal.get()
    if principal is None or principal.role != "admin":
        raise HTTPException(403, "Forbidden")
    with psycopg.connect(DATABASE_URL, row_factory=dict_row) as conn:
        rows = conn.execute(
            """
            SELECT o.source_key
            FROM verity.source_owners o
            JOIN verity.principals p USING (tenant_id)
            WHERE p.principal_id = %s AND p.tenant_id = %s
              AND p.enabled AND p.role = 'admin'
            ORDER BY o.source_key
            """,
            (principal.principal_id, principal.tenant_id),
        ).fetchall()
    return {"sources": [row["source_key"] for row in rows]}
