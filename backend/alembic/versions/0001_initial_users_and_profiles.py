"""Create initial users, customer_profiles, and vendor_profiles tables.

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-12-18 21:10:00

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0001_initial_schema"
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    user_role_enum = sa.Enum("customer", "vendor", "admin", name="user_role")
    account_status_enum = sa.Enum("active", "suspended", "deactivated", name="account_status")
    vendor_verification_enum = sa.Enum(
        "pending", "under_review", "approved", "rejected", name="vendor_verification_status"
    )

    op.create_table(
        "users",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column("full_name", sa.String(length=150), nullable=False),
        sa.Column("phone", sa.String(length=30), nullable=True),
        sa.Column("role", user_role_enum, nullable=False),
        sa.Column("account_status", account_status_enum, server_default="active", nullable=False),
        sa.Column("last_login_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_users_email", "users", ["email"], unique=True)
    op.create_index("ix_users_role", "users", ["role"], unique=False)

    op.create_table(
        "customer_profiles",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("user_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("city", sa.String(length=100), nullable=True),
        sa.Column("state", sa.String(length=100), nullable=True),
        sa.Column("country", sa.String(length=100), nullable=True),
        sa.Column("address", sa.Text(), nullable=True),
        sa.Column("preferred_budget_min", sa.Numeric(precision=12, scale=2), nullable=True),
        sa.Column("preferred_budget_max", sa.Numeric(precision=12, scale=2), nullable=True),
        sa.Column("preferences_notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_customer_profiles_user_id", "customer_profiles", ["user_id"], unique=True)

    op.create_table(
        "vendor_profiles",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("user_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("business_name", sa.String(length=200), nullable=False),
        sa.Column("business_description", sa.Text(), nullable=True),
        sa.Column("primary_category", sa.String(length=100), nullable=True),
        sa.Column("business_email", sa.String(length=255), nullable=True),
        sa.Column("business_phone", sa.String(length=30), nullable=True),
        sa.Column("address", sa.Text(), nullable=True),
        sa.Column("city", sa.String(length=100), nullable=True),
        sa.Column("state", sa.String(length=100), nullable=True),
        sa.Column("country", sa.String(length=100), nullable=True),
        sa.Column("service_radius_km", sa.Integer(), nullable=True),
        sa.Column("years_experience", sa.Integer(), nullable=True),
        sa.Column(
            "verification_status",
            vendor_verification_enum,
            server_default="pending",
            nullable=False,
        ),
        sa.Column("verification_notes", sa.Text(), nullable=True),
        sa.Column("trust_score", sa.Numeric(precision=4, scale=3), server_default="0.500", nullable=False),
        sa.Column("average_rating", sa.Numeric(precision=3, scale=2), server_default="0.00", nullable=False),
        sa.Column("total_reviews", sa.Integer(), server_default="0", nullable=False),
        sa.Column("is_accepting_bookings", sa.Boolean(), server_default="true", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_vendor_profiles_user_id", "vendor_profiles", ["user_id"], unique=True)
    op.create_index("ix_vendor_profiles_business_name", "vendor_profiles", ["business_name"], unique=False)
    op.create_index("ix_vendor_profiles_primary_category", "vendor_profiles", ["primary_category"], unique=False)
    op.create_index("ix_vendor_profiles_city", "vendor_profiles", ["city"], unique=False)
    op.create_index(
        "ix_vendor_profiles_verification_status", "vendor_profiles", ["verification_status"], unique=False
    )


def downgrade() -> None:
    op.drop_index("ix_vendor_profiles_verification_status", table_name="vendor_profiles")
    op.drop_index("ix_vendor_profiles_city", table_name="vendor_profiles")
    op.drop_index("ix_vendor_profiles_primary_category", table_name="vendor_profiles")
    op.drop_index("ix_vendor_profiles_business_name", table_name="vendor_profiles")
    op.drop_index("ix_vendor_profiles_user_id", table_name="vendor_profiles")
    op.drop_table("vendor_profiles")

    op.drop_index("ix_customer_profiles_user_id", table_name="customer_profiles")
    op.drop_table("customer_profiles")

    op.drop_index("ix_users_role", table_name="users")
    op.drop_index("ix_users_email", table_name="users")
    op.drop_table("users")

    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        sa.Enum(name="vendor_verification_status").drop(bind, checkfirst=True)
        sa.Enum(name="account_status").drop(bind, checkfirst=True)
        sa.Enum(name="user_role").drop(bind, checkfirst=True)
