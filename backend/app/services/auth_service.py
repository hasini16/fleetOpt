"""Authentication business logic for multi-tenant registration and login."""

from __future__ import annotations

from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import create_access_token, hash_password, verify_password
from app.repositories.tenant_repo import TenantRepository
from app.schemas.auth import TokenResponse


class AuthService:
    """Handles tenant account creation and JWT token issuance."""

    def __init__(self, db: AsyncSession) -> None:
        self.repo = TenantRepository(db)

    async def register(self, email: str, password: str) -> TokenResponse:
        existing = await self.repo.get_by_email(email)
        if existing is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="An account with this email already exists.",
            )
        tenant = await self.repo.create(email=email, password_hash=hash_password(password))
        token = create_access_token(str(tenant.id), {"email": tenant.email})
        return TokenResponse(access_token=token, tenant_id=tenant.id, email=tenant.email)

    async def login(self, email: str, password: str) -> TokenResponse:
        tenant = await self.repo.get_by_email(email)
        if tenant is None or not verify_password(password, tenant.password_hash):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid email or password.",
            )
        token = create_access_token(str(tenant.id), {"email": tenant.email})
        return TokenResponse(access_token=token, tenant_id=tenant.id, email=tenant.email)
