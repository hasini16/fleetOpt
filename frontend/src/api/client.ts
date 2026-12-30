import type {
  AuthResponse,
  ComparisonResponse,
  NetworkDetail,
  NetworkSummary,
  OptimizationRun,
  SolverStrategy,
} from "../types";

const API_BASE = (import.meta.env.VITE_API_BASE_URL as string | undefined) ?? "http://localhost:8000";
const WS_BASE = (import.meta.env.VITE_WS_BASE_URL as string | undefined) ?? "ws://localhost:8000";
const TOKEN_KEY = "fleetopt_token";

export function getToken(): string | null {
  return localStorage.getItem(TOKEN_KEY);
}

export function setToken(token: string): void {
  localStorage.setItem(TOKEN_KEY, token);
}

export function clearToken(): void {
  localStorage.removeItem(TOKEN_KEY);
}

export function buildWsUrl(path: string): string {
  return `${WS_BASE.replace(/\/$/, "")}${path}`;
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const token = getToken();
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
    ...(init.headers as Record<string, string> | undefined),
  };
  if (token) {
    headers.Authorization = `Bearer ${token}`;
  }

  const res = await fetch(`${API_BASE.replace(/\/$/, "")}${path}`, {
    ...init,
    headers,
  });

  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    try {
      const err = (await res.json()) as { detail?: string };
      if (err.detail) detail = err.detail;
    } catch {
      // Keep default status message
    }
    throw new Error(detail);
  }

  if (res.status === 204) {
    return undefined as T;
  }
  return (await res.json()) as T;
}

export const api = {
  register: (email: string, password: string) =>
    request<AuthResponse>("/api/v1/auth/register", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    }),
  login: (email: string, password: string) =>
    request<AuthResponse>("/api/v1/auth/login", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    }),
  listNetworks: () => request<NetworkSummary[]>("/api/v1/networks"),
  getNetwork: (id: string) => request<NetworkDetail>(`/api/v1/networks/${id}`),
  createSampleNetwork: (hubCount = 50, horizonDays = 15) =>
    request<NetworkDetail>(
      `/api/v1/networks/sample?hub_count=${hubCount}&horizon_days=${horizonDays}`,
      { method: "POST" }
    ),
  deleteNetwork: (id: string) => request<void>(`/api/v1/networks/${id}`, { method: "DELETE" }),
  submitRun: (payload: {
    network_id: string;
    solver_strategy: SolverStrategy;
    time_limit_seconds: number;
    optimality_gap_target: number;
    allow_adhoc: boolean;
  }) =>
    request<{ run_id: string; status: string; ws_path: string }>("/api/v1/runs", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  listRuns: (networkId?: string) =>
    request<OptimizationRun[]>(
      networkId ? `/api/v1/runs?network_id=${networkId}` : "/api/v1/runs"
    ),
  getRun: (runId: string) => request<OptimizationRun>(`/api/v1/runs/${runId}`),
  cancelRun: (runId: string) =>
    request<OptimizationRun>(`/api/v1/runs/${runId}/cancel`, { method: "POST" }),
  createComparison: (payload: {
    network_id: string;
    strategies: SolverStrategy[];
    time_limit_seconds: number;
    optimality_gap_target: number;
    allow_adhoc: boolean;
  }) =>
    request<ComparisonResponse>("/api/v1/comparisons", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  getComparison: (groupId: string) =>
    request<ComparisonResponse>(`/api/v1/comparisons/${groupId}`),
};
