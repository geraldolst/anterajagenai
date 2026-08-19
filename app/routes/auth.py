"""
Authentication routes: POST /register and POST /login.
"""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app import models
from app.auth import hash_pin, verify_pin, create_access_token, create_refresh_token
from app.database import get_db
from app.exceptions import WalletException

router = APIRouter(tags=["Authentication"])


# ─── POST /register ───────────────────────────────────────────────────────────

@router.post("/register", status_code=201)
def register(payload: dict, db: Session = Depends(get_db)):
    """
    Register a new user.
    phone_number must be unique; user_id is a UUID.
    """
    # Validate required fields
    required = ["first_name", "last_name", "phone_number", "pin"]
    for field in required:
        if not payload.get(field):
            raise WalletException(status_code=400, message=f"{field} is required")

    existing = db.query(models.User).filter(
        models.User.phone_number == payload["phone_number"]
    ).first()
    if existing:
        raise WalletException(status_code=400, message="Phone Number already registered")

    user = models.User(
        first_name   = payload["first_name"],
        last_name    = payload["last_name"],
        phone_number = payload["phone_number"],
        address      = payload.get("address"),
        pin          = hash_pin(payload["pin"]),
        balance      = 0.0,
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    return {
        "status": "SUCCESS",
        "result": {
            "user_id":      user.user_id,
            "first_name":   user.first_name,
            "last_name":    user.last_name,
            "phone_number": user.phone_number,
            "address":      user.address,
            "created_date": user.created_date.strftime("%Y-%m-%d %H:%M:%S"),
        },
    }


# ─── POST /login ──────────────────────────────────────────────────────────────

@router.post("/login", status_code=200)
def login(payload: dict, db: Session = Depends(get_db)):
    """
    Authenticate with phone_number + PIN.
    Returns access_token and refresh_token (JWT).
    """
    user = db.query(models.User).filter(
        models.User.phone_number == payload.get("phone_number", "")
    ).first()

    if user is None or not verify_pin(str(payload.get("pin", "")), user.pin):
        raise WalletException(
            status_code=401,
            message="Phone number and pin doesn't match",
        )

    return {
        "status": "SUCCESS",
        "result": {
            "access_token":  create_access_token(user.user_id),
            "refresh_token": create_refresh_token(user.user_id),
        },
    }
