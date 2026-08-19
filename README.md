# Anteraja Wallet API

REST API for a digital wallet built with **FastAPI**, **SQLAlchemy**, and **SQLite**.

## Quick Start

```bash
# Install dependencies
pip install -r requirements.txt

# Start the server
python -m uvicorn app.main:app --reload --port 8000
```

API docs tersedia di: **http://localhost:8000/docs**  
Dashboard monitoring di: **http://localhost:8000/dashboard**

---

## API Endpoints

| Method | Endpoint | Auth | Description |
|--------|----------|------|-------------|
| POST | `/register` | ❌ | Register new user |
| POST | `/login` | ❌ | Login, get JWT token |
| POST | `/topup` | ✅ | Top-up balance |
| POST | `/pay` | ✅ | Make a payment |
| POST | `/transfer` | ✅ | Transfer (background queue) |
| GET | `/transactions` | ✅ | Transaction history |
| PUT | `/profile` | ✅ | Update profile |

> **Auth**: Gunakan token dari `/login` sebagai `Authorization: Bearer <token>`

---

## Running Tests

```bash
# Run all tests
python -m pytest tests/ -v

# Run per file
python -m pytest tests/test_auth.py -v
python -m pytest tests/test_transactions.py -v
python -m pytest tests/test_profile.py -v
```