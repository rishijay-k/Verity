from pathlib import Path

import psycopg

from app.core.config import DATABASE_URL


def migrate():
    root = Path(__file__).resolve().parents[1]

    migrations = sorted((root / "migrations").glob("*.sql"))

    with psycopg.connect(DATABASE_URL) as conn:
        for migration in migrations:
            conn.execute(migration.read_text())
            print(f"PASS: {migration.name}")


if __name__ == "__main__":
    migrate()
