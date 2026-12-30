"""Unit test verifying OR-Tools MIP beats or matches Greedy baseline."""

from __future__ import annotations

from app.solver.dispatcher import run_solver
from app.solver.types import SolverInput, SolverStatus, SolverStrategy


def test_mip_beats_or_matches_greedy(small_problem: SolverInput) -> None:
    greedy = run_solver(SolverStrategy.GREEDY_BASELINE, small_problem)
    mip = run_solver(SolverStrategy.ORTOOLS_MIP, small_problem)

    assert greedy.status == SolverStatus.SUCCEEDED
    assert mip.status == SolverStatus.SUCCEEDED
    assert mip.total_cost <= greedy.total_cost + 1e-2
    assert not mip.diagnostics
