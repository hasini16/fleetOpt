"""Strategy registry, pre-solve validation, and post-solve verification bridge."""

from __future__ import annotations

import time
from collections.abc import Callable

from app.solver.gls_solver import solve_gls
from app.solver.greedy_baseline import solve_greedy
from app.solver.mip_solver import solve_mip
from app.solver.types import (
    ProgressCallback,
    ProgressEvent,
    SolverInput,
    SolverResult,
    SolverStatus,
    SolverStrategy,
)
from app.solver.validator import validate_problem
from app.solver.verifier import verify_solution

SolverFn = Callable[[SolverInput, ProgressCallback | None], SolverResult]

SOLVER_REGISTRY: dict[SolverStrategy, SolverFn] = {
    SolverStrategy.GREEDY_BASELINE: solve_greedy,
    SolverStrategy.ORTOOLS_MIP: solve_mip,
    SolverStrategy.ORTOOLS_VRP_GLS: solve_gls,
}


def run_solver(
    strategy: SolverStrategy,
    problem: SolverInput,
    progress_cb: ProgressCallback | None = None,
) -> SolverResult:
    """Validate inputs, dispatch chosen solver, and independently verify output."""
    start = time.perf_counter()

    if progress_cb is not None:
        progress_cb(
            ProgressEvent(stage="VALIDATING", elapsed_ms=0, message="Validating constraints.")
        )

    pre_issues = validate_problem(problem)
    if any(issue.severity == "error" for issue in pre_issues):
        return SolverResult(
            status=SolverStatus.INFEASIBLE,
            strategy=strategy,
            runtime_ms=int((time.perf_counter() - start) * 1000),
            diagnostics=pre_issues,
        )

    solver_fn = SOLVER_REGISTRY.get(strategy)
    if solver_fn is None:
        raise ValueError(f"Unsupported solver strategy: {strategy}")

    result = solver_fn(problem, progress_cb)
    if result.status != SolverStatus.SUCCEEDED:
        return result

    post_issues = verify_solution(problem, result)
    if any(issue.severity == "error" for issue in post_issues):
        return SolverResult(
            status=SolverStatus.FAILED,
            strategy=strategy,
            legs=result.legs,
            total_cost=result.total_cost,
            fixed_cost=result.fixed_cost,
            variable_cost=result.variable_cost,
            adhoc_cost=result.adhoc_cost,
            total_km=result.total_km,
            utilization_pct=result.utilization_pct,
            optimality_gap=result.optimality_gap,
            runtime_ms=result.runtime_ms,
            diagnostics=post_issues,
            convergence_log=result.convergence_log,
        )

    return result
