"""FastAPI application factory for FleetOpt Engine."""

from __future__ import annotations

import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from app.api import (
    routes_auth,
    routes_comparisons,
    routes_health,
    routes_networks,
    routes_runs,
    routes_ws,
)
from app.config import get_settings
from app.logging_config import configure_logging


@asynccontextmanager
async def lifespan(_: FastAPI):
    settings = get_settings()
    configure_logging(settings.log_level)
    yield


def create_app() -> FastAPI:
    """Create and configure the FleetOpt Engine FastAPI application."""
    settings = get_settings()
    app = FastAPI(
        title=settings.app_name,
        version="1.0.0",
        description="Distributed Multi-Constraint Vehicle Routing & Line-Haul Optimization Platform",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.middleware("http")
    async def request_id_middleware(request: Request, call_next):
        request_id = request.headers.get("X-Request-ID") or str(uuid.uuid4())
        request.state.request_id = request_id
        response = await call_next(request)
        response.headers["X-Request-ID"] = request_id
        return response

    app.include_router(routes_health.router)
    app.include_router(routes_auth.router)
    app.include_router(routes_networks.router)
    app.include_router(routes_runs.router)
    app.include_router(routes_comparisons.router)
    app.include_router(routes_ws.router)
    return app


app = create_app()
