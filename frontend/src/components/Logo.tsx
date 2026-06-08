"use client";
import { useState } from "react";
import { api } from "@/lib/api";

interface LogoProps {
  className?: string;
  size?: number;
  showWordmark?: boolean;
}

export function Logo({ className = "", size = 32, showWordmark = true }: LogoProps) {
  const [failed, setFailed] = useState(false);

  return (
    <div className={`flex items-center gap-3 ${className}`}>
      {!failed ? (
        // eslint-disable-next-line @next/next/no-img-element
        <img
          src={api.logoUrl()}
          alt="Hepalys logo"
          width={size}
          height={size}
          className="object-contain"
          onError={() => setFailed(true)}
        />
      ) : (
        <div
          className="rounded-md bg-primary-700 flex items-center justify-center text-white font-bold"
          style={{ width: size, height: size }}
        >
          H
        </div>
      )}
      {showWordmark && (
        <div className="flex flex-col leading-none">
          <span className="font-semibold text-primary tracking-tight text-[15px]">
            Hepalys
          </span>
          <span className="text-[10px] text-ink-muted uppercase tracking-[0.14em]">
            Liver tumour AI
          </span>
        </div>
      )}
    </div>
  );
}
