import uuid
from datetime import datetime, timezone

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.enums import AccountStatus, NotificationType, UserRole
from app.models.notification import Notification
from app.models.user import User
from app.schemas.notification import NotificationListOut, NotificationOut


def create_notification(
    db: Session,
    *,
    user_id: uuid.UUID,
    notification_type: NotificationType,
    title: str,
    message: str,
    related_entity_type: str | None = None,
    related_entity_id: uuid.UUID | None = None,
    link_path: str | None = None,
    commit: bool = False,
) -> Notification:
    notif = Notification(
        user_id=user_id,
        notification_type=notification_type,
        title=title[:180],
        message=message,
        is_read=False,
        related_entity_type=related_entity_type,
        related_entity_id=related_entity_id,
        link_path=link_path,
    )
    db.add(notif)
    if commit:
        db.commit()
        db.refresh(notif)
    return notif


def notify_admins(
    db: Session,
    *,
    notification_type: NotificationType,
    title: str,
    message: str,
    related_entity_type: str | None = None,
    related_entity_id: uuid.UUID | None = None,
    link_path: str | None = None,
) -> None:
    admin_ids = (
        db.execute(
            select(User.id).where(
                User.role == UserRole.ADMIN,
                User.account_status == AccountStatus.ACTIVE,
            )
        )
        .scalars()
        .all()
    )
    for admin_id in admin_ids:
        create_notification(
            db,
            user_id=admin_id,
            notification_type=notification_type,
            title=title,
            message=message,
            related_entity_type=related_entity_type,
            related_entity_id=related_entity_id,
            link_path=link_path,
            commit=False,
        )


def list_user_notifications(
    db: Session, user_id: uuid.UUID, *, unread_only: bool = False, limit: int = 50
) -> NotificationListOut:
    stmt = select(Notification).where(Notification.user_id == user_id)
    if unread_only:
        stmt = stmt.where(Notification.is_read.is_(False))
    stmt = stmt.order_by(Notification.created_at.desc()).limit(limit)
    rows = db.execute(stmt).scalars().all()

    unread_count = db.execute(
        select(func.count(Notification.id)).where(
            Notification.user_id == user_id,
            Notification.is_read.is_(False),
        )
    ).scalar_one()
    total = db.execute(
        select(func.count(Notification.id)).where(Notification.user_id == user_id)
    ).scalar_one()

    return NotificationListOut(
        unread_count=unread_count,
        total=total,
        items=[NotificationOut.model_validate(r) for r in rows],
    )


def mark_notification_read(
    db: Session, user_id: uuid.UUID, notification_id: uuid.UUID
) -> NotificationOut:
    notif = db.execute(
        select(Notification).where(
            Notification.id == notification_id,
            Notification.user_id == user_id,
        )
    ).scalar_one_or_none()
    if notif is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Notification not found.",
        )
    if not notif.is_read:
        notif.is_read = True
        notif.read_at = datetime.now(timezone.utc)
        db.commit()
        db.refresh(notif)
    return NotificationOut.model_validate(notif)


def mark_all_notifications_read(db: Session, user_id: uuid.UUID) -> int:
    unread = (
        db.execute(
            select(Notification).where(
                Notification.user_id == user_id,
                Notification.is_read.is_(False),
            )
        )
        .scalars()
        .all()
    )
    now = datetime.now(timezone.utc)
    for notif in unread:
        notif.is_read = True
        notif.read_at = now
    db.commit()
    return len(unread)
