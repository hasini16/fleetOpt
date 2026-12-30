import React from "react";

interface DaySliderProps {
  horizonDays: number;
  selectedDay: number | null;
  onChange: (day: number | null) => void;
}

export const DaySlider: React.FC<DaySliderProps> = ({ horizonDays, selectedDay, onChange }) => {
  return (
    <div className="bg-slate-900 border border-slate-800 rounded-xl px-4 py-3 flex items-center gap-4">
      <button
        onClick={() => onChange(selectedDay === null ? 1 : null)}
        className={`px-2.5 py-1 rounded-md text-xs font-medium border transition ${
          selectedDay === null
            ? "bg-indigo-600/20 border-indigo-500/40 text-indigo-300"
            : "bg-slate-800 border-slate-700 text-slate-300 hover:bg-slate-700"
        }`}
      >
        {selectedDay === null ? "Showing All Days" : `Day ${selectedDay}`}
      </button>

      <input
        type="range"
        min={1}
        max={Math.max(1, horizonDays)}
        value={selectedDay ?? 1}
        onChange={(e) => onChange(Number(e.target.value))}
        className="flex-1 accent-indigo-500"
      />

      <span className="text-xs text-slate-400 tabular-nums w-20 text-right">
        1 → {horizonDays} d
      </span>
    </div>
  );
};
