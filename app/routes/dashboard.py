"""
Dashboard route — background process monitoring UI.
"""
from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session
from sqlalchemy import func

from app import models
from app.database import SessionLocal

import os

router = APIRouter(tags=["Dashboard"])

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
templates = Jinja2Templates(directory=os.path.join(BASE_DIR, "templates"))


def _get_stats() -> dict:
    db: Session = SessionLocal()
    try:
        total = db.query(func.count(models.TransferTask.transfer_id)).scalar() or 0
        pending = db.query(func.count(models.TransferTask.transfer_id)).filter(
            models.TransferTask.status == models.TransferStatus.PENDING
        ).scalar() or 0
        processing = db.query(func.count(models.TransferTask.transfer_id)).filter(
            models.TransferTask.status == models.TransferStatus.PROCESSING
        ).scalar() or 0
        success = db.query(func.count(models.TransferTask.transfer_id)).filter(
            models.TransferTask.status == models.TransferStatus.SUCCESS
        ).scalar() or 0
        failed = db.query(func.count(models.TransferTask.transfer_id)).filter(
            models.TransferTask.status == models.TransferStatus.FAILED
        ).scalar() or 0

        recent_tasks = (
            db.query(models.TransferTask)
            .order_by(models.TransferTask.created_date.desc())
            .limit(20)
            .all()
        )

        tasks_list = []
        for t in recent_tasks:
            sender = db.get(models.User, t.sender_id)
            receiver = db.get(models.User, t.receiver_id)
            tasks_list.append({
                "transfer_id": t.transfer_id[:8] + "…",
                "sender": f"{sender.first_name} {sender.last_name}" if sender else t.sender_id[:8],
                "receiver": f"{receiver.first_name} {receiver.last_name}" if receiver else t.receiver_id[:8],
                "amount": t.amount,
                "status": t.status.value if hasattr(t.status, 'value') else t.status,
                "remarks": t.remarks or "-",
                "error": t.error_message or "-",
                "created_date": t.created_date.strftime("%Y-%m-%d %H:%M:%S") if t.created_date else "-",
            })

        return {
            "total": total,
            "pending": pending,
            "processing": processing,
            "success": success,
            "failed": failed,
            "tasks": tasks_list,
        }
    finally:
        db.close()


@router.get("/dashboard", response_class=HTMLResponse)
def dashboard(request: Request):
    """Render the background task monitoring dashboard."""
    stats = _get_stats()
    return templates.TemplateResponse(
        "dashboard.html",
        {"request": request, **stats},
    )


@router.get("/api/dashboard/stats")
def dashboard_stats():
    """JSON endpoint polled by the dashboard UI for live updates."""
    return _get_stats()
