export function formatVolume(ml: number | null | undefined): string {
  if (ml == null) return "—";
  if (ml < 0.01) return "0.00 mL";
  return `${ml.toFixed(2)} mL`;
}

export function formatMm3(mm3: number | null | undefined): string {
  if (mm3 == null) return "—";
  return `${Math.round(mm3).toLocaleString()} mm³`;
}

export function formatMm(mm: number | null | undefined, digits = 1): string {
  if (mm == null) return "—";
  return `${mm.toFixed(digits)} mm`;
}

export function formatPercent(p: number | null | undefined, digits = 1): string {
  if (p == null) return "—";
  return `${(p * 100).toFixed(digits)} %`;
}

export function formatSeconds(s: number | null | undefined): string {
  if (s == null) return "—";
  if (s < 60) return `${s.toFixed(1)} s`;
  const m = Math.floor(s / 60);
  const r = Math.round(s % 60);
  return `${m} min ${r} s`;
}
