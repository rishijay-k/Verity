import httpx
import psycopg

from app.core.config import DATABASE_URL, QDRANT_URL


def check_postgres() -> bool:
    try:
        with psycopg.connect(
            DATABASE_URL,
            connect_timeout=3,
        ) as connection:
            result = connection.execute("SELECT 1").fetchone()
            return result == (1,)
    except (psycopg.Error, ValueError):
        return False


def check_qdrant() -> bool:
    try:
        response = httpx.get(
            f"{QDRANT_URL}/readyz",
            timeout=3,
        )
        return response.status_code == 200
    except httpx.HTTPError:
        return False
