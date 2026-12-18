from psycopg import Connection

from app.governance.identity import current_principal
from app.retrieval.models import SourceReference


def active_versions(
    conn: Connection, source_key: str | None = None
) -> dict[str, list[SourceReference]]:
    principal = current_principal.get()
    # The public ASGI application authenticates before entering this code.
    if principal is None:
        rows = conn.execute(
            """
            SELECT DISTINCT ON (source_key)
                source_key, document_id, filename, version
            FROM verity.document_versions
            WHERE (%s::text IS NULL OR source_key = %s)
            ORDER BY source_key, version DESC
            """,
            (source_key, source_key),
        ).fetchall()
    else:
        rows = conn.execute(
            """
            SELECT DISTINCT ON (v.source_key)
                v.source_key, v.document_id, v.filename, v.version
            FROM verity.document_versions v
            JOIN verity.source_owners o USING (source_key)
            JOIN verity.principals p ON p.tenant_id = o.tenant_id
            WHERE p.principal_id = %s AND p.tenant_id = %s AND p.enabled
              AND (%s::text IS NULL OR v.source_key = %s)
              AND (p.role = 'admin' OR EXISTS (
                  SELECT 1 FROM verity.source_grants g
                  WHERE g.principal_id = p.principal_id
                    AND g.tenant_id = p.tenant_id
                    AND g.source_key = v.source_key
              ))
            ORDER BY v.source_key, v.version DESC
            """,
            (principal.principal_id, principal.tenant_id, source_key, source_key),
        ).fetchall()
    active = {}
    for row in rows:
        reference = SourceReference(
            source_key=row["source_key"],
            filename=row["filename"],
            version=row["version"],
        )
        active.setdefault(row["document_id"], []).append(reference)
    return active


def load_chunks(conn: Connection, chunk_ids: list[str]) -> dict[str, dict]:
    if not chunk_ids:
        return {}
    rows = conn.execute(
        """
        SELECT chunk_id, document_id, content, locator, page, heading,
               start_offset, end_offset
        FROM verity.chunks WHERE chunk_id = ANY(%s)
        """,
        (chunk_ids,),
    ).fetchall()
    return {row["chunk_id"]: row for row in rows}
