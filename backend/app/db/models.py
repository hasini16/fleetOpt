"""SQLAlchemy ORM models for FleetOpt Engine."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.types import JSON

from app.db.base import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _json_type() -> Any:
    """Use JSONB on PostgreSQL and portable JSON on SQLite (tests)."""
    return JSON().with_variant(JSONB(), "postgresql")


class Tenant(Base):
    """Multi-tenant account root."""

    __tablename__ = "tenants"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)

    networks: Mapped[list[Network]] = relationship(back_populates="tenant", cascade="all, delete-orphan")


class Network(Base):
    """Collection of hubs, fleet classes, and multi-day line-haul demands."""

    __tablename__ = "networks"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(180), nullable=False)
    horizon_days: Mapped[int] = mapped_column(Integer, nullable=False, default=15)
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    metadata_json: Mapped[dict[str, Any]] = mapped_column(_json_type(), nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow
    )

    tenant: Mapped[Tenant] = relationship(back_populates="networks")
    hubs: Mapped[list[Hub]] = relationship(back_populates="network", cascade="all, delete-orphan")
    vehicle_types: Mapped[list[VehicleType]] = relationship(
        back_populates="network", cascade="all, delete-orphan"
    )
    demands: Mapped[list[Demand]] = relationship(
        back_populates="network", cascade="all, delete-orphan"
    )


class Hub(Base):
    """Geographic logistics hub node."""

    __tablename__ = "hubs"
    __table_args__ = (UniqueConstraint("network_id", "code", name="uq_hub_network_code"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    network_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("networks.id", ondelete="CASCADE"), nullable=False, index=True
    )
    code: Mapped[str] = mapped_column(String(32), nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    lat: Mapped[float] = mapped_column(Float, nullable=False)
    lon: Mapped[float] = mapped_column(Float, nullable=False)
    capacity: Mapped[float] = mapped_column(Float, nullable=False)
    is_depot: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    network: Mapped[Network] = relationship(back_populates="hubs")


class VehicleType(Base):
    """Vehicle class definition with capacity, range, and cost parameters."""

    __tablename__ = "vehicle_types"
    __table_args__ = (UniqueConstraint("network_id", "code", name="uq_vtype_network_code"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    network_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("networks.id", ondelete="CASCADE"), nullable=False, index=True
    )
    code: Mapped[str] = mapped_column(String(32), nullable=False)
    capacity: Mapped[float] = mapped_column(Float, nullable=False)
    owned_count: Mapped[int] = mapped_column(Integer, nullable=False)
    fixed_daily_cost: Mapped[float] = mapped_column(Float, nullable=False)
    cost_per_km: Mapped[float] = mapped_column(Float, nullable=False)
    max_distance_km: Mapped[float] = mapped_column(Float, nullable=False)
    adhoc_cost_per_unit: Mapped[float] = mapped_column(Float, nullable=False)

    network: Mapped[Network] = relationship(back_populates="vehicle_types")


class Demand(Base):
    """Scheduled shipment volume between two hubs on a given day."""

    __tablename__ = "demands"
    __table_args__ = (Index("ix_demands_network_day", "network_id", "day_index"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    network_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("networks.id", ondelete="CASCADE"), nullable=False, index=True
    )
    day_index: Mapped[int] = mapped_column(Integer, nullable=False)
    origin_hub_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("hubs.id", ondelete="CASCADE"), nullable=False
    )
    dest_hub_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("hubs.id", ondelete="CASCADE"), nullable=False
    )
    volume: Mapped[float] = mapped_column(Float, nullable=False)
    priority: Mapped[int] = mapped_column(Integer, nullable=False, default=1)

    network: Mapped[Network] = relationship(back_populates="demands")


class OptimizationRun(Base):
    """Persisted optimization job metadata, KPIs, diagnostics, and convergence."""

    __tablename__ = "optimization_runs"
    __table_args__ = (
        Index("ix_runs_tenant_created", "tenant_id", "created_at"),
        Index("ix_runs_network_status", "network_id", "status"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False
    )
    network_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("networks.id", ondelete="CASCADE"), nullable=False
    )
    comparison_group_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), nullable=True, index=True
    )
    celery_task_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    solver_strategy: Mapped[str] = mapped_column(String(40), nullable=False)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="PENDING")
    time_limit_seconds: Mapped[int] = mapped_column(Integer, nullable=False, default=30)
    optimality_gap_target: Mapped[float] = mapped_column(Float, nullable=False, default=0.01)
    allow_adhoc: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    total_cost: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    fixed_cost: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    variable_cost: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    adhoc_cost: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    total_km: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    utilization_pct: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    optimality_gap: Mapped[float | None] = mapped_column(Float, nullable=True)
    runtime_ms: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    diagnostics: Mapped[list[dict[str, Any]]] = mapped_column(
        _json_type(), nullable=False, default=list
    )
    convergence_log: Mapped[list[dict[str, Any]]] = mapped_column(
        _json_type(), nullable=False, default=list
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    legs: Mapped[list[RouteLeg]] = relationship(
        back_populates="run", cascade="all, delete-orphan"
    )


class RouteLeg(Base):
    """Single solved vehicle movement leg belonging to an OptimizationRun."""

    __tablename__ = "route_legs"
    __table_args__ = (Index("ix_route_legs_run_day", "run_id", "day_index"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    run_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("optimization_runs.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    day_index: Mapped[int] = mapped_column(Integer, nullable=False)
    vehicle_type_code: Mapped[str] = mapped_column(String(32), nullable=False)
    vehicle_instance_idx: Mapped[int] = mapped_column(Integer, nullable=False)
    is_adhoc: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    origin_code: Mapped[str] = mapped_column(String(32), nullable=False)
    dest_code: Mapped[str] = mapped_column(String(32), nullable=False)
    distance_km: Mapped[float] = mapped_column(Float, nullable=False)
    load_volume: Mapped[float] = mapped_column(Float, nullable=False)
    leg_cost: Mapped[float] = mapped_column(Float, nullable=False)
    sequence_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    run: Mapped[OptimizationRun] = relationship(back_populates="legs")
