"""Unit test for deterministic greedy baseline solver."""

from __future__ import annotations

from app.solver.dispatcher import run_solver
from app.solver.types import SolverInput, SolverStatus, SolverStrategy


def test_greedy_produces_verified_solution(small_problem: SolverInput) -> None:
    result = run_solver(SolverStrategy.GREEDY_BASELINE, small_problem)
    assert result.status == SolverStatus.SUCCEEDED
    assert result.total_cost > 0
    assert result.legs
    assert not result.diagnostics
