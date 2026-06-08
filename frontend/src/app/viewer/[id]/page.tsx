"use client";
import { useEffect, useMemo, useState } from "react";
import { useParams } from "next/navigation";
import Link from "next/link";
import { api, type JobResult } from "@/lib/api";
import { useJobStatus } from "@/lib/hooks";
import { AxialScroller } from "@/components/viewer/AxialScroller";
import { OverlayPanel, type Overlays } from "@/components/viewer/OverlayPanel";
import { WindowLevel } from "@/components/viewer/WindowLevel";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { formatMm, formatPercent, formatVolume } from "@/lib/format";

export default function ViewerPage() {
  const params = useParams<{ id: string }>();
  const jobId = params?.id ?? null;
  const { status } = useJobStatus(jobId, { intervalMs: 1500 });
  const [result, setResult] = useState<JobResult | null>(null);
  const [z, setZ] = useState<number>(0);
  const [overlays, setOverlays] = useState<Overlays>({
    liver: true, tumour: true, vessel: true, line: true,
  });
  const [wl, setWl] = useState(50);
  const [ww, setWw] = useState(400);

  useEffect(() => {
    if (!jobId || !status) return;
    if (status.status === "segmentation_done" || status.status === "done") {
      api.result(jobId).then((r) => {
        setResult(r);
        if (r.hero_slice != null) setZ(r.hero_slice);
        else if (r.shape) setZ(Math.floor(r.shape[2] / 2));
      });
    }
  }, [status?.status, status?.stages, jobId, status]);

  const hasVessel = useMemo(() => {
    if (!status) return false;
    const ts = status.stages.find((s) => s.name === "totalseg");
    const dist = status.stages.find((s) => s.name === "distance");
    return ts?.status === "done" && dist?.status === "done";
  }, [status]);
  const hasTumour = !(result?.no_tumour_detected ?? false);

  if (!jobId) return null;
  if (!result || !result.shape) {
    return (
      <div className="mx-auto max-w-7xl px-6 py-16 text-center text-ink-muted">
        Loading viewer…
      </div>
    );
  }

  const depth = result.shape[2];

  return (
    <div className="mx-auto max-w-7xl px-6 py-8">
      <div className="flex items-center justify-between mb-6">
        <div>
          <div className="text-[11px] font-semibold uppercase tracking-wider text-ink-muted mb-1 flex items-center gap-2">
            <Badge tone="primary">Deep viewer</Badge>
            <span>{result.filename}</span>
          </div>
          <h1 className="text-2xl font-semibold text-primary tracking-tight">Axial review</h1>
        </div>
        <Link href={`/results/${jobId}`}>
          <Button variant="secondary" size="md">Back to dashboard</Button>
        </Link>
      </div>

      <div className="grid lg:grid-cols-[280px,1fr,280px] gap-6">
        {/* Left rail */}
        <div className="space-y-4 order-2 lg:order-1">
          <OverlayPanel
            overlays={overlays}
            onChange={setOverlays}
            hasVessel={hasVessel}
            hasTumour={hasTumour}
          />
          <WindowLevel wl={wl} ww={ww} onChange={({ wl, ww }) => { setWl(wl); setWw(ww); }} />
        </div>

        {/* Center: scroller */}
        <div className="order-1 lg:order-2">
          <AxialScroller
            jobId={jobId}
            depth={depth}
            z={z}
            onZ={setZ}
            overlays={overlays}
            wl={wl}
            ww={ww}
          />
        </div>

        {/* Right rail: metrics */}
        <div className="space-y-4 order-3">
          <div className="card p-4">
            <div className="stat-label mb-2">Current slice</div>
            <dl className="text-[13px] grid grid-cols-2 gap-y-1.5 gap-x-3">
              <dt className="text-ink-muted">Index</dt>
              <dd className="text-ink tabular-nums text-right">{z} / {depth - 1}</dd>
              <dt className="text-ink-muted">Position</dt>
              <dd className="text-ink tabular-nums text-right">
                {(z * (result.spacing_mm?.[2] ?? 1)).toFixed(1)} mm
              </dd>
            </dl>
          </div>

          <div className="card p-4">
            <div className="stat-label mb-2">Findings (volume)</div>
            <dl className="text-[13px] grid grid-cols-2 gap-y-1.5 gap-x-3">
              <dt className="text-ink-muted">Tumour</dt>
              <dd className="text-ink tabular-nums text-right font-medium">{formatVolume(result.tumour_volume_ml)}</dd>
              <dt className="text-ink-muted">Confidence</dt>
              <dd className="text-ink tabular-nums text-right">{formatPercent(result.mean_confidence)}</dd>
              <dt className="text-ink-muted">Slices</dt>
              <dd className="text-ink tabular-nums text-right">{result.n_tumour_slices ?? "—"}</dd>
              <dt className="text-ink-muted">Min vessel</dt>
              <dd className={result.risk_flag ? "text-alert-ink font-medium tabular-nums text-right" : "text-ink tabular-nums text-right"}>
                {formatMm(result.min_dist_mm)}
              </dd>
              <dt className="text-ink-muted">Mean vessel</dt>
              <dd className="text-ink tabular-nums text-right">{formatMm(result.mean_dist_mm)}</dd>
            </dl>
            {!hasVessel && hasTumour && (
              <div className="mt-3 text-[11px] text-ink-muted flex items-center gap-2">
                <span className="inline-block w-3 h-3 rounded-full border-2 border-primary border-r-transparent animate-spin" />
                Vessel mapping in progress…
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
