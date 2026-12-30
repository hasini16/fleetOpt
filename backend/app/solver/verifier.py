"""Independent post-solve constraint verifier.

Never trust a solver blindly: every route plan produced by Greedy, MIP, or GLS
must pass this checker before being persisted as SUCCEEDED.
"""

from __future__ import annotations

from collections import defaultdict

from app.solver.types import DiagnosticIssue, SolverInput, SolverResult

_TOL = 1e-4


def verify_solution(problem: SolverInput, result: SolverResult) -> list[DiagnosticIssue]:
    """Independently verify demand coverage, capacity, range, and fleet limits."""
    issues: list[DiagnosticIssue] = []
    vt_map = problem.vehicle_map()
    hub_map = problem.hub_map()

    required_by_lane: dict[tuple[int, str, str], float] = defaultdict(float)
    for d in problem.demands:
        if d.origin_code != d.dest_code and d.volume > 0:
            required_by_lane[(d.day_index, d.origin_code, d.dest_code)] += d.volume

    delivered_by_lane: dict[tuple[int, str, str], float] = defaultdict(float)
    vehicle_day_distance: dict[tuple[int, str, int], float] = defaultdict(float)
    vehicle_day_load: dict[tuple[int, str, int], float] = defaultdict(float)
    owned_instances_per_day: dict[tuple[int, str], set[int]] = defaultdict(set)
    hub_inbound_day: dict[tuple[int, str], float] = defaultdict(float)

    for leg in result.legs:
        if leg.day_index < 1 or leg.day_index > problem.horizon_days:
            issues.append(
                DiagnosticIssue(
                    code="VERIFIER_DAY_OUT_OF_RANGE",
                    severity="error",
                    message=f"Leg scheduled on invalid day {leg.day_index}.",
                    remediation="Ensure solver schedules legs strictly within 1..horizon_days.",
                )
            )
            continue

        if leg.origin_code not in hub_map or leg.dest_code not in hub_map:
            issues.append(
                DiagnosticIssue(
                    code="VERIFIER_UNKNOWN_HUB",
                    severity="error",
                    message=f"Leg references unknown hub {leg.origin_code}->{leg.dest_code}.",
                    remediation="Check solver hub index mapping.",
                )
            )
            continue

        if leg.load_volume < -_TOL:
            issues.append(
                DiagnosticIssue(
                    code="VERIFIER_NEGATIVE_LOAD",
                    severity="error",
                    message=f"Leg carries negative volume ({leg.load_volume:.2f}).",
                    remediation="Enforce non-negative flow variables.",
                )
            )

        expected_dist = problem.distance_km(leg.origin_code, leg.dest_code)
        if abs(leg.distance_km - expected_dist) > 0.5:
            issues.append(
                DiagnosticIssue(
                    code="VERIFIER_DISTANCE_MISMATCH",
                    severity="error",
                    message=(
                        f"Leg {leg.origin_code}->{leg.dest_code} distance {leg.distance_km:.2f} "
                        f"does not match matrix distance {expected_dist:.2f}."
                    ),
                    remediation="Use exact cached distance matrix values.",
                )
            )

        delivered_by_lane[(leg.day_index, leg.origin_code, leg.dest_code)] += leg.load_volume
        hub_inbound_day[(leg.day_index, leg.dest_code)] += leg.load_volume

        if leg.is_adhoc:
            if not problem.allow_adhoc:
                issues.append(
                    DiagnosticIssue(
                        code="VERIFIER_DISALLOWED_ADHOC",
                        severity="error",
                        message=(
                            f"Ad-hoc leg used on day {leg.day_index} lane "
                            f"{leg.origin_code}->{leg.dest_code} when ad-hoc is disabled."
                        ),
                        remediation="Disable ad-hoc fallback in solver or allow ad-hoc hiring.",
                    )
                )
            continue

        vt = vt_map.get(leg.vehicle_type_code)
        if vt is None:
            issues.append(
                DiagnosticIssue(
                    code="VERIFIER_UNKNOWN_VEHICLE",
                    severity="error",
                    message=f"Leg uses unknown vehicle type '{leg.vehicle_type_code}'.",
                    remediation="Ensure vehicle_type_code matches network vehicle types.",
                )
            )
            continue

        key = (leg.day_index, leg.vehicle_type_code, leg.vehicle_instance_idx)
        vehicle_day_distance[key] += leg.distance_km
        vehicle_day_load[key] += leg.load_volume
        owned_instances_per_day[(leg.day_index, leg.vehicle_type_code)].add(
            leg.vehicle_instance_idx
        )

    # 1. Demand satisfaction check
    for lane_key, req_vol in sorted(required_by_lane.items()):
        del_vol = delivered_by_lane.get(lane_key, 0.0)
        if del_vol + _TOL < req_vol:
            day, orig, dest = lane_key
            issues.append(
                DiagnosticIssue(
                    code="VERIFIER_UNMET_DEMAND",
                    severity="error",
                    message=(
                        f"Day {day} lane {orig}->{dest} unmet demand: "
                        f"delivered {del_vol:.2f} < required {req_vol:.2f}."
                    ),
                    remediation="Increase fleet capacity, range, or enable ad-hoc hiring.",
                    context={"day_index": day, "origin": orig, "dest": dest},
                )
            )

    # 2. Owned vehicle count, capacity, and max daily range checks
    for (day, vcode), inst_set in sorted(owned_instances_per_day.items()):
        vt = vt_map[vcode]
        if len(inst_set) > vt.owned_count:
            issues.append(
                DiagnosticIssue(
                    code="VERIFIER_FLEET_COUNT_EXCEEDED",
                    severity="error",
                    message=(
                        f"Day {day} used {len(inst_set)} {vcode} vehicles, "
                        f"exceeding owned count {vt.owned_count}."
                    ),
                    remediation=f"Increase {vcode} owned_count or offload excess demand.",
                )
            )

    for (day, vcode, vidx), load in sorted(vehicle_day_load.items()):
        vt = vt_map[vcode]
        if load > vt.capacity + _TOL:
            issues.append(
                DiagnosticIssue(
                    code="VERIFIER_VEHICLE_CAPACITY_EXCEEDED",
                    severity="error",
                    message=(
                        f"Day {day} vehicle {vcode}#{vidx} load {load:.2f} "
                        f"exceeds capacity {vt.capacity:.2f}."
                    ),
                    remediation="Split lane demand across multiple vehicles or larger class.",
                )
            )

    for (day, vcode, vidx), dist in sorted(vehicle_day_distance.items()):
        vt = vt_map[vcode]
        if dist > vt.max_distance_km + _TOL:
            issues.append(
                DiagnosticIssue(
                    code="VERIFIER_VEHICLE_RANGE_EXCEEDED",
                    severity="error",
                    message=(
                        f"Day {day} vehicle {vcode}#{vidx} distance {dist:.2f} km "
                        f"exceeds max range {vt.max_distance_km:.2f} km."
                    ),
                    remediation="Reassign long-haul lanes to a longer-range vehicle type.",
                )
            )

    # 3. Hub capacity checks
    for (day, hub_code), inbound in sorted(hub_inbound_day.items()):
        hub = hub_map[hub_code]
        if inbound > hub.capacity + _TOL:
            issues.append(
                DiagnosticIssue(
                    code="VERIFIER_HUB_CAPACITY_EXCEEDED",
                    severity="error",
                    message=(
                        f"Day {day} Hub {hub_code} inbound volume {inbound:.2f} "
                        f"exceeds capacity {hub.capacity:.2f}."
                    ),
                    remediation=f"Increase Hub {hub_code} capacity.",
                )
            )

    return issues
