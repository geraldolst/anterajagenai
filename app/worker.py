"""
Background Transfer Queue Worker.

Polls the `transfer_tasks` table for PENDING tasks and executes them
atomically: debit sender, credit receiver, log both Transaction records,
then mark the task SUCCESS or FAILED.
"""
import logging
import threading
import time
from datetime import datetime, timezone

from app import database as db_module   # late-bound → works with test monkey-patching
from app import models

logger = logging.getLogger("anteraja.worker")


class TransferWorker:
    """Daemon thread that drains the transfer task queue."""

    def __init__(self) -> None:
        self._stop_event = threading.Event()
        self._thread = threading.Thread(target=self._run, daemon=True, name="transfer-worker")

    # ── Lifecycle ─────────────────────────────────────────────────────────────

    def start(self) -> None:
        logger.info("Transfer worker starting …")
        self._thread.start()

    def stop(self) -> None:
        logger.info("Transfer worker stopping …")
        self._stop_event.set()
        self._thread.join(timeout=5)

    # ── Main loop ─────────────────────────────────────────────────────────────

    def _run(self) -> None:
        from app.config import WORKER_POLL_INTERVAL_SECONDS
        while not self._stop_event.is_set():
            try:
                self._process_pending_tasks()
            except Exception:
                logger.exception("Unexpected error in worker loop")
            self._stop_event.wait(WORKER_POLL_INTERVAL_SECONDS)

    def _process_pending_tasks(self) -> None:
        db = db_module.SessionLocal()
        try:
            pending = (
                db.query(models.TransferTask)
                .filter(models.TransferTask.status == models.TransferStatus.PENDING)
                .all()
            )
            for task in pending:
                self._execute_transfer(db, task)
        finally:
            db.close()

    # ── Transfer execution ────────────────────────────────────────────────────

    def _execute_transfer(self, db, task: models.TransferTask) -> None:
        """Execute one transfer atomically."""
        try:
            task.status = models.TransferStatus.PROCESSING
            task.updated_date = datetime.now(timezone.utc)
            db.commit()

            sender: models.User = db.get(models.User, task.sender_id)
            receiver: models.User = db.get(models.User, task.receiver_id)

            if sender is None or receiver is None:
                raise ValueError("Sender or receiver not found")
            if sender.balance < task.amount:
                raise ValueError("Balance is not enough")

            bal_before = sender.balance
            bal_after  = sender.balance - task.amount

            # Debit sender
            sender.balance = bal_after
            sender.updated_date = datetime.now(timezone.utc)
            db.add(models.Transaction(
                user_id          = sender.user_id,
                transaction_type = "TRANSFER",
                direction        = "DEBIT",
                status           = "SUCCESS",
                amount           = task.amount,
                remarks          = task.remarks or "",
                balance_before   = bal_before,
                balance_after    = bal_after,
                reference_id     = task.transfer_id,   # shared visible ID
            ))

            # Credit receiver
            recv_before = receiver.balance
            receiver.balance += task.amount
            receiver.updated_date = datetime.now(timezone.utc)
            db.add(models.Transaction(
                user_id          = receiver.user_id,
                transaction_type = "TRANSFER",
                direction        = "CREDIT",
                status           = "SUCCESS",
                amount           = task.amount,
                remarks          = task.remarks or "",
                balance_before   = recv_before,
                balance_after    = receiver.balance,
                reference_id     = task.transfer_id,
            ))

            task.status        = models.TransferStatus.SUCCESS
            task.balance_before = bal_before
            task.balance_after  = bal_after
            task.updated_date  = datetime.now(timezone.utc)
            db.commit()
            logger.info("Transfer %s ✔", task.transfer_id)

        except Exception as exc:
            db.rollback()
            task.status        = models.TransferStatus.FAILED
            task.error_message = str(exc)
            task.updated_date  = datetime.now(timezone.utc)
            try:
                db.commit()
            except Exception:
                db.rollback()
            logger.error("Transfer %s failed: %s", task.transfer_id, exc)


# ── Module-level singleton used by main.py ────────────────────────────────────
worker = TransferWorker()
