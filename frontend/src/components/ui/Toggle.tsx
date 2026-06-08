"use client";
import clsx from "clsx";

interface Props {
  checked: boolean;
  onChange: (next: boolean) => void;
  label?: string;
  description?: string;
  swatchColor?: string;
  disabled?: boolean;
}

export function Toggle({ checked, onChange, label, description, swatchColor, disabled }: Props) {
  return (
    <label
      className={clsx(
        "flex items-center gap-3 select-none cursor-pointer py-1.5",
        disabled && "opacity-50 cursor-not-allowed"
      )}
    >
      <button
        type="button"
        role="switch"
        aria-checked={checked}
        disabled={disabled}
        onClick={() => onChange(!checked)}
        className={clsx(
          "relative inline-flex h-5 w-9 shrink-0 cursor-pointer rounded-full transition-colors duration-150",
          checked ? "bg-primary" : "bg-border-strong"
        )}
      >
        <span
          className={clsx(
            "pointer-events-none inline-block h-4 w-4 rounded-full bg-white shadow transform transition-transform duration-150",
            checked ? "translate-x-4" : "translate-x-0.5",
            "mt-0.5"
          )}
        />
      </button>
      {swatchColor && (
        <span
          aria-hidden
          className="block w-3 h-3 rounded-sm border border-border"
          style={{ backgroundColor: swatchColor }}
        />
      )}
      <span className="flex-1 min-w-0">
        {label && (
          <span className="block text-sm font-medium text-ink leading-tight">{label}</span>
        )}
        {description && (
          <span className="block text-[11px] text-ink-muted leading-tight">{description}</span>
        )}
      </span>
    </label>
  );
}
