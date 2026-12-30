"""Unit test for OR-Tools VRP Guided Local Search solver."""

from __future__ import annotations

from app.solver.dispatcher import run_solver
from app.solver.types import SolverInput, SolverStatus, SolverStrategy


def test_gls_produces_verified_solution(small_problem: SolverInput) -> None:
    result = run_solver(SolverStrategy.ORTOOLS_VRP_GLS, small_problem)
    assert result.status == SolverStatus.SUCCEEDED
    assert result.total_cost > 0
    assert result.legs
    assert not result.diagnostics
