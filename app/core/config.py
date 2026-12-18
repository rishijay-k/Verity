import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]

load_dotenv(ROOT / ".env")

DATABASE_URL = os.getenv("DATABASE_URL", "")
QDRANT_URL = os.getenv(
    "QDRANT_URL",
    "http://127.0.0.1:16333",
)
