"use client";
import { Button } from "@/components/ui/Button";

interface Props {
  wl: number;
  ww: number;
  onChange: (next: { wl: number; ww: number }) => void;
}

const PRESETS: { name: string; wl: number; ww: number }[] = [
  { name: "Liver", wl: 50, ww: 400 },
  { name: "Soft tissue", wl: 40, ww: 350 },
  { name: "Bone", wl: 500, ww: 1500 },
  { name: "Lung", wl: -600, ww: 1500 },
];

export function WindowLevel({ wl, ww, onChange }: Props) {
  return (
    <div className="card p-4 space-y-3">
      <div className="stat-label">Window / Level</div>
      <div className="grid grid-cols-2 gap-3">
        <label className="block">
          <div className="text-[11px] text-ink-muted mb-1">Window width</div>
          <input
            type="number"
            value={ww}
            onChange={(e) => onChange({ wl, ww: Number(e.target.value) })}
            className="w-full h-9 px-3 rounded-md border border-border bg-white text-sm tabular-nums focus:outline-none focus:border-primary"
          />
        </label>
        <label className="block">
          <div className="text-[11px] text-ink-muted mb-1">Window level</div>
          <input
            type="number"
            value={wl}
            onChange={(e) => onChange({ wl: Number(e.target.value), ww })}
            className="w-full h-9 px-3 rounded-md border border-border bg-white text-sm tabular-nums focus:outline-none focus:border-primary"
          />
        </label>
      </div>
      <div>
        <div className="text-[11px] text-ink-muted mb-1.5">Presets</div>
        <div className="flex flex-wrap gap-1.5">
          {PRESETS.map((p) => (
            <Button
              key={p.name}
              size="sm"
              variant={p.wl === wl && p.ww === ww ? "primary" : "secondary"}
              onClick={() => onChange({ wl: p.wl, ww: p.ww })}
            >
              {p.name}
            </Button>
          ))}
        </div>
      </div>
    </div>
  );
}
