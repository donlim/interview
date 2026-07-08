"""Central paths and settings. Everything lives locally under backend/."""
import os
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
DB_PATH = BACKEND_DIR / "data" / "workspace.db"
SCHEMA_PATH = BACKEND_DIR / "db" / "schema.sql"
ENV_FILE = BACKEND_DIR / ".env"
# Built frontend (npm run build). When present, the backend serves the UI at /.
FRONTEND_DIST = BACKEND_DIR.parent / "frontend" / "dist"

# Frontend dev origin, for CORS.
FRONTEND_ORIGIN = "http://localhost:5173"


def _load_env() -> None:
    """Load KEY=VALUE lines from backend/.env into os.environ (file wins).

    Tiny hand-rolled loader so we don't add a python-dotenv dependency.
    """
    if not ENV_FILE.exists():
        return
    for line in ENV_FILE.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        value = value.strip().strip('"').strip("'")
        if value:
            os.environ[key.strip()] = value


_load_env()

# Ensure the local data dir exists.
DB_PATH.parent.mkdir(parents=True, exist_ok=True)
