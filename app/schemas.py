"""
Pydantic request / response schemas.
"""
from datetime import datetime
from typing import List, Optional
from pydantic import BaseModel, field_validator, ConfigDict


# ─── Auth ─────────────────────────────────────────────────────────────────────

class RegisterRequest(BaseModel):
    first_name: str
    last_name: str
    phone_number: str
    address: Optional[str] = None
    pin: str


class RegisterResponse(BaseModel):
    status: str = "SUCCESS"
    result: dict


class LoginRequest(BaseModel):
    phone_number: str
    pin: str


class LoginResponse(BaseModel):
    status: str = "SUCCESS"
    result: dict


# ─── Profile ──────────────────────────────────────────────────────────────────

class UpdateProfileRequest(BaseModel):
    first_name: str
    last_name: str
    address: Optional[str] = None


class UserOut(BaseModel):
    user_id: str
    first_name: str
    last_name: str
    phone_number: str
    address: Optional[str]
    balance: float
    created_date: datetime
    updated_date: datetime

    model_config = ConfigDict(from_attributes=True)


# ─── Top Up ───────────────────────────────────────────────────────────────────

class TopUpRequest(BaseModel):
    amount: float

    @field_validator("amount")
    @classmethod
    def amount_must_be_positive(cls, v: float) -> float:
        if v <= 0:
            raise ValueError("amount must be greater than 0")
        return v


class TopUpResponse(BaseModel):
    status: str = "SUCCESS"
    result: dict


# ─── Payment ──────────────────────────────────────────────────────────────────

class PaymentRequest(BaseModel):
    amount: float
    remarks: str

    @field_validator("amount")
    @classmethod
    def amount_must_be_positive(cls, v: float) -> float:
        if v <= 0:
            raise ValueError("amount must be greater than 0")
        return v


class PaymentResponse(BaseModel):
    status: str = "SUCCESS"
    result: dict


# ─── Transfer ─────────────────────────────────────────────────────────────────

class TransferRequest(BaseModel):
    target_user: str      # UUID of receiver
    amount: float
    remarks: str

    @field_validator("amount")
    @classmethod
    def amount_must_be_positive(cls, v: float) -> float:
        if v <= 0:
            raise ValueError("amount must be greater than 0")
        return v


class TransferResponse(BaseModel):
    status: str = "SUCCESS"
    result: dict


# ─── Transactions ─────────────────────────────────────────────────────────────

class TransactionOut(BaseModel):
    transaction_id: str
    transaction_type: str
    status: str
    amount: float
    remarks: Optional[str]
    balance_before: float
    balance_after: float
    created_date: datetime

    model_config = ConfigDict(from_attributes=True)


class TransactionListResponse(BaseModel):
    status: str = "SUCCESS"
    result: List[TransactionOut]
