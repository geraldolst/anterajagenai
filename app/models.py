"""
SQLAlchemy ORM models for the Anteraja Wallet API.
"""
import uuid
from datetime import datetime, timezone

from sqlalchemy import Column, String, Float, DateTime, Enum as SAEnum, ForeignKey
from sqlalchemy.orm import relationship
import enum

from app.database import Base


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _uuid() -> str:
    return str(uuid.uuid4())


# ─── Enumerations ─────────────────────────────────────────────────────────────

class TransferStatus(str, enum.Enum):
    PENDING    = "PENDING"
    PROCESSING = "PROCESSING"
    SUCCESS    = "SUCCESS"
    FAILED     = "FAILED"


# ─── Models ───────────────────────────────────────────────────────────────────

class User(Base):
    """Registered user / wallet account."""
    __tablename__ = "users"

    user_id      = Column(String, primary_key=True, default=_uuid)
    first_name   = Column(String, nullable=False)
    last_name    = Column(String, nullable=False)
    phone_number = Column(String, unique=True, nullable=False, index=True)
    address      = Column(String, nullable=True)
    pin          = Column(String, nullable=False)   # bcrypt hash
    balance      = Column(Float,  nullable=False, default=0.0)
    created_date = Column(DateTime(timezone=True), default=_now, nullable=False)
    updated_date = Column(DateTime(timezone=True), default=_now, onupdate=_now, nullable=False)

    transactions    = relationship("Transaction",  back_populates="user",     foreign_keys="Transaction.user_id")
    sent_transfers  = relationship("TransferTask", back_populates="sender",   foreign_keys="TransferTask.sender_id")
    recv_transfers  = relationship("TransferTask", back_populates="receiver", foreign_keys="TransferTask.receiver_id")


class Transaction(Base):
    """
    Unified ledger.

    Fields:
      transaction_type  — TOPUP | PAYMENT | TRANSFER
      direction         — CREDIT | DEBIT  (for the report response)
      reference_id      — For TOPUP/PAYMENT: same as transaction_id.
                          For TRANSFER: the TransferTask.transfer_id so both
                          sender and receiver share the same visible ID.
    """
    __tablename__ = "transactions"

    transaction_id   = Column(String, primary_key=True, default=_uuid)
    user_id          = Column(String, ForeignKey("users.user_id"), nullable=False)
    transaction_type = Column(String, nullable=False)   # TOPUP | PAYMENT | TRANSFER
    direction        = Column(String, nullable=False)   # CREDIT | DEBIT
    status           = Column(String, nullable=False, default="SUCCESS")
    amount           = Column(Float,  nullable=False)
    remarks          = Column(String, nullable=True, default="")
    balance_before   = Column(Float,  nullable=False)
    balance_after    = Column(Float,  nullable=False)
    # Visible ID returned to the caller (top_up_id / payment_id / transfer_id)
    reference_id     = Column(String, nullable=False, default=_uuid)
    created_date     = Column(DateTime(timezone=True), default=_now, nullable=False)

    user = relationship("User", back_populates="transactions", foreign_keys=[user_id])


class TransferTask(Base):
    """Queue table for background transfer execution."""
    __tablename__ = "transfer_tasks"

    transfer_id  = Column(String, primary_key=True, default=_uuid)
    sender_id    = Column(String, ForeignKey("users.user_id"), nullable=False)
    receiver_id  = Column(String, ForeignKey("users.user_id"), nullable=False)
    amount       = Column(Float,  nullable=False)
    remarks      = Column(String, nullable=True, default="")
    status       = Column(
        SAEnum(TransferStatus, values_callable=lambda obj: [e.value for e in obj]),
        nullable=False,
        default=TransferStatus.PENDING,
    )
    error_message  = Column(String, nullable=True)
    balance_before = Column(Float, nullable=True)
    balance_after  = Column(Float, nullable=True)
    created_date   = Column(DateTime(timezone=True), default=_now, nullable=False)
    updated_date   = Column(DateTime(timezone=True), default=_now, onupdate=_now, nullable=False)

    sender   = relationship("User", back_populates="sent_transfers", foreign_keys=[sender_id])
    receiver = relationship("User", back_populates="recv_transfers", foreign_keys=[receiver_id])
