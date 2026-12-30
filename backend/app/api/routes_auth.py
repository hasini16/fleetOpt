"""Authentication API routes (/api/v1/auth/*)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_tenant, get_db
from app.db.models import Tenant
from app.schemas.auth import LoginRequest, RegisterRequest, TenantOut, TokenResponse
from app.services.auth_service import AuthService

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
async def register(payload: RegisterRequest, db: AsyncSession = Depends(get_db)) -> TokenResponse:
    """Register a new tenant account and return a JWT token."""
    return await AuthService(db).register(payload.email, payload.password)


@router.post("/login", response_model=TokenResponse)
async def login(payload: LoginRequest, db: AsyncSession = Depends(get_db)) -> TokenResponse:
    """Authenticate an existing tenant account."""
    return await AuthService(db).login(payload.email, payload.password)


@router.get("/me", response_model=TenantOut)
async def me(tenant: Tenant = Depends(get_current_tenant)) -> TenantOut:
    """Return the authenticated tenant profile."""
    return TenantOut(id=tenant.id, email=tenant.email)
