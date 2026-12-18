import argparse
import json
from pathlib import Path

import psycopg

from app.core.config import DATABASE_URL
from app.ingestion.repository import store_document
from app.ingestion.service import ingest_document


def persist_document(
    path: str | Path,
    source_key: str | None = None,
) -> dict:

    path = Path(path)

    document, chunks = ingest_document(path)

    key = source_key if source_key is not None else str(path.resolve())

    with psycopg.connect(DATABASE_URL) as conn:
        return store_document(
            conn,
            document,
            chunks,
            key,
        )


def main():
    parser = argparse.ArgumentParser(description="Verity document ingestion")

    parser.add_argument("path")
    parser.add_argument("--source-key")

    args = parser.parse_args()

    result = persist_document(
        args.path,
        args.source_key,
    )

    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
