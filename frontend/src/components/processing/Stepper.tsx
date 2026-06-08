"use client";
import { useEffect, useState } from "react";
import clsx from "clsx";
import { motion } from "framer-motion";
import type { Stage } from "@/lib/api";

function useNow(intervalMs: number = 1000): number {
  const [now, setNow] = useState(() => Date.now() / 1000);
  useEffect(() => {
    const id = setInterval(() => setNow(Date.now() / 1000), intervalMs);
    return () => clearInterval(id);
  }, [intervalMs]);
  return now;
}

function fmtElapsed(s: number): string {
  if (s < 60) return `${s.toFixed(0)}s`;
  const m = Math.floor(s / 60);
  const r = Math.round(s % 60);
  return `${m}m ${r.toString().padStart(2, "0")}s`;
}

const LABELS: Record<string, { title: string; sub: string }> = {
  load: { title: "Loading CT volume", sub: "Reading NIfTI header & voxel spacing" },
  liver: { title: "Locating the liver", sub: "Full-slice SegFormer · 4-flip TTA" },
  segformer: { title: "Cropped SegFormer", sub: "Tumour probability map (model 1 of 2)" },
  unet: { title: "Cropped UNet++", sub: "Tumour probability map (model 2 of 2)" },
  fusion: { title: "Fusing models", sub: "Weighted average · α = 0.6" },
  postproc: { title: "Cleaning up", sub: "Threshold · HU gate · geometric refinement" },
  totalseg: { title: "Mapping vessels", sub: "TotalSegmentator on full abdomen (slow)" },
  distance: { title: "Computing distances", sub: "Euclidean distance transform · nearest vessel" },
};

interface Props {
  stages: Stage[];
}

export function Stepper({ stages }: Props) {
  const segStages = stages.filter((s) =>
    ["load", "liver", "segformer", "unet", "fusion", "postproc"].includes(s.name)
  );
  const vesselStages = stages.filter((s) => ["totalseg", "distance"].includes(s.name));

  return (
    <div className="space-y-8">
      <Group title="Segmentation" stages={segStages} />
      <Group title="Vessel distance" stages={vesselStages} muted />
    </div>
  );
}

function Group({ title, stages, muted = false }: { title: string; stages: Stage[]; muted?: boolean }) {
  const now = useNow(1000);
  return (
    <div>
      <h3
        className={clsx(
          "text-[11px] font-semibold uppercase tracking-wider mb-3",
          muted ? "text-ink-soft" : "text-ink-muted"
        )}
      >
        {title}
      </h3>
      <ol className="space-y-3">
        {stages.map((s, idx) => {
          const label = LABELS[s.name] ?? { title: s.name, sub: "" };
          return (
            <li key={s.name} className="flex items-start gap-4">
              <StageGlyph status={s.status} step={idx + 1} />
              <div className="flex-1 min-w-0">
                <div className="flex items-baseline justify-between gap-3">
                  <span
                    className={clsx(
                      "text-sm font-medium leading-tight",
                      s.status === "done" ? "text-primary" :
                      s.status === "running" ? "text-ink" :
                      s.status === "error" ? "text-alert-ink" :
                      s.status === "skipped" ? "text-ink-soft" :
                      "text-ink-muted"
                    )}
                  >
                    {label.title}
                  </span>
                  <span className="text-[11px] text-ink-muted tabular-nums shrink-0">
                    {s.status === "running" && s.started_at
                      ? `${fmtElapsed(now - s.started_at)} elapsed`
                      : s.seconds > 0 ? `${s.seconds.toFixed(1)}s` : ""}
                  </span>
                </div>
                <div className="text-[12px] text-ink-muted leading-tight mt-0.5">
                  {s.status === "error" ? (
                    <span className="text-alert-ink">{s.error || "Error"}</span>
                  ) : (
                    label.sub
                  )}
                </div>
              </div>
            </li>
          );
        })}
      </ol>
    </div>
  );
}

function StageGlyph({ status, step }: { status: Stage["status"]; step: number }) {
  if (status === "done") {
    return (
      <motion.div
        initial={{ scale: 0.6, opacity: 0 }}
        animate={{ scale: 1, opacity: 1 }}
        transition={{ duration: 0.25 }}
        className="w-7 h-7 rounded-full bg-primary text-white flex items-center justify-center shrink-0"
        aria-label="Done"
      >
        <svg viewBox="0 0 24 24" className="w-4 h-4" fill="none" stroke="currentColor" strokeWidth={3}>
          <path strokeLinecap="round" strokeLinejoin="round" d="M5 12l5 5L20 7" />
        </svg>
      </motion.div>
    );
  }
  if (status === "running") {
    return (
      <div className="w-7 h-7 rounded-full bg-primary-50 border-2 border-primary text-primary flex items-center justify-center shrink-0 relative">
        <span className="inline-block w-3 h-3 rounded-full border-2 border-primary border-r-transparent animate-spin" />
      </div>
    );
  }
  if (status === "error") {
    return (
      <div className="w-7 h-7 rounded-full bg-alert-soft border-2 border-alert text-alert-ink flex items-center justify-center shrink-0">
        <span className="text-sm font-bold leading-none">!</span>
      </div>
    );
  }
  if (status === "skipped") {
    return (
      <div className="w-7 h-7 rounded-full bg-bg border border-border text-ink-soft flex items-center justify-center shrink-0 text-[11px]">
        —
      </div>
    );
  }
  return (
    <div className="w-7 h-7 rounded-full bg-bg border border-border text-ink-muted flex items-center justify-center shrink-0 text-[11px] font-medium">
      {step}
    </div>
  );
}
