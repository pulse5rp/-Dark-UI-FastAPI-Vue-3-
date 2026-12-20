from pathlib import Path
import os

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
DEFAULT_DB_PATH = DATA_DIR / "users.db"

DATABASE_PATH = Path(os.getenv("REGISTRATION_DB_PATH", str(DEFAULT_DB_PATH)))
FRONTEND_DIR = BASE_DIR.parent / "frontend"

CORS_ORIGINS = [
    "http://localhost:8000",
    "http://127.0.0.1:8000",
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "http://localhost:3000",
    "http://127.0.0.1:3000",
]
