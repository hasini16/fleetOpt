import React, { useEffect, useState } from "react";
import { Plus, Trash2 } from "lucide-react";
import { api } from "../api/client";
import { RouteMap } from "../components/RouteMap";
import type { NetworkDetail, NetworkSummary } from "../types";

export const NetworkPage: React.FC = () => {
  const [networks, setNetworks] = useState<NetworkSummary[]>([]);
  const [selected, setSelected] = useState<NetworkDetail | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadNetworks = async () => {
    try {
      const list = await api.listNetworks();
      setNetworks(list);
      if (list.length > 0 && !selected) {
        const detail = await api.getNetwork(list[0].id);
        setSelected(detail);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load networks");
    }
  };

  useEffect(() => {
    void loadNetworks();
  }, []);

  const handleLoadSample = async () => {
    setLoading(true);
    setError(null);
    try {
      const detail = await api.createSampleNetwork(50, 15);
      setSelected(detail);
      await loadNetworks();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to seed sample network");
    } finally {
      setLoading(false);
    }
  };

  const handleDelete = async (id: string) => {
    try {
      await api.deleteNetwork(id);
      if (selected?.id === id) setSelected(null);
      await loadNetworks();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to delete network");
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-xl font-semibold text-white">Network Datasets</h2>
          <p className="text-xs text-slate-400">
            Inspect hubs, fleet classes, and 15-day demand schedules across corridors.
          </p>
        </div>
        <button
          onClick={handleLoadSample}
          disabled={loading}
          className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-500 disabled:opacity-50 text-sm font-medium text-white transition"
        >
          <Plus className="w-4 h-4" />
          {loading ? "Seeding..." : "Load 50-Hub India Sample"}
        </button>
      </div>

      {error && (
        <div className="text-xs text-rose-300 bg-rose-950/40 border border-rose-500/30 rounded-lg px-3 py-2">
          {error}
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
        <div className="space-y-2">
          {networks.length === 0 ? (
            <div className="p-4 rounded-xl border border-dashed border-slate-700 text-xs text-slate-400">
              No networks yet. Click &ldquo;Load 50-Hub India Sample&rdquo; to begin.
            </div>
          ) : (
            networks.map((net) => (
              <div
                key={net.id}
                onClick={() => void api.getNetwork(net.id).then(setSelected)}
                className={`cursor-pointer p-3.5 rounded-xl border transition ${
                  selected?.id === net.id
                    ? "bg-indigo-950/30 border-indigo-500/50"
                    : "bg-slate-900 border-slate-800 hover:border-slate-700"
                }`}
              >
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <div className="text-sm font-medium text-white">{net.name}</div>
                    <div className="text-[11px] text-slate-400 mt-1">
                      {net.hub_count} hubs · {net.vehicle_type_count} fleets · {net.demand_count} lanes
                    </div>
                  </div>
                  <button
                    onClick={(e) => {
                      e.stopPropagation();
                      void handleDelete(net.id);
                    }}
                    className="p-1 text-slate-500 hover:text-rose-400"
                  >
                    <Trash2 className="w-3.5 h-3.5" />
                  </button>
                </div>
              </div>
            ))
          )}
        </div>

        <div className="lg:col-span-2 space-y-4">
          {selected && (
            <>
              <RouteMap hubs={selected.hubs} />
              <div className="bg-slate-900 border border-slate-800 rounded-xl overflow-x-auto">
                <table className="w-full text-xs text-left">
                  <thead className="border-b border-slate-800 text-slate-400">
                    <tr>
                      <th className="px-4 py-2.5">Fleet Class</th>
                      <th className="px-4 py-2.5">Owned</th>
                      <th className="px-4 py-2.5">Capacity</th>
                      <th className="px-4 py-2.5">Fixed / Day</th>
                      <th className="px-4 py-2.5">Cost / km</th>
                      <th className="px-4 py-2.5">Max Range</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-800">
                    {selected.vehicle_types.map((vt) => (
                      <tr key={vt.id}>
                        <td className="px-4 py-2 font-mono text-indigo-300">{vt.code}</td>
                        <td className="px-4 py-2">{vt.owned_count}</td>
                        <td className="px-4 py-2">{vt.capacity} u</td>
                        <td className="px-4 py-2">₹{vt.fixed_daily_cost.toLocaleString()}</td>
                        <td className="px-4 py-2">₹{vt.cost_per_km}</td>
                        <td className="px-4 py-2">{vt.max_distance_km} km</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </>
          )}
        </div>
      </div>
    </div>
  );
};
