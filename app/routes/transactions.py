"""
Transaction routes: POST /topup, POST /pay, POST /transfer, GET /transactions.

All response shapes match the PDF assessment contract exactly.
"""
import time
from datetime import datetime, timezone

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app import database as db_module   # late-bound for test monkey-patching
from app import models
from app.auth import get_current_user
from app.config import TRANSFER_TIMEOUT_SECONDS
from app.database import get_db
from app.exceptions import WalletException

router = APIRouter(tags=["Transactions"])


# ─── POST /topup ──────────────────────────────────────────────────────────────

@router.post("/topup", status_code=200)
def top_up(
    payload: dict,
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Add funds to the user's wallet. Returns top_up_id and balance info."""
    amount = float(payload.get("amount", 0))
    if amount <= 0:
        raise WalletException(status_code=400, message="amount must be greater than 0")

    balance_before = current_user.balance
    balance_after  = balance_before + amount

    current_user.balance      = balance_after
    current_user.updated_date = datetime.now(timezone.utc)

    txn = models.Transaction(
        user_id          = current_user.user_id,
        transaction_type = "TOPUP",
        direction        = "CREDIT",
        status           = "SUCCESS",
        amount           = amount,
        remarks          = "",
        balance_before   = balance_before,
        balance_after    = balance_after,
    )
    # reference_id == transaction_id for TOPUP (set after commit)
    db.add(txn)
    db.flush()                  # populate transaction_id
    txn.reference_id = txn.transaction_id
    db.commit()
    db.refresh(txn)

    return {
        "status": "SUCCESS",
        "result": {
            "top_up_id":    txn.transaction_id,
            "amount_top_up": amount,
            "balance_before": balance_before,
            "balance_after":  balance_after,
            "created_date":   txn.created_date.strftime("%Y-%m-%d %H:%M:%S"),
        },
    }


# ─── POST /pay ────────────────────────────────────────────────────────────────

@router.post("/pay", status_code=200)
def payment(
    payload: dict,
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Deduct funds for a payment. Returns payment_id and balance info."""
    amount  = float(payload.get("amount", 0))
    remarks = payload.get("remarks", "")

    if amount <= 0:
        raise WalletException(status_code=400, message="amount must be greater than 0")

    if current_user.balance < amount:
        raise WalletException(status_code=400, message="Balance is not enough")

    balance_before = current_user.balance
    balance_after  = balance_before - amount

    current_user.balance      = balance_after
    current_user.updated_date = datetime.now(timezone.utc)

    txn = models.Transaction(
        user_id          = current_user.user_id,
        transaction_type = "PAYMENT",
        direction        = "DEBIT",
        status           = "SUCCESS",
        amount           = amount,
        remarks          = remarks,
        balance_before   = balance_before,
        balance_after    = balance_after,
    )
    db.add(txn)
    db.flush()
    txn.reference_id = txn.transaction_id
    db.commit()
    db.refresh(txn)

    return {
        "status": "SUCCESS",
        "result": {
            "payment_id":     txn.transaction_id,
            "amount":         amount,
            "remarks":        remarks,
            "balance_before": balance_before,
            "balance_after":  balance_after,
            "created_date":   txn.created_date.strftime("%Y-%m-%d %H:%M:%S"),
        },
    }


# ─── POST /transfer ───────────────────────────────────────────────────────────

@router.post("/transfer", status_code=200)
def transfer(
    payload: dict,
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Queue a transfer task for the background worker, then poll for the result.

    Flow:
      1. Fast upfront balance check → immediate 400 if insufficient.
      2. Validate receiver exists.
      3. Insert PENDING TransferTask row.
      4. Poll (separate DB session) until worker marks it SUCCESS/FAILED.
    """
    target_user_id = payload.get("target_user", "")
    amount         = float(payload.get("amount", 0))
    remarks        = payload.get("remarks", "")

    if amount <= 0:
        raise WalletException(status_code=400, message="amount must be greater than 0")

    db.refresh(current_user)
    if current_user.balance < amount:
        raise WalletException(status_code=400, message="Balance is not enough")

    receiver = db.get(models.User, target_user_id)
    if receiver is None:
        raise WalletException(status_code=404, message="Target user not found")

    if receiver.user_id == current_user.user_id:
        raise WalletException(status_code=400, message="Cannot transfer to yourself")

    # Enqueue
    task = models.TransferTask(
        sender_id   = current_user.user_id,
        receiver_id = receiver.user_id,
        amount      = amount,
        remarks     = remarks,
        status      = models.TransferStatus.PENDING,
    )
    db.add(task)
    db.commit()
    db.refresh(task)
    task_id = task.transfer_id

    # Poll for result using a separate session (late-bound SessionLocal)
    deadline = time.time() + TRANSFER_TIMEOUT_SECONDS
    poll_db  = db_module.SessionLocal()
    try:
        while time.time() < deadline:
            poll_db.expire_all()
            fetched: models.TransferTask = poll_db.get(models.TransferTask, task_id)
            if fetched is None:
                break
            if fetched.status == models.TransferStatus.SUCCESS:
                return {
                    "status": "SUCCESS",
                    "result": {
                        "transfer_id":    fetched.transfer_id,
                        "amount":         fetched.amount,
                        "remarks":        fetched.remarks,
                        "balance_before": fetched.balance_before,
                        "balance_after":  fetched.balance_after,
                        "created_date":   fetched.created_date.strftime("%Y-%m-%d %H:%M:%S"),
                    },
                }
            if fetched.status == models.TransferStatus.FAILED:
                raise WalletException(
                    status_code=400,
                    message=fetched.error_message or "Transfer failed",
                )
            time.sleep(0.2)
    finally:
        poll_db.close()

    raise WalletException(
        status_code=202,
        message="Transfer is being processed. Check /transactions for status.",
    )


# ─── GET /transactions ────────────────────────────────────────────────────────

@router.get("/transactions", status_code=200)
def list_transactions(
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Return all transactions for the authenticated user (most recent first).

    Each item uses the type-specific ID key:
      TOPUP    → top_up_id
      PAYMENT  → payment_id
      TRANSFER → transfer_id

    transaction_type in the response is CREDIT or DEBIT.
    """
    txns = (
        db.query(models.Transaction)
        .filter(models.Transaction.user_id == current_user.user_id)
        .order_by(models.Transaction.created_date.desc())
        .all()
    )

    result = []
    for t in txns:
        if t.transaction_type == "TOPUP":
            id_key = "top_up_id"
        elif t.transaction_type == "PAYMENT":
            id_key = "payment_id"
        else:  # TRANSFER
            id_key = "transfer_id"

        result.append({
            id_key:           t.reference_id,
            "status":         t.status,
            "user_id":        t.user_id,
            "transaction_type": t.direction,   # CREDIT or DEBIT
            "amount":         t.amount,
            "remarks":        t.remarks or "",
            "balance_before": t.balance_before,
            "balance_after":  t.balance_after,
            "created_date":   t.created_date.strftime("%Y-%m-%d %H:%M:%S"),
        })

    return {"status": "SUCCESS", "result": result}
