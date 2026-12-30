"""Pydantic schemas for optimization runs and route legs."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.solver.types import SolverStrategy


class RunCreateRequest(BaseModel):
    network_id: uuid.UUID
    solver_strategy: SolverStrategy = SolverStrategy.ORTOOLS_MIP
    time_limit_seconds: int = Field(default=30, ge=1, le=120)
    optimality_gap_target: float = Field(default=0.01, ge=0.0, le=0.5)
    allow_adhoc: bool = True


class RouteLegOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    day_index: int
    vehicle_type_code: str
    vehicle_instance_idx: int
    is_adhoc: bool
    origin_code: str
    dest_code: str
    distance_km: float
    load_volume: float
    leg_cost: float
    sequence_order: int


class RunOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    network_id: uuid.UUID
    comparison_group_id: uuid.UUID | None = None
    solver_strategy: str
    status: str
    time_limit_seconds: int
    optimality_gap_target: float
    allow_adhoc: bool
    total_cost: float
    fixed_cost: float
    variable_cost: float
    adhoc_cost: float
    total_km: float
    utilization_pct: float
    optimality_gap: float | None = None
    runtime_ms: int
    diagnostics: list[dict[str, Any]]
    convergence_log: list[dict[str, Any]]
    created_at: datetime
    completed_at: datetime | None = None


class RunDetailOut(RunOut):
    legs: list[RouteLegOut] = Field(default_factory=list)


class RunAcceptedOut(BaseModel):
    run_id: uuid.UUID
    status: str
    ws_path: str
