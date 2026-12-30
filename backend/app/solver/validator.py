"""Pre-solve infeasibility diagnostics and constraint sanity checks."""

from __future__ import annotations

from collections import defaultdict

from app.solver.types import DiagnosticIssue, SolverInput


def validate_problem(problem: SolverInput) -> list[DiagnosticIssue]:
    """Check whether an optimization instance is mathematically feasible.

    Runs prior to invoking any solver so impossible instances fail fast with
    actionable remediation guidance.
    """
    issues: list[DiagnosticIssue] = []

    if problem.horizon_days < 1:
        issues.append(
            DiagnosticIssue(
                code="INVALID_HORIZON",
                severity="error",
                message=f"horizon_days must be >= 1, got {problem.horizon_days}.",
                remediation="Set horizon_days to a positive integer (e.g., 15).",
            )
        )

    if not problem.hubs:
        issues.append(
            DiagnosticIssue(
                code="NO_HUBS",
                severity="error",
                message="Network contains zero hubs.",
                remediation="Add at least two hubs or load the 50-hub sample dataset.",
            )
        )

    if not problem.vehicle_types:
        issues.append(
            DiagnosticIssue(
                code="NO_VEHICLES",
                severity="error",
                message="Network defines zero vehicle types.",
                remediation="Add at least one vehicle type with positive capacity and range.",
            )
        )

    hub_map = problem.hub_map()
    for hub in problem.hubs:
        if hub.capacity <= 0:
            issues.append(
                DiagnosticIssue(
                    code="INVALID_HUB_CAPACITY",
                    severity="error",
                    message=f"Hub {hub.code} has non-positive capacity ({hub.capacity}).",
                    remediation=f"Set Hub {hub.code} capacity to a value greater than 0.",
                    context={"hub_code": hub.code, "capacity": hub.capacity},
                )
            )

    max_vehicle_range = 0.0
    total_owned_daily_capacity = 0.0
    for vt in problem.vehicle_types:
        if vt.capacity <= 0:
            issues.append(
                DiagnosticIssue(
                    code="INVALID_VEHICLE_CAPACITY",
                    severity="error",
                    message=f"Vehicle type {vt.code} has non-positive capacity ({vt.capacity}).",
                    remediation=f"Set vehicle {vt.code} capacity > 0.",
                    context={"vehicle_type": vt.code, "capacity": vt.capacity},
                )
            )
        if vt.max_distance_km <= 0:
            issues.append(
                DiagnosticIssue(
                    code="INVALID_VEHICLE_RANGE",
                    severity="error",
                    message=f"Vehicle type {vt.code} has non-positive max_distance_km ({vt.max_distance_km}).",
                    remediation=f"Set vehicle {vt.code} max_distance_km > 0.",
                    context={"vehicle_type": vt.code, "max_distance_km": vt.max_distance_km},
                )
            )
        if vt.owned_count < 0:
            issues.append(
                DiagnosticIssue(
                    code="NEGATIVE_VEHICLE_COUNT",
                    severity="error",
                    message=f"Vehicle type {vt.code} has negative owned_count ({vt.owned_count}).",
                    remediation=f"Set owned_count for {vt.code} to 0 or greater.",
                    context={"vehicle_type": vt.code, "owned_count": vt.owned_count},
                )
            )
        max_vehicle_range = max(max_vehicle_range, vt.max_distance_km)
        total_owned_daily_capacity += vt.capacity * max(vt.owned_count, 0)

    daily_volume: dict[int, float] = defaultdict(float)
    hub_daily_volume: dict[tuple[int, str], float] = defaultdict(float)

    for demand in problem.demands:
        if demand.volume < 0:
            issues.append(
                DiagnosticIssue(
                    code="NEGATIVE_DEMAND",
                    severity="error",
                    message=(
                        f"Day {demand.day_index} lane {demand.origin_code}->{demand.dest_code} "
                        f"has negative volume ({demand.volume})."
                    ),
                    remediation="Ensure all demand volumes are >= 0.",
                )
            )
            continue

        if demand.day_index < 1 or demand.day_index > problem.horizon_days:
            issues.append(
                DiagnosticIssue(
                    code="DEMAND_OUT_OF_HORIZON",
                    severity="error",
                    message=(
                        f"Demand on day {demand.day_index} falls outside horizon "
                        f"1..{problem.horizon_days}."
                    ),
                    remediation="Adjust demand day_index or increase horizon_days.",
                    context={"day_index": demand.day_index},
                )
            )
            continue

        if demand.origin_code not in hub_map or demand.dest_code not in hub_map:
            issues.append(
                DiagnosticIssue(
                    code="UNKNOWN_HUB_IN_DEMAND",
                    severity="error",
                    message=(
                        f"Demand references unknown hub pair "
                        f"{demand.origin_code}->{demand.dest_code}."
                    ),
                    remediation="Verify all demand origin and destination codes exist in hubs.",
                )
            )
            continue

        if demand.origin_code == demand.dest_code or demand.volume == 0:
            continue

        key = (demand.origin_code, demand.dest_code)
        if key not in problem.distance_matrix_km:
            issues.append(
                DiagnosticIssue(
                    code="MISSING_DISTANCE",
                    severity="error",
                    message=f"Missing distance entry for lane {demand.origin_code}->{demand.dest_code}.",
                    remediation="Recompute the Haversine distance matrix for this network.",
                )
            )
            continue

        dist_km = problem.distance_km(demand.origin_code, demand.dest_code)
        if max_vehicle_range > 0 and dist_km > max_vehicle_range and not problem.allow_adhoc:
            issues.append(
                DiagnosticIssue(
                    code="LANE_EXCEEDS_MAX_RANGE",
                    severity="error",
                    message=(
                        f"Day {demand.day_index} lane {demand.origin_code}->{demand.dest_code} "
                        f"distance ({dist_km:.1f} km) exceeds max vehicle range "
                        f"({max_vehicle_range:.1f} km) with ad-hoc disabled."
                    ),
                    remediation=(
                        "Increase max_distance_km on a long-haul vehicle type or enable "
                        "ad-hoc capacity hiring."
                    ),
                    context={
                        "day_index": demand.day_index,
                        "origin": demand.origin_code,
                        "dest": demand.dest_code,
                        "distance_km": round(dist_km, 2),
                        "max_range_km": round(max_vehicle_range, 2),
                    },
                )
            )

        daily_volume[demand.day_index] += demand.volume
        hub_daily_volume[(demand.day_index, demand.dest_code)] += demand.volume

    for day, volume in sorted(daily_volume.items()):
        if not problem.allow_adhoc and volume > total_owned_daily_capacity + 1e-6:
            shortfall = volume - total_owned_daily_capacity
            issues.append(
                DiagnosticIssue(
                    code="DAILY_FLEET_CAPACITY_EXCEEDED",
                    severity="error",
                    message=(
                        f"Day {day} total demand ({volume:.1f} units) exceeds owned fleet "
                        f"capacity ({total_owned_daily_capacity:.1f} units) by {shortfall:.1f} units."
                    ),
                    remediation=(
                        f"Enable ad-hoc hiring or add at least {shortfall:.1f} units of daily "
                        f"vehicle capacity."
                    ),
                    context={
                        "day_index": day,
                        "total_demand": round(volume, 2),
                        "fleet_capacity": round(total_owned_daily_capacity, 2),
                        "shortfall": round(shortfall, 2),
                    },
                )
            )

    for (day, hub_code), vol in sorted(hub_daily_volume.items()):
        hub = hub_map[hub_code]
        if vol > hub.capacity + 1e-6:
            issues.append(
                DiagnosticIssue(
                    code="HUB_CAPACITY_EXCEEDED",
                    severity="error",
                    message=(
                        f"Day {day} inbound volume at Hub {hub_code} ({vol:.1f} units) "
                        f"exceeds hub capacity ({hub.capacity:.1f} units)."
                    ),
                    remediation=(
                        f"Increase Hub {hub_code} capacity by at least "
                        f"{vol - hub.capacity:.1f} units or rebalance day {day} demand."
                    ),
                    context={
                        "day_index": day,
                        "hub_code": hub_code,
                        "inbound_volume": round(vol, 2),
                        "hub_capacity": round(hub.capacity, 2),
                    },
                )
            )

    return issues
