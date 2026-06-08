"use client";
import { useCallback, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import clsx from "clsx";
import { Button } from "@/components/ui/Button";
import { api } from "@/lib/api";

const ACCEPTED = [".nii", ".nii.gz"];

export function Dropzone() {
  const router = useRouter();
  const inputRef = useRef<HTMLInputElement>(null);
  const [dragging, setDragging] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [selected, setSelected] = useState<File | null>(null);
  const [error, setError] = useState<string | null>(null);

  const onFiles = useCallback((files: FileList | File[] | null) => {
    if (!files || !files.length) return;
    const f = files[0];
    const name = f.name.toLowerCase();
    if (!ACCEPTED.some((ext) => name.endsWith(ext))) {
      setError(`Unsupported file type. Upload .nii or .nii.gz.`);
      return;
    }
    setError(null);
    setSelected(f);
  }, []);

  const onSubmit = useCallback(async () => {
    if (!selected) return;
    setSubmitting(true);
    setError(null);
    try {
      const { job_id } = await api.submit(selected);
      router.push(`/process/${job_id}`);
    } catch (e: any) {
      setError(e?.message ?? "Upload failed");
      setSubmitting(false);
    }
  }, [selected, router]);

  return (
    <div className="w-full max-w-3xl mx-auto">
      <div
        onDragEnter={(e) => {
          e.preventDefault();
          e.stopPropagation();
          setDragging(true);
        }}
        onDragOver={(e) => {
          e.preventDefault();
          e.stopPropagation();
          setDragging(true);
        }}
        onDragLeave={(e) => {
          e.preventDefault();
          e.stopPropagation();
          setDragging(false);
        }}
        onDrop={(e) => {
          e.preventDefault();
          e.stopPropagation();
          setDragging(false);
          onFiles(e.dataTransfer.files);
        }}
        onClick={() => inputRef.current?.click()}
        className={clsx(
          "rounded-2xl border-2 border-dashed p-12 md:p-16 text-center cursor-pointer transition-all duration-200",
          dragging
            ? "bg-primary-50 border-primary-300"
            : "bg-white border-border hover:border-primary-300 hover:bg-primary-50/50"
        )}
      >
        <input
          ref={inputRef}
          type="file"
          accept=".nii,.nii.gz,application/gzip,application/octet-stream"
          className="sr-only"
          onChange={(e) => onFiles(e.target.files)}
        />
        <div className="mx-auto w-12 h-12 rounded-full bg-primary-50 border border-primary-100 flex items-center justify-center mb-4">
          <svg viewBox="0 0 24 24" className="w-6 h-6 text-primary" fill="none" stroke="currentColor" strokeWidth={2}>
            <path strokeLinecap="round" strokeLinejoin="round" d="M12 16V4M12 4l-4 4M12 4l4 4" />
            <path strokeLinecap="round" strokeLinejoin="round" d="M4 16v2a2 2 0 002 2h12a2 2 0 002-2v-2" />
          </svg>
        </div>
        <div className="text-lg font-semibold text-ink">
          {selected ? selected.name : "Drag a CT volume here, or click to browse"}
        </div>
        <div className="text-sm text-ink-muted mt-1.5">
          {selected
            ? `${(selected.size / 1e6).toFixed(1)} MB · ready to analyse`
            : "Supported formats: .nii, .nii.gz · Hounsfield-unit abdominal CT"}
        </div>
      </div>

      {error && (
        <div
          role="alert"
          className="mt-4 rounded-lg border border-alert/30 bg-alert-soft px-4 py-3 text-sm text-alert-ink"
        >
          {error}
        </div>
      )}

      <div className="mt-6 flex flex-col sm:flex-row gap-3 sm:items-center sm:justify-between">
        <p className="text-xs text-ink-muted leading-relaxed max-w-md">
          Your scan stays on this machine. Nothing is uploaded to any external service.
        </p>
        <div className="flex gap-2">
          {selected && (
            <Button variant="ghost" size="md" onClick={() => setSelected(null)} disabled={submitting}>
              Clear
            </Button>
          )}
          <Button size="lg" disabled={!selected} loading={submitting} onClick={onSubmit}>
            Analyse scan
          </Button>
        </div>
      </div>
    </div>
  );
}
