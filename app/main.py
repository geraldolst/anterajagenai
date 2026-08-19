"""
FastAPI application entry point.

- Registers all routers.
- Configures CORS middleware.
- Starts / stops the background transfer worker via the lifespan context.
- Registers the custom WalletException handler so errors return {"message": "..."}.
- Creates all DB tables on startup (no Alembic needed for local dev).
"""
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app import database as db_module   # late-bound so monkey-patching works in tests
from app import models
from app.exceptions import WalletException, wallet_exception_handler
from app.routes import auth, profile, transactions, dashboard
from app.worker import worker as transfer_worker

# ─── Logging ──────────────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("anteraja")


# ─── Lifespan ─────────────────────────────────────────────────────────────────
@asynccontextmanager
async def lifespan(app: FastAPI):
    # Create tables using whichever engine is currently active
    # (the test suite monkey-patches db_module.engine to an in-memory DB)
    models.Base.metadata.create_all(bind=db_module.engine)
    transfer_worker.start()
    logger.info("Anteraja API started ✔")
    yield
    transfer_worker.stop()
    logger.info("Anteraja API shut down ✔")


# ─── App ──────────────────────────────────────────────────────────────────────
app = FastAPI(
    title="Anteraja Wallet API",
    description="REST API for the Anteraja digital wallet — Maxy Academy FullStack Assessment.",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)

# ─── Custom exception handler ─────────────────────────────────────────────────
app.add_exception_handler(WalletException, wallet_exception_handler)

# ─── CORS ─────────────────────────────────────────────────────────────────────
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ─── Routers ──────────────────────────────────────────────────────────────────
app.include_router(auth.router)
app.include_router(profile.router)
app.include_router(transactions.router)
app.include_router(dashboard.router)


# ─── Health check ─────────────────────────────────────────────────────────────
@app.get("/", tags=["Health"])
def root():
    return {"message": "Anteraja Wallet API is running 🚀", "version": "1.0.0"}
