"""Pydantic schemas for networks, hubs, vehicle types, and demands."""

from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class HubIn(BaseModel):
    code: str = Field(min_length=1, max_length=32)
    name: str = Field(min_length=1, max_length=120)
    lat: float = Field(ge=-90.0, le=90.0)
    lon: float = Field(ge=-180.0, le=180.0)
    capacity: float = Field(gt=0.0)
    is_depot: bool = False


class HubOut(HubIn):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID


class VehicleTypeIn(BaseModel):
    code: str = Field(min_length=1, max_length=32)
    capacity: float = Field(gt=0.0)
    owned_count: int = Field(ge=0)
    fixed_daily_cost: float = Field(ge=0.0)
    cost_per_km: float = Field(ge=0.0)
    max_distance_km: float = Field(gt=0.0)
    adhoc_cost_per_unit: float = Field(ge=0.0)


class VehicleTypeOut(VehicleTypeIn):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID


class DemandIn(BaseModel):
    day_index: int = Field(ge=1)
    origin_code: str
    dest_code: str
    volume: float = Field(ge=0.0)
    priority: int = Field(default=1, ge=1, le=5)


class DemandOut(BaseModel):
    id: uuid.UUID
    day_index: int
    origin_code: str
    dest_code: str
    volume: float
    priority: int


class NetworkCreate(BaseModel):
    name: str = Field(min_length=1, max_length=180)
    horizon_days: int = Field(default=15, ge=1, le=90)


class NetworkImportPayload(BaseModel):
    hubs: list[HubIn]
    vehicle_types: list[VehicleTypeIn]
    demands: list[DemandIn] = Field(default_factory=list)


class NetworkSummaryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    name: str
    horizon_days: int
    content_hash: str
    hub_count: int = 0
    vehicle_type_count: int = 0
    demand_count: int = 0
    created_at: datetime
    updated_at: datetime


class NetworkDetailOut(BaseModel):
    id: uuid.UUID
    name: str
    horizon_days: int
    content_hash: str
    hubs: list[HubOut]
    vehicle_types: list[VehicleTypeOut]
    demands: list[DemandOut]
    created_at: datetime
    updated_at: datetime
