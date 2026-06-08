"use client";
import { useEffect, useRef, useState } from "react";
import { api, type JobStatus } from "./api";

/**
 * Poll the status endpoint at a steady cadence until the segmentation finishes
 * (or the whole job finishes). Returns the latest snapshot.
 *
 *   const { status, error } = useJobStatus(jobId, { intervalMs: 600 });
 */
export function useJobStatus(jobId: string | null, opts: { intervalMs?: number; stopAfterSegmentation?: boolean } = {}) {
  const intervalMs = opts.intervalMs ?? 700;
  const [status, setStatus] = useState<JobStatus | null>(null);
  const [error, setError] = useState<string | null>(null);
  const timer = useRef<ReturnType<typeof setTimeout> | null>(null);

  useEffect(() => {
    if (!jobId) return;
    let cancelled = false;

    async function poll() {
      try {
        const s = await api.status(jobId!);
        if (cancelled) return;
        setStatus(s);
        setError(null);

        const terminal =
          s.status === "error" ||
          s.status === "done" ||
          (opts.stopAfterSegmentation && s.status === "segmentation_done");
        if (!terminal) {
          timer.current = setTimeout(poll, intervalMs);
        }
      } catch (e: any) {
        if (cancelled) return;
        setError(e?.message ?? String(e));
        timer.current = setTimeout(poll, Math.max(intervalMs * 2, 1500));
      }
    }
    poll();
    return () => {
      cancelled = true;
      if (timer.current) clearTimeout(timer.current);
    };
  }, [jobId, intervalMs, opts.stopAfterSegmentation]);

  return { status, error };
}

/** Animate a number from 0 -> target over `durationMs` ms. */
export function useCountUp(target: number | null | undefined, durationMs = 400): number {
  const [value, setValue] = useState(0);
  useEffect(() => {
    if (target == null || !Number.isFinite(target)) {
      setValue(0);
      return;
    }
    const t0 = performance.now();
    let raf: number;
    const tick = (now: number) => {
      const t = Math.min(1, (now - t0) / durationMs);
      // ease-out cubic
      const eased = 1 - Math.pow(1 - t, 3);
      setValue(target * eased);
      if (t < 1) raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  }, [target, durationMs]);
  return value;
}
