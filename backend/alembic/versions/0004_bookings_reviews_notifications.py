"""Add bookings, booking_items, reviews, review_moderation_logs, and notifications tables.

Revision ID: 0004_bookings_reviews_notif
Revises: 0003_events_trust_compat_ga
Create Date: 2026-12-18 21:42:00

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0004_bookings_reviews_notif"
down_revision: Union[str, Sequence[str], None] = "0003_events_trust_compat_ga"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    booking_type_enum = sa.Enum("individual", "bundle", name="booking_type")
    booking_status_enum = sa.Enum(
        "pending",
        "partially_accepted",
        "confirmed",
        "rejected",
        "completed",
        "cancelled",
        name="booking_status",
    )
    booking_item_status_enum = sa.Enum(
        "pending",
        "accepted",
        "rejected",
        "completed",
        "cancelled",
        name="booking_item_status",
    )
    review_mod_enum = sa.Enum("published", "flagged", "hidden", name="review_moderation_status")
    notif_type_enum = sa.Enum(
        "registration", "verification", "booking", "review", "system", name="notification_type"
    )

    op.create_table(
        "bookings",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("customer_profile_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("event_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("bundle_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("booking_type", booking_type_enum, nullable=False),
        sa.Column("event_date", sa.Date(), nullable=False),
        sa.Column("start_time", sa.Time(), nullable=False),
        sa.Column("end_time", sa.Time(), nullable=False),
        sa.Column("event_location", sa.String(length=255), nullable=False),
        sa.Column("guest_count", sa.Integer(), nullable=False),
        sa.Column("total_amount", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("status", booking_status_enum, server_default="pending", nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("cancellation_reason", sa.Text(), nullable=True),
        sa.Column("cancelled_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["bundle_id"], ["optimization_bundles.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["customer_profile_id"], ["customer_profiles.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["event_id"], ["events.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_bookings_customer_profile_id", "bookings", ["customer_profile_id"], unique=False)
    op.create_index("ix_bookings_event_id", "bookings", ["event_id"], unique=False)
    op.create_index("ix_bookings_bundle_id", "bookings", ["bundle_id"], unique=False)
    op.create_index("ix_bookings_event_date", "bookings", ["event_date"], unique=False)
    op.create_index("ix_bookings_status", "bookings", ["status"], unique=False)

    op.create_table(
        "booking_items",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("booking_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("vendor_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("category_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("offering_type", sa.String(length=20), nullable=False),
        sa.Column("offering_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("offering_title", sa.String(length=160), nullable=False),
        sa.Column("unit_price", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("pricing_unit", sa.String(length=30), nullable=False),
        sa.Column("agreed_price", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("service_date", sa.Date(), nullable=False),
        sa.Column("start_time", sa.Time(), nullable=False),
        sa.Column("end_time", sa.Time(), nullable=False),
        sa.Column("item_status", booking_item_status_enum, server_default="pending", nullable=False),
        sa.Column("vendor_response_notes", sa.Text(), nullable=True),
        sa.Column("responded_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["booking_id"], ["bookings.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["category_id"], ["vendor_categories.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["vendor_id"], ["vendor_profiles.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_booking_items_booking_id", "booking_items", ["booking_id"], unique=False)
    op.create_index("ix_booking_items_vendor_id", "booking_items", ["vendor_id"], unique=False)
    op.create_index("ix_booking_items_service_date", "booking_items", ["service_date"], unique=False)
    op.create_index("ix_booking_items_item_status", "booking_items", ["item_status"], unique=False)

    op.create_table(
        "reviews",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("booking_item_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("booking_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("customer_profile_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("vendor_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("rating", sa.Integer(), nullable=False),
        sa.Column("title", sa.String(length=150), nullable=True),
        sa.Column("comment", sa.Text(), nullable=False),
        sa.Column("moderation_status", review_mod_enum, server_default="published", nullable=False),
        sa.Column("moderation_notes", sa.Text(), nullable=True),
        sa.Column("moderated_by", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("moderated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint("rating >= 1 AND rating <= 5", name="ck_reviews_rating_range"),
        sa.ForeignKeyConstraint(["booking_id"], ["bookings.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["booking_item_id"], ["booking_items.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["customer_profile_id"], ["customer_profiles.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["moderated_by"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["vendor_id"], ["vendor_profiles.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("booking_item_id"),
    )
    op.create_index("ix_reviews_booking_item_id", "reviews", ["booking_item_id"], unique=True)
    op.create_index("ix_reviews_booking_id", "reviews", ["booking_id"], unique=False)
    op.create_index("ix_reviews_customer_profile_id", "reviews", ["customer_profile_id"], unique=False)
    op.create_index("ix_reviews_vendor_id", "reviews", ["vendor_id"], unique=False)
    op.create_index("ix_reviews_moderation_status", "reviews", ["moderation_status"], unique=False)

    op.create_table(
        "review_moderation_logs",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("review_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("admin_user_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("previous_status", sa.String(length=30), nullable=False),
        sa.Column("new_status", sa.String(length=30), nullable=False),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["admin_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["review_id"], ["reviews.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_review_moderation_logs_review_id", "review_moderation_logs", ["review_id"], unique=False
    )

    op.create_table(
        "notifications",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("user_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("notification_type", notif_type_enum, server_default="system", nullable=False),
        sa.Column("title", sa.String(length=180), nullable=False),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("is_read", sa.Boolean(), server_default="false", nullable=False),
        sa.Column("read_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("related_entity_type", sa.String(length=60), nullable=True),
        sa.Column("related_entity_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("link_path", sa.String(length=255), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_notifications_user_id", "notifications", ["user_id"], unique=False)
    op.create_index(
        "ix_notifications_notification_type", "notifications", ["notification_type"], unique=False
    )
    op.create_index("ix_notifications_is_read", "notifications", ["is_read"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_notifications_is_read", table_name="notifications")
    op.drop_index("ix_notifications_notification_type", table_name="notifications")
    op.drop_index("ix_notifications_user_id", table_name="notifications")
    op.drop_table("notifications")

    op.drop_index("ix_review_moderation_logs_review_id", table_name="review_moderation_logs")
    op.drop_table("review_moderation_logs")

    op.drop_index("ix_reviews_moderation_status", table_name="reviews")
    op.drop_index("ix_reviews_vendor_id", table_name="reviews")
    op.drop_index("ix_reviews_customer_profile_id", table_name="reviews")
    op.drop_index("ix_reviews_booking_id", table_name="reviews")
    op.drop_index("ix_reviews_booking_item_id", table_name="reviews")
    op.drop_table("reviews")

    op.drop_index("ix_booking_items_item_status", table_name="booking_items")
    op.drop_index("ix_booking_items_service_date", table_name="booking_items")
    op.drop_index("ix_booking_items_vendor_id", table_name="booking_items")
    op.drop_index("ix_booking_items_booking_id", table_name="booking_items")
    op.drop_table("booking_items")

    op.drop_index("ix_bookings_status", table_name="bookings")
    op.drop_index("ix_bookings_event_date", table_name="bookings")
    op.drop_index("ix_bookings_bundle_id", table_name="bookings")
    op.drop_index("ix_bookings_event_id", table_name="bookings")
    op.drop_index("ix_bookings_customer_profile_id", table_name="bookings")
    op.drop_table("bookings")

    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        sa.Enum(name="notification_type").drop(bind, checkfirst=True)
        sa.Enum(name="review_moderation_status").drop(bind, checkfirst=True)
        sa.Enum(name="booking_item_status").drop(bind, checkfirst=True)
        sa.Enum(name="booking_status").drop(bind, checkfirst=True)
        sa.Enum(name="booking_type").drop(bind, checkfirst=True)
