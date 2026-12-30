"""Optimization run submission, retrieval, and cancellation service."""

from __future__ import annotations

import uuid

from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.metrics import RUNS_SUBMITTED
from app.repositories.network_repo import NetworkRepository
from app.repositories.run_repo import RunRepository
from app.schemas.run import RunAcceptedOut, RunCreateRequest, RunDetailOut, RunOut
from app.workers.celery_app import celery_app
from app.workers.tasks import execute_optimization_run


class RunService:
    """Orchestrates asynchronous Celery optimization runs."""

    def __init__(self, db: AsyncSession) -> None:
        self.run_repo = RunRepository(db)
        self.network_repo = NetworkRepository(db)

    async def submit_run(
        self,
        tenant_id: uuid.UUID,
        req: RunCreateRequest,
        comparison_group_id: uuid.UUID | None = None,
    ) -> RunAcceptedOut:
        network = await self.network_repo.get_for_tenant(tenant_id, req.network_id)
        if network is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Network not found."
            )

        run = await self.run_repo.create(
            tenant_id=tenant_id,
            network_id=req.network_id,
            solver_strategy=req.solver_strategy.value,
            time_limit_seconds=req.time_limit_seconds,
            optimality_gap_target=req.optimality_gap_target,
            allow_adhoc=req.allow_adhoc,
            comparison_group_id=comparison_group_id,
        )
        RUNS_SUBMITTED.labels(solver_strategy=req.solver_strategy.value).inc()

        async_result = execute_optimization_run.delay(str(run.id))
        await self.run_repo.set_celery_task_id(run, str(async_result.id))

        return RunAcceptedOut(
            run_id=run.id,
            status=run.status,
            ws_path=f"/api/v1/ws/runs/{run.id}",
        )

    async def get_run(self, tenant_id: uuid.UUID, run_id: uuid.UUID) -> RunDetailOut:
        run = await self.run_repo.get_for_tenant(tenant_id, run_id, with_legs=True)
        if run is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Run not found.")
        return RunDetailOut.model_validate(run)

    async def list_runs(
        self, tenant_id: uuid.UUID, network_id: uuid.UUID | None = None
    ) -> list[RunOut]:
        runs = await self.run_repo.list_for_tenant(tenant_id, network_id=network_id)
        return [RunOut.model_validate(r) for r in runs]

    async def cancel_run(self, tenant_id: uuid.UUID, run_id: uuid.UUID) -> RunOut:
        run = await self.run_repo.get_for_tenant(tenant_id, run_id)
        if run is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Run not found.")

        if run.celery_task_id and run.status in ("PENDING", "VALIDATING", "SOLVING"):
            celery_app.control.revoke(run.celery_task_id, terminate=True, signal="SIGTERM")

        updated = await self.run_repo.mark_cancelled(run)
        return RunOut.model_validate(updated)
