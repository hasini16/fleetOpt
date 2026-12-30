export type SolverStrategy = "greedy_baseline" | "ortools_mip" | "ortools_vrp_gls";

export interface AuthResponse {
  access_token: string;
  token_type: string;
  tenant_id: string;
  email: string;
}

export interface Hub {
  id: string;
  code: string;
  name: string;
  lat: number;
  lon: number;
  capacity: number;
  is_depot: boolean;
}

export interface VehicleType {
  id: string;
  code: string;
  capacity: number;
  owned_count: number;
  fixed_daily_cost: number;
  cost_per_km: number;
  max_distance_km: number;
  adhoc_cost_per_unit: number;
}

export interface Demand {
  id: string;
  day_index: number;
  origin_code: string;
  dest_code: string;
  volume: number;
  priority: number;
}

export interface NetworkSummary {
  id: string;
  name: string;
  horizon_days: number;
  content_hash: string;
  hub_count: number;
  vehicle_type_count: number;
  demand_count: number;
  created_at: string;
  updated_at: string;
}

export interface NetworkDetail {
  id: string;
  name: string;
  horizon_days: number;
  content_hash: string;
  hubs: Hub[];
  vehicle_types: VehicleType[];
  demands: Demand[];
  created_at: string;
  updated_at: string;
}

export interface DiagnosticIssue {
  code: string;
  severity: "error" | "warning";
  message: string;
  remediation: string;
  context: Record<string, unknown>;
}

export interface ConvergencePoint {
  elapsed_ms: number;
  objective_cost: number;
  optimality_gap: number | null;
}

export interface RouteLeg {
  id: string;
  day_index: number;
  vehicle_type_code: string;
  vehicle_instance_idx: number;
  is_adhoc: boolean;
  origin_code: string;
  dest_code: string;
  distance_km: number;
  load_volume: number;
  leg_cost: number;
  sequence_order: number;
}

export interface OptimizationRun {
  id: string;
  network_id: string;
  comparison_group_id: string | null;
  solver_strategy: SolverStrategy;
  status: string;
  time_limit_seconds: number;
  optimality_gap_target: number;
  allow_adhoc: boolean;
  total_cost: number;
  fixed_cost: number;
  variable_cost: number;
  adhoc_cost: number;
  total_km: number;
  utilization_pct: number;
  optimality_gap: number | null;
  runtime_ms: number;
  diagnostics: DiagnosticIssue[];
  convergence_log: ConvergencePoint[];
  created_at: string;
  completed_at: string | null;
  legs?: RouteLeg[];
}

export interface ComparisonRow {
  run_id: string;
  solver_strategy: SolverStrategy;
  status: string;
  total_cost: number;
  fixed_cost: number;
  variable_cost: number;
  adhoc_cost: number;
  total_km: number;
  utilization_pct: number;
  improvement_vs_greedy_pct: number | null;
  runtime_ms: number;
  optimality_gap: number | null;
}

export interface ComparisonResponse {
  comparison_group_id: string;
  network_id: string;
  rows: ComparisonRow[];
}

export interface WsProgressEvent {
  stage: string;
  elapsed_ms?: number;
  best_cost?: number | null;
  optimality_gap?: number | null;
  message?: string;
}
