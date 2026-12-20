import uuid
from datetime import date, datetime, time
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.models.enums import EventStatus


class EventRequirementInput(BaseModel):
    category_id: uuid.UUID
    allocated_budget: Decimal | None = Field(default=None, gt=0)
    priority_weight: Decimal = Field(default=Decimal("1.000"), ge=0, le=1)
    notes: str | None = Field(default=None, max_length=500)


class EventRequirementOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    event_id: uuid.UUID
    category_id: uuid.UUID
    category_name: str | None = None
    category_slug: str | None = None
    allocated_budget: Decimal | None = None
    priority_weight: Decimal
    notes: str | None = None
    created_at: datetime


class EventCreateRequest(BaseModel):
    event_name: str = Field(..., min_length=2, max_length=200)
    event_type: str | None = Field(default=None, max_length=100)
    event_date: date
    start_time: time | None = None
    end_time: time | None = None
    location: str = Field(..., min_length=2, max_length=255)
    city: str | None = Field(default=None, max_length=100)
    state: str | None = Field(default=None, max_length=100)
    country: str | None = Field(default="India", max_length=100)
    guest_count: int = Field(..., gt=0, le=100000)
    total_budget: Decimal = Field(..., gt=0)
    additional_requirements: str | None = Field(default=None, max_length=2000)
    planning_preferences: dict[str, Any] = Field(default_factory=dict)
    required_categories: list[EventRequirementInput] = Field(..., min_length=1)

    @field_validator("event_name", "location")
    @classmethod
    def strip_required(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("Field must contain at least 2 non-space characters.")
        return cleaned

    @field_validator("event_date")
    @classmethod
    def validate_future_or_today(cls, value: date) -> date:
        if value < date.today():
            raise ValueError("event_date cannot be in the past.")
        return value

    @model_validator(mode="after")
    def validate_event_constraints(self):
        if self.start_time and self.end_time and self.start_time >= self.end_time:
            raise ValueError("start_time must be earlier than end_time.")
        seen: set[uuid.UUID] = set()
        for req in self.required_categories:
            if req.category_id in seen:
                raise ValueError("Duplicate category_id in required_categories.")
            seen.add(req.category_id)
        return self


class EventUpdateRequest(BaseModel):
    event_name: str | None = Field(default=None, min_length=2, max_length=200)
    event_type: str | None = Field(default=None, max_length=100)
    event_date: date | None = None
    start_time: time | None = None
    end_time: time | None = None
    location: str | None = Field(default=None, min_length=2, max_length=255)
    city: str | None = Field(default=None, max_length=100)
    state: str | None = Field(default=None, max_length=100)
    country: str | None = Field(default=None, max_length=100)
    guest_count: int | None = Field(default=None, gt=0, le=100000)
    total_budget: Decimal | None = Field(default=None, gt=0)
    additional_requirements: str | None = Field(default=None, max_length=2000)
    planning_preferences: dict[str, Any] | None = None
    status: EventStatus | None = None
    required_categories: list[EventRequirementInput] | None = Field(default=None, min_length=1)

    @field_validator("event_date")
    @classmethod
    def validate_event_date(cls, value: date | None) -> date | None:
        if value is not None and value < date.today():
            raise ValueError("event_date cannot be in the past.")
        return value


class EventRequirementsUpdateRequest(BaseModel):
    required_categories: list[EventRequirementInput] = Field(..., min_length=1)

    @model_validator(mode="after")
    def no_duplicates(self):
        seen: set[uuid.UUID] = set()
        for req in self.required_categories:
            if req.category_id in seen:
                raise ValueError("Duplicate category_id in required_categories.")
            seen.add(req.category_id)
        return self


class EventOut(BaseModel):
    id: uuid.UUID
    customer_profile_id: uuid.UUID
    event_name: str
    event_type: str | None = None
    event_date: date
    start_time: time | None = None
    end_time: time | None = None
    location: str
    city: str | None = None
    state: str | None = None
    country: str | None = None
    guest_count: int
    total_budget: Decimal
    additional_requirements: str | None = None
    planning_preferences: dict[str, Any] = Field(default_factory=dict)
    status: EventStatus
    requirements: list[EventRequirementOut] = Field(default_factory=list)
    optimization_runs_count: int = 0
    created_at: datetime
    updated_at: datetime
