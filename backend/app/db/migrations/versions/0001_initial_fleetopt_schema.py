"""Initial FleetOpt Engine schema.

Revision ID: 0001_initial_fleetopt_schema
Revises:
Create Date: 2026-12-30
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0001_initial_fleetopt_schema"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "tenants",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("email", sa.String(255), nullable=False, unique=True),
        sa.Column("password_hash", sa.String(255), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_tenants_email", "tenants", ["email"], unique=True)

    op.create_table(
        "networks",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "tenant_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("tenants.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("name", sa.String(180), nullable=False),
        sa.Column("horizon_days", sa.Integer(), nullable=False, server_default="15"),
        sa.Column("content_hash", sa.String(64), nullable=False, server_default=""),
        sa.Column("metadata_json", postgresql.JSONB(), nullable=False, server_default="{}"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_networks_tenant_id", "networks", ["tenant_id"])

    op.create_table(
        "hubs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "network_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("networks.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("code", sa.String(32), nullable=False),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("lat", sa.Float(), nullable=False),
        sa.Column("lon", sa.Float(), nullable=False),
        sa.Column("capacity", sa.Float(), nullable=False),
        sa.Column("is_depot", sa.Boolean(), nullable=False, server_default="false"),
        sa.UniqueConstraint("network_id", "code", name="uq_hub_network_code"),
    )
    op.create_index("ix_hubs_network_id", "hubs", ["network_id"])

    op.create_table(
        "vehicle_types",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "network_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("networks.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("code", sa.String(32), nullable=False),
        sa.Column("capacity", sa.Float(), nullable=False),
        sa.Column("owned_count", sa.Integer(), nullable=False),
        sa.Column("fixed_daily_cost", sa.Float(), nullable=False),
        sa.Column("cost_per_km", sa.Float(), nullable=False),
        sa.Column("max_distance_km", sa.Float(), nullable=False),
        sa.Column("adhoc_cost_per_unit", sa.Float(), nullable=False),
        sa.UniqueConstraint("network_id", "code", name="uq_vtype_network_code"),
    )
    op.create_index("ix_vehicle_types_network_id", "vehicle_types", ["network_id"])

    op.create_table(
        "demands",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "network_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("networks.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("day_index", sa.Integer(), nullable=False),
        sa.Column(
            "origin_hub_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("hubs.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "dest_hub_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("hubs.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("volume", sa.Float(), nullable=False),
        sa.Column("priority", sa.Integer(), nullable=False, server_default="1"),
    )
    op.create_index("ix_demands_network_day", "demands", ["network_id", "day_index"])

    op.create_table(
        "optimization_runs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "tenant_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("tenants.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "network_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("networks.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("comparison_group_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("celery_task_id", sa.String(128), nullable=True),
        sa.Column("solver_strategy", sa.String(40), nullable=False),
        sa.Column("status", sa.String(24), nullable=False, server_default="PENDING"),
        sa.Column("time_limit_seconds", sa.Integer(), nullable=False, server_default="30"),
        sa.Column("optimality_gap_target", sa.Float(), nullable=False, server_default="0.01"),
        sa.Column("allow_adhoc", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column("total_cost", sa.Float(), nullable=False, server_default="0"),
        sa.Column("fixed_cost", sa.Float(), nullable=False, server_default="0"),
        sa.Column("variable_cost", sa.Float(), nullable=False, server_default="0"),
        sa.Column("adhoc_cost", sa.Float(), nullable=False, server_default="0"),
        sa.Column("total_km", sa.Float(), nullable=False, server_default="0"),
        sa.Column("utilization_pct", sa.Float(), nullable=False, server_default="0"),
        sa.Column("optimality_gap", sa.Float(), nullable=True),
        sa.Column("runtime_ms", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("diagnostics", postgresql.JSONB(), nullable=False, server_default="[]"),
        sa.Column("convergence_log", postgresql.JSONB(), nullable=False, server_default="[]"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_runs_tenant_created", "optimization_runs", ["tenant_id", "created_at"])
    op.create_index("ix_runs_network_status", "optimization_runs", ["network_id", "status"])
    op.create_index(
        "ix_optimization_runs_comparison_group_id",
        "optimization_runs",
        ["comparison_group_id"],
    )

    op.create_table(
        "route_legs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "run_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("optimization_runs.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("day_index", sa.Integer(), nullable=False),
        sa.Column("vehicle_type_code", sa.String(32), nullable=False),
        sa.Column("vehicle_instance_idx", sa.Integer(), nullable=False),
        sa.Column("is_adhoc", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("origin_code", sa.String(32), nullable=False),
        sa.Column("dest_code", sa.String(32), nullable=False),
        sa.Column("distance_km", sa.Float(), nullable=False),
        sa.Column("load_volume", sa.Float(), nullable=False),
        sa.Column("leg_cost", sa.Float(), nullable=False),
        sa.Column("sequence_order", sa.Integer(), nullable=False, server_default="0"),
    )
    op.create_index("ix_route_legs_run_id", "route_legs", ["run_id"])
    op.create_index("ix_route_legs_run_day", "route_legs", ["run_id", "day_index"])


def downgrade() -> None:
    op.drop_table("route_legs")
    op.drop_table("optimization_runs")
    op.drop_table("demands")
    op.drop_table("vehicle_types")
    op.drop_table("hubs")
    op.drop_table("networks")
    op.drop_table("tenants")
