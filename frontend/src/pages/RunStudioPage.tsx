import React, { useEffect, useRef, useState } from "react";
import { Play, Square } from "lucide-react";
import { api, buildWsUrl } from "../api/client";
import { ConvergenceChart } from "../components/ConvergenceChart";
import { DaySlider } from "../components/DaySlider";
import { DiagnosticBanner } from "../components/DiagnosticBanner";
import { RouteMap } from "../components/RouteMap";
import type {
  ConvergencePoint,
  NetworkDetail,
  NetworkSummary,
  OptimizationRun,
  SolverStrategy,
  WsProgressEvent,
} from "../types";

export const RunStudioPage: React.FC = () => {
  const [networks, setNetworks] = useState<NetworkSummary[]>([]);
  const [networkId, setNetworkId] = useState("");
  const [networkDetail, setNetworkDetail] = useState<NetworkDetail | null>(null);
  const [strategy, setStrategy] = useState<SolverStrategy>("ortools_mip");
  const [timeLimit, setTimeLimit] = useState(20);
  const [allowAdhoc, setAllowAdhoc] = useState(true);
  const [activeRun, setActiveRun] = useState<OptimizationRun | null>(null);
  const [statusMsg, setStatusMsg] = useState<string>("");
  const [convergence, setConvergence] = useState<ConvergencePoint[]>([]);
  const [selectedDay, setSelectedDay] = useState<number | null>(1);
  const [running, setRunning] = useState(false);
  const wsRef = useRef<WebSocket | null>(null);

  useEffect(() => {
    void api.listNetworks().then((list) => {
      setNetworks(list);
      if (list.length > 0) setNetworkId(list[0].id);
    });
    return () => wsRef.current?.close();
  }, []);

  useEffect(() => {
    if (!networkId) return;
    void api.getNetwork(networkId).then(setNetworkDetail);
  }, [networkId]);

  const handleOptimize = async () => {
    if (!networkId) return;
    setRunning(true);
    setConvergence([]);
    setStatusMsg("Submitting job to isolated solver worker...");
    try {
      const accepted = await api.submitRun({
        network_id: networkId,
        solver_strategy: strategy,
        time_limit_seconds: timeLimit,
        optimality_gap_target: 0.01,
        allow_adhoc: allowAdhoc,
      });

      const ws = new WebSocket(buildWsUrl(accepted.ws_path));
      wsRef.current = ws;
      ws.onmessage = async (evt) => {
        const event = JSON.parse(evt.data) as WsProgressEvent;
        setStatusMsg(`${event.stage}: ${event.message ?? ""}`);
        if (event.best_cost !== undefined && event.best_cost !== null && event.elapsed_ms !== undefined) {
          setConvergence((prev) => [
            ...prev,
            {
              elapsed_ms: event.elapsed_ms ?? 0,
              objective_cost: event.best_cost ?? 0,
              optimality_gap: event.optimality_gap ?? null,
            },
          ]);
        }
        if (["SUCCEEDED", "INFEASIBLE", "FAILED", "CANCELLED"].includes(event.stage)) {
          const finalRun = await api.getRun(accepted.run_id);
          setActiveRun(finalRun);
          if (finalRun.convergence_log?.length) setConvergence(finalRun.convergence_log);
          setRunning(false);
          ws.close();
        }
      };
      ws.onerror = async () => {
        const fallback = await api.getRun(accepted.run_id);
        setActiveRun(fallback);
        setRunning(false);
      };
    } catch (err) {
      setStatusMsg(err instanceof Error ? err.message : "Failed to submit run");
      setRunning(false);
    }
  };

  const handleCancel = async () => {
    if (!activeRun) return;
    await api.cancelRun(activeRun.id);
    setRunning(false);
    setStatusMsg("Run cancelled.");
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-end gap-3 bg-slate-900 border border-slate-800 rounded-xl p-4">
        <div className="flex-1 min-w-[200px]">
          <label className="block text-[11px] text-slate-400 mb-1">Network</label>
          <select
            value={networkId}
            onChange={(e) => setNetworkId(e.target.value)}
            className="w-full px-3 py-2 rounded-lg bg-slate-950 border border-slate-700 text-sm"
          >
            {networks.map((n) => (
              <option key={n.id} value={n.id}>{n.name}</option>
            ))}
          </select>
        </div>

        <div className="w-48">
          <label className="block text-[11px] text-slate-400 mb-1">Solver Strategy</label>
          <select
            value={strategy}
            onChange={(e) => setStrategy(e.target.value as SolverStrategy)}
            className="w-full px-3 py-2 rounded-lg bg-slate-950 border border-slate-700 text-sm"
          >
            <option value="greedy_baseline">Greedy Baseline</option>
            <option value="ortools_mip">OR-Tools MIP</option>
            <option value="ortools_vrp_gls">OR-Tools VRP GLS</option>
          </select>
        </div>

        <div className="w-28">
          <label className="block text-[11px] text-slate-400 mb-1">Time Budget (s)</label>
          <input
            type="number"
            min={1}
            max={120}
            value={timeLimit}
            onChange={(e) => setTimeLimit(Number(e.target.value))}
            className="w-full px-3 py-2 rounded-lg bg-slate-950 border border-slate-700 text-sm"
          />
        </div>

        <label className="flex items-center gap-2 text-xs text-slate-300 pb-2.5">
          <input
            type="checkbox"
            checked={allowAdhoc}
            onChange={(e) => setAllowAdhoc(e.target.checked)}
            className="accent-indigo-500"
          />
          Allow Ad-hoc
        </label>

        {running ? (
          <button
            onClick={handleCancel}
            className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-rose-600 hover:bg-rose-500 text-sm font-medium text-white"
          >
            <Square className="w-4 h-4" /> Cancel
          </button>
        ) : (
          <button
            onClick={handleOptimize}
            disabled={!networkId}
            className="inline-flex items-center gap-2 px-5 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-500 disabled:opacity-50 text-sm font-medium text-white"
          >
            <Play className="w-4 h-4" /> Optimize
          </button>
        )}
      </div>

      {statusMsg && (
        <div className="text-xs text-indigo-300 bg-indigo-950/30 border border-indigo-500/30 rounded-lg px-3 py-2 font-mono">
          {statusMsg}
        </div>
      )}

      {activeRun?.diagnostics?.length ? <DiagnosticBanner issues={activeRun.diagnostics} /> : null}

      {activeRun && (
        <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
          {[
            { label: "Total Cost", value: `₹${activeRun.total_cost.toLocaleString()}` },
            { label: "Total Distance", value: `${activeRun.total_km.toLocaleString()} km` },
            { label: "Utilization", value: `${activeRun.utilization_pct.toFixed(1)}%` },
            { label: "Runtime", value: `${activeRun.runtime_ms} ms` },
          ].map((kpi) => (
            <div key={kpi.label} className="bg-slate-900 border border-slate-800 rounded-xl p-3.5">
              <div className="text-[11px] text-slate-400">{kpi.label}</div>
              <div className="text-lg font-semibold text-white mt-0.5 tabular-nums">{kpi.value}</div>
            </div>
          ))}
        </div>
      )}

      {networkDetail && (
        <>
          <DaySlider
            horizonDays={networkDetail.horizon_days}
            selectedDay={selectedDay}
            onChange={setSelectedDay}
          />
          <RouteMap
            hubs={networkDetail.hubs}
            legs={activeRun?.legs ?? []}
            selectedDay={selectedDay}
          />
        </>
      )}

      <ConvergenceChart points={convergence} />
    </div>
  );
};
