"""CLI script to seed a demo tenant and the 50-hub India-corridor dataset."""

from __future__ import annotations

import asyncio
import os

from app.core.security import hash_password
from app.db.session import AsyncSessionLocal
from app.repositories.tenant_repo import TenantRepository
from app.services.network_service import NetworkService, generate_sample_india_payload


async def main() -> None:
    email = os.getenv("DEMO_EMAIL", "demo@fleetopt.io")
    password = os.getenv("DEMO_PASSWORD", "FleetOptDemo123!")

    async with AsyncSessionLocal() as db:
        tenant_repo = TenantRepository(db)
        tenant = await tenant_repo.get_by_email(email)
        if tenant is None:
            tenant = await tenant_repo.create(email=email, password_hash=hash_password(password))
            print(f"Created demo tenant: {tenant.email}")
        else:
            print(f"Using existing tenant: {tenant.email}")

        net_svc = NetworkService(db)
        summary = await net_svc.create_network(
            tenant.id,
            name="India Corridor 50-Hub Sample (15d)",
            horizon_days=15,
        )
        payload = generate_sample_india_payload(hub_count=50, horizon_days=15, seed=42)
        detail = await net_svc.import_payload(tenant.id, summary.id, payload)
        print(
            f"Seeded network '{detail.name}' (id={detail.id}): "
            f"{len(detail.hubs)} hubs, {len(detail.vehicle_types)} vehicle types, "
            f"{len(detail.demands)} demand lanes."
        )


if __name__ == "__main__":
    asyncio.run(main())
