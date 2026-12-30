"""FleetOpt Engine optimization solver package.

Pure Python + OR-Tools module with zero web, ORM, or broker dependencies.
"""

from app.solver.dispatcher import run_solver
from app.solver.types import (
    ConvergencePoint,
    DemandSpec,
    DiagnosticIssue,
    HubSpec,
    ProgressEvent,
    RouteLegResult,
    SolverInput,
    SolverResult,
    SolverStatus,
    SolverStrategy,
    VehicleTypeSpec,
)
from app.solver.validator import validate_problem
from app.solver.verifier import verify_solution

__all__ = [
    "ConvergencePoint",
    "DemandSpec",
    "DiagnosticIssue",
    "HubSpec",
    "ProgressEvent",
    "RouteLegResult",
    "SolverInput",
    "SolverResult",
    "SolverStatus",
    "SolverStrategy",
    "VehicleTypeSpec",
    "run_solver",
    "validate_problem",
    "verify_solution",
]
