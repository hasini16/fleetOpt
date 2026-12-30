"""Side-by-side scenario comparison API routes (/api/v1/comparisons/*)."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_tenant, get_db
from app.db.models import Tenant
from app.schemas.comparison import ComparisonRequest, ComparisonResponse
from app.services.comparison_service import ComparisonService

router = APIRouter(prefix="/api/v1/comparisons", tags=["comparisons"])


@router.post("", response_model=ComparisonResponse, status_code=status.HTTP_202_ACCEPTED)
async def create_comparison(
    payload: ComparisonRequest,
    tenant: Tenant = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
) -> ComparisonResponse:
    """Launch multiple solver strategies against the same network for comparison."""
    return await ComparisonService(db).launch_comparison(tenant.id, payload)


@router.get("/{comparison_group_id}", response_model=ComparisonResponse)
async def get_comparison(
    comparison_group_id: uuid.UUID,
    tenant: Tenant = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
) -> ComparisonResponse:
    """Retrieve updated KPIs and greedy-baseline deltas for a comparison group."""
    return await ComparisonService(db).get_comparison(tenant.id, comparison_group_id)
