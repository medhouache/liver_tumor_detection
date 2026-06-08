"use client";
import clsx from "clsx";

interface Option<T extends string> {
  value: T;
  label: string;
  sublabel?: string;
}

interface Props<T extends string> {
  value: T;
  onChange: (next: T) => void;
  options: Option<T>[];
  disabled?: boolean;
  size?: "sm" | "md";
}

export function SegmentedControl<T extends string>({
  value,
  onChange,
  options,
  disabled = false,
  size = "md",
}: Props<T>) {
  const padding = size === "sm" ? "py-1 px-3 text-xs" : "py-1.5 px-4 text-sm";
  return (
    <div
      role="tablist"
      className="inline-flex items-center bg-white p-1 border border-border rounded-lg shadow-card gap-1"
    >
      {options.map((o) => {
        const active = o.value === value;
        return (
          <button
            key={o.value}
            role="tab"
            aria-selected={active}
            disabled={disabled}
            onClick={() => onChange(o.value)}
            className={clsx(
              padding,
              "rounded-md font-medium transition-all duration-150 outline-none",
              active
                ? "bg-primary text-white shadow-card"
                : "text-ink-muted hover:text-primary hover:bg-primary-50",
              disabled && "opacity-50 cursor-not-allowed"
            )}
          >
            <span className="block leading-tight">{o.label}</span>
            {o.sublabel && (
              <span
                className={clsx(
                  "block text-[10px] mt-0.5 leading-none",
                  active ? "text-white/80" : "text-ink-soft"
                )}
              >
                {o.sublabel}
              </span>
            )}
          </button>
        );
      })}
    </div>
  );
}
