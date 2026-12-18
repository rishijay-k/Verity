from pathlib import Path

import psycopg

from app.core.config import DATABASE_URL
from app.ingestion.persist import persist_document

ROOT = Path("data/samples/retrieval")


def seed(name: str, content: str):
    path = ROOT / f"{name}.txt"

    path.write_text(
        content,
        encoding="utf-8",
    )

    result = persist_document(
        path,
        f"demo/retrieval/{name}",
    )

    print(name, result["status"])


def main():
    ROOT.mkdir(parents=True, exist_ok=True)

    seed(
        "supplier-agreement",
        "Fictional supplier agreement. "
        "Reference VERITYINV2049. "
        "International suppliers receive payment "
        "within 45 calendar days after approval.",
    )

    seed(
        "security-policy",
        "Fictional security policy. "
        "Employees must enable multi-factor "
        "authentication for privileged access. "
        "Access permissions are reviewed quarterly.",
    )

    seed(
        "disaster-recovery",
        "Fictional disaster recovery procedure. "
        "Database backups run every six hours. "
        "Recovery time objective is two hours.",
    )

    seed(
        "employee-travel",
        "Fictional travel policy. "
        "Employees must obtain management approval "
        "for international business travel.",
    )

    key = "demo/retrieval/cancellation-policy"

    with psycopg.connect(DATABASE_URL) as conn:
        existing = conn.execute(
            """
            SELECT 1
            FROM verity.document_versions
            WHERE source_key = %s
            LIMIT 1
            """,
            (key,),
        ).fetchone()

    if existing is None:
        seed(
            "cancellation-policy",
            "Obsolete cancellation policy. "
            "Reference LEGACY4917. "
            "Cancellation requires 90 days notice.",
        )

    seed(
        "cancellation-policy",
        "Current cancellation policy. "
        "Reference CURRENT8521. "
        "Cancellation requires 30 days notice.",
    )


if __name__ == "__main__":
    main()
