"""OptimizationRun and RouteLeg persistence repository."""

from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.db.models import OptimizationRun


class RunRepository:
    """Tenant-scoped data access for optimization runs and route plans."""

    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def create(
        self,
        tenant_id: uuid.UUID,
        network_id: uuid.UUID,
        solver_strategy: str,
        time_limit_seconds: int,
        optimality_gap_target: float,
        allow_adhoc: bool,
        comparison_group_id: uuid.UUID | None = None,
    ) -> OptimizationRun:
        run = OptimizationRun(
            tenant_id=tenant_id,
            network_id=network_id,
            solver_strategy=solver_strategy,
            time_limit_seconds=time_limit_seconds,
            optimality_gap_target=optimality_gap_target,
            allow_adhoc=allow_adhoc,
            comparison_group_id=comparison_group_id,
            status="PENDING",
        )
        self.db.add(run)
        await self.db.commit()
        await self.db.refresh(run)
        return run

    async def get_for_tenant(
        self, tenant_id: uuid.UUID, run_id: uuid.UUID, with_legs: bool = False
    ) -> OptimizationRun | None:
        stmt = select(OptimizationRun).where(
            OptimizationRun.id == run_id, OptimizationRun.tenant_id == tenant_id
        )
        if with_legs:
            stmt = stmt.options(selectinload(OptimizationRun.legs))
        result = await self.db.execute(stmt)
        return result.scalar_one_or_none()

    async def list_for_tenant(
        self, tenant_id: uuid.UUID, network_id: uuid.UUID | None = None, limit: int = 50
    ) -> list[OptimizationRun]:
        stmt = select(OptimizationRun).where(OptimizationRun.tenant_id == tenant_id)
        if network_id is not None:
            stmt = stmt.where(OptimizationRun.network_id == network_id)
        stmt = stmt.order_by(OptimizationRun.created_at.desc()).limit(limit)
        result = await self.db.execute(stmt)
        return list(result.scalars().all())

    async def list_by_comparison_group(
        self, tenant_id: uuid.UUID, group_id: uuid.UUID
    ) -> list[OptimizationRun]:
        stmt = (
            select(OptimizationRun)
            .where(
                OptimizationRun.tenant_id == tenant_id,
                OptimizationRun.comparison_group_id == group_id,
            )
            .order_by(OptimizationRun.created_at.asc())
        )
        result = await self.db.execute(stmt)
        return list(result.scalars().all())

    async def set_celery_task_id(self, run: OptimizationRun, task_id: str) -> None:
        run.celery_task_id = task_id
        await self.db.commit()

    async def mark_cancelled(self, run: OptimizationRun) -> OptimizationRun:
        run.status = "CANCELLED"
        await self.db.commit()
        await self.db.refresh(run)
        return run
