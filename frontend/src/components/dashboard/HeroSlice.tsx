"use client";
import { api } from "@/lib/api";

interface Props {
  jobId: string;
  z: number;
  overlays?: string[];
  noTumour?: boolean;
  cacheKey?: string | number;
}

export function HeroSlice({ jobId, z, overlays = ["liver", "tumour", "vessel", "line"], noTumour, cacheKey }: Props) {
  if (noTumour) {
    return (
      <div className="aspect-square w-full max-w-[640px] mx-auto rounded-card bg-white border border-border flex items-center justify-center text-center p-8 shadow-card">
        <div>
          <div className="mx-auto w-12 h-12 rounded-full bg-bg border border-border flex items-center justify-center mb-3">
            <svg viewBox="0 0 24 24" className="w-6 h-6 text-ink-muted" fill="none" stroke="currentColor" strokeWidth={2}>
              <circle cx="12" cy="12" r="9" />
              <path strokeLinecap="round" d="M8 12h8" />
            </svg>
          </div>
          <div className="text-base font-semibold text-ink">No tumour detected</div>
          <div className="text-sm text-ink-muted mt-1 max-w-xs mx-auto leading-relaxed">
            The pipeline did not find evidence of hepatic lesions in this volume.
          </div>
        </div>
      </div>
    );
  }

  const src = api.slice(jobId, z, overlays);
  return (
    <div className="relative w-full max-w-[640px] mx-auto rounded-card overflow-hidden shadow-hero bg-black">
      {/* eslint-disable-next-line @next/next/no-img-element */}
      <img
        src={`${src}${cacheKey ? `&_=${cacheKey}` : ""}`}
        alt={`Axial slice z=${z}`}
        className="w-full h-auto block"
      />
      <div className="absolute top-3 left-3 flex flex-col gap-1.5">
        <span className="text-[11px] font-medium text-white/90 bg-black/40 backdrop-blur px-2 py-1 rounded-md">
          Axial · z = {z}
        </span>
      </div>
      <div className="absolute bottom-3 right-3 flex items-center gap-3 text-[10px] text-white/90 bg-black/40 backdrop-blur px-2.5 py-1 rounded-md">
        <LegendDot color="#1F6F8B" label="Liver" />
        <LegendDot color="#E11D48" label="Tumour" />
        <LegendDot color="#06B6D4" label="Vessel" />
      </div>
    </div>
  );
}

function LegendDot({ color, label }: { color: string; label: string }) {
  return (
    <span className="inline-flex items-center gap-1">
      <span aria-hidden className="block w-2 h-2 rounded-sm" style={{ backgroundColor: color }} />
      {label}
    </span>
  );
}
