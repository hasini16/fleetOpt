"""Unit tests ensuring independent verifier catches bad synthetic solutions."""

from __future__ import annotations

from app.solver.types import RouteLegResult, SolverInput, SolverResult, SolverStatus, SolverStrategy
from app.solver.verifier import verify_solution


def test_verifier_catches_unmet_demand_and_overload(small_problem: SolverInput) -> None:
    bad_result = SolverResult(
        status=SolverStatus.SUCCEEDED,
        strategy=SolverStrategy.GREEDY_BASELINE,
        legs=[
            RouteLegResult(
                day_index=1,
                vehicle_type_code="LCV_8T",
                vehicle_instance_idx=0,
                is_adhoc=False,
                origin_code="HYD",
                dest_code="BZA",
                distance_km=small_problem.distance_km("HYD", "BZA"),
                load_volume=12.0,  # exceeds LCV_8T capacity of 8.0
                leg_cost=1000.0,
                sequence_order=0,
            )
        ],
    )
    issues = verify_solution(small_problem, bad_result)
    codes = {i.code for i in issues}
    assert "VERIFIER_UNMET_DEMAND" in codes
    assert "VERIFIER_VEHICLE_CAPACITY_EXCEEDED" in codes
