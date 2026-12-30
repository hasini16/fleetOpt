import React from "react";
import { AlertTriangle } from "lucide-react";
import type { DiagnosticIssue } from "../types";

interface DiagnosticBannerProps {
  issues: DiagnosticIssue[];
}

export const DiagnosticBanner: React.FC<DiagnosticBannerProps> = ({ issues }) => {
  if (!issues.length) return null;

  return (
    <div className="bg-rose-950/40 border border-rose-500/40 rounded-xl p-4 space-y-3">
      <div className="flex items-center gap-2 text-rose-300 font-medium text-sm">
        <AlertTriangle className="w-4 h-4 shrink-0" />
        <span>Constraint Diagnostics ({issues.length})</span>
      </div>
      <div className="space-y-2">
        {issues.map((issue, idx) => (
          <div
            key={`${issue.code}-${idx}`}
            className="bg-slate-950/70 border border-rose-500/20 rounded-lg p-3 text-xs space-y-1"
          >
            <div className="font-mono text-rose-400">{issue.code}</div>
            <div className="text-slate-200">{issue.message}</div>
            <div className="text-emerald-300/90">Remediation: {issue.remediation}</div>
          </div>
        ))}
      </div>
    </div>
  );
};
