"""Shared pytest fixtures for FleetOpt unit and integration tests."""

from __future__ import annotations

import pytest

from app.core.geo import build_distance_matrix
from app.solver.types import DemandSpec, HubSpec, SolverInput, VehicleTypeSpec


@pytest.fixture
def small_problem() -> SolverInput:
    """Return a compact 6-hub, 2-day, 2-vehicle-type feasible fixture."""
    hubs = [
        HubSpec("HYD", "Hyderabad", 17.3850, 78.4867, capacity=200.0, is_depot=True),
        HubSpec("VIZ", "Visakhapatnam", 17.6868, 83.2185, capacity=150.0),
        HubSpec("BZA", "Vijayawada", 16.5062, 80.6480, capacity=150.0),
        HubSpec("BLR", "Bengaluru", 12.9716, 77.5946, capacity=200.0),
        HubSpec("MAA", "Chennai", 13.0827, 80.2707, capacity=200.0),
        HubSpec("PNQ", "Pune", 18.5204, 73.8567, capacity=150.0),
    ]
    vehicle_types = [
        VehicleTypeSpec(
            code="HCV_20T",
            capacity=20.0,
            owned_count=4,
            fixed_daily_cost=4500.0,
            cost_per_km=32.0,
            max_distance_km=1500.0,
            adhoc_cost_per_unit=1600.0,
        ),
        VehicleTypeSpec(
            code="LCV_8T",
            capacity=8.0,
            owned_count=4,
            fixed_daily_cost=2000.0,
            cost_per_km=18.0,
            max_distance_km=800.0,
            adhoc_cost_per_unit=1800.0,
        ),
    ]
    demands = [
        DemandSpec(day_index=1, origin_code="HYD", dest_code="BZA", volume=6.0),
        DemandSpec(day_index=1, origin_code="HYD", dest_code="VIZ", volume=12.0),
        DemandSpec(day_index=1, origin_code="HYD", dest_code="PNQ", volume=10.0),
        DemandSpec(day_index=2, origin_code="HYD", dest_code="BLR", volume=14.0),
        DemandSpec(day_index=2, origin_code="HYD", dest_code="MAA", volume=7.0),
    ]
    dist_matrix = build_distance_matrix(hubs)
    return SolverInput(
        horizon_days=2,
        hubs=hubs,
        vehicle_types=vehicle_types,
        demands=demands,
        distance_matrix_km=dist_matrix,
        time_limit_seconds=10,
        optimality_gap_target=0.01,
        allow_adhoc=True,
    )
