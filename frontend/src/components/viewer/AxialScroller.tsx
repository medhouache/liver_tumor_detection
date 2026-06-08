"use client";
import { useEffect, useRef } from "react";
import { api } from "@/lib/api";
import type { Overlays } from "./OverlayPanel";

interface Props {
  jobId: string;
  depth: number;          // number of axial slices
  z: number;
  onZ: (next: number) => void;
  overlays: Overlays;
  wl: number;
  ww: number;
  cacheKey?: string | number;  // appended to URL to invalidate after refusion
}

const OVERLAY_KEYS: (keyof Overlays)[] = ["liver", "tumour", "vessel", "line"];

function overlayList(o: Overlays): string[] {
  return OVERLAY_KEYS.filter((k) => o[k]);
}

export function AxialScroller({ jobId, depth, z, onZ, overlays, wl, ww, cacheKey }: Props) {
  const containerRef = useRef<HTMLDivElement>(null);
  const overlaysStr = overlayList(overlays);

  // Wheel + keyboard scrubbing
  useEffect(() => {
    const el = containerRef.current;
    if (!el) return;
    function onWheel(e: WheelEvent) {
      e.preventDefault();
      const step = e.deltaY > 0 ? 1 : -1;
      onZ(Math.max(0, Math.min(depth - 1, z + step)));
    }
    function onKey(e: KeyboardEvent) {
      if (document.activeElement && (document.activeElement as HTMLElement).tagName === "INPUT") return;
      if (e.key === "ArrowUp" || e.key === "ArrowLeft") {
        e.preventDefault();
        onZ(Math.max(0, z - 1));
      } else if (e.key === "ArrowDown" || e.key === "ArrowRight") {
        e.preventDefault();
        onZ(Math.min(depth - 1, z + 1));
      }
    }
    el.addEventListener("wheel", onWheel, { passive: false });
    window.addEventListener("keydown", onKey);
    return () => {
      el.removeEventListener("wheel", onWheel);
      window.removeEventListener("keydown", onKey);
    };
  }, [z, depth, onZ]);

  // Prefetch ±2 neighbours so scrubbing feels instant
  useEffect(() => {
    const overlaysArr = overlayList(overlays);
    for (const delta of [-2, -1, 1, 2]) {
      const zn = z + delta;
      if (zn < 0 || zn >= depth) continue;
      const img = new Image();
      img.src = api.slice(jobId, zn, overlaysArr, { wl, ww }) + (cacheKey ? `&_=${cacheKey}` : "");
    }
  }, [z, depth, overlays, jobId, wl, ww, cacheKey]);

  const src = api.slice(jobId, z, overlaysStr, { wl, ww }) + (cacheKey ? `&_=${cacheKey}` : "");

  return (
    <div ref={containerRef} className="w-full">
      <div className="relative rounded-card overflow-hidden bg-black shadow-hero aspect-square">
        {/* eslint-disable-next-line @next/next/no-img-element */}
        <img src={src} alt={`Axial slice z=${z}`} className="w-full h-full object-contain block" />
        <div className="absolute top-3 left-3 text-[11px] font-medium text-white/90 bg-black/45 backdrop-blur px-2 py-1 rounded-md tabular-nums">
          Axial · z = {z} / {depth - 1}
        </div>
        <div className="absolute bottom-3 right-3 text-[10px] text-white/80 bg-black/45 backdrop-blur px-2 py-1 rounded-md">
          Wheel · ← → · slider
        </div>
      </div>
      <div className="mt-4 px-1">
        <input
          type="range"
          min={0}
          max={depth - 1}
          step={1}
          value={z}
          onChange={(e) => onZ(Number(e.target.value))}
          className="w-full accent-primary"
        />
      </div>
    </div>
  );
}
