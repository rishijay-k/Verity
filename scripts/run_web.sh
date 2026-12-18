#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
source .venv/bin/activate
exec python -m uvicorn app.web.main:app --host 127.0.0.1 --port 18080 --no-access-log
