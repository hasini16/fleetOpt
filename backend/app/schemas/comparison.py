"""Pydantic schemas for side-by-side solver scenario comparisons."""

from __future__ import annotations

import uuid

from pydantic import BaseModel, Field

from app.solver.types import SolverStrategy


class ComparisonRequest(BaseModel):
    network_id: uuid.UUID
    strategies: list[SolverStrategy] = Field(
        default_factory=lambda: [
            SolverStrategy.GREEDY_BASELINE,
            SolverStrategy.ORTOOLS_MIP,
            SolverStrategy.ORTOOLS_VRP_GLS,
        ],
        min_length=1,
    )
    time_limit_seconds: int = Field(default=30, ge=1, le=120)
    optimality_gap_target: float = Field(default=0.01, ge=0.0, le=0.5)
    allow_adhoc: bool = True


class ComparisonRow(BaseModel):
    run_id: uuid.UUID
    solver_strategy: str
    status: str
    total_cost: float
    fixed_cost: float
    variable_cost: float
    adhoc_cost: float
    total_km: float
    utilization_pct: float
    improvement_vs_greedy_pct: float | None = None
    runtime_ms: int
    optimality_gap: float | None = None


class ComparisonResponse(BaseModel):
    comparison_group_id: uuid.UUID
    network_id: uuid.UUID
    rows: list[ComparisonRow]
