import clsx from "clsx";
import { HTMLAttributes } from "react";

type Tone = "neutral" | "primary" | "success" | "alert" | "muted";

interface Props extends HTMLAttributes<HTMLSpanElement> {
  tone?: Tone;
}

const TONE: Record<Tone, string> = {
  neutral: "bg-white text-ink border border-border",
  primary: "bg-primary-50 text-primary border border-primary-100",
  success: "bg-success-soft text-primary border border-primary-100",
  alert: "bg-alert-soft text-alert-ink border border-alert/30",
  muted: "bg-bg text-ink-muted border border-border",
};

export function Badge({ tone = "neutral", className, ...rest }: Props) {
  return (
    <span
      className={clsx(
        "inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-[11px] font-medium",
        TONE[tone],
        className
      )}
      {...rest}
    />
  );
}
