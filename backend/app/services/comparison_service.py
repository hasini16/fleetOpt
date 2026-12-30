"""Side-by-side scenario comparison service and delta calculation."""

from __future__ import annotations

import uuid

from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.repositories.run_repo import RunRepository
from app.schemas.comparison import ComparisonRequest, ComparisonResponse, ComparisonRow
from app.schemas.run import RunCreateRequest
from app.services.run_service import RunService
from app.solver.types import SolverStrategy


def compute_improvement_pct(baseline_cost: float | None, candidate_cost: float) -> float | None:
    """Compute honest % cost reduction relative to greedy_baseline."""
    if baseline_cost is None or baseline_cost <= 0:
        return None
    return round(((baseline_cost - candidate_cost) / baseline_cost) * 100.0, 2)


class ComparisonService:
    """Launches and aggregates multi-solver scenario comparisons."""

    def __init__(self, db: AsyncSession) -> None:
        self.db = db
        self.run_service = RunService(db)
        self.run_repo = RunRepository(db)

    async def launch_comparison(
        self, tenant_id: uuid.UUID, req: ComparisonRequest
    ) -> ComparisonResponse:
        group_id = uuid.uuid4()
        for strategy in req.strategies:
            await self.run_service.submit_run(
                tenant_id=tenant_id,
                req=RunCreateRequest(
                    network_id=req.network_id,
                    solver_strategy=strategy,
                    time_limit_seconds=req.time_limit_seconds,
                    optimality_gap_target=req.optimality_gap_target,
                    allow_adhoc=req.allow_adhoc,
                ),
                comparison_group_id=group_id,
            )
        return await self.get_comparison(tenant_id, group_id)

    async def get_comparison(
        self, tenant_id: uuid.UUID, comparison_group_id: uuid.UUID
    ) -> ComparisonResponse:
        runs = await self.run_repo.list_by_comparison_group(tenant_id, comparison_group_id)
        if not runs:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Comparison group not found.",
            )

        baseline_cost: float | None = None
        for r in runs:
            if (
                r.solver_strategy == SolverStrategy.GREEDY_BASELINE.value
                and r.status == "SUCCEEDED"
            ):
                baseline_cost = r.total_cost
                break

        rows = [
            ComparisonRow(
                run_id=r.id,
                solver_strategy=r.solver_strategy,
                status=r.status,
                total_cost=r.total_cost,
                fixed_cost=r.fixed_cost,
                variable_cost=r.variable_cost,
                adhoc_cost=r.adhoc_cost,
                total_km=r.total_km,
                utilization_pct=r.utilization_pct,
                improvement_vs_greedy_pct=(
                    compute_improvement_pct(baseline_cost, r.total_cost)
                    if r.status == "SUCCEEDED"
                    else None
                ),
                runtime_ms=r.runtime_ms,
                optimality_gap=r.optimality_gap,
            )
            for r in runs
        ]

        return ComparisonResponse(
            comparison_group_id=comparison_group_id,
            network_id=runs[0].network_id,
            rows=rows,
        )
