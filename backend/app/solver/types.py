"""Pure dataclass contracts for FleetOpt optimization solvers."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from enum import Enum
from typing import Any


class SolverStrategy(str, Enum):
    """Supported optimization solver strategies."""

    GREEDY_BASELINE = "greedy_baseline"
    ORTOOLS_MIP = "ortools_mip"
    ORTOOLS_VRP_GLS = "ortools_vrp_gls"


class SolverStatus(str, Enum):
    """Outcome status emitted by solvers and verification stages."""

    SUCCEEDED = "SUCCEEDED"
    INFEASIBLE = "INFEASIBLE"
    FAILED = "FAILED"


@dataclass(frozen=True)
class HubSpec:
    """Network hub definition used by the solver."""

    code: str
    name: str
    lat: float
    lon: float
    capacity: float
    is_depot: bool = False


@dataclass(frozen=True)
class VehicleTypeSpec:
    """Vehicle fleet class definition with owned and ad-hoc economics."""

    code: str
    capacity: float
    owned_count: int
    fixed_daily_cost: float
    cost_per_km: float
    max_distance_km: float
    adhoc_cost_per_unit: float


@dataclass(frozen=True)
class DemandSpec:
    """Origin-destination shipment demand scheduled on a specific day."""

    day_index: int
    origin_code: str
    dest_code: str
    volume: float
    priority: int = 1


@dataclass(frozen=True)
class SolverInput:
    """Self-contained optimization instance passed to any solver strategy."""

    horizon_days: int
    hubs: list[HubSpec]
    vehicle_types: list[VehicleTypeSpec]
    demands: list[DemandSpec]
    distance_matrix_km: dict[tuple[str, str], float]
    time_limit_seconds: int = 30
    optimality_gap_target: float = 0.01
    allow_adhoc: bool = True
    seed: int = 42

    def hub_map(self) -> dict[str, HubSpec]:
        """Return lookup table of hub code to HubSpec."""
        return {hub.code: hub for hub in self.hubs}

    def vehicle_map(self) -> dict[str, VehicleTypeSpec]:
        """Return lookup table of vehicle code to VehicleTypeSpec."""
        return {vt.code: vt for vt in self.vehicle_types}

    def distance_km(self, origin_code: str, dest_code: str) -> float:
        """Return cached great-circle or road distance in kilometers."""
        if origin_code == dest_code:
            return 0.0
        return float(self.distance_matrix_km[(origin_code, dest_code)])


@dataclass(frozen=True)
class RouteLegResult:
    """Single executed leg in a solved fleet schedule."""

    day_index: int
    vehicle_type_code: str
    vehicle_instance_idx: int
    is_adhoc: bool
    origin_code: str
    dest_code: str
    distance_km: float
    load_volume: float
    leg_cost: float
    sequence_order: int


@dataclass(frozen=True)
class DiagnosticIssue:
    """Structured constraint violation or remediation hint."""

    code: str
    severity: str  # "error" | "warning"
    message: str
    remediation: str
    context: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        """Serialize diagnostic issue to JSON-compatible dictionary."""
        return {
            "code": self.code,
            "severity": self.severity,
            "message": self.message,
            "remediation": self.remediation,
            "context": self.context,
        }


@dataclass(frozen=True)
class ConvergencePoint:
    """Recorded incumbent cost checkpoint during a solve."""

    elapsed_ms: int
    objective_cost: float
    optimality_gap: float | None = None

    def to_dict(self) -> dict[str, Any]:
        """Serialize convergence point to JSON-compatible dictionary."""
        return {
            "elapsed_ms": self.elapsed_ms,
            "objective_cost": round(self.objective_cost, 4),
            "optimality_gap": (
                round(self.optimality_gap, 6) if self.optimality_gap is not None else None
            ),
        }


@dataclass(frozen=True)
class ProgressEvent:
    """Live progress payload emitted to Redis Pub/Sub / WebSocket bridge."""

    stage: str
    elapsed_ms: int
    best_cost: float | None = None
    optimality_gap: float | None = None
    message: str = ""

    def to_dict(self) -> dict[str, Any]:
        """Serialize progress event to JSON-compatible dictionary."""
        return {
            "stage": self.stage,
            "elapsed_ms": self.elapsed_ms,
            "best_cost": round(self.best_cost, 4) if self.best_cost is not None else None,
            "optimality_gap": (
                round(self.optimality_gap, 6) if self.optimality_gap is not None else None
            ),
            "message": self.message,
        }


@dataclass
class SolverResult:
    """Unified output returned by every FleetOpt solver strategy."""

    status: SolverStatus
    strategy: SolverStrategy
    legs: list[RouteLegResult] = field(default_factory=list)
    total_cost: float = 0.0
    fixed_cost: float = 0.0
    variable_cost: float = 0.0
    adhoc_cost: float = 0.0
    total_km: float = 0.0
    utilization_pct: float = 0.0
    optimality_gap: float | None = None
    runtime_ms: int = 0
    diagnostics: list[DiagnosticIssue] = field(default_factory=list)
    convergence_log: list[ConvergencePoint] = field(default_factory=list)


ProgressCallback = Callable[[ProgressEvent], None]
