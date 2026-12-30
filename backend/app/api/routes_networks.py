"""Network dataset CRUD, bulk JSON import, and 50-hub sample seed routes."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_tenant, get_db
from app.db.models import Tenant
from app.schemas.network import (
    NetworkCreate,
    NetworkDetailOut,
    NetworkImportPayload,
    NetworkSummaryOut,
)
from app.services.network_service import NetworkService, generate_sample_india_payload

router = APIRouter(prefix="/api/v1/networks", tags=["networks"])


@router.get("", response_model=list[NetworkSummaryOut])
async def list_networks(
    tenant: Tenant = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
) -> list[NetworkSummaryOut]:
    """List all networks belonging to the authenticated tenant."""
    return await NetworkService(db).list_networks(tenant.id)


@router.post("", response_model=NetworkSummaryOut, status_code=status.HTTP_201_CREATED)
async def create_network(
    payload: NetworkCreate,
    tenant: Tenant = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
) -> NetworkSummaryOut:
    """Create a new empty network dataset."""
    return await NetworkService(db).create_network(
        tenant.id, payload.name, payload.horizon_days
    )


@router.post("/sample", response_model=NetworkDetailOut, status_code=status.HTTP_201_CREATED)
async def create_sample_network(
    hub_count: int = 50,
    horizon_days: int = 15,
    tenant: Tenant = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
) -> NetworkDetailOut:
    """Create and seed a synthetic India-corridor sample network in one click."""
    svc = NetworkService(db)
    summary = await svc.create_network(
        tenant.id,
        name=f"India Corridor {hub_count}-Hub Sample ({horizon_days}d)",
        horizon_days=horizon_days,
    )
    payload = generate_sample_india_payload(hub_count=hub_count, horizon_days=horizon_days)
    return await svc.import_payload(tenant.id, summary.id, payload)


@router.get("/{network_id}", response_model=NetworkDetailOut)
async def get_network(
    network_id: uuid.UUID,
    tenant: Tenant = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
) -> NetworkDetailOut:
    """Retrieve a network with its hubs, fleet classes, and demands."""
    return await NetworkService(db).get_network_detail(tenant.id, network_id)


@router.post("/{network_id}/import", response_model=NetworkDetailOut)
async def import_network_data(
    network_id: uuid.UUID,
    payload: NetworkImportPayload,
    tenant: Tenant = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
) -> NetworkDetailOut:
    """Bulk replace hubs, vehicle types, and demands on a network."""
    return await NetworkService(db).import_payload(tenant.id, network_id, payload)


@router.delete("/{network_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_network(
    network_id: uuid.UUID,
    tenant: Tenant = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
) -> None:
    """Delete a network owned by the authenticated tenant."""
    await NetworkService(db).delete_network(tenant.id, network_id)
