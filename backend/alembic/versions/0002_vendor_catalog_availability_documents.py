"""Add vendor categories, services, packages, portfolio images, verification docs, and availability.

Revision ID: 0002_vendor_catalog_and_ops
Revises: 0001_initial_schema
Create Date: 2026-12-18 21:20:00

"""
import uuid
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0002_vendor_catalog_and_ops"
down_revision: Union[str, Sequence[str], None] = "0001_initial_schema"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


SEED_CATEGORIES = [
    ("11111111-1111-4111-8111-111111111101", "Catering", "catering", "Full-service event catering, buffets, live counters, and beverages."),
    ("11111111-1111-4111-8111-111111111102", "Photography", "photography", "Candid, traditional, and aerial photography & videography services."),
    ("11111111-1111-4111-8111-111111111103", "Decoration", "decoration", "Stage setup, floral arrangements, theme design, and mandap decor."),
    ("11111111-1111-4111-8111-111111111104", "Venue", "venue", "Banquet halls, outdoor lawns, convention centers, and resort spaces."),
    ("11111111-1111-4111-8111-111111111105", "Music & DJ", "music-dj", "Live bands, DJs, emcees, and entertainment artists."),
    ("11111111-1111-4111-8111-111111111106", "Lighting & Sound", "lighting-sound", "Professional PA systems, stage lighting, LED walls, and AV production."),
    ("11111111-1111-4111-8111-111111111107", "Security", "security", "Event bouncers, crowd management, VIP protection, and access control."),
    ("11111111-1111-4111-8111-111111111108", "Transportation", "transportation", "Guest shuttles, luxury wedding cars, and logistics fleets."),
    ("11111111-1111-4111-8111-111111111109", "Makeup & Styling", "makeup-styling", "Bridal makeup, hairstyling, and event wardrobe styling."),
    ("11111111-1111-4111-8111-111111111110", "Florist", "florist", "Fresh flower garlands, centerpieces, and custom floral installations."),
]


def upgrade() -> None:
    pricing_unit_enum = sa.Enum("per_event", "per_guest", "per_hour", "custom", name="pricing_unit")
    availability_status_enum = sa.Enum("available", "unavailable", "booked", name="availability_status")
    doc_type_enum = sa.Enum(
        "business_license", "tax_id", "identity_proof", "insurance", "other",
        name="verification_document_type",
    )
    doc_review_enum = sa.Enum("pending", "approved", "rejected", name="document_review_status")

    op.create_table(
        "vendor_categories",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("slug", sa.String(length=120), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("is_active", sa.Boolean(), server_default="true", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_vendor_categories_name", "vendor_categories", ["name"], unique=True)
    op.create_index("ix_vendor_categories_slug", "vendor_categories", ["slug"], unique=True)

    categories_table = sa.table(
        "vendor_categories",
        sa.column("id", sa.Uuid(as_uuid=True)),
        sa.column("name", sa.String),
        sa.column("slug", sa.String),
        sa.column("description", sa.Text),
        sa.column("is_active", sa.Boolean),
    )
    op.bulk_insert(
        categories_table,
        [
            {
                "id": uuid.UUID(cid),
                "name": name,
                "slug": slug,
                "description": desc,
                "is_active": True,
            }
            for cid, name, slug, desc in SEED_CATEGORIES
        ],
    )

    with op.batch_alter_table("vendor_profiles") as batch_op:
        batch_op.add_column(sa.Column("category_id", sa.Uuid(as_uuid=True), nullable=True))
        batch_op.create_index("ix_vendor_profiles_category_id", ["category_id"], unique=False)
        batch_op.create_foreign_key(
            "fk_vendor_profiles_category_id",
            "vendor_categories",
            ["category_id"],
            ["id"],
            ondelete="SET NULL",
        )

    op.create_table(
        "vendor_services",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("vendor_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("category_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("title", sa.String(length=160), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("price", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("pricing_unit", pricing_unit_enum, server_default="per_event", nullable=False),
        sa.Column("min_capacity", sa.Integer(), nullable=True),
        sa.Column("max_capacity", sa.Integer(), nullable=True),
        sa.Column("duration_hours", sa.Numeric(precision=5, scale=2), nullable=True),
        sa.Column("is_active", sa.Boolean(), server_default="true", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["category_id"], ["vendor_categories.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["vendor_id"], ["vendor_profiles.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_vendor_services_vendor_id", "vendor_services", ["vendor_id"], unique=False)
    op.create_index("ix_vendor_services_category_id", "vendor_services", ["category_id"], unique=False)

    op.create_table(
        "vendor_packages",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("vendor_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("category_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("title", sa.String(length=160), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("price", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("included_items", sa.JSON(), nullable=False),
        sa.Column("min_guests", sa.Integer(), nullable=True),
        sa.Column("max_guests", sa.Integer(), nullable=True),
        sa.Column("duration_hours", sa.Numeric(precision=5, scale=2), nullable=True),
        sa.Column("is_active", sa.Boolean(), server_default="true", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["category_id"], ["vendor_categories.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["vendor_id"], ["vendor_profiles.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_vendor_packages_vendor_id", "vendor_packages", ["vendor_id"], unique=False)
    op.create_index("ix_vendor_packages_category_id", "vendor_packages", ["category_id"], unique=False)

    op.create_table(
        "vendor_portfolio_images",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("vendor_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("title", sa.String(length=150), nullable=True),
        sa.Column("caption", sa.Text(), nullable=True),
        sa.Column("storage_bucket", sa.String(length=100), nullable=False),
        sa.Column("storage_path", sa.String(length=500), nullable=False),
        sa.Column("public_url", sa.String(length=1000), nullable=True),
        sa.Column("mime_type", sa.String(length=100), nullable=False),
        sa.Column("file_size_bytes", sa.Integer(), nullable=False),
        sa.Column("is_cover", sa.Boolean(), server_default="false", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["vendor_id"], ["vendor_profiles.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("storage_path"),
    )
    op.create_index(
        "ix_vendor_portfolio_images_vendor_id", "vendor_portfolio_images", ["vendor_id"], unique=False
    )

    op.create_table(
        "vendor_verification_documents",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("vendor_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("document_type", doc_type_enum, nullable=False),
        sa.Column("document_name", sa.String(length=200), nullable=False),
        sa.Column("storage_bucket", sa.String(length=100), nullable=False),
        sa.Column("storage_path", sa.String(length=500), nullable=False),
        sa.Column("mime_type", sa.String(length=100), nullable=False),
        sa.Column("file_size_bytes", sa.Integer(), nullable=False),
        sa.Column("review_status", doc_review_enum, server_default="pending", nullable=False),
        sa.Column("reviewer_notes", sa.Text(), nullable=True),
        sa.Column("reviewed_by", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["reviewed_by"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["vendor_id"], ["vendor_profiles.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("storage_path"),
    )
    op.create_index(
        "ix_vendor_verification_documents_vendor_id",
        "vendor_verification_documents",
        ["vendor_id"],
        unique=False,
    )
    op.create_index(
        "ix_vendor_verification_documents_review_status",
        "vendor_verification_documents",
        ["review_status"],
        unique=False,
    )

    op.create_table(
        "vendor_availability",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("vendor_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("available_date", sa.Date(), nullable=False),
        sa.Column("start_time", sa.Time(), nullable=False),
        sa.Column("end_time", sa.Time(), nullable=False),
        sa.Column("status", availability_status_enum, server_default="available", nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["vendor_id"], ["vendor_profiles.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "vendor_id", "available_date", "start_time", "end_time", name="uq_vendor_availability_slot"
        ),
    )
    op.create_index("ix_vendor_availability_vendor_id", "vendor_availability", ["vendor_id"], unique=False)
    op.create_index(
        "ix_vendor_availability_available_date", "vendor_availability", ["available_date"], unique=False
    )
    op.create_index("ix_vendor_availability_status", "vendor_availability", ["status"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_vendor_availability_status", table_name="vendor_availability")
    op.drop_index("ix_vendor_availability_available_date", table_name="vendor_availability")
    op.drop_index("ix_vendor_availability_vendor_id", table_name="vendor_availability")
    op.drop_table("vendor_availability")

    op.drop_index(
        "ix_vendor_verification_documents_review_status", table_name="vendor_verification_documents"
    )
    op.drop_index(
        "ix_vendor_verification_documents_vendor_id", table_name="vendor_verification_documents"
    )
    op.drop_table("vendor_verification_documents")

    op.drop_index("ix_vendor_portfolio_images_vendor_id", table_name="vendor_portfolio_images")
    op.drop_table("vendor_portfolio_images")

    op.drop_index("ix_vendor_packages_category_id", table_name="vendor_packages")
    op.drop_index("ix_vendor_packages_vendor_id", table_name="vendor_packages")
    op.drop_table("vendor_packages")

    op.drop_index("ix_vendor_services_category_id", table_name="vendor_services")
    op.drop_index("ix_vendor_services_vendor_id", table_name="vendor_services")
    op.drop_table("vendor_services")

    with op.batch_alter_table("vendor_profiles") as batch_op:
        batch_op.drop_constraint("fk_vendor_profiles_category_id", type_="foreignkey")
        batch_op.drop_index("ix_vendor_profiles_category_id")
        batch_op.drop_column("category_id")

    op.drop_index("ix_vendor_categories_slug", table_name="vendor_categories")
    op.drop_index("ix_vendor_categories_name", table_name="vendor_categories")
    op.drop_table("vendor_categories")

    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        sa.Enum(name="document_review_status").drop(bind, checkfirst=True)
        sa.Enum(name="verification_document_type").drop(bind, checkfirst=True)
        sa.Enum(name="availability_status").drop(bind, checkfirst=True)
        sa.Enum(name="pricing_unit").drop(bind, checkfirst=True)
