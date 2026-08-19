"""
Profile route: PUT /profile — update user profile.
"""
from datetime import datetime, timezone

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app import models
from app.auth import get_current_user
from app.database import get_db

router = APIRouter(tags=["Profile"])


# ─── PUT /profile ─────────────────────────────────────────────────────────────

@router.put("/profile", status_code=200)
def update_profile(
    payload: dict,
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Update first_name, last_name, and address.
    phone_number is immutable (unique key) and cannot be changed.
    """
    if "first_name" in payload:
        current_user.first_name = payload["first_name"]
    if "last_name" in payload:
        current_user.last_name = payload["last_name"]
    if "address" in payload:
        current_user.address = payload["address"]

    current_user.updated_date = datetime.now(timezone.utc)
    db.commit()
    db.refresh(current_user)

    return {
        "status": "SUCCESS",
        "result": {
            "user_id":      current_user.user_id,
            "first_name":   current_user.first_name,
            "last_name":    current_user.last_name,
            "address":      current_user.address,
            "updated_date": current_user.updated_date.strftime("%Y-%m-%d %H:%M:%S"),
        },
    }
