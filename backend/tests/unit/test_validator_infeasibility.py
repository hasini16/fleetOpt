"""Unit tests for pre-solve infeasibility diagnostics."""

from __future__ import annotations

from app.core.geo import build_distance_matrix
from app.solver.types import DemandSpec, HubSpec, SolverInput, VehicleTypeSpec
from app.solver.validator import validate_problem


def test_validator_catches_fleet_capacity_exceeded() -> None:
    hubs = [
        HubSpec("A", "Hub A", 17.0, 78.0, 100.0, True),
        HubSpec("B", "Hub B", 17.5, 78.5, 100.0),
    ]
    vt = [VehicleTypeSpec("SMALL", capacity=5.0, owned_count=1, fixed_daily_cost=100.0, cost_per_km=10.0, max_distance_km=500.0, adhoc_cost_per_unit=500.0)]
    problem = SolverInput(
        horizon_days=1,
        hubs=hubs,
        vehicle_types=vt,
        demands=[DemandSpec(1, "A", "B", volume=12.0)],
        distance_matrix_km=build_distance_matrix(hubs),
        allow_adhoc=False,
    )
    issues = validate_problem(problem)
    codes = {i.code for i in issues}
    assert "DAILY_FLEET_CAPACITY_EXCEEDED" in codes


def test_validator_catches_range_exceeded_without_adhoc() -> None:
    hubs = [
        HubSpec("DEL", "Delhi", 28.6139, 77.2090, 100.0, True),
        HubSpec("MAA", "Chennai", 13.0827, 80.2707, 100.0),
    ]
    vt = [VehicleTypeSpec("CITY", capacity=20.0, owned_count=2, fixed_daily_cost=100.0, cost_per_km=10.0, max_distance_km=300.0, adhoc_cost_per_unit=500.0)]
    problem = SolverInput(
        horizon_days=1,
        hubs=hubs,
        vehicle_types=vt,
        demands=[DemandSpec(1, "DEL", "MAA", volume=5.0)],
        distance_matrix_km=build_distance_matrix(hubs),
        allow_adhoc=False,
    )
    issues = validate_problem(problem)
    codes = {i.code for i in issues}
    assert "LANE_EXCEEDS_MAX_RANGE" in codes
