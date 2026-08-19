"""
Application configuration settings.
"""
import os
from datetime import timedelta


# ─── Database ─────────────────────────────────────────────────────────────────
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATABASE_URL = f"sqlite:///{os.path.join(BASE_DIR, '..', 'anteraja.db')}"

# ─── JWT ──────────────────────────────────────────────────────────────────────
JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY", "supersecretkey-change-in-production")
JWT_ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 60
REFRESH_TOKEN_EXPIRE_DAYS = 7

# ─── Worker ───────────────────────────────────────────────────────────────────
WORKER_POLL_INTERVAL_SECONDS = 1   # How often the worker checks for pending tasks
TRANSFER_TIMEOUT_SECONDS = 10      # How long the API waits for a transfer task to finish
