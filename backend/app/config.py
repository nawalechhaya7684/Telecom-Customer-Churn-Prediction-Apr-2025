import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

# Put best_model.pt and model_meta.json (from training) in this folder
MODEL_DIR = Path(os.getenv("MODEL_DIR", BASE_DIR / "models"))
UPLOAD_DIR = Path(os.getenv("UPLOAD_DIR", BASE_DIR / "uploads"))
DATABASE_URL = os.getenv("DATABASE_URL", f"sqlite:///{BASE_DIR / 'waste.db'}")

MAX_UPLOAD_BYTES = int(os.getenv("MAX_UPLOAD_MB", "10")) * 1024 * 1024
TOP_K = 3

# Predictions below this confidence are flagged for manual review
REVIEW_THRESHOLD = float(os.getenv("REVIEW_THRESHOLD", "0.6"))

# "auto" picks cuda -> mps (Apple Silicon) -> cpu
DEVICE = os.getenv("DEVICE", "auto")

CORS_ORIGINS = os.getenv("CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173").split(",")
