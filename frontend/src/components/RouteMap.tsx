import React from "react";
import { CircleMarker, MapContainer, Polyline, Popup, TileLayer } from "react-leaflet";
import type { Hub, RouteLeg } from "../types";

interface RouteMapProps {
  hubs: Hub[];
  legs?: RouteLeg[];
  selectedDay?: number | null;
}

const VEHICLE_COLORS: Record<string, string> = {
  HCV_20T: "#6366f1",
  MCV_12T: "#10b981",
  LCV_6T: "#f59e0b",
  REEFER_15T: "#06b6d4",
  ADHOC: "#f43f5e",
};

export const RouteMap: React.FC<RouteMapProps> = ({ hubs, legs = [], selectedDay = null }) => {
  const hubByCode = new Map(hubs.map((h) => [h.code, h]));
  const visibleLegs = selectedDay ? legs.filter((l) => l.day_index === selectedDay) : legs;

  const center: [number, number] =
    hubs.length > 0
      ? [
          hubs.reduce((sum, h) => sum + h.lat, 0) / hubs.length,
          hubs.reduce((sum, h) => sum + h.lon, 0) / hubs.length,
        ]
      : [20.5937, 78.9629];

  return (
    <div className="h-[460px] w-full rounded-xl overflow-hidden border border-slate-800 relative">
      <MapContainer center={center} zoom={5} className="h-full w-full">
        <TileLayer
          attribution='&copy; OpenStreetMap contributors'
          url="https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png"
        />

        {visibleLegs.map((leg) => {
          const orig = hubByCode.get(leg.origin_code);
          const dest = hubByCode.get(leg.dest_code);
          if (!orig || !dest) return null;
          const color = VEHICLE_COLORS[leg.vehicle_type_code] ?? "#a855f7";
          return (
            <Polyline
              key={leg.id}
              positions={[
                [orig.lat, orig.lon],
                [dest.lat, dest.lon],
              ]}
              pathOptions={{
                color,
                weight: leg.is_adhoc ? 2 : 2.5,
                opacity: 0.78,
                dashArray: leg.is_adhoc ? "6 6" : undefined,
              }}
            >
              <Popup>
                <div className="text-xs text-slate-900 space-y-0.5">
                  <div className="font-semibold">
                    Day {leg.day_index}: {leg.origin_code} → {leg.dest_code}
                  </div>
                  <div>Vehicle: {leg.vehicle_type_code} #{leg.vehicle_instance_idx}</div>
                  <div>Load: {leg.load_volume.toFixed(1)} u | {leg.distance_km.toFixed(1)} km</div>
                  <div>Leg Cost: ₹{leg.leg_cost.toLocaleString()}</div>
                </div>
              </Popup>
            </Polyline>
          );
        })}

        {hubs.map((hub) => (
          <CircleMarker
            key={hub.id}
            center={[hub.lat, hub.lon]}
            radius={hub.is_depot ? 7 : 4.5}
            pathOptions={{
              color: hub.is_depot ? "#38bdf8" : "#94a3b8",
              fillColor: hub.is_depot ? "#0284c7" : "#475569",
              fillOpacity: 0.9,
              weight: 1.5,
            }}
          >
            <Popup>
              <div className="text-xs text-slate-900 space-y-0.5">
                <div className="font-semibold">{hub.code} — {hub.name}</div>
                <div>Type: {hub.is_depot ? "Primary Depot" : "Satellite Hub"}</div>
                <div>Capacity: {hub.capacity.toFixed(1)} units/day</div>
              </div>
            </Popup>
          </CircleMarker>
        ))}
      </MapContainer>

      <div className="absolute bottom-3 left-3 z-[500] bg-slate-950/90 border border-slate-800 rounded-lg px-3 py-2 text-[11px] flex flex-wrap gap-3">
        {Object.entries(VEHICLE_COLORS).map(([label, color]) => (
          <div key={label} className="flex items-center gap-1.5">
            <span className="inline-block w-2.5 h-2.5 rounded-full" style={{ background: color }} />
            <span className="text-slate-300">{label}</span>
          </div>
        ))}
      </div>
    </div>
  );
};
