"""Network, hub, vehicle type, and demand repository with tenant scoping."""

from __future__ import annotations

import uuid

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.db.models import Demand, Hub, Network, VehicleType


class NetworkRepository:
    """Tenant-scoped data access for logistics networks."""

    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def create(self, tenant_id: uuid.UUID, name: str, horizon_days: int) -> Network:
        network = Network(tenant_id=tenant_id, name=name, horizon_days=horizon_days)
        self.db.add(network)
        await self.db.commit()
        await self.db.refresh(network)
        return network

    async def list_for_tenant(self, tenant_id: uuid.UUID) -> list[tuple[Network, int, int, int]]:
        result = await self.db.execute(
            select(Network)
            .where(Network.tenant_id == tenant_id)
            .order_by(Network.updated_at.desc())
        )
        networks = list(result.scalars().all())
        rows: list[tuple[Network, int, int, int]] = []
        for net in networks:
            hc = await self.db.scalar(
                select(func.count()).select_from(Hub).where(Hub.network_id == net.id)
            )
            vc = await self.db.scalar(
                select(func.count())
                .select_from(VehicleType)
                .where(VehicleType.network_id == net.id)
            )
            dc = await self.db.scalar(
                select(func.count()).select_from(Demand).where(Demand.network_id == net.id)
            )
            rows.append((net, int(hc or 0), int(vc or 0), int(dc or 0)))
        return rows

    async def get_for_tenant(
        self, tenant_id: uuid.UUID, network_id: uuid.UUID, with_children: bool = False
    ) -> Network | None:
        stmt = select(Network).where(Network.id == network_id, Network.tenant_id == tenant_id)
        if with_children:
            stmt = stmt.options(
                selectinload(Network.hubs),
                selectinload(Network.vehicle_types),
                selectinload(Network.demands),
            )
        result = await self.db.execute(stmt)
        return result.scalar_one_or_none()

    async def delete_for_tenant(self, tenant_id: uuid.UUID, network_id: uuid.UUID) -> bool:
        net = await self.get_for_tenant(tenant_id, network_id)
        if net is None:
            return False
        await self.db.delete(net)
        await self.db.commit()
        return True

    async def replace_contents(
        self,
        network: Network,
        hubs: list[Hub],
        vehicle_types: list[VehicleType],
        demands_spec: list[tuple[int, str, str, float, int]],
        content_hash: str,
    ) -> None:
        """Atomically replace hubs, fleet classes, and demands on a network."""
        await self.db.execute(delete(Demand).where(Demand.network_id == network.id))
        await self.db.execute(delete(VehicleType).where(VehicleType.network_id == network.id))
        await self.db.execute(delete(Hub).where(Hub.network_id == network.id))

        for hub in hubs:
            hub.network_id = network.id
            self.db.add(hub)
        for vt in vehicle_types:
            vt.network_id = network.id
            self.db.add(vt)
        await self.db.flush()

        hub_id_by_code = {h.code: h.id for h in hubs}
        for day_index, orig_code, dest_code, volume, priority in demands_spec:
            if orig_code not in hub_id_by_code or dest_code not in hub_id_by_code:
                continue
            self.db.add(
                Demand(
                    network_id=network.id,
                    day_index=day_index,
                    origin_hub_id=hub_id_by_code[orig_code],
                    dest_hub_id=hub_id_by_code[dest_code],
                    volume=volume,
                    priority=priority,
                )
            )
        network.content_hash = content_hash
        await self.db.commit()
