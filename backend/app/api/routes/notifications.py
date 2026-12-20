import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user
from app.db.session import get_db
from app.models.user import User
from app.schemas.notification import NotificationListOut, NotificationOut
from app.services import notification_service

router = APIRouter()


@router.get("", response_model=NotificationListOut)
def list_notifications(
    unread_only: bool = Query(default=False),
    limit: int = Query(default=50, ge=1, le=200),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> NotificationListOut:
    """Fetch in-app notifications and unread count for the authenticated user."""
    return notification_service.list_user_notifications(
        db, current_user.id, unread_only=unread_only, limit=limit
    )


@router.patch("/{notification_id}/read", response_model=NotificationOut)
def mark_read(
    notification_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> NotificationOut:
    """Mark a single notification owned by the current user as read."""
    return notification_service.mark_notification_read(db, current_user.id, notification_id)


@router.post("/read-all")
def mark_all_read(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, int]:
    """Mark all unread notifications for the current user as read."""
    updated = notification_service.mark_all_notifications_read(db, current_user.id)
    return {"marked_read": updated}
