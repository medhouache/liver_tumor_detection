import type { Stage } from "@/lib/api";
import clsx from "clsx";

const LABELS: Record<string, string> = {
  load: "Load",
  liver: "Liver localiser",
  segformer: "SegFormer",
  unet: "UNet++",
  fusion: "Fusion",
  postproc: "Post-process",
  totalseg: "Vessel segmentation",
  distance: "Vessel distance",
};

export function PipelineStages({ stages }: { stages: Stage[] }) {
  return (
    <div className="card p-4">
      <div className="stat-label mb-3">Pipeline</div>
      <ul className="grid grid-cols-2 md:grid-cols-4 gap-2.5">
        {stages.map((s) => (
          <li
            key={s.name}
            className={clsx(
              "rounded-lg border px-3 py-2 flex flex-col gap-0.5",
              s.status === "done" && "border-primary-100 bg-primary-50/50",
              s.status === "running" && "border-primary-200 bg-primary-50",
              s.status === "error" && "border-alert/40 bg-alert-soft",
              s.status === "skipped" && "border-border bg-bg",
              s.status === "pending" && "border-border bg-white"
            )}
          >
            <div className="flex items-center justify-between gap-2">
              <span
                className={clsx(
                  "text-[12px] font-medium",
                  s.status === "error" ? "text-alert-ink" : "text-ink"
                )}
              >
                {LABELS[s.name] ?? s.name}
              </span>
              <Glyph status={s.status} />
            </div>
            <span className="text-[11px] text-ink-muted tabular-nums">
              {s.seconds > 0 ? `${s.seconds.toFixed(1)}s` : s.status === "running" ? "running…" : "—"}
            </span>
          </li>
        ))}
      </ul>
    </div>
  );
}

function Glyph({ status }: { status: Stage["status"] }) {
  if (status === "done") {
    return (
      <svg viewBox="0 0 24 24" className="w-3.5 h-3.5 text-primary" fill="none" stroke="currentColor" strokeWidth={3}>
        <path strokeLinecap="round" strokeLinejoin="round" d="M5 12l5 5L20 7" />
      </svg>
    );
  }
  if (status === "running") {
    return <span className="inline-block w-3 h-3 rounded-full border-2 border-primary border-r-transparent animate-spin" />;
  }
  if (status === "error") {
    return <span className="text-alert-ink text-sm leading-none">!</span>;
  }
  if (status === "skipped") {
    return <span className="text-ink-soft text-[11px]">—</span>;
  }
  return <span className="w-2 h-2 rounded-full bg-border-strong" />;
}
