"use client";
import { useEffect } from "react";
import { useParams, useRouter } from "next/navigation";
import { motion } from "framer-motion";
import { Stepper } from "@/components/processing/Stepper";
import { Button } from "@/components/ui/Button";
import { useJobStatus } from "@/lib/hooks";

export default function ProcessingPage() {
  const params = useParams<{ id: string }>();
  const router = useRouter();
  const jobId = params?.id ?? null;
  const { status, error } = useJobStatus(jobId, { stopAfterSegmentation: true });

  // Auto-advance the moment segmentation finishes; vessel stage runs in the background.
  useEffect(() => {
    if (!status) return;
    if (status.status === "segmentation_done" || status.status === "done") {
      router.replace(`/results/${jobId}`);
    }
  }, [status?.status, jobId, router, status]);

  if (!jobId) return null;

  const progress = status?.progress_segmentation ?? 0;
  const filename = status?.filename ?? "scan";

  return (
    <div className="mx-auto max-w-3xl px-6 py-12 md:py-16">
      <div className="text-center mb-10">
        <h1 className="text-2xl md:text-3xl font-semibold text-primary tracking-tight">
          Analysing {filename}
        </h1>
        <p className="mt-2 text-sm text-ink-muted">
          The full inference takes 2–4 minutes on GPU. Vessel mapping (~10 min) continues in the background after results appear.
        </p>
      </div>

      <div className="card-elev p-8 md:p-10">
        <div className="mb-8">
          <div className="flex items-baseline justify-between mb-2">
            <span className="text-[11px] font-semibold uppercase tracking-wider text-ink-muted">
              Segmentation progress
            </span>
            <span className="text-sm font-medium text-ink tabular-nums">
              {Math.round(progress * 100)} %
            </span>
          </div>
          <div className="h-1.5 w-full rounded-full bg-bg overflow-hidden">
            <motion.div
              className="h-full bg-primary rounded-full"
              initial={{ width: 0 }}
              animate={{ width: `${progress * 100}%` }}
              transition={{ duration: 0.3, ease: "easeOut" }}
            />
          </div>
        </div>

        {status ? (
          <Stepper stages={status.stages} />
        ) : (
          <div className="text-sm text-ink-muted">Waking up the models…</div>
        )}

        {(error || status?.error) && (
          <div className="mt-8 rounded-lg border border-alert/30 bg-alert-soft px-4 py-3 text-sm text-alert-ink">
            <div className="font-semibold mb-1">Pipeline error</div>
            <div>{error || status?.error}</div>
            <div className="mt-3">
              <Button size="sm" variant="secondary" onClick={() => router.replace("/")}>
                Start over
              </Button>
            </div>
          </div>
        )}
      </div>

      <p className="mt-6 text-center text-[11px] text-ink-soft">
        Job ID: <span className="font-mono">{jobId}</span>
      </p>
    </div>
  );
}
