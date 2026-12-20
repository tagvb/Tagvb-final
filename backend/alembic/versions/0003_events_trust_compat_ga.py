"""Add events, event_requirements, trust_metrics, vendor_compatibility, and optimization tables.

Revision ID: 0003_events_trust_compat_ga
Revises: 0002_vendor_catalog_and_ops
Create Date: 2026-12-18 21:35:00

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0003_events_trust_compat_ga"
down_revision: Union[str, Sequence[str], None] = "0002_vendor_catalog_and_ops"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    event_status_enum = sa.Enum("draft", "planning", "optimized", "archived", name="event_status")
    optimization_status_enum = sa.Enum(
        "completed", "no_feasible_bundle", "failed", name="optimization_status"
    )

    op.create_table(
        "events",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("customer_profile_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("event_name", sa.String(length=200), nullable=False),
        sa.Column("event_type", sa.String(length=100), nullable=True),
        sa.Column("event_date", sa.Date(), nullable=False),
        sa.Column("start_time", sa.Time(), nullable=True),
        sa.Column("end_time", sa.Time(), nullable=True),
        sa.Column("location", sa.String(length=255), nullable=False),
        sa.Column("city", sa.String(length=100), nullable=True),
        sa.Column("state", sa.String(length=100), nullable=True),
        sa.Column("country", sa.String(length=100), nullable=True),
        sa.Column("guest_count", sa.Integer(), nullable=False),
        sa.Column("total_budget", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("additional_requirements", sa.Text(), nullable=True),
        sa.Column("planning_preferences", sa.JSON(), nullable=False),
        sa.Column("status", event_status_enum, server_default="planning", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["customer_profile_id"], ["customer_profiles.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_events_customer_profile_id", "events", ["customer_profile_id"], unique=False)
    op.create_index("ix_events_event_date", "events", ["event_date"], unique=False)
    op.create_index("ix_events_city", "events", ["city"], unique=False)
    op.create_index("ix_events_status", "events", ["status"], unique=False)

    op.create_table(
        "event_requirements",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("event_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("category_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("allocated_budget", sa.Numeric(precision=12, scale=2), nullable=True),
        sa.Column("priority_weight", sa.Numeric(precision=4, scale=3), server_default="1.000", nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["category_id"], ["vendor_categories.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["event_id"], ["events.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("event_id", "category_id", name="uq_event_requirement_category"),
    )
    op.create_index("ix_event_requirements_event_id", "event_requirements", ["event_id"], unique=False)
    op.create_index("ix_event_requirements_category_id", "event_requirements", ["category_id"], unique=False)

    op.create_table(
        "trust_metrics",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("vendor_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("verification_proof_score", sa.Numeric(precision=4, scale=3), nullable=False),
        sa.Column("past_performance_score", sa.Numeric(precision=4, scale=3), nullable=False),
        sa.Column("service_quality_score", sa.Numeric(precision=4, scale=3), nullable=False),
        sa.Column("reputation_score", sa.Numeric(precision=4, scale=3), nullable=False),
        sa.Column("reliability_score", sa.Numeric(precision=4, scale=3), nullable=False),
        sa.Column("past_event_results_score", sa.Numeric(precision=4, scale=3), nullable=False),
        sa.Column("composite_trust_score", sa.Numeric(precision=4, scale=3), nullable=False),
        sa.Column("meets_min_threshold", sa.Boolean(), server_default="false", nullable=False),
        sa.Column("min_threshold_used", sa.Numeric(precision=4, scale=3), server_default="0.600", nullable=False),
        sa.Column("data_completeness_ratio", sa.Numeric(precision=4, scale=3), server_default="0.000", nullable=False),
        sa.Column("weights_json", sa.JSON(), nullable=False),
        sa.Column("calculation_details", sa.JSON(), nullable=False),
        sa.Column("calculated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["vendor_id"], ["vendor_profiles.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("vendor_id"),
    )
    op.create_index("ix_trust_metrics_vendor_id", "trust_metrics", ["vendor_id"], unique=True)
    op.create_index("ix_trust_metrics_composite_trust_score", "trust_metrics", ["composite_trust_score"], unique=False)

    op.create_table(
        "vendor_compatibility",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("vendor_a_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("vendor_b_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("service_coordination_score", sa.Numeric(precision=4, scale=3), nullable=False),
        sa.Column("time_compatibility_score", sa.Numeric(precision=4, scale=3), nullable=False),
        sa.Column("location_compatibility_score", sa.Numeric(precision=4, scale=3), nullable=False),
        sa.Column("operational_suitability_score", sa.Numeric(precision=4, scale=3), nullable=False),
        sa.Column("overall_compatibility_score", sa.Numeric(precision=4, scale=3), nullable=False),
        sa.Column("conflict_flags", sa.JSON(), nullable=False),
        sa.Column("calculation_details", sa.JSON(), nullable=False),
        sa.Column("calculated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint("vendor_a_id < vendor_b_id", name="ck_vendor_compatibility_order"),
        sa.ForeignKeyConstraint(["vendor_a_id"], ["vendor_profiles.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["vendor_b_id"], ["vendor_profiles.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("vendor_a_id", "vendor_b_id", name="uq_vendor_compatibility_pair"),
    )
    op.create_index("ix_vendor_compatibility_vendor_a_id", "vendor_compatibility", ["vendor_a_id"], unique=False)
    op.create_index("ix_vendor_compatibility_vendor_b_id", "vendor_compatibility", ["vendor_b_id"], unique=False)

    op.create_table(
        "optimization_runs",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("event_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("request_fingerprint", sa.String(length=64), nullable=True),
        sa.Column("status", optimization_status_enum, nullable=False),
        sa.Column("population_size", sa.Integer(), nullable=False),
        sa.Column("generations", sa.Integer(), nullable=False),
        sa.Column("crossover_prob", sa.Numeric(precision=4, scale=3), nullable=False),
        sa.Column("mutation_prob", sa.Numeric(precision=4, scale=3), nullable=False),
        sa.Column("min_trust_threshold", sa.Numeric(precision=4, scale=3), nullable=False),
        sa.Column("weights_json", sa.JSON(), nullable=False),
        sa.Column("random_seed", sa.Integer(), nullable=True),
        sa.Column("execution_time_ms", sa.Numeric(precision=10, scale=2), nullable=False),
        sa.Column("eligible_vendors_count", sa.Integer(), nullable=False),
        sa.Column("filtered_out_trust_count", sa.Integer(), nullable=False),
        sa.Column("feasible_bundles_found", sa.Integer(), nullable=False),
        sa.Column("convergence_history", sa.JSON(), nullable=False),
        sa.Column("diagnostic_message", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["event_id"], ["events.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_optimization_runs_event_id", "optimization_runs", ["event_id"], unique=False)
    op.create_index("ix_optimization_runs_request_fingerprint", "optimization_runs", ["request_fingerprint"], unique=False)
    op.create_index("ix_optimization_runs_status", "optimization_runs", ["status"], unique=False)

    op.create_table(
        "optimization_bundles",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("run_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("rank", sa.Integer(), nullable=False),
        sa.Column("fitness_score", sa.Numeric(precision=6, scale=4), nullable=False),
        sa.Column("trust_score", sa.Numeric(precision=4, scale=3), nullable=False),
        sa.Column("quality_score", sa.Numeric(precision=4, scale=3), nullable=False),
        sa.Column("compatibility_score", sa.Numeric(precision=4, scale=3), nullable=False),
        sa.Column("normalized_cost", sa.Numeric(precision=4, scale=3), nullable=False),
        sa.Column("operational_risk", sa.Numeric(precision=4, scale=3), nullable=False),
        sa.Column("total_cost", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("remaining_budget", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("is_valid", sa.Boolean(), nullable=False),
        sa.Column("constraint_results", sa.JSON(), nullable=False),
        sa.Column("score_explanation", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["run_id"], ["optimization_runs.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_optimization_bundles_run_id", "optimization_bundles", ["run_id"], unique=False)

    op.create_table(
        "optimization_bundle_items",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("bundle_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("vendor_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("category_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("offering_type", sa.String(length=20), nullable=False),
        sa.Column("offering_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("offering_title", sa.String(length=160), nullable=False),
        sa.Column("unit_price", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("pricing_unit", sa.String(length=30), nullable=False),
        sa.Column("estimated_price", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.ForeignKeyConstraint(["bundle_id"], ["optimization_bundles.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["category_id"], ["vendor_categories.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["vendor_id"], ["vendor_profiles.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_optimization_bundle_items_bundle_id", "optimization_bundle_items", ["bundle_id"], unique=False)
    op.create_index("ix_optimization_bundle_items_vendor_id", "optimization_bundle_items", ["vendor_id"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_optimization_bundle_items_vendor_id", table_name="optimization_bundle_items")
    op.drop_index("ix_optimization_bundle_items_bundle_id", table_name="optimization_bundle_items")
    op.drop_table("optimization_bundle_items")

    op.drop_index("ix_optimization_bundles_run_id", table_name="optimization_bundles")
    op.drop_table("optimization_bundles")

    op.drop_index("ix_optimization_runs_status", table_name="optimization_runs")
    op.drop_index("ix_optimization_runs_request_fingerprint", table_name="optimization_runs")
    op.drop_index("ix_optimization_runs_event_id", table_name="optimization_runs")
    op.drop_table("optimization_runs")

    op.drop_index("ix_vendor_compatibility_vendor_b_id", table_name="vendor_compatibility")
    op.drop_index("ix_vendor_compatibility_vendor_a_id", table_name="vendor_compatibility")
    op.drop_table("vendor_compatibility")

    op.drop_index("ix_trust_metrics_composite_trust_score", table_name="trust_metrics")
    op.drop_index("ix_trust_metrics_vendor_id", table_name="trust_metrics")
    op.drop_table("trust_metrics")

    op.drop_index("ix_event_requirements_category_id", table_name="event_requirements")
    op.drop_index("ix_event_requirements_event_id", table_name="event_requirements")
    op.drop_table("event_requirements")

    op.drop_index("ix_events_status", table_name="events")
    op.drop_index("ix_events_city", table_name="events")
    op.drop_index("ix_events_event_date", table_name="events")
    op.drop_index("ix_events_customer_profile_id", table_name="events")
    op.drop_table("events")

    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        sa.Enum(name="optimization_status").drop(bind, checkfirst=True)
        sa.Enum(name="event_status").drop(bind, checkfirst=True)
