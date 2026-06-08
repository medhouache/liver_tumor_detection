"use client";
import { Toggle } from "@/components/ui/Toggle";

export interface Overlays {
  liver: boolean;
  tumour: boolean;
  vessel: boolean;
  line: boolean;
}

interface Props {
  overlays: Overlays;
  onChange: (next: Overlays) => void;
  hasVessel: boolean;
  hasTumour: boolean;
}

export function OverlayPanel({ overlays, onChange, hasVessel, hasTumour }: Props) {
  const set = (key: keyof Overlays, value: boolean) =>
    onChange({ ...overlays, [key]: value });
  return (
    <div className="card p-4 space-y-1">
      <div className="stat-label mb-2">Overlays</div>
      <Toggle
        checked={overlays.liver}
        onChange={(v) => set("liver", v)}
        label="Liver"
        description="Predicted liver mask"
        swatchColor="#1F6F8B"
      />
      <Toggle
        checked={overlays.tumour && hasTumour}
        onChange={(v) => set("tumour", v)}
        label="Tumour"
        description={hasTumour ? "Fused & post-processed" : "No tumour detected"}
        swatchColor="#E11D48"
        disabled={!hasTumour}
      />
      <Toggle
        checked={overlays.vessel && hasVessel}
        onChange={(v) => set("vessel", v)}
        label="Vessels"
        description={hasVessel ? "TotalSegmentator output" : "Pending or unavailable"}
        swatchColor="#06B6D4"
        disabled={!hasVessel}
      />
      <Toggle
        checked={overlays.line && hasVessel && hasTumour}
        onChange={(v) => set("line", v)}
        label="Distance marker"
        description="Tumour → nearest vessel"
        swatchColor="#E8632A"
        disabled={!hasVessel || !hasTumour}
      />
    </div>
  );
}
