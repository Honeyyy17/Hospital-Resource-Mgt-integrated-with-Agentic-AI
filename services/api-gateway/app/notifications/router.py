"""Notifications endpoints (patient & hospital staff)."""

from datetime import datetime, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.security import CurrentUser, get_current_user
from database.models import Notification

router = APIRouter(prefix="/notifications", tags=["notifications"])


@router.get("")
def list_notifications(
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if user.account_type == "PATIENT":
        stmt = (
            select(Notification)
            .where(Notification.recipient_id == user.account_id)
            .order_by(Notification.created_at.desc())
            .limit(50)
        )
    else:
        stmt = (
            select(Notification)
            .where(
                (Notification.recipient_id == user.account_id)
                | (Notification.recipient_type == "STAFF_BROADCAST")
            )
            .order_by(Notification.created_at.desc())
            .limit(50)
        )
    rows = db.scalars(stmt).all()
    return [
        {
            "id": str(n.id),
            "title": n.title,
            "body": n.body,
            "category": n.category,
            "read_at": n.read_at.isoformat() if n.read_at else None,
            "created_at": n.created_at.isoformat(),
        }
        for n in rows
    ]


@router.post("/{notification_id}/read")
def mark_notification_read(
    notification_id: UUID,
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    row = db.get(Notification, notification_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Notification not found")
    if row.recipient_id != user.account_id and row.recipient_type != "STAFF_BROADCAST":
        raise HTTPException(status_code=403, detail="Cannot modify another user's notification")
    row.read_at = datetime.now(timezone.utc)
    db.commit()
    return {"id": str(row.id), "read_at": row.read_at.isoformat()}
