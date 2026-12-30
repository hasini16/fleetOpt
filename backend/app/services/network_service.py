"""Network dataset management service including India 50-hub sample loader."""

from __future__ import annotations

import random
import uuid

from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.geo import compute_hubs_hash
from app.db.models import Hub, VehicleType
from app.repositories.network_repo import NetworkRepository
from app.schemas.network import (
    DemandIn,
    DemandOut,
    HubIn,
    NetworkDetailOut,
    NetworkImportPayload,
    NetworkSummaryOut,
    VehicleTypeIn,
)
from app.solver.types import HubSpec

# 10 major Indian logistics corridors (5 hubs sampled/anchored per corridor -> 50 hubs)
INDIA_CORRIDOR_ANCHORS: list[tuple[str, str, float, float]] = [
    ("DEL", "Delhi NCR", 28.6139, 77.2090),
    ("MUM", "Mumbai", 19.0760, 72.8777),
    ("BLR", "Bengaluru", 12.9716, 77.5946),
    ("HYD", "Hyderabad", 17.3850, 78.4867),
    ("MAA", "Chennai", 13.0827, 80.2707),
    ("CCU", "Kolkata", 22.5726, 88.3639),
    ("PNQ", "Pune", 18.5204, 73.8567),
    ("AMD", "Ahmedabad", 23.0225, 72.5714),
    ("VIZ", "Visakhapatnam", 17.6868, 83.2185),
    ("JAI", "Jaipur", 26.9124, 75.7873),
]


def generate_sample_india_payload(
    hub_count: int = 50,
    horizon_days: int = 15,
    seed: int = 42,
) -> NetworkImportPayload:
    """Generate a realistic synthetic India-corridor hub & fleet dataset."""
    rng = random.Random(seed)
    hubs: list[HubIn] = []

    for idx in range(hub_count):
        anchor_code, anchor_name, base_lat, base_lon = INDIA_CORRIDOR_ANCHORS[
            idx % len(INDIA_CORRIDOR_ANCHORS)
        ]
        ring = idx // len(INDIA_CORRIDOR_ANCHORS)
        if ring == 0:
            code = anchor_code
            name = anchor_name
            lat, lon = base_lat, base_lon
            is_depot = True
            capacity = 650.0
        else:
            code = f"{anchor_code}{ring:02d}"
            name = f"{anchor_name} Satellite {ring}"
            lat = round(base_lat + rng.uniform(-1.35, 1.35), 4)
            lon = round(base_lon + rng.uniform(-1.35, 1.35), 4)
            is_depot = False
            capacity = round(rng.uniform(220.0, 480.0), 1)

        hubs.append(
            HubIn(code=code, name=name, lat=lat, lon=lon, capacity=capacity, is_depot=is_depot)
        )

    vehicle_types = [
        VehicleTypeIn(
            code="HCV_20T",
            capacity=20.0,
            owned_count=18,
            fixed_daily_cost=4800.0,
            cost_per_km=34.0,
            max_distance_km=1600.0,
            adhoc_cost_per_unit=1450.0,
        ),
        VehicleTypeIn(
            code="MCV_12T",
            capacity=12.0,
            owned_count=22,
            fixed_daily_cost=3200.0,
            cost_per_km=25.0,
            max_distance_km=1100.0,
            adhoc_cost_per_unit=1550.0,
        ),
        VehicleTypeIn(
            code="LCV_6T",
            capacity=6.0,
            owned_count=26,
            fixed_daily_cost=1900.0,
            cost_per_km=17.0,
            max_distance_km=650.0,
            adhoc_cost_per_unit=1700.0,
        ),
        VehicleTypeIn(
            code="REEFER_15T",
            capacity=15.0,
            owned_count=12,
            fixed_daily_cost=5600.0,
            cost_per_km=41.0,
            max_distance_km=1400.0,
            adhoc_cost_per_unit=1850.0,
        ),
    ]

    demands: list[DemandIn] = []
    depots = [h.code for h in hubs if h.is_depot]
    spokes = [h.code for h in hubs if not h.is_depot] or depots

    for day in range(1, horizon_days + 1):
        lane_count = max(8, min(30, hub_count // 2))
        for _ in range(lane_count):
            origin = rng.choice(depots)
            dest = rng.choice([c for c in spokes if c != origin])
            volume = round(rng.uniform(3.5, 18.5), 1)
            demands.append(
                DemandIn(
                    day_index=day,
                    origin_code=origin,
                    dest_code=dest,
                    volume=volume,
                    priority=rng.randint(1, 3),
                )
            )

    return NetworkImportPayload(hubs=hubs, vehicle_types=vehicle_types, demands=demands)


class NetworkService:
    """Tenant-scoped business operations for networks and dataset imports."""

    def __init__(self, db: AsyncSession) -> None:
        self.repo = NetworkRepository(db)

    async def create_network(
        self, tenant_id: uuid.UUID, name: str, horizon_days: int
    ) -> NetworkSummaryOut:
        net = await self.repo.create(tenant_id, name, horizon_days)
        return NetworkSummaryOut(
            id=net.id,
            name=net.name,
            horizon_days=net.horizon_days,
            content_hash=net.content_hash,
            hub_count=0,
            vehicle_type_count=0,
            demand_count=0,
            created_at=net.created_at,
            updated_at=net.updated_at,
        )

    async def list_networks(self, tenant_id: uuid.UUID) -> list[NetworkSummaryOut]:
        rows = await self.repo.list_for_tenant(tenant_id)
        return [
            NetworkSummaryOut(
                id=net.id,
                name=net.name,
                horizon_days=net.horizon_days,
                content_hash=net.content_hash,
                hub_count=hc,
                vehicle_type_count=vc,
                demand_count=dc,
                created_at=net.created_at,
                updated_at=net.updated_at,
            )
            for net, hc, vc, dc in rows
        ]

    async def get_network_detail(
        self, tenant_id: uuid.UUID, network_id: uuid.UUID
    ) -> NetworkDetailOut:
        net = await self.repo.get_for_tenant(tenant_id, network_id, with_children=True)
        if net is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Network not found."
            )
        code_by_id = {h.id: h.code for h in net.hubs}
        return NetworkDetailOut(
            id=net.id,
            name=net.name,
            horizon_days=net.horizon_days,
            content_hash=net.content_hash,
            hubs=net.hubs,
            vehicle_types=net.vehicle_types,
            demands=[
                DemandOut(
                    id=d.id,
                    day_index=d.day_index,
                    origin_code=code_by_id.get(d.origin_hub_id, ""),
                    dest_code=code_by_id.get(d.dest_hub_id, ""),
                    volume=d.volume,
                    priority=d.priority,
                )
                for d in net.demands
            ],
            created_at=net.created_at,
            updated_at=net.updated_at,
        )

    async def import_payload(
        self,
        tenant_id: uuid.UUID,
        network_id: uuid.UUID,
        payload: NetworkImportPayload,
    ) -> NetworkDetailOut:
        net = await self.repo.get_for_tenant(tenant_id, network_id)
        if net is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Network not found."
            )

        hub_models = [
            Hub(
                code=h.code,
                name=h.name,
                lat=h.lat,
                lon=h.lon,
                capacity=h.capacity,
                is_depot=h.is_depot,
            )
            for h in payload.hubs
        ]
        vt_models = [
            VehicleType(
                code=vt.code,
                capacity=vt.capacity,
                owned_count=vt.owned_count,
                fixed_daily_cost=vt.fixed_daily_cost,
                cost_per_km=vt.cost_per_km,
                max_distance_km=vt.max_distance_km,
                adhoc_cost_per_unit=vt.adhoc_cost_per_unit,
            )
            for vt in payload.vehicle_types
        ]
        demands_spec = [
            (d.day_index, d.origin_code, d.dest_code, d.volume, d.priority)
            for d in payload.demands
        ]
        hub_specs = [
            HubSpec(
                code=h.code,
                name=h.name,
                lat=h.lat,
                lon=h.lon,
                capacity=h.capacity,
                is_depot=h.is_depot,
            )
            for h in payload.hubs
        ]
        content_hash = compute_hubs_hash(hub_specs)
        await self.repo.replace_contents(net, hub_models, vt_models, demands_spec, content_hash)
        return await self.get_network_detail(tenant_id, network_id)

    async def delete_network(self, tenant_id: uuid.UUID, network_id: uuid.UUID) -> None:
        deleted = await self.repo.delete_for_tenant(tenant_id, network_id)
        if not deleted:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Network not found."
            )
