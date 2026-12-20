import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.models.enums import NotificationType


class NotificationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    user_id: uuid.UUID
    notification_type: NotificationType
    title: str
    message: str
    is_read: bool
    read_at: datetime | None = None
    related_entity_type: str | None = None
    related_entity_id: uuid.UUID | None = None
    link_path: str | None = None
    created_at: datetime


class NotificationListOut(BaseModel):
    unread_count: int
    total: int
    items: list[NotificationOut]
