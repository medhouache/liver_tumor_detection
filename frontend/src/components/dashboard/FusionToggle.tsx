"use client";
import { SegmentedControl } from "@/components/ui/SegmentedControl";

export type FusionMethod = "weighted" | "smoothor" | "average";

const OPTIONS: { value: FusionMethod; label: string; sublabel: string }[] = [
  { value: "weighted", label: "Weighted", sublabel: "α = 0.6" },
  { value: "smoothor", label: "Smooth-OR", sublabel: "noisy-OR" },
  { value: "average", label: "Average", sublabel: "equal weight" },
];

interface Props {
  value: FusionMethod;
  onChange: (v: FusionMethod) => void;
  disabled?: boolean;
}

export function FusionToggle({ value, onChange, disabled }: Props) {
  return (
    <SegmentedControl<FusionMethod>
      value={value}
      onChange={onChange}
      options={OPTIONS}
      disabled={disabled}
    />
  );
}
