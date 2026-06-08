"use client";
import { useCallback, useEffect, useMemo, useState } from "react";
import { useParams, useRouter } from "next/navigation";
import Link from "next/link";
import { api, type JobResult } from "@/lib/api";
import { useJobStatus } from "@/lib/hooks";
import { Stat } from "@/components/ui/Stat";
import { Button } from "@/components/ui/Button";
import { Badge } from "@/components/ui/Badge";
import { RiskBadge } from "@/components/dashboard/RiskBadge";
import { FusionToggle, type FusionMethod } from "@/components/dashboard/FusionToggle";
import { HeroSlice } from "@/components/dashboard/HeroSlice";
import { PipelineStages } from "@/components/dashboard/PipelineStages";
import { formatMm, formatPercent, formatVolume } from "@/lib/format";

export default function ResultsPage() {
  const params = useParams<{ id: string }>();
  const router = useRouter();
  const jobId = params?.id ?? null;
  const { status } = useJobStatus(jobId, { intervalMs: 1500 });

  const [result, setResult] = useState<JobResult | null>(null);
  const [fusion, setFusion] = useState<FusionMethod>("weighted");
  const [refusing, setRefusing] = useState(false);
  const [cacheKey, setCacheKey] = useState(0);

  // Fetch result whenever status flips to ready/changes
  useEffect(() => {
    if (!jobId) return;
    if (!status) return;
    if (status.status === "segmentation_done" || status.status === "done") {
      api.result(jobId).then((r) => {
        setResult(r);
        setFusion((r.fusion_method as FusionMethod) || "weighted");
      }).catch(() => {});
    }
  }, [status?.status, status?.stages, jobId, status]);

  const onFusionChange = useCallback(async (next: FusionMethod) => {
    if (!jobId || refusing || next === fusion) return;
    setRefusing(true);
    setFusion(next);
    try {
      await api.refuse(jobId, next);
      await api.invalidateCache(jobId);
      const r = await api.result(jobId);
      setResult(r);
      setCacheKey((k) => k + 1);
    } catch (e) {
      // Revert on error
      if (result) setFusion(result.fusion_method as FusionMethod);
    } finally {
      setRefusing(false);
    }
  }, [jobId, fusion, refusing, result]);

  const riskState = useMemo<"safe" | "critical" | "pending" | "no-tumour">(() => {
    if (!result) return "pending";
    if (result.no_tumour_detected) return "no-tumour";
    if (result.min_dist_mm == null) return "pending";
    return result.risk_flag ? "critical" : "safe";
  }, [result]);

  if (!jobId) return null;

  if (!result) {
    return (
      <div className="mx-auto max-w-6xl px-6 py-16 text-center text-ink-muted">
        Loading results…
      </div>
    );
  }

  const noTumour = result.no_tumour_detected;

  return (
    <div className="mx-auto max-w-6xl px-6 py-10 md:py-14">
      {/* Header */}
      <div className="flex flex-col md:flex-row md:items-end md:justify-between gap-4 mb-8">
        <div>
          <div className="text-[11px] font-semibold uppercase tracking-wider text-ink-muted mb-1.5 flex items-center gap-2">
            <Badge tone="primary">Analysis complete</Badge>
            <span className="text-ink-soft">·</span>
            <span>{result.filename}</span>
          </div>
          <h1 className="text-3xl font-semibold text-primary tracking-tight">Results dashboard</h1>
          <p className="text-sm text-ink-muted mt-1">
            Shape {result.shape?.join(" × ")} · spacing {result.spacing_mm?.map((s) => s.toFixed(2)).join(" × ")} mm · device {result.device}
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2.5">
          <Link href={`/viewer/${jobId}`}>
            <Button size="md" variant="primary">Open full viewer</Button>
          </Link>
          <a href={api.maskUrl(jobId, "tumour")} target="_blank" rel="noreferrer">
            <Button size="md" variant="secondary" disabled={noTumour}>Download mask</Button>
          </a>
          <a href={api.reportUrl(jobId)} target="_blank" rel="noreferrer">
            <Button size="md" variant="secondary">Download report</Button>
          </a>
        </div>
      </div>

      {/* Top row: risk + metrics */}
      <div className="mb-6">
        <RiskBadge state={riskState} minDistMm={result.min_dist_mm} />
      </div>

      <div className="grid grid-cols-2 md:grid-cols-4 gap-4 mb-8">
        <Stat
          label="Tumour volume"
          value={noTumour ? "0.00 mL" : formatVolume(result.tumour_volume_ml)}
          sub={noTumour ? "Not detected" : result.tumour_volume_mm3 != null
            ? `${Math.round(result.tumour_volume_mm3).toLocaleString()} mm³`
            : undefined}
          numeric={result.tumour_volume_ml ?? 0}
          format={(v) => formatVolume(v)}
          highlight
          tone={noTumour ? "neutral" : "success"}
        />
        <Stat
          label="Min tumour–vessel distance"
          value={formatMm(result.min_dist_mm)}
          sub={result.min_dist_mm == null
            ? noTumour ? "No tumour to measure" : "TotalSegmentator running…"
            : result.risk_flag ? "Below 20 mm threshold" : "Above 20 mm threshold"}
          numeric={result.min_dist_mm ?? 0}
          format={(v) => formatMm(v)}
          tone={result.risk_flag ? "alert" : "neutral"}
          highlight={result.risk_flag}
        />
        <Stat
          label="Mean confidence"
          value={formatPercent(result.mean_confidence)}
          sub={noTumour ? "—" : `${result.n_tumour_slices ?? 0} axial slices`}
          numeric={result.mean_confidence ? result.mean_confidence * 100 : null}
          format={(v) => `${v.toFixed(1)} %`}
        />
        <Stat
          label="Mean vessel distance"
          value={formatMm(result.mean_dist_mm)}
          sub={result.vessel_file_used ? `Source: ${result.vessel_file_used.replace(".nii.gz", "")}` : undefined}
          numeric={result.mean_dist_mm ?? 0}
          format={(v) => formatMm(v)}
        />
      </div>

      {/* Hero + controls */}
      <div className="grid lg:grid-cols-[1fr,320px] gap-6 mb-8">
        <div className="card p-5">
          <div className="flex items-center justify-between mb-4 flex-wrap gap-3">
            <div>
              <div className="text-sm font-semibold text-ink">
                {noTumour ? "Representative slice" : "Largest tumour cross-section"}
              </div>
              <div className="text-xs text-ink-muted mt-0.5">
                {noTumour
                  ? "Liver mid-slice rendered for orientation"
                  : `Axial z = ${result.hero_slice}`}
              </div>
            </div>
            {!noTumour && (
              <div className="flex items-center gap-2.5">
                <span className="text-[11px] font-medium text-ink-muted">Fusion</span>
                <FusionToggle value={fusion} onChange={onFusionChange} disabled={refusing} />
              </div>
            )}
          </div>
          <HeroSlice
            jobId={jobId}
            z={noTumour ? Math.floor((result.shape?.[2] ?? 1) / 2) : result.hero_slice ?? 0}
            noTumour={noTumour}
            cacheKey={cacheKey}
          />
        </div>

        <div className="flex flex-col gap-4">
          <PipelineStages stages={(status?.stages ?? result.stages).slice(0, 8)} />
          <div className="card p-5">
            <div className="stat-label mb-2">Details</div>
            <dl className="text-[13px] grid grid-cols-2 gap-y-1.5 gap-x-3">
              <dt className="text-ink-muted">Voxel size</dt>
              <dd className="text-ink tabular-nums text-right">{result.voxel_volume_mm3?.toFixed(2)} mm³</dd>
              <dt className="text-ink-muted">Slices w/ tumour</dt>
              <dd className="text-ink tabular-nums text-right">{noTumour ? "—" : result.n_tumour_slices ?? "—"}</dd>
              <dt className="text-ink-muted">Hero slice</dt>
              <dd className="text-ink tabular-nums text-right">{noTumour ? "—" : result.hero_slice ?? "—"}</dd>
              <dt className="text-ink-muted">Fusion method</dt>
              <dd className="text-ink text-right capitalize">{result.fusion_method} {result.fusion_method === "weighted" && `(α=${result.fusion_alpha})`}</dd>
              {result.dice_vs_gt != null && (
                <>
                  <dt className="text-ink-muted">Dice vs GT</dt>
                  <dd className="text-primary font-medium tabular-nums text-right">{result.dice_vs_gt.toFixed(3)}</dd>
                </>
              )}
            </dl>
          </div>
        </div>
      </div>

      <div className="text-[11px] text-ink-soft text-center">
        Live pipeline uses the predicted liver mask, not ground-truth crops. Numbers may differ slightly from thesis figures.
      </div>
    </div>
  );
}
