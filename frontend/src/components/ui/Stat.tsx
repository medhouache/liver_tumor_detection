"use client";
import clsx from "clsx";
import { useCountUp } from "@/lib/hooks";

interface Props {
  label: string;
  value: string;
  sub?: string;
  numeric?: number | null;          // when set, animates count-up
  format?: (v: number) => string;   // formatter for the animated numeric
  highlight?: boolean;              // emphasises with a left accent bar
  tone?: "neutral" | "alert" | "success";
}

export function Stat({ label, value, sub, numeric, format, highlight, tone = "neutral" }: Props) {
  const animated = useCountUp(numeric);
  const shown = numeric != null && format ? format(animated) : value;
  return (
    <div className="card p-5 relative overflow-hidden">
      {highlight && (
        <span
          className={clsx(
            "absolute left-0 top-0 bottom-0 w-1",
            tone === "alert" ? "bg-alert" : tone === "success" ? "bg-primary-500" : "bg-primary"
          )}
        />
      )}
      <div className="stat-label">{label}</div>
      <div className="stat-value mt-1.5 animate-count-up">{shown}</div>
      {sub && <div className="stat-sub mt-1">{sub}</div>}
    </div>
  );
}
