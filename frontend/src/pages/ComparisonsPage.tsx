import React, { useEffect, useState } from "react";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { Play } from "lucide-react";
import { api } from "../api/client";
import type { ComparisonResponse, NetworkSummary } from "../types";

export const ComparisonsPage: React.FC = () => {
  const [networks, setNetworks] = useState<NetworkSummary[]>([]);
  const [networkId, setNetworkId] = useState("");
  const [timeLimit, setTimeLimit] = useState(15);
  const [comparison, setComparison] = useState<ComparisonResponse | null>(null);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    void api.listNetworks().then((list) => {
      setNetworks(list);
      if (list.length > 0) setNetworkId(list[0].id);
    });
  }, []);

  const handleRunComparison = async () => {
    if (!networkId) return;
    setLoading(true);
    try {
      const resp = await api.createComparison({
        network_id: networkId,
        strategies: ["greedy_baseline", "ortools_mip", "ortools_vrp_gls"],
        time_limit_seconds: timeLimit,
        optimality_gap_target: 0.01,
        allow_adhoc: true,
      });
      setComparison(resp);
      const timer = setInterval(async () => {
        const updated = await api.getComparison(resp.comparison_group_id);
        setComparison(updated);
        const done = updated.rows.every((r) =>
          ["SUCCEEDED", "INFEASIBLE", "FAILED", "CANCELLED"].includes(r.status)
        );
        if (done) {
          clearInterval(timer);
          setLoading(false);
        }
      }, 1500);
    } catch {
      setLoading(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h2 className="text-xl font-semibold text-white">Scenario Comparator</h2>
          <p className="text-xs text-slate-400">
            Side-by-side comparison of Greedy Baseline vs. OR-Tools MIP vs. OR-Tools GLS.
          </p>
        </div>

        <div className="flex items-end gap-3">
          <select
            value={networkId}
            onChange={(e) => setNetworkId(e.target.value)}
            className="px-3 py-2 rounded-lg bg-slate-900 border border-slate-700 text-sm"
          >
            {networks.map((n) => (
              <option key={n.id} value={n.id}>{n.name}</option>
            ))}
          </select>

          <input
            type="number"
            min={1}
            max={120}
            value={timeLimit}
            onChange={(e) => setTimeLimit(Number(e.target.value))}
            className="w-20 px-3 py-2 rounded-lg bg-slate-900 border border-slate-700 text-sm"
          />

          <button
            onClick={handleRunComparison}
            disabled={!networkId || loading}
            className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-500 disabled:opacity-50 text-sm font-medium text-white"
          >
            <Play className="w-4 h-4" />
            {loading ? "Comparing..." : "Run Comparison"}
          </button>
        </div>
      </div>

      {comparison && (
        <>
          <div className="bg-slate-900 border border-slate-800 rounded-xl overflow-x-auto">
            <table className="w-full text-xs text-left">
              <thead className="border-b border-slate-800 text-slate-400">
                <tr>
                  <th className="px-4 py-2.5">Solver</th>
                  <th className="px-4 py-2.5">Status</th>
                  <th className="px-4 py-2.5">Total Cost</th>
                  <th className="px-4 py-2.5">Fixed</th>
                  <th className="px-4 py-2.5">Variable</th>
                  <th className="px-4 py-2.5">Ad-hoc</th>
                  <th className="px-4 py-2.5">Util %</th>
                  <th className="px-4 py-2.5">vs. Greedy</th>
                  <th className="px-4 py-2.5">Runtime</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800">
                {comparison.rows.map((row) => (
                  <tr key={row.run_id}>
                    <td className="px-4 py-2.5 font-mono text-indigo-300">{row.solver_strategy}</td>
                    <td className="px-4 py-2.5">{row.status}</td>
                    <td className="px-4 py-2.5 tabular-nums">₹{row.total_cost.toLocaleString()}</td>
                    <td className="px-4 py-2.5 tabular-nums">₹{row.fixed_cost.toLocaleString()}</td>
                    <td className="px-4 py-2.5 tabular-nums">₹{row.variable_cost.toLocaleString()}</td>
                    <td className="px-4 py-2.5 tabular-nums">₹{row.adhoc_cost.toLocaleString()}</td>
                    <td className="px-4 py-2.5 tabular-nums">{row.utilization_pct.toFixed(1)}%</td>
                    <td className="px-4 py-2.5 tabular-nums text-emerald-300">
                      {row.improvement_vs_greedy_pct !== null
                        ? `${row.improvement_vs_greedy_pct.toFixed(2)}%`
                        : "—"}
                    </td>
                    <td className="px-4 py-2.5 tabular-nums">{row.runtime_ms} ms</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <div className="h-64 bg-slate-900 border border-slate-800 rounded-xl p-4">
            <div className="text-xs font-medium text-slate-300 mb-2">Total Cost Breakdown by Solver</div>
            <ResponsiveContainer width="100%" height="88%">
              <BarChart data={comparison.rows}>
                <CartesianGrid stroke="#1e293b" strokeDasharray="3 3" />
                <XAxis dataKey="solver_strategy" stroke="#64748b" fontSize={11} />
                <YAxis stroke="#64748b" fontSize={11} width={75} />
                <Tooltip contentStyle={{ backgroundColor: "#0f172a", borderColor: "#334155" }} />
                <Bar dataKey="fixed_cost" stackId="a" fill="#6366f1" name="Fixed Cost" />
                <Bar dataKey="variable_cost" stackId="a" fill="#10b981" name="Variable Cost" />
                <Bar dataKey="adhoc_cost" stackId="a" fill="#f43f5e" name="Ad-hoc Cost" />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </>
      )}
    </div>
  );
};
