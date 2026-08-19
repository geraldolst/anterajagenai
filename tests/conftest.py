"""
Shared pytest fixtures.

SQLite in-memory caveat: `:memory:` databases are per-connection.
Solution: use a single persistent connection for the ENTIRE test session,
bind all sessions (routes + worker) to that connection, and use
BEGIN SAVEPOINT / ROLLBACK TO SAVEPOINT for per-test isolation.
"""
import pytest
from unittest.mock import patch
from sqlalchemy import create_engine, event, text
from sqlalchemy.orm import sessionmaker
from fastapi.testclient import TestClient

# ── 1. One persistent in-memory connection for the whole test session ──────────
test_engine = create_engine(
    "sqlite+pysqlite:///:memory:",
    connect_args={"check_same_thread": False},
)

# Enable FK enforcement
@event.listens_for(test_engine, "connect")
def _pragma(dbapi_conn, _rec):
    cur = dbapi_conn.cursor()
    cur.execute("PRAGMA foreign_keys=ON")
    cur.close()

# One connection that stays open for all tests
_conn = test_engine.connect()

# ── 2. Patch app.database BEFORE importing app ─────────────────────────────────
import app.database as _db  # noqa: E402

_db.engine       = test_engine
# Sessions bound to the shared connection so route handlers see the same tables
_TestSession     = sessionmaker(autocommit=False, autoflush=False, bind=_conn)
_db.SessionLocal = _TestSession

# ── 3. Import app after patching ───────────────────────────────────────────────
from app.main import app            # noqa: E402
from app.database import Base, get_db  # noqa: E402
from app import models              # noqa: F401, E402
from app.worker import TransferWorker  # noqa: E402

# ── 4. Override get_db dependency ──────────────────────────────────────────────
def _test_get_db():
    db = _TestSession()
    try:
        yield db
    finally:
        db.close()

app.dependency_overrides[get_db] = _test_get_db

# ── 5. Create all tables once (on the shared connection) ──────────────────────
Base.metadata.create_all(bind=_conn)


# ── 6. run_worker_once helper ─────────────────────────────────────────────────
def run_worker_once():
    """Synchronously process all PENDING transfer tasks."""
    w = TransferWorker()
    w._process_pending_tasks()


# ── Fixtures ──────────────────────────────────────────────────────────────────

@pytest.fixture(autouse=True)
def reset_db():
    """
    Wrap each test in a transaction that is rolled back after the test,
    giving full isolation without recreating tables each time.
    """
    txn = _conn.begin_nested()   # SAVEPOINT
    yield
    txn.rollback()               # ROLLBACK TO SAVEPOINT → clean state
    _conn.expire_all() if hasattr(_conn, "expire_all") else None


@pytest.fixture()
def client():
    """TestClient with worker thread patched out."""
    with patch("app.worker.worker.start"), patch("app.worker.worker.stop"):
        with TestClient(app, raise_server_exceptions=True) as c:
            yield c


# ── PDF-aligned fixtures ───────────────────────────────────────────────────────

@pytest.fixture()
def registered_user(client):
    """Register 'Guntur Saputro'."""
    resp = client.post("/register", json={
        "first_name":   "Guntur",
        "last_name":    "Saputro",
        "phone_number": "0811255501",
        "address":      "Jl. Kebon Sirih No. 1",
        "pin":          "123456",
    })
    assert resp.status_code == 201, resp.text
    return resp.json()["result"]


@pytest.fixture()
def auth_headers(client, registered_user):
    resp = client.post("/login", json={"phone_number": "0811255501", "pin": "123456"})
    assert resp.status_code == 200, resp.text
    token = resp.json()["result"]["access_token"]
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture()
def topped_up_headers(client, auth_headers):
    r = client.post("/topup", json={"amount": 500000}, headers=auth_headers)
    assert r.status_code == 200, r.text
    return auth_headers


@pytest.fixture()
def second_user(client):
    resp = client.post("/register", json={
        "first_name":   "Siti",
        "last_name":    "Rahayu",
        "phone_number": "08222222222",
        "address":      "Bandung",
        "pin":          "654321",
    })
    assert resp.status_code == 201, resp.text
    return resp.json()["result"]
