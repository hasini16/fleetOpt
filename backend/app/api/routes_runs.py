"""Optimization run lifecycle API routes (/api/v1/runs/*)."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_tenant, get_db
from app.db.models import Tenant
from app.schemas.run import RunAcceptedOut, RunCreateRequest, RunDetailOut, RunOut
from app.services.run_service import RunService

router = APIRouter(prefix="/api/v1/runs", tags=["runs"])


@router.post("", response_model=RunAcceptedOut, status_code=status.HTTP_202_ACCEPTED)
async def submit_run(
    payload: RunCreateRequest,
    tenant: Tenant = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
) -> RunAcceptedOut:
    """Submit an asynchronous optimization job and return HTTP 202 with run_id."""
    return await RunService(db).submit_run(tenant.id, payload)


@router.get("", response_model=list[RunOut])
async def list_runs(
    network_id: uuid.UUID | None = None,
    tenant: Tenant = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
) -> list[RunOut]:
    """List recent optimization runs for the authenticated tenant."""
    return await RunService(db).list_runs(tenant.id, network_id=network_id)


@router.get("/{run_id}", response_model=RunDetailOut)
async def get_run(
    run_id: uuid.UUID,
    tenant: Tenant = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
) -> RunDetailOut:
    """Fetch run status, KPIs, diagnostics, convergence log, and solved route legs."""
    return await RunService(db).get_run(tenant.id, run_id)


@router.post("/{run_id}/cancel", response_model=RunOut)
async def cancel_run(
    run_id: uuid.UUID,
    tenant: Tenant = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
) -> RunOut:
    """Revoke an active Celery optimization job and mark it CANCELLED."""
    return await RunService(db).cancel_run(tenant.id, run_id)
