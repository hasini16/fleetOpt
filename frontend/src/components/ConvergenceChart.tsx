import React from "react";
import {
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type { ConvergencePoint } from "../types";

interface ConvergenceChartProps {
  points: ConvergencePoint[];
}

export const ConvergenceChart: React.FC<ConvergenceChartProps> = ({ points }) => {
  if (points.length === 0) {
    return (
      <div className="h-52 flex items-center justify-center text-xs text-slate-500 bg-slate-900 border border-slate-800 rounded-xl">
        Run an optimization to visualize live incumbent cost convergence.
      </div>
    );
  }

  return (
    <div className="h-56 bg-slate-900 border border-slate-800 rounded-xl p-4">
      <div className="text-xs font-medium text-slate-300 mb-2">
        Incumbent Objective Cost vs. Elapsed Time (ms)
      </div>
      <ResponsiveContainer width="100%" height="88%">
        <LineChart data={points}>
          <CartesianGrid stroke="#1e293b" strokeDasharray="3 3" />
          <XAxis dataKey="elapsed_ms" stroke="#64748b" fontSize={11} />
          <YAxis stroke="#64748b" fontSize={11} width={70} />
          <Tooltip
            contentStyle={{
              backgroundColor: "#0f172a",
              borderColor: "#334155",
              fontSize: 12,
            }}
          />
          <Line
            type="monotone"
            dataKey="objective_cost"
            stroke="#818cf8"
            strokeWidth={2}
            dot={{ r: 3 }}
          />
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
};
