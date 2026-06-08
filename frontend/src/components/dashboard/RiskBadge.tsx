"use client";
import clsx from "clsx";
import { motion } from "framer-motion";

interface Props {
  state: "safe" | "critical" | "pending" | "no-tumour";
  minDistMm?: number | null;
}

export function RiskBadge({ state, minDistMm }: Props) {
  if (state === "no-tumour") {
    return (
      <div className="inline-flex items-center gap-2 px-3 py-1.5 rounded-full bg-bg border border-border text-ink-muted text-sm font-medium">
        <span aria-hidden className="w-2 h-2 rounded-full bg-ink-soft" />
        No tumour detected
      </div>
    );
  }
  if (state === "pending") {
    return (
      <div className="inline-flex items-center gap-2 px-3 py-1.5 rounded-full bg-bg border border-border text-ink-muted text-sm font-medium">
        <span className="inline-block w-3 h-3 rounded-full border-2 border-primary border-r-transparent animate-spin" />
        Computing vessel distance…
      </div>
    );
  }
  if (state === "critical") {
    return (
      <motion.div
        initial={{ opacity: 0, y: 4 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.25 }}
        className="inline-flex items-center gap-2 px-3.5 py-1.5 rounded-full bg-alert text-white text-sm font-semibold shadow-card animate-pulse-soft"
        role="alert"
      >
        <svg viewBox="0 0 24 24" className="w-4 h-4" fill="currentColor">
          <path d="M12 2L1 21h22L12 2zm0 7l7 12H5L12 9zm-1 4v3h2v-3h-2zm0 4v2h2v-2h-2z" />
        </svg>
        CRITICAL — within {minDistMm?.toFixed(1)} mm of vessel
      </motion.div>
    );
  }
  return (
    <motion.div
      initial={{ opacity: 0, y: 4 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.25 }}
      className={clsx(
        "inline-flex items-center gap-2 px-3.5 py-1.5 rounded-full bg-success-soft text-primary border border-primary-100 text-sm font-semibold"
      )}
    >
      <svg viewBox="0 0 24 24" className="w-4 h-4" fill="none" stroke="currentColor" strokeWidth={2.5}>
        <path strokeLinecap="round" strokeLinejoin="round" d="M5 12l5 5L20 7" />
      </svg>
      SAFE — {minDistMm?.toFixed(1)} mm from nearest vessel
    </motion.div>
  );
}
