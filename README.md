# Anteraja Wallet API

REST API for a digital wallet application built with **FastAPI**, **SQLAlchemy**, and **Alembic**.  
Submitted for the **Maxy Academy FullStack Assessment**.

---

## Tech Stack

| Layer | Technology |
|---|---|
| Framework | FastAPI 0.141+ |
| ORM | SQLAlchemy 2.0 |
| Migrations | Alembic |
| Database | SQLite (WAL mode) |
| Auth | JWT (PyJWT) + bcrypt PIN hashing |
| Background Queue | Custom daemon thread worker |
| Testing | pytest + httpx TestClient |
| Dashboard | Jinja2 + Vanilla JS (dark UI) |

---

## Project Structure

```
anterajagenai/
├── app/
│   ├── main.py           # FastAPI entry point, lifespan, routers
│   ├── config.py         # Centralized configuration
│   ├── database.py       # SQLAlchemy engine + session factory
│   ├── models.py         # ORM models: User, Transaction, TransferTask
│   ├── schemas.py        # Pydantic request/response schemas
│   ├── auth.py           # PIN hashing, JWT utilities, get_current_user
│   ├── worker.py         # Background transfer queue worker thread
│   ├── routes/
│   │   ├── auth.py       # POST /register, POST /login
│   │   ├── profile.py    # PUT /profile
│   │   ├── transactions.py # POST /topup, POST /pay, POST /transfer, GET /transactions
│   │   └── dashboard.py  # GET /dashboard, GET /api/dashboard/stats
│   └── templates/
│       └── dashboard.html  # Background task monitoring UI
├── alembic/              # Database migration scripts
├── tests/
│   ├── conftest.py       # Shared fixtures (in-memory test DB)
│   ├── test_auth.py      # Register + Login tests
│   ├── test_transactions.py # TopUp + Payment + Transfer + Report tests
│   └── test_profile.py   # Update Profile tests
├── requirements.txt
└── README.md
```

---

## Setup & Installation

```powershell
# 1. Clone the repository
git clone <repo-url>
cd anterajagenai

# 2. Install dependencies
pip install -r requirements.txt

# 3. Run database migrations
python -m alembic upgrade head

# 4. Start the development server
python -m uvicorn app.main:app --reload --port 8000
```

---

## API Endpoints

| Method | Endpoint | Auth | Description |
|--------|----------|------|-------------|
| POST | `/register` | ❌ | Register new user |
| POST | `/login` | ❌ | Login, get JWT tokens |
| POST | `/topup` | ✅ | Add balance |
| POST | `/pay` | ✅ | Make a payment |
| POST | `/transfer` | ✅ | Transfer to another user (background queue) |
| GET | `/transactions` | ✅ | List all transactions |
| PUT | `/profile` | ✅ | Update profile |
| GET | `/dashboard` | ❌ | Background task monitoring UI |
| GET | `/docs` | ❌ | Swagger UI |

---

## Running Tests

```powershell
# Run all tests with verbose output
python -m pytest tests/ -v

# Run specific test file
python -m pytest tests/test_auth.py -v
python -m pytest tests/test_transactions.py -v
python -m pytest tests/test_profile.py -v
```

---

## Architecture Notes

### Background Transfer Queue
The `POST /transfer` endpoint does **not** process the transfer synchronously.
Instead it:
1. Validates the sender's balance upfront.
2. Inserts a `PENDING` row into the `transfer_tasks` table.
3. Polls the task status until the background worker marks it `SUCCESS` or `FAILED`.
4. Returns the final `balance_before` / `balance_after` from the task record.

The **worker** (`app/worker.py`) is a daemon thread that polls the database every second, processes each pending task in an atomic transaction, and updates the task status.

### Database
SQLite is used with **WAL (Write-Ahead Logging)** mode enabled, which allows concurrent reads and writes from both the API server and the background worker thread without blocking.

### Security
- PINs are hashed with **bcrypt** via passlib and never stored in plaintext.
- JWT access tokens expire in **60 minutes**; refresh tokens in **7 days**.